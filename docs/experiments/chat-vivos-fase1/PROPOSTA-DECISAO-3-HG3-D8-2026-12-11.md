# PROPOSTA — Decisão 3: herança de linhagem (H-G3 / D8)

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD investigado:** `ba314e41`
**Worktree:** `~/workspace/nlg-chat-vivos-worktree` · **Âmbito:** somente investigação (leitura + este documento).
Nada foi alterado: nenhum código, teste ou regra; nenhum commit, push, merge ou PR.
**Decisões em causa:** Decisão 3 da auditoria (herança de linhagem — chat/paredes/marcos viajam para o
filho, ou mantém-se o desenho?); H-G3 (linhagem descarta chat/paredes/marcos); D8 (marcos não herdam —
a porta morre a cada geração).

**Documentos lidos antes de investigar:** `AUDITORIA-COMPLETA-2026-12-11.md` (H-G3, D8),
`RELATORIO-ONDA2-FINAL-2026-12-11.md`, `AUDITORIA-FINAL-C-B1-2026-12-11.md`,
`REGRAS_DO_PROJETO.md` (§8/§9/§10), `ARQUITETURA-2DB-PLUS-X.md`.
**Dados do experimento lidos (só leitura):** `~/workspace/experimento-12x12-fase2-2026-12-10/results.json`
e `results-individuals.jsonl` (17 gerações × 30 indivíduos = 510; parado na geração 16).

**Correção prévia ao enunciado da auditoria — ler primeiro:** a auditoria (HEAD `2b02e205`) afirma em H-G3
que a herança de linhagem descarta "chat, paredes e marcos". **A parte das paredes já não é verdadeira
no HEAD atual.** O commit `e5935107` ("fix(onda2): H-G4 re-verificação via rota + H-G10 paredes
inferidas na herança") fez as paredes inferidas viajarem na linhagem, com portão próprio de segredo
(ver §1.2). O que continua descartado é só **chat e marcos**. O resto desta proposta usa o estado atual
do código, não o da auditoria — e assinala onde a auditoria e o `ARQUITETURA-2DB-PLUS-X.md` (§2, tabela)
estão desatualizados quanto às paredes.

---

## 1. Estado atual exato — o que herda, o que descarta

### 1.1 O caminho de produção: `transfer_inheritance` (vivo)

Dois únicos chamadores em produção, ambos em `src/neural_link_game/evolution/breeding.py`:

| Chamador | Linha | Quando |
|---|---|---|
| `PopulationBreeder.breed` (clássico, barreira de geração) | `:176` | um `transfer_inheritance(parent, child)` por filho, depois de `attach_brain` |
| `PopulationBreeder.breed_replacement` (temporal, reposição por linhagem) | `:325` | um `transfer_inheritance(parent, child)` por substituto |

A implementação vive em `src/neural_link_game/evolution/inheritance.py`:

- `build_inherited_map_records(parent_episode, parent_id=...)` — `:148-294`: constrói os registros de mapa.
- `transfer_inheritance(parent_member, child_member)` — `:296-384`: entrega os registros ao filho
  (`child_episode.inherited_knowledge = existing + new_records`, `:330`), aplica as paredes herdadas
  direto no mapa do filho (`individual_map.add_wall`, `:335-340`) e transmite habilidades validadas/
  refutadas entre repositórios de aprendizagem (`inherit_validated_skills` / `inherit_refuted_skills`,
  `:367-376`). Não toca em pesos (o reprodutor já os herdou/mutou), placar (zerado), trajetória nem
  recompensas — conforme REGRAS §4 (Fase D).

#### O que viaja hoje (produção)

| Conteúdo | Fonte no pai | Semeadura no filho | Portão de segredo |
|---|---|---|---|
| Células visitadas próprias (minicélulas) | `parent_map.visited_cell_set()` (`inheritance.py:214-231`) | `spatial_map_knowledge` → `_ensure_individual_map_seeded` (`episode.py:1452-1489`), origem `"memory"` | Semântico (H-G2): qualquer minicélula da célula semântica do alvo é excluída (`_cell_is_secret`, `:216-218`); filtragem repetida na leitura (`spatial_map_knowledge`, `episode.py:3251-3300`) |
| Células `spatial-cell` que o pai já herdou (cadeia acumula: neto recebe o que o avô sabia, com `original_source_id` original) | `parent_episode.inherited_knowledge`, só `kind == "spatial-cell"` (`inheritance.py:185-212`) | idem | idem; registros em quadro semântico comparados diretamente com as células semânticas secretas (`inheritance.py:171-176`) |
| Paredes inferidas (H-G10, **desde `e5935107`**) | registros `inferred-wall` herdados pelo pai + `parent_map.walls()` (`inheritance.py:232-273`) | direto no mapa (`add_wall`, `:335-340`) + reaplicadas em `_ensure_individual_map_seeded` (`episode.py:1490-1510`) | Portão PRÓPRIO, mais largo (`_wall_is_secret_or_adjacent`): exclui parede secreta **ou adjacente** (Chebyshev ≤ 1) à célula secreta (`inheritance.py:243-247, 259-263`) — as paredes do quartinho de B, juntas, triangulariam B |
| Habilidades validadas (contexto → ação, 3+ sucessos) | `parent_repo.validated_skills()` → `child_repo.inherit_validated_skills` (`inheritance.py:367-370`) | contexto do `LearnedSkillSensor`, fora do banco; **não** contam em `validated_skill_count` (H-G5.3) | Só `context_hash` (sha256 de sensores) + ação; nenhuma coordenada viaja |
| Habilidades refutadas (evidência negativa) | `parent_repo.refuted_skills()` → `inherit_refuted_skills` (`inheritance.py:371-376`) | saldo negativo semeado no banco do filho | idem |
| Pesos do cérebro (elite = clone exato; demais = clone mutado, 5% σ=0,1) | `breeding.py:145-170` (`breed`), `:293-300` (`breed_replacement`) | `attach_brain` | — (não é conhecimento espacial) |

#### O que é descartado hoje (produção)

| Conteúdo descartado | Onde morre | Porquê (mecanismo exato) |
|---|---|---|
| **Células aceites via chat** (origem `"chat"`) | O aceite vive só no mapa em memória daquela vida | `build_inherited_map_records` lê **só** duas fontes: `inherited_knowledge` do pai (registros `spatial-cell`) e `visited_cell_set()` (visitas próprias). Células aceites via chat são `add_known`, não visita (`episode.py:3579`, `_seed_semantic_cell(..., origin=ORIGIN_CHAT)`), logo nunca entram em `visited_cell_set()`. E o ficheiro `inheritance.py` **não tem nenhuma referência** a `individual_memory` nem a `ORIGIN_CHAT` (a única menção a "chat" é o comentário de quadro em `:171`). O aceite **é** registado em `IndividualMemory` quando ela existe (`accept_collective_map_message`, `episode.py:3545-3572`, chave `spatial-cell:<map_id>:default:semantic:<x>:<y>`, `outcome="accepted_from_chat"`) — mas a linhagem de produção **nunca lê `IndividualMemory`**: zero ocorrências de `individual_memory` / `PopulationMemoryManager` em `evolution/` e em `service/live_run.py`; `EpisodeRunner.individual_memory` nasce `None` (`episode.py:852`) e nenhum caminho de produção o liga (ver §2.2 e §5). Sem `IndividualMemory`, o aceite nem sequer é registado — vive só no mapa em memória e morre com o indivíduo (conflito C-2DB-4). |
| **Marcos — todos os tipos** (GOAL, KEY, DOOR, ENEMY, TRAP, TELEPORT) | `IndividualSpatialMap._landmarks` do pai nunca é lido pela herança | `build_inherited_map_records` não toca em `parent_episode.individual_map.landmarks()` / `landmark_cells()`; `InheritedKnowledge` não tem nenhum `kind` de marco; `_ensure_individual_map_seeded` (`episode.py:1452-1510`) semeia células e paredes herdadas, mas nenhum marco herdado — marcos no filho só nascem de (a) semeadura coletiva validada (`_seed_validated_shared_locations`, `:1376-1450`, via `register_validated_landmark`, `:1560-1576`) ou (b) experiência própria em vida (`add_landmark` em `episode.py:1946, 1978, 2017, 2100, 2244, 2256`). |
| **Cursor de chat / histórico aceite** (temporal) | `breed_replacement` herda o cursor do pai (`breeding.py:280`) | O substituto continua a leitura **a partir** da posição do pai — não relê o histórico, logo não re-aceita o que o pai aceitou. Decisão provisória registada no próprio código (decisão 8 aberta). No clássico o cursor nasce em 0 (`episode.py:735`) e `begin_generation` não o toca (ver §1.3). |
| Pontuação, rota, trajetória, recompensas, registos de movimentação | por desenho (REGRAS §4) | `transfer_inheritance` não os toca; placar nasce zerado por episódio. **Não é objeto desta decisão.** |

**Resumo numa frase:** a linhagem de produção transporta *visitas próprias + cadeia de herdados + paredes
inferidas + habilidades validadas/refutadas + pesos*. Tudo o resto que o pai aprendeu em vida por via
social (chat) ou como identidade tipada (marco) morre com ele — excepto o que já atravessou o coletivo
validado (2 fontes), que re-entra no filho pela semeadura coletiva no nascimento (ver §1.3).

### 1.2 Paredes: o que mudou desde a auditoria (H-G10)

- Antes (`2b02e205`, auditoria H-G3/H-G10): paredes inferidas **não** viajavam; o filho nascia sem nenhuma
  parede e re-colidia para inferir cada uma; as rotas iniciais planeavam através de paredes/porta fechada.
- Agora (`e5935107`, HEAD atual): paredes viajam, com o portão largo (secreta ou adjacente, Chebyshev ≤ 1).
  Testes: `tests/test_chat_vivos_onda2_h_g4_h_g10_d5_d6.py:165-215` (transferência, cadeia e portão).
- Consequência para a decisão 3: **a opção "herdar paredes" já está executada e não precisa de decisão**.
  O que a decisão 3 ainda tem de decidir é só **chat e marcos**. Os documentos
  `ARQUITETURA-2DB-PLUS-X.md` (§2, linha de `transfer_inheritance`: "não carrega aceites de chat,
  paredes nem marcos") e a auditoria §2 H-G3 ("paredes inferidas e marcos também não viajam") estão
  desatualizados quanto às paredes — ver §7 (implementável sem decisão: correção documental).

### 1.3 O que o filho recebe NO nascimento por outros canais (não é linhagem)

Isto é essencial para calibrar as opções: parte do que a linhagem descarta **já re-entra** no filho por
outra via — mas só o validado, e nunca a porta.

| Canal | Quando | O que entrega | Porta? |
|---|---|---|---|
| Semeadura coletiva validada — B | `_seed_validated_final_point` (`episode.py:1243-1295`), chamada em `_ensure_individual_map_seeded` (`:1506`) e na re-verificação de 25 ticks (`_recheck_validated_locations`, `:1512-1532`, via `_route_features`, sempre ligado — H-G4 corrigido) | Célula de B (origem `"memory"`) + marco GOAL (`register_validated_landmark`, `:1293`), **só após validação por 2 fontes** | Não se aplica |
| Semeadura coletiva validada — locais | `_seed_validated_shared_locations` (`episode.py:1376-1450`) | Células + marcos KEY / ENEMY / TRAP (`_landmark_kind_for_discovery_id`, `:1359-1374`) e TELEPORT (origem/destino, `:1444-1447`), só validados | **Não** — `_shared_location_discovery_ids` (`:1323-1357`) exclui deliberadamente a porta: "semear a sua localização compartilhada revelaria B por adjacência". `register_validated_landmark` nunca é chamado com DOOR (`:1293` GOAL, `:1428` só KEY/ENEMY/TRAP, `:1444/:1447` TELEPORT). D3 revalidado em 2026-12-11 (REGRAS §10.2) |
| Releitura do histórico de chat (clássico) | Cursor nasce em 0 (`episode.py:735`); `EvolutionCoordinator.begin_generation` (`coordinator.py:467-475`) liga `world_knowledge_memory` + `collective_memory` a cada geração mas **não toca no cursor** | O recém-nascido pode reler **todo** o histórico e re-aceitar ofertas de mapa em vida (área-descoberta, 1 fonte, sem validação) — é "chat como herança" por releitura, não por linhagem | As ofertas de mapa nunca carregam a célula de B (guarda semântica H-G8 em `accept_collective_map_message`, `episode.py:3540-3544`); a porta **pode** aparecer como célula conhecida via oferta (é uma célula como as outras para o ofertante), mas **sem identidade de marco** — o aceite semeia células, nunca marcos |
| Releitura do histórico (temporal / LiveRun) | `wire_chat` (`service/live_run.py:60-78`) fixa o cursor em `latest_message_id`; `breed_replacement` herda o cursor do pai (`breeding.py:280`) | O recém-nascido **não** vê o histórico — só o futuro | — (semântica divergente: decisão 8 / C-B11, aberta) |

Conclusão: **o marco DOOR é o único conhecimento espacial que não tem nenhum caminho inter-geracional.**
KEY/GOAL/ENEMY/TRAP/TELEPORT chegam ao filho via coletivo validado; células de chat chegam (no clássico)
por releitura do histórico em vida; a porta só existe no filho se ele próprio a encontrar com os sensores
(D3). É esta assimetria que D8 descreve.

### 1.4 Como nasce o marco DOOR em vida (o que teria de ser herdado)

Duas únicas fontes, ambas de experiência própria (`AUDITORIA-FINAL-C-B1-2026-12-11.md` §4.1, reverificado
neste HEAD):

1. **Adjacência após destrancar** — `episode.py:1955-1980`: quando `door_unlocked_tick is not None` e o
   agente está a distância de Chebyshev 1 de uma célula de porta, `add_landmark(door_cell, LANDMARK_DOOR)`.
   Pré-condição: a porta já estar destrancada, o que exige a chave (regra `has_item → unlock_door`).
2. **Abertura própria** — `episode.py:2095-2102`: evento `door.opened` com `actor_entity_id == agent_id`,
   `add_landmark(door_cell, LANDMARK_DOOR)`.

Efeito do marco: entra em `_route_candidates` (`episode.py:1595-1612`, prioridade
`ROUTE_TARGET_PRIORITY = (GOAL, DOOR, KEY)`, `route_planning.py:87`) — sem marco DOOR, o portador da
chave **não tem rota para a porta** (D3, dependência circular). O marco alimenta também as 8 features
de marcos (`individual_map.landmark_features`, `individual_map.py:207-240`, peso DOOR 0,3).

Agravante registado (auditoria D8): `add_landmark` é "primeiro vence" (`individual_map.py:179-191`) —
um marco registado numa célula bloqueia outro tipo na mesma célula, sem teste de interação. No mapa
12×12 não há colisão (chave (6,6), porta (10,11), B (11,11) são células distintas), mas qualquer
proposta de herança de marcos tem de decidir o que acontece quando o marco herdado e um marco validado
posterior discordam na mesma célula.

---

## 2. As duas heranças mapeadas

### 2.1 Tabela comparativa

| | **Herança A — linhagem (`transfer_inheritance`)** | **Herança B — gestor (`PopulationMemoryManager.load_inheritance`)** |
|---|---|---|
| Ficheiro | `src/neural_link_game/evolution/inheritance.py:148-384` | `src/neural_link_game/memory/population_memory.py:895-1173` (`load_inheritance`); `consolidate_and_release` `:1175-...` |
| Quem chama | `breeding.py:176` (`breed`) e `:325` (`breed_replacement`) — **produção** | `examples/run_a_to_b_population.py:287` (`_make_life`) — **só o exemplo** |
| Quem a alimenta | Nada persiste: lê os artefactos em memória do pai (mapa individual + repositório de aprendizagem) no instante do nascimento | `consolidate_and_release` (`run_a_to_b_population.py:889, 1067`): no fim da vida, `_export_for_consolidation` (`population_memory.py:338-...`) exporta **todo** o `local_knowledge` + `local_evidence` do `IndividualMemory` para `heritage.sqlite3` (canónico, append-only, com `individual_knowledge_refs` por indivíduo) |
| Carrega células de visita própria? | Sim (minicélulas) | Sim — via `local_knowledge` consolidado |
| Carrega paredes inferidas? | Sim (H-G10) | Sim, em princípio — `_export_for_consolidation` exporta todos os `kind` de `local_knowledge` (não filtra por tipo); **não verificado** se alguma parede chega a ser registada em `IndividualMemory` (o registo de paredes vive no mapa em memória, não no `IndividualMemory`) |
| Carrega **aceites de chat**? | **Não** (ver §1.1) | **Sim** — é a diferença central. O aceite é registado em `IndividualMemory` com `kind="spatial-cell"`, chave `...:semantic:<x>:<y>`, `outcome="accepted_from_chat"` (`episode.py:3545-3572`); consolidado, volta como `InheritedKnowledge(kind="spatial-cell")` no filho; e `_ensure_individual_map_seeded` semeia-o no quadro certo (registo semântico → expande nas 100 minicélulas, `episode.py:1472-1481`). A cadeia acumula: um registo herdado via B volta a viajar na próxima geração pela mesma via |
| Carrega **marcos**? | **Não** | **Não** — `load_inheritance` devolve `InheritedKnowledge` de qualquer `kind` presente no `local_knowledge`, mas **nenhum marco é alguma vez registado em `IndividualMemory`**: `add_landmark` escreve só em `IndividualSpatialMap._landmarks` (em memória) e nenhum sítio do código persiste marcos no `IndividualMemory`. Ou seja, mesmo a herança B não resolve D8 — resolve só H-G3-chat |
| Carrega habilidades validadas/refutadas? | Sim, entre repositórios (`inherit_validated_skills` / `inherit_refuted_skills`) | Sim — via `kind="learned-skill"` consolidado (com `unpublished_delta` / `evidence_is_published` para não duplicar agregados, `population_memory.py:895-1050`) |
| Proveniência | `original_source_id` preservado na cadeia; resumo no evento `"born"` (`history`, `breeding.py:177-190, 326-339`) | `original_source_id` + `LazyEvidence` (evidência canónica consultada a pedido, `population_memory.py:90-99`); referências por indivíduo em `individual_knowledge_refs`; reconciliação de refs do pai consolidado depois do nascimento do filho (`:1010-1040`) |
| Portão de segredo | Semântico, 3 camadas (não-registo em `_record_spatial_visit`, filtro em `build_inherited_map_records`, filtro na leitura em `spatial_map_knowledge`) | Filtragem **não verificada** nesta investigação: `load_inheritance` não mostra um filtro de segredo próprio no troço lido — depende dos portões a montante (o registo em `IndividualMemory` já passa por `accept_collective_map_message`, que recusa células secretas semânticas, `episode.py:3540-3544`). **É um ponto a verificar antes de qualquer reutilização de B** (ver §8) |
| Estado | **Viva em produção** (único caminho de herança dos experimentos) | **Morta em produção**: zero ocorrências de `PopulationMemoryManager` em `evolution/`; zero em `service/`; `consolidate_and_release` / `load_inheritance` só são chamados no exemplo. Confirmado por grep neste HEAD. O teste `tests/test_population_memory_2_plus_x.py` fixa a estrutura do gestor (heritage + chat + 1 slot individual) — próximo mas não idêntico ao 2db+x de REGRAS §8 (ver `ARQUITETURA-2DB-PLUS-X.md` §2.1) |
| Porque é que B está morta? | — | A produção cresceu por outro caminho: `CollectiveMemory` (validados) + `WorldKnowledgeMemory` (chat dos vivos) + `transfer_inheritance` (linhagem em memória), ligados por `EvolutionCoordinator.begin_generation` / `PopulationFactory.create`. O gestor foi construído para o exemplo `run_a_to_b_population.py` e nunca foi ligado ao coordenador. A unificação ("qual dos dois é o Banco de Herança canónico") é uma decisão pendente registada em `ARQUITETURA-2DB-PLUS-X.md` §2.1 e §8 — **fora** da decisão 3, mas qualquer opção que passe por B esbarra nela. |

### 2.2 Porque é que a divergência importa para a decisão 3

- A herança B **já implementa** a semântica "chat viaja na linhagem" (com proveniência e dedup).
  A decisão 3 não precisa de inventar o mecanismo para o chat — precisa de decidir **se** o mecanismo
  deve ser ligado à produção, e por qual via (ligar o gestor ao coordenador vs. estender
  `transfer_inheritance` para ler os aceites do pai).
- **Mas há um obstáculo estrutural prévio:** em produção o `IndividualMemory` nem existe
  (`episode.py:852`, `None`; nenhum caminho de produção o liga — o runner 12×12 regista-o
  explicitamente: "individual_memory NÃO é necessária para o chat funcionar em vida",
  `run_key_door_teleport_12x12.py:266`, no outro worktree). Sem `IndividualMemory`, o aceite de chat
  **não é registado em lado nenhum** — não há nada para herdar, por nenhuma das duas vias. Qualquer
  opção de "herdar chat" exige primeiro ligar o `IndividualMemory` em produção (ou registar os aceites
  noutro artefacto do pai legível no nascimento) — isto é o conflito C-2DB-4.
- Para **marcos**, nem B ajuda: nenhum dos dois caminhos persiste marcos. Herdar marcos exige um
  `kind` novo de registo (ou transporte direto mapa→mapa no `transfer_inheritance`) em qualquer opção.

---

## 3. D8 quantificado — o que a porta morrer a cada geração custou no experimento parado

Fonte: `results-individuals.jsonl` (510 indivíduos, gens 0–16), recalculado nesta investigação.
Geometria do mapa: A (0,0), chave (6,6), porta (10,11), B (11,11)
(`key_door_teleport_12x12.py:84-89`, outro worktree) — a porta é vizinha ortogonal oeste de B.

### 3.1 Números

| Medida | Valor |
|---|---|
| Indivíduos que coletaram a chave | **9 / 510 (1,8%)** |
| Indivíduos que chegaram à porta (com chave) | **3 / 510 (0,6%)** — os únicos 3 `reached_door_tick` não-nulos; todos com chave |
| Portas abertas | **3** (gens 11, 12, 16 — 1 por geração) |
| Chegadas a B | **2** (gens 11, 12) |
| `key_tick` dos 9 coletores | 165–267 (a coleta da chave já consome quase toda a vida média) |
| Intervalo chave → porta nos 3 que abriram | **70, 90 e 83 ticks** (gen11: 233→303; gen12: 223→313; gen16: 165→248) |
| Gerações em que **todos** nascem sabendo a chave (coletivo validado) | 30/30 nas gens 11–16 |
| Gerações em que **todos** nascem sabendo B (coletivo validado) | 30/30 nas gens 13–16 |
| Gerações em que **alguém** nasce sabendo a porta | **0 / 17** — estrutural: não existe canal (ver §1.3) |
| Chaves coletadas nas gens 13, 14, 15 (todos sabendo a chave **e** B ao nascer) | **0, 0, 0** |
| Células de origem `"chat"` no mapa ao fim da vida (soma das 510 vidas) | **30.796 minicélulas** (~60 por indivíduo; ≈ 308 aceites semânticos de ~100 minicélulas cada) — tudo perdido na morte em produção (não viaja na linhagem; só re-entra por releitura do histórico / coletivo validado) |
| Células de origem `"memory"` ao fim da vida (soma) | 641.629 minicélulas (herança + semeadura validada — o canal que funciona) |

### 3.2 Leitura honesta: o que estes números provam e o que não provam

**Provam (estrutural):**
- A taxa de redescoberta da porta é **100%**: cada filho de um abridor de porta nasce sem marco DOOR
  e sem rota para a porta. Os filhos dos 2 abridores bem-sucedidos (gens 11 e 12) tiveram de redescobrir
  a porta do zero por adjacência — a gen 12 conseguiu (1 abertura), a gen 13 não chegou sequer a coletar
  a chave.
- A assimetria é total: chave e B chegam a 30/30 ao nascer via coletivo validado a partir das gens 11/13;
  a porta chega a 0/30 em todas as gerações.

**Não provam (contrafactual não mensurável neste experimento):**
- **O custo de D8 em portas perdidas não é isolável.** Nas gens 13–15, com chave e B conhecidos por
  todos ao nascer, coletaram-se **0 chaves** — o estrangulamento era a vida curta e a pressão
  (D4/D9: cadeia ótima ~220 ticks vs. vida efetiva ~131–212 ticks; 508/510 mortes por piso de score),
  não a falta do marco da porta. Herdar o marco DOOR não teria feito ninguém chegar à porta sem antes
  coletar a chave, e ninguém coletou a chave nessas gerações.
- O intervalo chave→porta (70–90 ticks) é um **limite inferior observável** do custo de redescoberta
  *para quem já tem a chave*: inclui trânsito (porta a ~5 células semânticas da chave) e procura sem
  rota (D3). Quanto desse intervalo é procura vs. trânsito não se distingue dos dados — não há
  registo de trajetória por célula com marco no JSONL. Qualquer afirmação de "pouparia X ticks" seria
  inventada; só um re-run com a correção a mediria.
- A gen 12 prova que a redescoberta **é possível** (abriu a porta 90 ticks após a chave, aos 313 ticks
  de vida, e venceu). D8 é um custo sistemático, não um bloqueio absoluto.

**Conclusão da quantificação:** D8 custa 100% de redescoberta estrutural + 70–90 ticks de
chave→porta nos raros casos em que alguém chega lá; mas no experimento parado o custo **realizado**
foi ~zero portas atribuíveis a D8, porque D4/D9 matavam os indivíduos antes da porta. D8 só se torna
o estrangulamento dominante **depois** de D4/D9 resolvidos (decisão 7) — é um custo latente, não o
explicador dos números baixos.

---

## 4. O segredo de B em cada variante — o ponto que decide o desenho

### 4.1 A geometria que torna a porta especial neste mapa

- B (11,11) tem 4 vizinhos ortogonais: porta (10,11) a oeste, parede do quartinho (11,10) a sul,
  e duas células fora do quartinho a norte/este. Conhecer a célula da porta reduz B a **1 de 4
  vizinhos**; com o mapa conhecido em redor (paredes inferidas herdadas + células conhecidas), a
  eliminação deixa em geral **1 candidato**. É por isto que D3 proíbe partilhar a porta como validado
  (auditoria §3 D3; REGRAS §10.2) — e é por isto que herdar DOOR **não** é equivalente a herdar KEY.
- A chave (6,6) está a 5 células de B: conhecê-la não localiza B. Inimigo/armadilha/teleporte idem
  (nenhum é adjacente a B neste mapa — verificar por mapa noutras fases).

### 4.2 O portão existente não serve, tal como está, para marcos

Ponto analítico central desta investigação: **as células dos marcos GOAL, KEY e DOOR são todas células
secretas** (`_secret_cells`, `episode.py:1114-1125`: "a célula onde B está, qualquer que seja a missão" —
na prática, as células ocupadas pelas entidades-alvo dos objetivos, cf. H-G2/D7: "vale igual para chave
e porta"). O portão de `build_inherited_map_records` exclui qualquer registo cuja célula seja secreta
(`inheritance.py:191-201, 216-218`).

Consequência: **aplicar o portão atual aos marcos herdaria zero marcos** — KEY, DOOR e GOAL seriam todos
excluídos. Herdar marcos exige, por isso, um portão **diferente** do de células: não "a célula é secreta?",
mas "a **identidade** pode viajar?". As respostas possíveis são:

- KEY/GOAL/ENEMY/TRAP/TELEPORT: a identidade não acrescenta localização nova — o filho já recebe a
  célula **e** o marco via coletivo validado no nascimento (§1.3). Herdá-los da linhagem só antecipa
  marcos ainda **não validados** (1 fonte) — isto é, baixa o limiar de 2 fontes para 1 fonte na prática.
- DOOR: a identidade **é** a localização nova — não existe outro canal. Herdá-la é uma exceção
  explícita à regra "a porta nunca é partilhada", e no mapa 12×12 equivale a revelar B a 1 célula de
  distância (ver §4.1). **Não há variante de herança de DOOR que não seja, neste mapa, uma forma de
  vazar B por adjacência** — a única questão é *quanto* vaza e com que guarda (ver opções §6).

### 4.3 Regras duras que qualquer opção tem de respeitar

1. **D3 (REGRAS §10.2):** DOOR só vira marco por contato sensorial próprio; a localização da porta
   nunca é partilhada como conhecimento coletivo validado. Uma herança de DOOR **não** é
   "conhecimento coletivo validado" no sentido literal — mas é partilha da mesma localização pelo
   mesmo motivo que D3 proíbe. Qualquer opção que herde DOOR tem de ser lida como **exceção a D3**
   (ou como redefinição do seu âmbito: "nunca partilhada *via coletivo*", permitindo a linhagem) —
   e registada como tal em REGRAS, com a justificação de Alexandre. Não se pode herdar DOOR
   "respeitando D3" sem redefinir D3.
2. **REGRAS §4 (Fase D):** "A célula de B e de qualquer alvo de objetivo nunca viajam na herança."
   Lida à letra, esta regra **proíbe herdar qualquer marco de objetivo** (KEY e DOOR incluídos).
   As opções do §6 que herdam marcos exigem emenda a esta regra — ou uma leitura que distinga
   "célula" (posição) de "identidade do marco" (o que seria um artifício: o marco *é* a célula
   tipada). A proposta regista isto como emenda necessária, não como interpretação.
3. **REGRAS §1 (missão sem pistas) e §4 (partilha como informação, nunca comando):** o herdado tem
   de chegar como informação (marco no mapa / célula conhecida com proveniência), nunca como rota,
   direção ou ordem; e com proveniência distinguível do observado (`original_source_id`, origem
   `"memory"` — nunca `"own"`).
4. **Pontos só ao primeiro descobridor (§3):** herdar um marco **não** pode gerar pontos nem claim
   para o herdeiro (hoje já não gera: pontos vêm de `report_discovery` / claims do coletivo; um
   marco herdado não é uma descoberta). Qualquer opção tem de manter isto — e de não contar marcos
   herdados em `individual_discovery_count` (cf. H-G7).

---

## 5. A 2db+x em cada variante — o que viaja em que banco

Mapeamento de referência: `ARQUITETURA-2DB-PLUS-X.md` §2 (REGRAS §8.1).

| Banco | Papel normativo | Estado hoje |
|---|---|---|
| **(1) Herança (fixo)** — consultado **1× no nascimento** | Fonte da linhagem | Em produção é `CollectiveMemory` (validados, lidos na semeadura 1×) **+** `transfer_inheritance` (artefactos em memória do pai, não um DB). O canónico `heritage.sqlite3` do gestor está morto (§2.1). A unificação dos dois é decisão pendente (§2.1 de `ARQUITETURA-2DB-PLUS-X.md`) |
| **(2) Chat (fixo)** — vivos recebem atualizações | `WorldKnowledgeMemory` (`chat.sqlite3` + `world-knowledge.sqlite3`) | Vivo em produção; ingestão por polling 1×/tick (conflito C-2DB-1, grupo de comunicação) |
| **(+1) Individual por indivíduo** | Aceites de chat guardados; **na morte, o conteúdo vai para a herança** | **Não existe em produção** (`individual_memory=None`); só no exemplo. É o elo em falta (C-2DB-4) |

**O que isto implica por variante:**

- **Herdar chat via linhagem** (§6, opção 2) só é "2db+x-conforme" se o caminho for
  **individual → herança na morte → 1× no nascimento**: o aceite guardado no DB individual, fundido
  na herança na morte (`consolidate_and_release` ou equivalente), lido 1× no nascimento do filho.
  Um atalho que lesse o banco de chat no nascimento, ou que copiasse o mapa em memória do pai sem
  passar pelo DB individual, violaria a letra de §8.1 (o chat é para os vivos; a herança é o outro
  banco) — mesmo que o efeito observável fosse o mesmo.
- **Herdar marcos** não tem banco hoje: marcos vivem só em memória (`IndividualSpatialMap._landmarks`).
  Para serem 2db+x-conformes, teriam de ser persistidos — ou no DB individual (e fundidos na morte)
  ou como registos `InheritedKnowledge` com `kind` novo (ex.: `"landmark"`) no fluxo de
  `transfer_inheritance`. A segunda via é mais barata (não exige ligar o `IndividualMemory`), mas
  mantém a herança de produção fora de qualquer DB — alarga a divergência "dois 2+X" (§2.1).
- **Nenhuma opção pode introduzir consulta por tick ao banco geral nem fila** (REGRAS §8.2). Todas as
  opções do §6 são 1× no nascimento por construção; o risco 2db+x está no **volume** (ver por opção)
  e na **escrita na morte** (nascimentos aglomerados → mortes aglomeradas → escritas aglomeradas na
  herança — é para isto que existe a cadência fixa de 5 ticks, §8.3; a herança de chat/marcos aumenta
  o custo por morte, o que torna a cadência mais importante, não menos).
- **Volume (ordem de grandeza):** um aceite semântico = 100 minicélulas; o experimento mostra
  ~60 minicélulas de origem chat por vida (~0,6 aceites/vida em média, mas até ~112 num indivíduo).
  Herdar aceites é barato em registos (1 registo semântico por aceite, não 100). Marcos: ≤ 6 tipos
  × poucas células por vida (no 12×12: no máximo 1 KEY + 1 DOOR + 1 GOAL + 2 TELEPORT + 2 TRAP +
  3 ENEMY ≈ 10 registos). O custo de armazenamento é negligenciável em qualquer opção; o custo é
  de **desenho e segredo**, não de bytes.

---

## 6. Opções para a decisão 3 (neutras — nenhuma escolhida)

Legenda de risco: **B** = segredo de B; **2db+x** = conformidade com REGRAS §8; **D3** = compatibilidade
com REGRAS §10.2; **Custo** = trabalho de implementação (estimativa grosseira, sem compromisso).

### Opção 0 — Manter o desenho: chat só via coletivo validado; marcos morrem a cada geração

- **O que muda:** nada no código. Registar explicitamente em REGRAS (adenda à §4 / §8) que (a) aceites
  de chat não viajam na linhagem e só re-entram via coletivo validado (2 fontes) ou releitura do
  histórico em vida (clássico, cursor 0 — decisão 8); (b) marcos não viajam, incluindo DOOR; (c) a
  porta é redescoberta a cada geração por desenho.
- **Prós:** zero risco de segredo novo; zero trabalho; coerente com D3 e com REGRAS §4 à letra;
  mantém a distinção nítida chat (vivos) / herança (validados) que Alexandre desenhou ("chat≠herança
  por desenho", AUDITORIA-FASE1 §5).
- **Contras:** D8 mantém-se para sempre: 100% de redescoberta da porta; o portador da chave continua
  sem rota até estar adjacente à porta destrancada (D3); os ~308 aceites de chat do experimento
  continuam a morrer por geração (só re-entram por releitura/validação); a divergência das duas
  heranças (§2) mantém-se como armadilha para o próximo leitor.
- **Risco B:** nenhum adicional. **Risco 2db+x:** nenhum — é o estado atual, já conforme neste ponto.
  **D3:** conforme sem emenda. **Custo:** só documentação.
- **Nota:** "manter" não é "nada fazer" — exige o registo explícito, senão a próxima auditoria
  redescobre H-G3/D8 como bug (foi o que aconteceu: a auditoria regista como MODERADO um desenho
  deliberado).

### Opção 1 — Herdar paredes + marcos não-DOOR (KEY/ENEMY/TRAP/TELEPORT/GOAL)

- **O que muda:** `transfer_inheritance` passa a transportar os marcos do pai exceto DOOR (e exceto
  GOAL se se entender que B nunca viaja — ver abaixo), como registos com `kind` novo (ex.:
  `"landmark"`) ou como extensão de `InheritedKnowledge`, com proveniência (`original_source_id`) e
  origem `"memory"`; `_ensure_individual_map_seeded` semeia-os no mapa do filho. Paredes: **já feito**
  (H-G10) — esta opção, na parte das paredes, é só a confirmação do estado atual.
- **Prós:** fecha a assimetria para os marcos "seguros"; o filho nasce com a identidade do que o pai
  já sabia (não só com as células); útil sobretudo para ENEMY/TRAP/TELEPORT de fonte única (ainda
  não validados) — hoje esses marcos morrem mesmo quando a célula sobrevive via linhagem.
- **Contras:** **ganho quase nulo no mapa 12×12** — KEY/GOAL/ENEMY/TRAP/TELEPORT validados já chegam
  ao filho via coletivo no nascimento (§1.3); só os de fonte única (não validados) seriam novos, e
  esses são exatamente os menos confiáveis (1 fonte; inimigo move-se — o marco herdado pode estar
  desatualizado; cf. `_seed_validated_shared_locations`: "a última localização é a que ganha o marco
  novo", e o mapa nunca esquece o antigo). Não resolve D8 (a porta continua a morrer). Acrescenta
  um `kind` novo e a regra de conflito "primeiro vence" (§1.4) passa a opor herdado vs. validado.
- **Risco B:** baixo **neste mapa** (nenhum destes marcos é adjacente a B); **médio em geral** — a
  opção precisa de uma guarda por mapa ("nenhum marco herdado a distância ≤ 1 de uma célula secreta"
  ou equivalente), senão uma fase futura com armadilha/inimigo adjacente a B vaza B da mesma forma
  que a porta. A guarda tem de ser definida na decisão, não descoberta depois.
- **Risco 2db+x:** baixo — 1× no nascimento, volume ≤ ~10 registos/vida; mas exige persistir marcos
  (hoje só em memória) — ver §5. **D3:** conforme (DOOR excluído). **REGRAS §4:** exige emenda
  ("a célula de B e de qualquer alvo de objetivo nunca viajam na herança" — KEY é alvo de objetivo;
  ou a emenda distingue célula de identidade, ver §4.3.2). **Custo:** pequeno-médio (novo `kind`,
  semeadura, guarda de adjacência, testes).
- **Variante 1a (GOAL fora):** herdar KEY/ENEMY/TRAP/TELEPORT mas **não** GOAL — B continua a só
  viajar via coletivo validado (2 fontes), nunca via linhagem. Recomendada como sub-decisão se a
  opção 1 for escolhida: herdar GOAL pela linhagem baixaria o limiar de B de 2 fontes para 1
  (o pai viu B sozinho → o filho nasce com o marco GOAL), o que contradiz o desenho de validação
  de B. **Na prática, a opção 1 sem a variante 1a é uma decisão sobre B, não só sobre marcos.**

### Opção 2 — Herdar chat validado via linhagem (aceites de chat viajam para o filho)

- **O que muda:** os aceites de chat do pai (células semânticas com origem `"chat"`, mais `shared_by` /
  `shared_at_tick` / `classification` no payload) passam a viajar na linhagem, com a proveniência
  original preservada (quem partilhou primeiro, não o pai). Duas vias de implementação (a decisão
  pode escolher a via, ou deixar para a implementação):
  - **Via A (gestor):** ligar o `IndividualMemory` em produção + `consolidate_and_release` na morte +
    `load_inheritance` no nascimento — i.e., trazer a herança B para a produção (e enfrentar a
    unificação do Banco de Herança canónico, §2.1).
  - **Via B (linhagem em memória):** `transfer_inheritance` lê os aceites do pai (do mapa em memória
    — células com origem `"chat"` — ou de um registo de aceites no episódio) e escreve-os como
    registos `spatial-cell` semânticos no `inherited_knowledge` do filho. Não exige `IndividualMemory`,
    mas mantém a herança fora de qualquer DB.
- **Prós:** fecha H-G3-chat: o conhecimento social de uma vida deixa de morrer na morte (hoje morrem
  ~308 aceites por experimento); o filho herda o território que o pai aprendeu com os outros, não só
  o que pisou; coerente com a regra "tudo o que é descoberto é partilhado como informação" (o chat
  é informação, e a linhagem é o segundo canal para os nascidos depois).
- **Contras:** **o ganho no 12×12 é provavelmente pequeno** — os aceites são, na sua maioria, células
  que o filho voltaria a conhecer por visita própria ou por semeadura validada; e no caminho clássico
  o filho já pode re-aceitar o histórico em vida (cursor 0, §1.3). O valor real está no caminho
  temporal (cursor herdado — sem releitura) e em fases maiores. Acrescenta o problema da
  **confiança**: um aceite é 1 fonte (o ofertante) sem validação — herdar aceites é herdar
  conhecimento de 1 fonte com proveniência de 2ª mão (o pai aceitou o que outro disse). Um aceite
  errado (célula mal classificada, oferta de inimigo desatualizado) propaga-se por gerações sem
  nunca passar pela validação de 2 fontes. É preciso decidir se o aceite herdado conta como
  "validado" para algum efeito (não deveria — e então para que efeitos conta? só como célula
  conhecida, como hoje no mapa do pai).
- **Risco B:** baixo **se** o portão semântico for aplicado aos aceites herdados como é aplicado aos
  aceites em vida (`accept_collective_map_message` recusa células secretas, `episode.py:3540-3544`;
  e a defesa em profundidade em `spatial_map_knowledge` filtra de novo). O risco está na **via B**:
  sem `IndividualMemory`, o registo do aceite perde-se se o mapa do pai for re-semeado/limpo antes
  do nascimento — e na **via A**: o filtro de segredo de `load_inheritance` não foi verificado
  nesta investigação (ver §2.1) e tem de ser auditado antes de ligar. Em ambos os casos: um aceite
  de célula secreta nunca deve poder ser herdado — o portão tem de ser o semântico (H-G2), não o
  de minicélula.
- **Risco 2db+x:** **alto na via B, médio na via A.** A via A é a conforme (§5: individual → herança
  na morte → 1× no nascimento) mas exige ligar o `IndividualMemory` em produção (C-2DB-4) e
  resolver a unificação dos dois Bancos de Herança. A via B é um atalho que cimenta a herança fora
  de DB e agrava a divergência "dois 2+X". **D3:** conforme (aceites nunca carregam DOOR como marco;
  uma célula de porta aceite via chat chega como célula conhecida sem identidade — o filho saberia
  que a célula existe, mas sem marco nem rota para ela; notar que isto já acontece hoje por
  releitura no clássico). **Custo:** via A grande (ligar `IndividualMemory` + consolidação na morte
  + unificação); via B pequeno-médio.

### Opção 3 — Herdar tudo exceto DOOR/B (chat + paredes + marcos não-DOOR + habilidades)

- **O que muda:** opção 1 + opção 2 juntas, com GOAL excluído (variante 1a) e DOOR excluído.
  É a "herança máxima segura": o filho recebe tudo o que o pai sabia, menos os dois segredos.
- **Prós:** um único desenho coerente ("o filho herda o conhecimento do pai, exceto os segredos");
  elimina H-G3 por completo exceto D8; simplifica o modelo mental (uma regra em vez de três).
- **Contras:** soma os contras da opção 1 (ganho marginal; marcos de fonte única) e da opção 2
  (confiança de 1 fonte; via A vs. via B). **Não resolve D8** — a porta continua a ser o único
  conhecimento que morre, agora explicitamente como exceção. Se o objetivo da decisão 3 é resolver
  D8, esta opção não o faz (ver opção 4).
- **Risco B:** baixo neste mapa, médio em geral (guarda de adjacência da opção 1 + portão semântico
  da opção 2, ambos obrigatórios). **Risco 2db+x:** o da opção 2 (via A ou B) + persistência de
  marcos da opção 1. **D3:** conforme. **REGRAS §4:** exige a mesma emenda da opção 1.
  **Custo:** o maior das opções "seguras" (soma de 1 + 2).

### Opção 4 — Herdar DOOR (a única que resolve D8) — com guarda explícita

- **O que muda:** o marco DOOR de experiência própria do pai viaja na linhagem (mesmo mecanismo da
  opção 1, mas incluindo DOOR), com uma guarda a definir. É a única opção que faz o filho do
  abridor de porta nascer com rota para a porta.
- **Prós:** resolve D8 estruturalmente: 0% de redescoberta obrigatória; o portador da chave nasce
  com a rota para a porta (resolve também a dependência circular D3 para os descendentes de quem
  abriu a porta — não para o primeiro descobridor, que continua a precisar de a encontrar sozinho).
- **Contras:** **é uma exceção a D3 e a REGRAS §4** (ver §4.3) — tem de ser decidida como tal, com
  emenda às regras. O ganho realizado no experimento parado seria ~zero (D4/D9 dominam — ver §3.2);
  o ganho só aparece depois da decisão 7 (valores de vida/pressão). E o "primeiro vence"
  (`individual_map.py:179-191`) ganha uma nova aresta: um DOOR herdado numa célula bloqueia um
  marco validado posterior de outro tipo na mesma célula (e vice-versa).
- **Risco B: ALTO neste mapa — é o ponto central.** Herdar DOOR (10,11) revela B (11,11) a 1 célula
  de distância: o filho sabe que a porta está ali e que B está num dos 4 vizinhos ortogonais; com
  o mapa herdado (paredes + células conhecidas), a eliminação deixa em geral 1 candidato — antes
  de qualquer validação coletiva de B. **Não existe guarda geométrica que evite isto no mapa 12×12:**
  qualquer guarda "não herdar DOOR se adjacente a B" bloqueia a herança neste mapa (a porta é
  sempre adjacente a B aqui) e a opção 4 colapsa na opção 0 neste mapa. Guardas possíveis e os
  seus custos honestos:
  - (a) Herdar DOOR sem célula (só "existe uma porta algures") — ver opção 5.
  - (b) Herdar DOOR só após B validado coletivamente — nesse caso o filho já conhece B por via
    validada e a herança de DOOR é redundante (a rota para B já existe); a opção 4 torna-se inútil.
  - (c) Herdar DOOR com atraso de N gerações / só para descendentes diretos do abridor — atrasa o
    vazamento, não o evita; e o filho do abridor é precisamente quem mais beneficia (e quem mais
    vaza).
  - (d) Aceitar o vazamento como desenho ("a porta é, por definição, a antecâmara de B; quem herda
    a porta herda a vizinhança de B") — honesto, mas contradiz D3 e REGRAS §1/§4; seria uma
    mudança de princípio, não um detalhe.
- **Risco 2db+x:** baixo (mesmo mecanismo da opção 1). **D3:** **incompatível sem emenda** — ver
  §4.3.1. **Custo:** pequeno-médio (o mecanismo é o da opção 1; o custo é a decisão, não o código).
- **Veredicto da investigação (facto, não escolha):** se Alexandre quiser resolver D8 sem tocar no
  segredo de B, a opção 4 não o faz neste mapa — só as opções 0/5 o fazem. A opção 4 resolve D8
  **ao preço de** redefinir o que "vazar B" significa.

### Opção 5 — Herdar a existência da porta, sem a célula (variante sem localização)

- **O que muda:** o filho herda um facto sem coordenadas — "o pai encontrou/abriu uma porta" (e
  eventualmente "a porta precisa de chave X") — como conhecimento semântico (`kind` novo ou
  registo em `IndividualMemory`), sem célula e sem marco. O cérebro recebe a informação (ex.: uma
  entrada de contexto / contagem), mas **nenhuma direção, rota ou waypoint** para a porta.
- **Prós:** não vaza B (não há célula); preserva D3 (a localização continua a exigir contato
  sensorial próprio); o filho sabe que vale a pena procurar uma porta (o que pode mudar a
  exploração — sem lhe dizer onde); resolve D8 parcialmente — a *identidade* da porta sobrevive,
  a *localização* não.
- **Contras:** **não resolve D8 na sua formulação** ("o filho precisa redescobrir a porta do zero") —
  a localização continua a ser redescoberta do zero; o ganho comportamental é especulativo (não há
  sensor nem feature hoje para "existe uma porta algures" — seria preciso desenhar como é que este
  facto chega à decisão, e uma entrada mal desenhada é ruído); é o desenho mais complexo de
  especificar por o valor mais incerto. Interage com C-B3/C-B9 (o chat semântico que transportaria
  este facto está morto em produção).
- **Risco B:** nenhum (sem célula, sem direção). **Risco 2db+x:** baixo-médio (facto sem coordenadas
  viaja como registo herdado 1× no nascimento; se for via chat semântico, esbarra em C-B3).
  **D3:** conforme. **Custo:** médio (novo tipo de conhecimento + fiação até à decisão + testes).

### Quadro-resumo das opções

| Opção | Resolve H-G3-chat? | Resolve D8? | Vaza B (12×12)? | Emenda a REGRAS? | Custo |
|---|---|---|---|---|---|
| 0 — Manter desenho | Não | Não | Não | Só registo explícito | Doc |
| 1 — Paredes + marcos não-DOOR | Não | Não | Não (neste mapa) | §4 (KEY é alvo) | Pequeno-médio |
| 2 — Chat validado via linhagem | Sim | Não | Não (com portão semântico) | §8.1 se via A (unificação) | Médio (B) / grande (A) |
| 3 — Tudo exceto DOOR/B | Sim | Não | Não (neste mapa) | §4 (+ §8.1 se via A) | Grande |
| 4 — Herdar DOOR | Não* | **Sim** | **Sim (a 1 célula)** | §10.2 (D3) + §4 | Pequeno-médio |
| 5 — Existência da porta, sem célula | Não | Parcial (identidade, não localização) | Não | Nenhuma (facto novo) | Médio |

\* A opção 4, sozinha, não herda chat; pode combinar-se com a 2.

---

## 7. O que é implementável sem decisão (nada disto executa a decisão 3)

Itens verificados como independentes da escolha — nenhum muda o que viaja na linhagem:

1. **Testes de caracterização do comportamento atual** (recomendado primeiro): congelar que
   `transfer_inheritance` **não** transporta aceites de chat nem marcos — ex.: pai com aceite de chat
   (célula semântica, origem `"chat"`) e com marcos DOOR/KEY → filho sem essas células sem marco
   (só visitas + paredes + habilidades). Ficheiros existentes como modelo:
   `tests/test_chat_vivos_h_g1_h_g2.py` (herança/segredo),
   `tests/test_chat_vivos_onda2_h_g4_h_g10_d5_d6.py` (paredes),
   `tests/test_fase_d_memoria_coletiva_heranca.py` (transferência). Sem estes testes, qualquer
   implementação futura da decisão 3 não tem linha de base — e um bug que começasse a herdar chat
   passaria despercebido. **Isto é o item mais valioso desta secção.**
2. **Contador de descartes no resumo de nascimento:** `transfer_inheritance` já devolve um resumo
   (`map_cells`, `secret_cells_excluded`, `inherited_walls`, … — `inheritance.py:282-293`).
   Acrescentar `chat_cells_discarded` e `landmarks_discarded` (por tipo) — só observabilidade,
   sem mudar comportamento. Permite medir, no próximo re-run, quanto conhecimento social e quantos
   marcos morrem por geração (hoje só se infere dos `origin_counts` do JSONL).
3. **Correção documental (paredes):** `ARQUITETURA-2DB-PLUS-X.md` §2 (linha de `transfer_inheritance`)
   e §5.3, e a auditoria §2 H-G3, afirmam que as paredes não viajam — desatualizado desde `e5935107`
   (H-G10). Corrigir o doc (não a auditoria histórica — essa regista-se como emendada, sem reescrever
   o passado). O docstring de `inheritance.py:1-100` já está atualizado (menciona H-G10 e D8).
4. **Verificação do filtro de segredo de `load_inheritance`** (auditoria de leitura, sem código): o
   §2.1 assinala que o filtro não foi verificado no troço lido. Confirmá-lo (ou registar a sua
   ausência) é pré-requisito de qualquer opção que passe pela via A — e é útil mesmo que a decisão
   seja a opção 0, porque documenta por que é que B está morta.
5. **Nada mais.** Em particular, **não** é implementável sem decisão: ligar o `IndividualMemory` em
   produção (é o pré-requisito da opção 2 via A — muda o que é registado e retido); qualquer `kind`
   novo de registo herdado; qualquer semeadura de marcos herdados; qualquer alteração ao cursor
   (decisão 8); qualquer guarda de adjacência para marcos (pressupõe a opção 1/4).

---

## 8. Testes necessários para validar a futura correção (por opção)

Pré-requisito comum (qualquer opção excepto a 0): os testes de caracterização do §7.1, para provar
que a mudança é a decidida e mais nenhuma.

### Comuns a 1/2/3/4/5

- **Herança transporta / não transporta (unitário, `transfer_inheritance`):** pai com visitas,
  paredes, aceites de chat, marcos de cada tipo, habilidades validadas/refutadas → assert exato
  do `inherited_knowledge` do filho e do seu `individual_map` após `_ensure_individual_map_seeded`
  (células, paredes, marcos, origens `"memory"` vs. `"chat"` vs. `"own"`).
- **Proveniência:** `original_source_id` do primeiro conhecedor preservado ao longo de 3 gerações
  (avô → pai → filho); o herdado distingue-se do observado (`origin != "own"`, não vira
  experiência pessoal nem competência própria — REGRAS §4).
- **Segredo semântico (H-G2):** pai com visitas/marcos/aceites nas 100 minicélulas da célula de
  B/chave/porta → **nada** disso chega ao filho (nem a forma); contador `secret_cells_excluded`
  coerente. Incluir o caso do registo semântico (`...:semantic:<x>:<y>`).
- **Sem pontos por herança:** filho que nasce com marco/célula herdada não recebe pontos nem claim
  por "descobrir" o que herdou (REGRAS §3.2: conhecida = 0); `individual_discovery_count` não
  conta células herdadas (H-G7).
- **Dois caminhos (`breed` e `breed_replacement`):** os mesmos asserts nos dois — o temporal já
  divergiu uma vez (G1) e volta a divergir se só um for testado.
- **Suíte completa sem regressão** (o estado atual é 3.172 passed / 1 skipped no HEAD `85dfbcfd`
  após C+B1, cf. `AUDITORIA-FINAL-C-B1-2026-12-11.md` §4 — revalidar no HEAD da implementação).

### Específicos

- **Opção 1:** marco KEY/ENEMY/TRAP/TELEPORT de fonte única herdado → filho com marco e rota
  (`_route_candidates` inclui-o); marco GOAL **não** herdado (variante 1a) ou herdado (se decidido
  o contrário — o teste tem de afirmar a escolha); conflito "primeiro vence": marco herdado vs.
  marco validado posterior na mesma célula (qual vence? — o teste fixa a regra decidida);
  guarda de adjacência a célula secreta (marco a distância ≤ 1 de B/chave/porta não viaja);
  inimigo que se moveu: marco herdado desatualizado não induz rota para célula errada
  (ou o teste documenta que induz — comportamento decidido, não acidente).
- **Opção 2:** aceite de chat do pai → filho com a célula (origem `"memory"`, proveniência do
  ofertante original, não do pai); **via A:** `IndividualMemory` ligado em produção,
  `consolidate_and_release` na morte, `load_inheritance` no nascimento — teste de ponta a ponta
  (aceite → morte → nascimento do filho); **via B:** o mesmo percurso sem `IndividualMemory`;
  dedup: o mesmo aceite não é herdado duas vezes nem soma agregados (cf. `unpublished_delta`);
  aceite de célula secreta nunca herdado (portão semântico nos dois lados).
- **Opção 3:** a soma dos testes de 1 + 2.
- **Opção 4:** marco DOOR herdado → filho com rota para a porta **antes** de qualquer contato
  próprio; teste de vazamento explícito: com o mapa herdado (DOOR + paredes + células), um
  classificador/observador não obtém a célula de B — ou, se a decisão for aceitar o vazamento
  (§6 opção 4, guarda (d)), o teste **documenta** que obtém (o teste fixa o desenho aceite, não
  esconde o vazamento); porta destrancada vs. fechada: o marco herdado distingue os dois estados?
  (hoje `add_landmark` não regista estado — um DOOR herdado de porta fechada propõe rota para uma
  porta que pode continuar fechada; o teste tem de afirmar o comportamento).
- **Opção 5:** facto "existe porta" herdado sem célula → nenhuma feature de direção/rota muda
  (teste negativo: `_route_candidates` e `landmark_features` idênticos com e sem o facto);
  o facto chega à decisão pelo canal desenhado (a especificar — sem canal, não há o que testar).

### Interações com outras decisões (a testar em conjunto, se forem decididas)

- **Decisão 8 / C-B11 (cursor do recém-nascido):** a opção 2 muda de valor conforme o cursor — com
  cursor 0 (clássico) o filho já re-aceita o histórico; com cursor herdado/`latest` (temporal/
  LiveRun) não. O teste da opção 2 tem de cobrir os dois caminhos, senão a correção "funciona"
  num e é invisível no outro.
- **Decisão 1 (sucesso no temporal / G3):** o vencedor que nunca é pai (G3) nunca transmite nada —
  hoje os 2 vencedores do experimento não deixaram descendência pela via temporal; a herança de
  marcos/chat só chega aos filhos de quem morre, não de quem vence, enquanto G3 não for resolvido.
- **H-G2/D7 (portão semântico):** já implementado nas visitas; qualquer `kind` novo tem de passar
  pelo mesmo portão semântico — o teste de segredo acima é o guarda.
- **C-B11 / `wire_chat`:** se a opção 2 via A for escolhida, `wire_chat` (cursor = `latest`) e
  `load_inheritance` passam a coexistir no nascimento — definir qual dos dois alimenta o filho
  com o quê, sem dupla contagem.

---

## 9. Recomendação de formulação da decisão (para Alexandre — sem escolher)

A decisão 3, tal como enunciada ("chat/paredes/marcos viajam para o filho, ou mantém-se o desenho?"),
mistura três perguntas independentes — e as paredes já foram respondidas (H-G10). Para a decisão ser
executável, ela precisa de três respostas separadas:

1. **Chat:** os aceites de chat viajam na linhagem (opção 2, via A ou B) — ou morrem com o indivíduo
   (opção 0)?
2. **Marcos não-DOOR:** viajam (opção 1, com ou sem GOAL) — ou morrem (opção 0)?
3. **DOOR:** viaja (opção 4, aceitando a redefinição de D3 e o vazamento a 1 célula neste mapa),
   viaja sem célula (opção 5), ou morre (opção 0)?

Qualquer combinação é coerente desde que registada; a combinação "tudo exceto DOOR/B" (opção 3) é a
que mais se aproxima de uma resposta única — mas **não** resolve D8, e D8 é o motivo pelo qual esta
decisão existe. Se o objetivo é resolver D8, a pergunta 3 é a decisão; as perguntas 1 e 2 são
independentes dela.

---

## 10. Fontes

- Código (HEAD `ba314e41`, worktree `~/workspace/nlg-chat-vivos-worktree`):
  `src/neural_link_game/evolution/inheritance.py` (todo, 384 linhas),
  `src/neural_link_game/evolution/breeding.py` (`breed` :102-236, `breed_replacement` :238-340),
  `src/neural_link_game/memory/population_memory.py` (`InheritedKnowledge` :90-99,
  `load_inheritance` :895-1173, `consolidate_and_release` :1175+, `_export_for_consolidation` :338+),
  `src/neural_link_game/engine/episode.py` (cursor :735, `individual_memory` :852,
  `_secret_cells` :1114-1125, `_secret_semantic_cells` :1141-1154, `_seed_validated_final_point`
  :1243-1295, `_seed_semantic_cell` :1296-1321, `_shared_location_discovery_ids` :1323-1357,
  `_landmark_kind_for_discovery_id` :1359-1374, `_seed_validated_shared_locations` :1376-1450,
  `_ensure_individual_map_seeded` :1452-1510, `register_validated_landmark` :1560-1576,
  `_route_candidates` :1595-1612, `add_landmark` DOOR :1978 e :2100,
  `accept_collective_map_message` :3514-3585, `spatial_map_knowledge` :3251-3300),
  `src/neural_link_game/engine/individual_map.py` (`add_landmark` primeiro-vence :179-191,
  `landmark_features` :207-240), `src/neural_link_game/engine/route_planning.py`
  (`ROUTE_TARGET_PRIORITY` :87, pesos :71-73),
  `src/neural_link_game/evolution/coordinator.py` (`begin_generation` :340-483, fiação :467-475),
  `src/neural_link_game/service/live_run.py` (`wire_chat` :60-78),
  `src/neural_link_game/examples/run_a_to_b_population.py` (`load_inheritance` :287,
  `consolidate_and_release` :889, :1067).
- Documentos: `REGRAS_DO_PROJETO.md` §4, §8, §9, §10; `AUDITORIA-COMPLETA-2026-12-11.md`
  (§2 H-G1–H-G10, §3 D3/D8/D9, §4 C-B11); `RELATORIO-ONDA2-FINAL-2026-12-11.md` (§8–§9, §14);
  `AUDITORIA-FINAL-C-B1-2026-12-11.md` (§4.1); `ARQUITETURA-2DB-PLUS-X.md` (§2, §5.3, §8).
- Dados: `~/workspace/experimento-12x12-fase2-2026-12-10/results-individuals.jsonl`
  (recalculado: §3.1) e `results.json`; geometria em
  `~/workspace/nlg-12x12-fase2-worktree/src/neural_link_game/examples/key_door_teleport_12x12.py:84-89`
  (A (0,0), chave (6,6), porta (10,11), B (11,11)) e
  `scripts/run_key_door_teleport_12x12.py:266` (individual_memory não ligada em produção).
- Histórico: `git log` de `inheritance.py` — `c751ac48` (Fase D), `71f781da` (H-G1/H-G2/H-G8),
  `e5935107` (H-G4/H-G10 — paredes passam a viajar).
