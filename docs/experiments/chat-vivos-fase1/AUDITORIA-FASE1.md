# Auditoria independente — Fase 1: chat dos vivos

Data: 2026-12-10. Auditor: agente independente (somente leitura; nenhum
código alterado, nenhum push/merge/PR, `individual_memory` NÃO ligada).
Branch auditada: `fix/chat-vivos-2026-12-10` (HEAD `770f0a70`), a partir da
`main` `a9cd7cc3`, worktree `~/workspace/nlg-chat-vivos-worktree`.
Relatório da implementação:
`docs/experiments/chat-vivos-fase1/RELATORIO.md`. Plano:
`~/workspace/experimento-12x12-flags-ligadas-2026-12-10/PLANO-CORRECOES.md`.

Método: revisão do diff completo contra `a9cd7cc3`, leitura do código real
nos caminhos de produção (não só dos testes), sonda própria em `/tmp`
(aceite sem `individual_memory`), reprodução independente do smoke e da
bateria de testes novos, e suíte completa (item 6 — concluída, ver §6).

## Veredicto geral

**CONFIRMADO — com ressalvas de desenho, não de funcionamento.**
O canal de chat funciona de ponta a ponta em produção (não só em teste):
descoberta validada vira oferta, chega ao vivo, o cérebro decide e o
aceite entra no mapa com origem `"chat"`. A proteção de B está intacta em
4 camadas independentes. A herança não foi tocada nem quebrada. **E a
suíte completa está verde: 2.994 passed, 1 skipped, 0 falhas (ver §6).**
O que resta não é correção de bug, e sim decisões de Alexandre (§7):
ligar ou não `individual_memory` no script do experimento, e se o
conhecimento aceito via chat deve atravessar gerações pelo reprodutor.

| item | veredicto |
|---|---|
| 1. Revisão dos 8 commits e diff | CONFIRMADO |
| 2. Produtor usa ofertas validadas, sem contornar B | CONFIRMADO (com 2 ressalvas menores, §7) |
| 3. Caminho oferta → entrega → decisão → aceitação | CONFIRMADO (com 1 atalho de teste, §7) |
| 4. Dependência de `individual_memory` | CONFIRMADO — investigado e respondido (ver §4) |
| 5. Herança intacta | CONFIRMADO (com 1 esclarecimento, §7) |
| 6. Suíte completa sem regressões | CONFIRMADO — 2.994 passed, 1 skipped, 0 falhas (ver §6) |

## 1. Revisão dos 8 commits e do diff completo

`git log a9cd7cc3..HEAD` (8 commits) e `git diff --stat a9cd7cc3..HEAD`:
**7 arquivos, 898 inserções, 6 remoções.** Worktree limpo no início da
auditoria. Nada fora desta lista foi tocado — em particular, nenhum
arquivo de pontuação, seleção, herança, relógio ou `main` fora do
escopo.

| commit | arquivo(s) | o que faz |
|---|---|---|
| `bd5cac79` | `memory/collective_memory.py` (+96) | `validated_spatial_offers()` + helpers `_is_cell_int` / `_parse_spatial_cell` |
| `20d952f9` | `engine/episode.py` (+90/−6) | produtor (repassa `spatial_cell` ao classificador) + `_pull_validated_map_offers()` + `_map_offer_check_tick` |
| `e4ca7923` | `evolution/population.py`, `evolution/coordinator.py` (+29) | `world_knowledge_memory` opt-in na factory e no coordenador |
| `87f11cb9` | `tests/test_chat_vivos_fase1.py` (+317) | 10 testes de integração |
| `1ed56d21` | `docs/.../RELATORIO.md`, `scripts/smoke_chat_vivos.py` (+345) | smoke + relatório |
| `a4f01229` | `memory/collective_memory.py` (1 linha) | correção de digitação no leitor |
| `f3a3037c` | `docs/.../RELATORIO.md` | registro de subconjunto de regressão |
| `770f0a70` | `docs/.../RELATORIO.md`, smoke movido `scripts/` → `docs/...` | corrige regressão F3.17 (ver §6) |

Arquivos de produção alterados: só 4 (`collective_memory.py`,
`episode.py`, `population.py`, `coordinator.py`). O diff de `episode.py`
generaliza o parâmetro `spatial_cell` de `report_discovery` (antes só
para `final-point-found`, agora também para `spatial-cell:<x>:<y>`) e
acrescenta o puxão; não altera o consumidor legado, o resolvedor, o
aceite, a pontuação ou a seleção. Verificado: nenhum `score`, `fitness`,
`selection`, `inheritance.py`, `breeding.py` ou relógio no diff.

## 2. Produtor e proteção de B — CONFIRMADO

Verificado no código real, camada por camada:

1. **Só validadas viram oferta.** `validated_spatial_offers()`
   (`memory/collective_memory.py:1217`) seleciona
   `status='validated' AND discovery_id LIKE 'spatial-cell:%' AND
   spatial_cell_json IS NOT NULL`. A promoção a `validated` é automática
   em `classify_and_record` (`collective_memory.py:1018-1032`) quando há
   **2 fontes individuais distintas** (`independent_sources >= 2`); com
   1 fonte o registro fica `candidate` e o leitor devolve `()`.
   Confirmado por teste (`test_validated_spatial_offer...`, 1 fonte →
   nenhuma oferta) e pela sonda da auditoria.
2. **B nunca vira oferta.** O filtro `LIKE 'spatial-cell:%'` exclui
   `final-point-found` por construção; B continua sendo semeado por
   `validated_final_point` (`collective_memory.py:1147`) via
   `_seed_validated_final_point` (`engine/episode.py:1037`), nunca via
   chat. Teste `test_b_is_never_offered_as_chat` passa; a sonda
   confirmou `validated_final_point` devolvendo a célula enquanto o
   leitor devolve `()`.
3. **Células secretas não entram.** Três portões independentes:
   - relato: `step()` só chama `report_discovery("spatial-cell:…")` se
     `semantic_cell not in self._secret_semantic_cells()`
     (`episode.py:1295`); `_secret_cells()` (`episode.py:913`) = células
     de TODOS os alvos de objetivos (B, chave e porta);
   - puxão: `_pull_validated_map_offers` (`episode.py:2894`) descarta
     `cell in secret_cells`;
   - aceite e features: `accept_collective_map_message`
     (`episode.py:2710`) retorna `False` para célula secreta;
     `_first_offer_without_secret` / `_spatial_offer_context_features`
     excluem ofertas secretas das entradas neurais.
   Logo, chave e porta — que são células secretas na `main` — não vazam
   por este canal. (Consequência: ofertas carregam só células comuns
   exploradas; o TIPO do marco — chave/inimigo/armadilha/teleporte —
   não viaja. É o escopo declarado da Fase 2, não um vazamento.)
4. **Coordenadas nunca vão no payload do chat semântico.**
   `WorldKnowledgeMemory._validate_message`
   (`memory/world_knowledge.py:1089-1119`) rejeita `area-discovery`
   explicitamente e o sanitizador (`sanitize_for_agent`,
   `memory/access_policy.py:869`) remove dicionários de coordenadas e
   vetores. O produtor da Fase 1 **não passa por esse canal**: a célula
   viaja como parâmetro dedicado até a coluna `spatial_cell_json`
   (nunca em `metadata`/payload/bus) e é lida de volta só pelo episódio
   (avaliador) com capability do avaliador
   (`_require_evaluator_authorization`, como `validated_final_point`).
   As visões do agente (`query_for_agent`, `search`, `export_json`)
   continuam removendo `spatial_cell_json` e sanitizando o payload
   (`collective_memory.py:1322,1616,1717`). A célula só aparece no
   dicionário `_pending_collective_map_messages`, em memória, por
   episódio — o mesmo nível de confiança do `_seed_validated_final_point`
   que semeia B no mapa. Não é um bypass do sanitizador: o sanitizador
   nunca é chamado para esse caminho por desenho, como já acontecia
   com B.
5. **Proveniência preservada.** O leitor lê o primeiro descobridor da
   evidência mais antiga (`ORDER BY recorded_at ASC LIMIT 1`) e a
   oferta carrega `sender_id`/`generation`/`episode_id`/`tick`; o
   aceite grava `shared_by` + evidência completa com `message_id` no
   registro `accepted_from_chat` (quando há `individual_memory`, §4).
   Pontos: o claim de recompensa é criado uma única vez para o primeiro
   descobridor (`set_validation`, `collective_memory.py`, `LIMIT 1` na
   evidência mais antiga) — a Fase 1 não toca nisso.

Ressalvas menores (ver §7): (a) `validated_spatial_offers()` em si não
filtra células secretas — confia no portão do relato + no filtro do
puxão; um registro legado/importado de célula secreta seria listado
pelo leitor (mas descartado no puxão e no aceite). (b) `message_id =
int(record_id[:12], 16)` usa 48 bits do SHA-256 — colisão
desprezível em 144 células, mas o esquema não é documentado como
garantia.

## 3. Caminho oferta → entrega → decisão → aceitação — CONFIRMADO

Caminho auditado no código real, sem atalhos em produção:

1. **Produção:** `step()` → `_record_spatial_visit` + `report_discovery`
   (`episode.py:1295-1316`, com `spatial_cell=semantic_cell`) →
   `classify_and_record` → 2ª fonte → `status='validated'`.
2. **Entrega:** `_ingest_collective_messages` (`episode.py:2961`) chama
   `_pull_validated_map_offers()` **antes** do retorno por
   `world_knowledge_memory is None` — ou seja, o canal de ofertas vive
   na memória coletiva validada e funciona mesmo com o chat semântico
   desligado. O puxão roda no máximo 1×/25 ticks
   (`FINAL_POINT_RECHECK_TICKS`, primeira puxada imediata), exclui
   ofertas do próprio indivíduo, já pendentes, já resolvidas e secretas,
   e insere no formato legado `_pending_collective_map_messages`
   (`message_type: "map-offer"`, célula em `payload["area"]`,
   `classification: "green"`, `discovery_id`, proveniência).
   A ingestão é chamada em `observe()` (`_observe`, `episode.py:766`)
   e em `decide()` quando `observe()` não leu no tick — sempre em modo
   `continuous` (`collective_communication_enabled` setter,
   `episode.py:1163-1170`).
3. **Decisão cerebral:** `_compute_observation` anexa
   `_spatial_chat_decision_features()` (3 entradas: presença + vetor
   normalizado até a célula ofertada) e, quando enriquecido,
   `_spatial_offer_context_features()` (5 entradas: distância,
   conhecida/desconhecida, vizinhança desconhecida, idade, pendentes) —
   totalizando as 8 entradas de chat. `decide()` (`episode.py:2207`)
   resolve a saída neural de chat via `_resolve_spatial_chat_choice`
   (`episode.py:2669`, `> 0` aceita, `<= 0` ignora) sobre a oferta em
   vista. A oferta é informação: o cérebro pode ignorá-la; nada é
   imposto, nenhuma rota é entregue (só a célula + direção relativa,
   como no fluxo legado).
4. **Aceitação:** `accept_collective_map_message` (`episode.py:2710`)
   valida a célula, grava o aceite (se houver `individual_memory`),
   marca resolvida, remove da pendência e faz
   `self._individual_map.add_known((x, y), ORIGIN_CHAT)` — a célula
   passa a alimentar o sensor de mapa individual. `ignore_*` descarta
   sem alterar o mapa.
5. **Prova independente:** o smoke foi reproduzido por esta auditoria
   com números **idênticos** aos do relatório (seed 7, 1 geração × 4
   indivíduos, vida 200): 15 ofertas validadas, 33 entregues a 4/4
   membros, 17 células com origem `"chat"`, 17 registros
   `accepted_from_chat`, 62 mensagens semânticas, `b_validated: false`,
   PASS em todos os critérios. Os cérebros do smoke são reais
   (factory + coordenador, sem cérebro scriptado), logo o aceite
   via `decide()` cerebral está provado pelo smoke, não só pelo teste.

Atalho de teste (não de produção — ver §7): o teste ponta a ponta
chama `c._resolve_spatial_chat_choice(1.0)` diretamente em vez de
passar por `decide()`/cérebro, e guia A e B com ação fixa `(1.0, 0.0)`
em vez de cérebro. O caminho resolvido é o real; o smoke cobre a
lacuna do cérebro.

## 4. Dependência de `individual_memory` — CONFIRMADO (resposta)

**Pergunta de Alexandre: a ausência de `individual_memory` no runner
explica a ausência de `accepted_from_chat`? E ela é necessária para o
chat funcionar ou só para registrar o aceite?**

**Resposta, provada no código e por sonda: as duas coisas são
verdadeiras em sentidos diferentes — e a distinção importa.**

### 4.1 O "0 accepted_from_chat" media o banco errado

Verificado no runner do re-run
(`scripts/run_key_door_teleport_12x12.py`, worktree
`nlg-12x12-flags-ligadas-worktree`, `create_population` e
`run_experiment`): ele **nunca** instancia `PopulationMemoryManager`,
**nunca** chama `acquire()` e **nunca** atribui
`episode.individual_memory` — em nenhum membro, em nenhuma geração.
Também nunca ligava `world_knowledge_memory`. Os "661 bancos" do
relatório eram `memory/learning/*.sqlite3` (`LearningMemoryRepository`,
um por membro) — e `accepted_from_chat` **só** é escrito em
`IndividualMemory.record_knowledge`
(`engine/episode.py:2749`, dentro de `accept_collective_map_message`).
Ou seja: mesmo com o chat funcionando perfeitamente, aquele run jamais
poderia produzir um registro `accepted_from_chat`. A evidência "0 em
661" **não prova que o chat estava quebrado** — prova que o instrumento
de medida não existia. (O chat estava quebrado por outras razões, já
corrigidas na Fase 1: sem produtor e sem `world_knowledge_memory`.)
O relatório da Fase 1 registra corretamente essa segunda causa.

### 4.2 Para o funcionamento do chat em vida: NÃO é necessária

Sonda própria desta auditoria (`/tmp/audit_probe_nomem.py`, episódio C
**sem** `individual_memory`, como no runner 12×12): a oferta validada
chegou (`pending: 1`), o cérebro a viu (`features[0] == 1.0`), o aceite
pelo caminho real marcou `map knows cell: True` com
`origin: "chat"`. O aceite em si é incondicional:
`accept_collective_map_message` (`episode.py:2710-2770`) só condiciona
o `record_knowledge` à memória existir; `add_known(..., ORIGIN_CHAT)`,
`_collective_chat_knowledge.append` e a marcação de resolvido acontecem
sempre. O mesmo vale para o chat semântico (`_ingest_collective_messages`
acumula em `_collective_chat_knowledge` sem depender da memória) e para
a semeadura de B. **Conclusão: receber, interpretar e utilizar
descobertas durante a vida não depende de `individual_memory`.**

### 4.3 Para o registro, a persistência e a herança: SIM, é necessária

Sem `individual_memory`, o aceite:

- **não deixa registro auditável**: nenhum `accepted_from_chat`, nenhuma
  proveniência persistida — o fato só existe no mapa em memória daquela
  vida e some com o episódio;
- **não aparece em `spatial_map_knowledge`**: essa propriedade
  (`episode.py:2496-2520`) lê `individual_memory.query_local_knowledge`
  — sem ela, só há os registros herdados. Consequência prática:
  `query_world_cell_knowledge` não encontra células aceitas via chat, e
  a semeadura do mapa (`_ensure_individual_map_seeded`) não as
  re-carrega;
- **não entra na herança pelo caminho do exemplo**: `load_inheritance`
  (`memory/population_memory.py:895`) exporta o `local_knowledge` do pai
  (`_export_for_consolidation`, incluindo aceites `spatial-cell`) para o
  filho como snapshot. Sem a memória, não há o que exportar.

### 4.4 Efeitos, custo e consequências de ligá-la automaticamente

**Não recomendado ligar automaticamente na factory/coordenador sem
decisão de desenho — e não é uma linha só.** Evidência:

- **Custo:** `IndividualMemory` é um SQLite por slot
  (`memory/population_memory.py:109`); cada `record_knowledge` é uma
  transação própria (`BEGIN IMMEDIATE` + commit,
  `_transaction`, `population_memory.py:37-50`). Num run 35×30, cada vida
  grava visitas, descobertas, transições e aceites — milhares de
  transações por vida, num disco que já se mostrou lento (a suíte
  parcial escreveu 2,5 GB). O smoke (1×4) é leve; o custo em escala de
  experimento não foi medido.
- **Persistência / ciclo de vida:** a memória vive num
  `PopulationMemoryManager` (2 bancos compartilhados — `heritage.sqlite3`
  e `chat.sqlite3` — + 1 SQLite por slot). Slots só são reutilizados
  quando comprovadamente limpos (`_restore_slot_allocator`,
  `population_memory.py:731-760`) e a herança é namespaced por
  `experiment_id` — o desenho anti-vazamento existe. **Mas** o ciclo
  `acquire → consolidate_and_release` por geração hoje só existe no
  exemplo `run_a_to_b_population.py` (linhas 871, 1049); **o
  coordenador e o reprodutor nunca tocam `PopulationMemoryManager`**
  (grep: zero ocorrências em `evolution/`). Ligar a memória na factory
  sem o ciclo de consolidação/liberação criaria slots órfãos e bancos
  sem dono a cada geração.
- **Herança — ponto mais sutil:** mesmo COM `individual_memory`, o
  caminho de produção (coordenador → `breeding.py` →
  `transfer_inheritance`, `evolution/inheritance.py:172`) **não** carrega
  células aceitas via chat para o filho: `build_inherited_map_records`
  só usa (1) registros herdados do pai e (2) `visited_cell_set()` —
  células **visitadas** (origem OWN). Células com origem `"chat"` são
  `add_known`, não visita (`individual_map.py:81-82,111-120`) — a sonda
  confirmou: após o aceite, `visited: False`,
  `spatial_map_knowledge` sem a célula, e o resumo de herança com
  `map_cells: 0`. Ou seja: ligar `individual_memory` **não** faz o
  conhecimento de chat atravessar gerações pelo reprodutor; ele só
  atravessa pelo caminho do exemplo (`load_inheritance`) ou é
  re-adquirido na vida seguinte pelo puxão de ofertas (a memória
  coletiva persiste). Isso é coerente com o desenho de Alexandre
  (chat = vivos; herança = nascidos depois), mas significa que
  "ligar a memória" **não resolve** a travessia entre gerações pelo
  caminho do experimento 12×12 — seria preciso decidir se o aceite de
  chat deve virar herança (mudança de `build_inherited_map_records`,
  fora da Fase 1) ou continuar sendo re-aprendido em vida.
- **Risco de proveniência:** herdado via `load_inheritance`, o aceite
  viajaria como snapshot com o aceitador como fonte; a evidência
  original (primeiro descobridor) está no `evidence` do registro, mas a
  cadeia de `original_source_id` precisaria ser verificada antes de
  confiar nela.

**Proposta (sem implementar):** manter `individual_memory` desligada
por padrão (decisão de Alexandre). Para medir o chat num experimento
futuro, preferir (a) contar aceites pelo mapa em memória
(`origin_counts()["chat"]`, como o smoke já faz — não precisa de
banco) e (b) se o registro persistido for necessário, ligar a memória
**no script do experimento** (padrão do exemplo: `acquire` por membro
+ `consolidate_and_release` por geração), nunca na factory — e medir o
custo de escrita antes de adotar. A decisão sobre chat-aceito virar
herança no reprodutor fica para a validação da Fase 1 / Fase 2.

## 5. Herança intacta — CONFIRMADO

- O diff não toca `evolution/inheritance.py`, `evolution/breeding.py`,
  `memory/population_memory.py`, pontuação ou seleção.
- Semeadura de B no nascimento inalterada
  (`_ensure_individual_map_seeded` → `_seed_validated_final_point`,
  origem `"memory"`); teste `test_newborn_still_seeds_b_from_validated_record`
  passa (ver §6 parcial).
- Herança de mapa por linhagem (`transfer_inheritance`) e de habilidades
  (`inherit_validated_skills` / `inherit_refuted_skills`) inalteradas;
  os testes de herança existentes fazem parte da suíte completa (§6).
- Esclarecimento (§4.4): a Fase 1 **não quebra** a herança, mas também
  **não a estende** ao conhecimento aceito via chat no caminho do
  reprodutor — o aceite vive e morre naquela vida, salvo re-aquisição
  pelo puxão na geração seguinte. Se Alexandre esperava que o chat
  alimentasse a herança, isso é um gap de desenho a decidir, não uma
  regressão.

## 6. Suíte completa — CONFIRMADO (verde)

Comando (a partir do worktree):
`TMPDIR=~/tmp-nlg PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/ -q -p no:cacheprovider`
— baseline da `main` `a9cd7cc3`: 2.984 passed, 1 skipped, 0 falhas.

**Resultado final, medido por esta auditoria: 2.994 passed, 1 skipped,
68 subtests passed, 0 falhas, em 5.189,51 s (1:26:29), EXIT=0.**
Log completo em `~/tmp-nlg/full-suite-audit.log`. Os 2.995 testes
coletados são 2.985 da `main` + 10 novos da Fase 1 — exatamente +10
passed sobre o baseline, sem nenhuma regressão.

Incidente durante a medição: a primeira rodada foi morta por um restart
do runtime em ~40% (sem linha de EXIT, processo sumido; log parcial
preservado). A rodada foi relançada do zero (o comando é só-leitura
quanto ao código; só escreve bancos temporários de teste sob
`~/tmp-nlg`) e completou. O processo é quase todo espera de disco
(2,3 GB escritos, ~2 min de CPU em ~86 min de relógio) — o gargalo é o
disco da VM, não o código.

Verificação independente já feita por esta auditoria (antes da suíte
completa terminar):

- `tests/test_chat_vivos_fase1.py` + `tests/test_collective_chat.py` +
  `tests/test_f317_migration_contamination.py`: **22 passed, 1 skipped
  em 65,58 s** (10 novos + 5 de chat coletivo + 7 F3.17).
- Smoke reproduzido: **PASS** com números idênticos aos do relatório
  (15/33/17/17/62, ver §3).

Histórico: a única falha da rodada parcial anterior
(`test_f317_no_migration_mechanism_exists`) era regressão da própria
implementação (smoke em `scripts/`), já corrigida pelo movimento do
smoke para `docs/` no commit `770f0a70` — confirmado por esta auditoria
(arquivo F3.17: 7 passed, 1 skipped na bateria acima, e verde na suíte
completa).

## 7. Gaps, riscos e o que falta para validar a Fase 1

1. **Suíte completa: FECHADO.** 2.994 passed, 1 skipped, 0 falhas (§6).
   Não há mais pendência de regressão.
2. **Nenhum teste prova o aceite sem `individual_memory`.** O teste
   ponta a ponta usa `individual_memory` ligada; a sonda desta auditoria
   prova o comportamento, mas ele deveria virar teste de regressão
   (aceite → mapa com origem `"chat"` com memória `None`, e
   `accepted_from_chat` ausente por desenho).
3. **Nenhum teste prova o aceite via cérebro real.** O teste chama
   `_resolve_spatial_chat_choice(1.0)` diretamente; o smoke cobre o
   cérebro, mas um teste que passe por `decide()` fecharia o ciclo em
   teste automatizado.
4. **Ofertas acumulam sem teto e sem decisão quando o chat de decisão
   está desligado.** O puxão roda sempre que `collective_receive_mode ==
   "continuous"` (ligado junto com `world_knowledge_memory`), mesmo com
   `spatial_chat_decision_enabled=False` — nesse caso as ofertas ficam
   pendentes para sempre (até 144 no 12×12), sem aceite nem descarte.
   Sem teto de pendentes (já registrado no relatório da implementação).
5. **O leitor não filtra células secretas** (§2, ressalva a) — depende
   do portão do relato + filtro do puxão. Defesa em profundidade
   sugerida: filtrar também em `validated_spatial_offers()` (precisaria
   conhecer as células secretas da fase — custo de desenho, não
   implementado aqui).
6. **`message_id` derivado de 12 hex do `record_id`** (§2, ressalva b) —
   estável e suficiente no 12×12, mas sem garantia documentada contra
   colisão com outros tipos de mensagem no mesmo dicionário de pendentes.
7. **Decisão pendente de Alexandre:** (a) ligar ou não
   `individual_memory` no script do experimento (ver proposta no §4.4);
   (b) se o conhecimento aceito via chat deve atravessar gerações pelo
   reprodutor (hoje não atravessa) ou continuar sendo re-adquirido em
   vida pelo puxão.
8. **Escopo confirmado (não é gap):** ofertas carregam só células
   espaciais comuns validadas; chave/porta/inimigo/armadilha/teleporte
   não têm célula ofertada e o tipo do marco não chega ao sensor —
   trabalho da Fase 2, que só começa após esta validação.

## Anexos — evidências

- Diff: `git diff a9cd7cc3..HEAD --stat` → 7 arquivos, 898+/6−.
- Sonda sem `individual_memory`: `/tmp/audit_probe_nomem.py`
  (saída: `offers: 1`, `pending: 1`, `map knows cell: True`,
  `origin: "chat"`, `visited: False`, herança `map_cells: 0`).
- Smoke reproduzido: `/tmp/audit-smoke` (saída JSON com os números do §3).
- Bateria independente: 22 passed, 1 skipped em 65,58 s.
- Log da suíte completa: `~/tmp-nlg/full-suite-audit.log`.
