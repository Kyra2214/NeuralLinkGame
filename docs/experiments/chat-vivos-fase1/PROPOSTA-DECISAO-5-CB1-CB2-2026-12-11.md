# Proposta — Decisão 5: projetor genérico de desfechos (C-B1/C-B2)

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **Worktree:**
`~/workspace/nlg-chat-vivos-worktree` · **HEAD investigado:** `ba314e41`
· **Tipo:** investigação e desenho — SOMENTE leitura; nenhum código, teste
ou regra foi alterado; nenhum commit foi feito.

**Decisão em causa (não executada aqui):** decisão 5 da auditoria
(`AUDITORIA-COMPLETA-2026-12-11.md` §7, item 5) — substituir as três
listas fixas paralelas de publicação por um projetor único de desfecho
derivado do envelope do evento, com fila única e aceite genérico.

**Leituras de base:** `AUDITORIA-COMPLETA-2026-12-11.md` (§4, C-B1–C-B11);
`RELATORIO-ONDA2-FINAL-2026-12-11.md`; `MEDICAO-E-DESENHO-ONDA2-2026-12-11.md`
(C-B3/C-B4/C-B5 + desenho sem-poll/sem-fila);
`CORRECAO-ONDA2-CB6-CB10-2026-12-11.md` (C-B6–C-B10);
`ARQUITETURA-2DB-PLUS-X.md` (conflitos C-2DB-1–C-2DB-9);
`REGRAS_DO_PROJETO.md` §8/§9/§10. Todas as afirmações de código abaixo
foram verificadas no HEAD `ba314e41` por leitura direta; onde um dado vem
só da auditoria, isso está marcado.

**Como ler este documento:** a §1 é o estado atual exato (o que existe,
onde vive, o que chega e o que não chega). A §2 é o desenho do projetor.
A §3 lista o que o desenho NÃO resolve. A §4 lista os riscos. A §5
desenha os testes do caminho completo (a auditoria exige-os ANTES da
implementação; aqui estão desenhados, não implementados). A §6 lista o
que é separável da decisão 5. Pontos em que o desenho genuinamente se
bifurca estão marcados como **BIFURCAÇÃO** — sem escolha feita aqui.

---

## 1. Estado atual exato

### 1.1 As listas fixas paralelas — são quatro, não três

A auditoria fala em três listas fixas paralelas. Verificado no código,
há **quatro** conjuntos de nomes de evento mantidos à mão em sítios
diferentes, com coberturas diferentes e sem fonte única. Três alimentam
o chat (direta ou indiretamente); a quarta alimenta a memória de
habilidade e é vizinha do problema:

| # | Lista | Onde vive | Nomes | Papel |
|---|---|---|---|---|
| L1 | Filtro do `interaction-result` | `src/neural_link_game/engine/episode.py:2665` | 3: `item.collected`, `door.opened`, `entity.activated` | Decide o que vira mensagem `interaction-result` no chat |
| L2 | `relevant_events` da `transition-evidence` | `src/neural_link_game/engine/episode.py:2597–2600` (+ `discovery.known`, `inactivity.penalty`, `exploration.pressure`) | 11: `collision.resolved`, `discovery.new`, `discovery.known`, `item.collected`, `door.opened`, `door.unlocked`, `entity.activated`, `entity.teleported`, `trap.triggered`, `inactivity.penalty`, `exploration.pressure` | Decide que nomes entram, como nome nu, em `consequences` da `transition-evidence` |
| L3 | `produced_information` | `src/neural_link_game/engine/individual_planning.py:44–45` (`_AGENT_ID_EVENTS`, `_ACTOR_EVENTS`) e `:79` | 3: `item.collected`, `door.opened`, `entity.activated` (os mesmos 3 de L1) | Decide o que conta como "informação nova produzida" — alimenta `valid_exploration` e, por ela, a pressão de exploração (D9) |
| L4 | `learning_effects` | `src/neural_link_game/engine/episode.py:2541–2560` | 12: `collision.resolved`, `discovery.new`, `discovery.known`, `item.collected`, `door.opened`, `entity.activated`, `inactivity.penalty`, `exploration.pressure`, `objective.completed`, `entity.teleported`, `trap.triggered` (+ `cell.new_for_individual` quando a célula é nova para o indivíduo) | Decide que eventos viram consequência em `LearningMemoryRepository.record_outcome` (formação de habilidade, H-G5) |

Consequências verificadas desta fragmentação:

- **L1 ⊂ L2 ⊂ L4, mas nenhuma deriva da outra.** `entity.teleported`
  está em L2 e L4, não em L1; `objective.completed` está só em L4;
  `door.unlocked` está só em L2. Adicionar um nome a uma lista não o
  adiciona às outras — é exatamente assim que o buraco C-B1 se formou.
- **L3 = L1 por coincidência, não por construção.** Se o projetor
  ampliar L1 sem tocar L3, o teleporte passa a ser partilhado mas
  continua a não contar como exploração válida (D9) — e vice-versa.
  L3 NÃO pode ser ampliada como efeito colateral do projetor: ela
  alimenta punição/pressão, e mudar o seu conteúdo é decisão de
  valores (Fase 3, decisão 7), não de comunicação. Ver §3 e §6.
- **L4 não é chat, mas é o quarto exemplar do mesmo padrão.** O
  projetor desenhado na §2 cobre a publicação no chat (L1+L2); L4
  fica explicitamente fora do seu âmbito, com a divergência registada
  como dívida (ver §2.10, bifurcação F5).

### 1.2 O publicador — onde vive e como funciona hoje

Todo o bloco de publicação vive dentro de `EpisodeRunner.step()`
(`episode.py:1736`), depois do consumo de score e antes do fecho do
tick. A ordem dentro do passo, verificada no código:

1. Eventos do tick são despachados (`dispatch_pending` com
   `_EVALUATOR_ACCESS`, a capability do avaliador — o runner vê os
   eventos inteiros, inclusive os `MISSION_SECRET`).
2. `score_tracker.consume(...)` calcula `reward` (delta de score do tick).
3. `learning_effects` (L4) alimenta `record_outcome`.
4. **Bloco de publicação** (`episode.py:~2590–2720`), sob o portão
   `if self.collective_publish_enabled and self.world_knowledge_memory is not None`:
   - (a) constrói **um** candidato `transition-evidence` por tick, se
     `reward != 0.0` ou houver `consequence_kinds` (nomes de L2
     presentes nos eventos do tick). O payload é
     `{context_signature, reward, consequences: [nomes], outcome:
     positive|negative|neutral (pelo sinal do reward), step,
     evidence_scope}` — ver `episode.py:2605–2655`.
   - (b) percorre `self._evaluator_events()` e, para cada evento cujo
     nome está em L1 **e** cujo ator é o próprio indivíduo
     (`actor_id == self.agent_id`), constrói um candidato
     `interaction-result` com payload
     `{target_id, interaction: <nome>, result: "success", consequence:
     <payload integral do evento>, evidence_scope}` — ver
     `episode.py:2665–2720`. O `result` é **sempre `"success"`**,
     fixo no código: o publicador não deriva desfecho nenhum, só
     confirma que a interação aconteceu.
5. Cada candidato vai para `_queue_collective_publication` (se o voto
   neural de publicação está ligado,
   `collective_publish_decision_enabled`) ou para
   `_dispatch_collective_publication` direto (caso contrário).

Dois publicadores furam este portão por desenho próprio, já corrigidos
quanto ao portão na onda C-B7 (hoje respeitam
`collective_publish_enabled`): o `inactivity-warning`
(`episode.py:2374–2380`) e o `experience-note` de descoberta de célula
em `report_discovery` (`episode.py:4661–4698`, via
`send_collective_chat`). O envio manual (`send_collective_chat`,
`episode.py:3636`) NÃO passa pelo portão — é ação explícita, não
publicação automática; o projetor não o toca.

### 1.3 O que o teleporte é hoje no chat: um nome nu

`entity.teleported` NÃO está em L1, logo nunca vira
`interaction-result`. A sua única presença no chat é como string em
`consequences` da `transition-evidence` (L2). O que se perde nessa
forma, verificado contra o evento original (`scenario.py:682–692`,
`access_class=RESTRICTED`):

| Campo do evento | Valor | Chega ao chat? |
|---|---|---|
| `entity_id` (quem teleportou) | id do agente | Não — só o remetente da mensagem (`sender_id`) |
| `source_entity_id` (pad de origem) | id opaco | Não |
| `destination_entity_id` (pad de destino) | id opaco | Não |
| `dangerous` (o destino mata?) | booleano | Não |
| `result` / desfecho | — (o evento não declara resultado) | Não — a `transition-evidence` só carrega o `outcome` do tick (sinal do `reward`), não do teleporte |

O mesmo vale para `trap.triggered` (perdem-se `damage`,
`health_remaining`, `trigger_mode`; `scenario.py:597–605`) e para
`door.unlocked` (perdem-se `key_id` e o alvo; `scenario.py:356–363` e
`:415–422`, ambos `RESTRICTED`). E, como mostra a §1.6, mesmo esse nome
nu só chega ao cérebro se `semantic_memory` + `SemanticMemorySensor`
estiverem ligados — o que o runner do experimento 12×12 não faz
(ver §1.6, ponto 4).

### 1.4 `produced_information` (L3) — o terceiro nome da auditoria

`produced_information(events, agent_id)`
(`individual_planning.py:79`) devolve `True` se algum evento do tick é
`item.collected` (por `agent_id`), `door.opened` ou
`entity.activated` (por `actor_entity_id`) do próprio indivíduo. É
usada em `valid_exploration` (`episode.py:~2387` e `:2801`): atravessar
células conhecidas a caminho de um marco dá `False` a menos que um
destes 3 eventos aconteça. Teleportar, destrancar, concluir objetivo
ou morrer não contam como "produzir informação" — o que alimenta a
D9. Ver §3: o projetor não resolve isto e não deve tocar nisto sem a
decisão 7.

### 1.5 Inventário completo — evento → canais (HEAD `ba314e41`)

Tabela atualizada a partir da auditoria §4, com cada célula
re-verificada no código onde indicado. Legenda: ✅ = o evento flui por
esse canal; ❌ = não flui; ◐ = flui parcial/indireto.

| Evento (emissor) | `interaction-result` (L1) | `transition-evidence` (L2, só o nome) | `report_discovery` | `learning_effects` (L4) | `produced_information` (L3) |
|---|---|---|---|---|---|
| `item.collected` (`objectives.py:287–310`) | ✅ | ✅ | ✅ (`item-collected`, `episode.py:2030`) | ✅ | ✅ |
| `door.opened` | ✅ | ✅ | ✅ (`door-opened`, `:2103`) | ✅ | ✅ |
| `entity.activated` | ✅ | ✅ | ✅ (`entity-activated`, `:2124`) | ✅ | ✅ |
| `entity.teleported` (`scenario.py:682`) | ❌ | ✅ (nome nu) | ✅ (`teleporter-link`, `:2204` — a LIGAÇÃO, não o uso) | ✅ | ❌ |
| `trap.triggered` (`scenario.py:597`) | ❌ | ✅ (nome nu) | ✅ (`trap-found`, `:2066` — o achado da armadilha, não o disparo) | ✅ | ❌ |
| `door.unlocked` (`scenario.py:356`, `:415`) | ❌ | ✅ (nome nu) | ◐ (a descoberta correspondente é `item-used`, `:2157` — o USO da chave; não há `report_discovery` próprio de `door.unlocked`) | ❌ | ❌ |
| `objective.completed` (`objectives.py:183`) | ❌ | ❌ | ✅ (`objective-completion`, `:2264`) | ✅ | ❌ |
| `objective.failed` (`objectives.py:167`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `objective.attempt_failed` (`objectives.py:167`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `objective.started` (`objectives.py:~160`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `phase.won` (`objectives.py:196`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `phase.failed` (`objectives.py:526–536`, via `_fail`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `goal.reached` (`physics.py:611`, `scenario.py:716`) | ❌ | ❌ | ✅ (indireto: `final-point-found`, `episode.py:1225` — a DESCOBERTA de B, não o desfecho) | ❌ | ❌ |
| `entity.died` (`scenario.py:609`, `:693`; `physics.py:605`) | ❌ | ◐ (só indireto: a morte dá `policy.death = -1` em `domain/scoring.py:59,163–166`, logo o tick publica `transition-evidence` com `reward=-1` e `consequences` SEM `"entity.died"` — o tipo da falha some) | ❌ | ❌ | ❌ |
| `entity.defeated` (`scenario.py:508`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `zone.enter` (`scenario.py:~700`) | ❌ | ❌ | ❌ | ❌ | ❌ |
| `item.picked_up` / `dropped` / `pushed` | ❌ | ❌ | ❌ | ❌ | ❌ |
| `discovery.new` / `discovery.known` | ❌ | ✅ (nome nu) | — (são elas próprias o mecanismo) | ✅ | ❌ |
| `collision.resolved` | ❌ | ✅ (nome nu, e só se o agente ficou parado — `distance <= 1e-9`, `episode.py:~2560`) | ❌ | ✅ (mesma condição) | ❌ |
| `inactivity.penalty` / `exploration.pressure` | ❌ | ✅ (nome nu) | ❌ | ✅ | ❌ |
| `collective_publication.*` (publicado/retido/expirado) | ❌ | ❌ | ❌ | ❌ | ❌ |

Notas de verificação:

- **Correção à auditoria (pequena):** a auditoria marcava
  `report_discovery` ✅ para `door.unlocked`. Verificado: não existe
  `report_discovery` próprio de `door.unlocked`; o que existe é o
  relato `item-used` (`episode.py:2140–2175`), cujo produtor é o
  evento `door.unlocked` mas cuja identidade é o uso da chave. A
  tabela acima corrige para ◐ com a explicação.
- **Os eventos de objetivo/fase são `MISSION_SECRET` na origem.**
  `objective.started`, `objective.attempt_failed`,
  `objective.failed`, `objective.completed`, `phase.won` e
  `phase.failed` são todos emitidos com
  `access_class=AccessClass.MISSION_SECRET` (`objectives.py:160–200`,
  `:526–536`). `goal.reached` também (`physics.py:611`,
  `scenario.py:716`; `zone.enter` em zona GOAL idem). Isto é o ponto
  central da §2.5, regra R3: uma exclusão por classe de acesso
  excluiria exatamente os eventos que C-B2 quer publicar.
- **Os eventos de interação/morte são `RESTRICTED` na origem.**
  `entity.teleported`, `trap.triggered`, `entity.died`,
  `entity.defeated`, `door.unlocked` são `RESTRICTED`
  (`scenario.py:356–693`, `physics.py:605`). Nenhum deles é `PUBLIC`.
  Ou seja: **nenhum** evento relevante chega ao projetor como
  `PUBLIC` — o projetor trabalha sempre sobre eventos que só o
  avaliador pode ler na íntegra, e produz um artefacto derivado
  `PUBLIC`. Ver §2.5/R3 e §4.4.
- **O canal de chat recusa classes restritas.** `_validate_access_class`
  (`world_knowledge.py:1134–1143`) recusa publicar mensagens com
  `RESTRICTED`, `MISSION_SECRET` ou `DEBUG`. `publish_collective_message`
  (`episode.py:4178` → `world_knowledge.py:1149`) não passa
  `access_class`, logo publica `PUBLIC` por omissão — e o payload é
  sanitizado à publicação (`_validate_message`,
  `world_knowledge.py:1089–1130`: recusa `area-discovery`; recusa
  payload esvaziado pela sanitização) e novamente à leitura
  (`read_messages`, `world_knowledge.py:1278–1330`). O projetor tem
  de produzir payloads que sobrevivam a estas duas passagens — é o
  segundo portão do desenho (§2.5).

### 1.6 Lado receptor pós-Onda 2 — o que já tem efeito e o que continua morto

A Onda 2 corrigiu o lado receptor (C-B3/C-B4/C-B5 e C-B6–C-B10). Estado
verificado no HEAD:

**Já funciona (não voltar a propor):**

1. **Aceite genérico com efeito por família (C-B3).** O que chega
   como `interaction-result` / `experience-note` / `object-property` /
   `npc-dialogue` já não para numa lista: `_ingest_collective_messages`
   (`episode.py:3950–4160`) chama
   `accept_collective_interaction_message` (`episode.py:3734`), que
   regista o aceite (`message_id` → aceito/recusado + efeito) em
   `_collective_interaction_acceptance` (`episode.py:744`) e, quando
   há `individual_memory`, no banco individual
   (`collective-interaction-acceptance:{message_id}`), e roteia o
   efeito pelo interpretador único `_apply_collective_interaction_effect`
   (`episode.py:3776`). O efeito deriva dos campos do payload
   (`interaction`/`result`/`outcome`), nunca de uma lista de nomes —
   por isso falhas e vitórias **recebidas** já contam como tal:
   `test_failure_and_victory_are_received_as_such`
   (`tests/test_chat_vivos_c_b3_c_b4_c_b5.py:238`) prova que
   `entity.died`/`objective.failed` recebidos contam como falha e
   `objective.completed`/`phase.won` como sucesso no sensor.
   A normalização é `_normalize_collective_outcome`
   (`episode.py:475`), com os conjuntos
   `_COLLECTIVE_SUCCESS_OUTCOMES` / `_COLLECTIVE_FAILURE_OUTCOMES` /
   `_COLLECTIVE_PARTIAL_OUTCOMES` (`episode.py:464–473`).
2. **Interpretação semântica com caminho ao cérebro (C-B3).** O
   efeito chama `_interpret_collective_semantic_message`
   (`episode.py:3699`), que alimenta `SemanticKnowledgeMemory.interpret`
   (`memory/semantic_knowledge.py:86`) e, dali, o
   `CollectiveSemanticSensor` (4 features: presença, proporção de
   sucessos, proporção de falhas, confiança —
   `domain/sensors.py:162`; `semantic_knowledge.py:268–293`). O
   aceite **nunca** escreve no mapa individual (portão de segredo;
   guarda `test_semantic_acceptance_never_writes_the_map`,
   `tests/test_chat_vivos_c_b3_c_b4_c_b5.py:206`).
3. **`transition-evidence` chega ao cérebro em qualquer modo (C-B4).**
   O overlay em `semantic_memory` (`add_collective_overlay`) já não
   depende de `batch` nem do flag; o remetente é excluído antes da
   agregação (sem auto-eco); o cérebro lê via `SemanticMemorySensor`
   (3 features, `domain/sensors.py:109`). Ver `episode.py:4100–4130`.
4. **Cursor persistido no `reset()` + dedup por `message_id` (C-B5).**
   `reset()` preserva `_collective_message_cursor`,
   `_collective_transition_evidence_message_ids`,
   `_collective_chat_message_ids`, `_collective_chat_messages`,
   `_collective_interaction_acceptance` e os ids de aceites
   (`episode.py:4785–4805`, `:4890–4909`). A `transition-evidence`
   tem dedup por `message_id` (`episode.py:4086–4090`), como os tipos
   de chat (`episode.py:3980–3981`). O substituto temporal herda
   cursor e dedup (`breed_replacement`).
5. **Fila de publicação com prioridade por família e contabilidade
   (C-B6).** `_COLLECTIVE_PUBLICATION_FAMILY_PRIORITY`
   (`episode.py:103–112`): `transition-evidence` 0,
   `interaction-result` 1, `experience-note` 2, resto 3. O descarte
   por teto (32) leva o mais antigo da família de menor prioridade;
   o voto neural despacha a de maior prioridade primeiro
   (`_resolve_collective_publication_choice`, `episode.py:4343`); o
   descarte é contabilizado por família
   (`collective_publication_discards_by_type`, acumulado entre
   resets; `collective_publication_report`, `episode.py:~4300`).
   Expiração por idade (256 ticks) contabilizada por família.
6. **Portão único (C-B7), `batch` com ingestão (C-B8(i)),
   `inactivity-warning` guardado (C-B8(ii)), evidência inválida
   contada (C-B8(iii)), `green-discovery` fora do aceite (C-B9),
   registo próprio 1× e chave com tick (C-B10).** Ver
   `CORRECAO-ONDA2-CB6-CB10-2026-12-11.md`. A ingestão acontece no
   máximo 1× por tick por indivíduo (guarda `_chat_ingested_tick`),
   em `_observe` (`episode.py:956–965`), no fim de `step()` para
   `batch` (`episode.py:2732–2735`) e em `decide()`
   (`episode.py:2962–2966`).

**Continua morto / continua por fazer (é o âmbito desta proposta):**

7. **A publicação automática continua a conhecer só 3 nomes (L1).**
   Teleporte, armadilha, destrancar, falhas e vitória continuam sem
   `interaction-result`. Guarda viva:
   `test_automatic_publication_of_failures_awaits_decision_5`
   (`tests/test_chat_vivos_c_b3_c_b4_c_b5.py:273`) — afirma o buraco
   e diz que DEVE ser atualizado quando o projetor chegar.
8. **O recetor é genérico, o emissor não.** Um `interaction-result`
   com `interaction: "entity.teleported"` e `result: "success"` seria
   aceite e interpretado hoje (o teste do ponto 1 prova-o com envio
   manual via `send_collective_chat`) — mas nenhum caminho automático
   o emite. O buraco é só do lado emissor.
9. **A fiação do runner 12×12 não liga o caminho ao cérebro.**
   `semantic_knowledge_memory` só é ligada no exemplo
   (`examples/run_a_to_b_population.py:431`); nunca em `evolution/`
   nem no runner. `semantic_memory` + `SemanticMemorySensor` idem
   (ver `MEDICAO-E-DESENHO-ONDA2-2026-12-11.md` §7). Ou seja: mesmo
   com o projetor, nada chega ao cérebro do experimento sem ligar
   estas duas memórias — e ligá-las muda a interface do cérebro
   (expansão). É fiação do worktree de re-run, fora desta decisão.
   Ver §3.5.
10. **O modo `batch` ingere, mas o `off` não.** `collective_receive_mode
    == "off"` continua sem ingestão — por desenho (é o "desligado").

### 1.7 `_collective_chat_knowledge` e o seu (não-)consumidor

A lista `_collective_chat_knowledge` (`episode.py:753`) continua a
não ter consumidor comportamental: os únicos usos verificados são o
`append` na ingestão (`episode.py:3982`), o `append` no aceite de
oferta de mapa (`episode.py:3572`), a cópia em `reset()`
(`episode.py:4791`, `:4893`) e a propriedade de leitura
`collective_chat_knowledge` (`episode.py:3677`). Isto já não é o
buraco C-B3 — o efeito hoje vive noutro sítio (o registo de aceites,
§1.6.1, e a interpretação semântica). A lista é hoje um **registo de
auditoria em memória** do que foi recebido, não um canal de efeito.
O projetor não precisa de lhe dar um consumidor; precisa de não
duplicar o registo (ver §2.6: a dedup e o aceite continuam a ser por
`message_id`, e a lista continua a ser só registo).

### 1.8 A fila de publicação hoje — e o conflito C-2DB-2

`_pending_collective_publications` (`episode.py:4208–4343`) é uma fila
em memória com teto 32, dreno de 1 por `decide()` (o voto neural),
descarte do mais antigo da família de menor prioridade e expiração
por idade (256 ticks). Um `step()` pode enfileirar até 4 candidatos
(1 `transition-evidence` + até 3 `interaction-result`). É o conflito
C-2DB-2 com REGRAS §8.2 ("não há fila de mensagens"). A Onda 2
contabilizou e priorizou a fila; não a removeu. O desenho da §2.7
parte daqui: o projetor não cria uma segunda fila — usa esta, e a
proposta de conformidade é esvaziá-la por construção (ver §2.7).

### 1.9 O que chega e o que não chega ao chat hoje — resumo

**Chega hoje (publicação automática):** `interaction-result` só para
`item.collected`, `door.opened`, `entity.activated` (sempre com
`result: "success"`); `transition-evidence` por tick com nomes de L2
e `reward` do tick; `inactivity-warning`; `experience-note` de
descoberta de célula; ofertas de mapa validadas (canal separado,
`_pull_validated_map_offers`, só 2 fontes; B nunca ofertado).

**Não chega hoje (publicação automática):** `interaction-result` de
`entity.teleported` (só o nome nu em evidência), `trap.triggered`,
`door.unlocked`, `objective.completed`, `entity.died`,
`entity.defeated`, `objective.failed`, `objective.attempt_failed`,
`phase.failed`, `phase.won`, `goal.reached`, `zone.enter`,
`item.picked_up/dropped/pushed`, `collision.resolved` como desfecho.
**Não chega como falha nem como vitória:** nada — a morte só aparece
como `reward=-1` sem tipo (§1.5), e a vitória só na memória coletiva
(`phase-solution`, `episode.py:2246`), nunca no chat.

---

## 2. Desenho do projetor genérico de desfechos

### 2.1 Princípio e posição no fluxo

**Princípio:** um único ponto de projeção substitui os dois laços
inline do bloco de publicação (`episode.py:~2590–2720`, itens (a) e
(b) da §1.2). O projetor recebe os eventos do tick — os mesmos que o
runner já vê com `_evaluator_events()` — e devolve, por tick, no
máximo **um candidato de evidência** (a `transition-evidence` de
sempre) e **zero ou mais candidatos de desfecho** (mensagens
`interaction-result`, uma por desfecho projetável). Nada de novo é
lido do mundo: o projetor consome a mesma fonte que o bloco atual
já consome; muda o que se deriva dela.

**Posição:** dentro de `step()`, no mesmo lugar do bloco atual
(depois de `score_tracker.consume` e depois de todos os sistemas do
tick terem emitido os seus eventos — objetivos, cenário, física).
Isto importa para a §4.2: a projeção tem de correr **depois** da
atualização de objetivos e do cenário no tick, senão os eventos
terminais do tick não estão visíveis. O projetor não corre em
`decide()` nem em `_observe()`: projetar é publicar, e publicar
pertence ao fecho do passo.

**Assinatura (desenho, não código):**

```
project_outcomes(events, *, actor_id, tick, reward_delta, secret_cells)
  -> (evidence_candidate | None, [outcome_candidate, ...])
```

- `events`: os eventos do tick com autorização de avaliador
  (`_evaluator_events()` — a mesma chamada de hoje).
- `reward_delta`: o delta de score do tick, já calculado.
- `secret_cells`: `_secret_semantic_cells()` (`episode.py:1141`) —
  o portão semântico de segredo, passado como parâmetro para o
  projetor não precisar de conhecer o episódio.
- Cada candidato devolvido carrega: `message_type`, `payload`,
  `local_record` (registo próprio, 1×, como hoje) e `deferred`
  (como hoje). O resto do fluxo — portão, fila/staging, voto neural,
  despacho, contabilidade — é o existente (§2.7).

**O que o projetor NÃO faz:** não decide o que o recetor aprende
(isso é o aceite, §2.8, já existente); não toca na memória coletiva
validada nem nas ofertas de mapa; não toca em `report_discovery`;
não atribui pontos (a pontuação continua a ser do `ScoreTracker` e
dos claims de primeiro descobridor); não emite comandos, rotas,
direções ou vetores — só desfechos.

### 2.2 Componentes

| Componente | Responsabilidade | Estado hoje |
|---|---|---|
| **(A) Leitor de envelope** | Iterar `events` do tick; extrair `name`, `payload`, `actor_id`/`target_id`, `consequence`, `access_class`, `sequence`, `tick`. Reutiliza `WorldEvent` (`engine/events.py:198`) — o envelope já existe e já carrega tudo; nada de novo a inventar. | Existe (`_evaluator_events`, `episode.py:871`); o projetor só o consome |
| **(B) Derivador de desfecho** | Para cada evento projetável, derivar `result`/`outcome` a partir dos campos declarados do evento e do sinal do `reward_delta` (§2.3). Nunca por tabela nome→resultado. | Não existe — hoje o `result` é a constante `"success"` |
| **(C) Projetor de campos (allowlist)** | Construir o payload projetado só com campos declarados seguros (§2.4). Qualquer campo fora da allowlist é descartado e contado (§2.9). | Não existe — hoje o `interaction-result` copia o payload integral do evento em `consequence` (`episode.py:2691`) e confia só no sanitizador |
| **(D) Portão de exclusão por regra** | Aplicar as regras R1–R6 (§2.5) e devolver `None` para o evento excluído, com contabilização do motivo. | Não existe — hoje a exclusão é a lista fixa L1 |
| **(E) Registo de projeção (dedup de emissão)** | Registar `(episode_id, event sequence)` projetados, preservado no `reset()` e, quando ligado, no banco individual (§2.6). | Não existe — é o componente novo de estado do projetor |
| **(F) Staging único com política por família** | A fila/staging existente (`_pending_collective_publications`), reutilizada sem duplicar, com a política da §2.7. | Existe (C-B6); o projetor só a alimenta |
| **(G) Aceite por família (recetor)** | O existente (C-B3): `_apply_collective_interaction_effect` + interpretação semântica + overlay de evidência (§2.8). O projetor só tem de emitir payloads que (G) já entende. | Existe; o projetor é desenhado contra ele |

O projetor é (A)+(B)+(C)+(D)+(E). (F) e (G) são reutilização do
existente — o desenho não os recria.

### 2.3 Derivação do desfecho — do envelope, nunca de tabela de nomes

O `result` de um desfecho projetado deriva-se por precedência fixa,
sem consultar o nome do evento:

1. **Campo declarado de resultado, se presente.** Se o payload traz
   `result`, `outcome` ou `status` com valor nos conjuntos partilhados
   de sucesso/falha/parcial (§2.8), esse valor — normalizado por
   `_normalize_collective_outcome` — é o desfecho. (Hoje nenhum
   evento de cenário/objetivo declara esse campo; a regra existe
   para eventos futuros e para o envio manual, que já a usa.)
2. **Relação com o ator, para eventos de vida/morte.** `entity.died`
   com `entity_id == actor_id` é falha do ator; `entity.defeated`
   com `actor_entity_id == actor_id` é sucesso do ator. A mesma
   morte é falha para quem morre e sucesso para quem derrotou — o
   desfecho é relativo ao ator, não ao nome. É por isto que a
   derivação precisa do ator (o projetor só projeta eventos do
   próprio indivíduo, regra R4).
3. **Terminalidade estrutural.** `phase.won` e `goal.reached` são
   sucesso; `phase.failed` é falha; `objective.completed` é sucesso;
   `objective.failed` e `objective.attempt_failed` são falha. Aqui
   o desenho apoia-se na semântica estrutural do evento (é um
   terminal do grafo de objetivos), não numa tabela arbitrária — a
   distinção é fina e deve ficar registada: a lista de "eventos
   terminais" é fechada e pertence ao sistema de objetivos, não ao
   projetor. Se um novo sistema passar a emitir terminais, o
   projetor não os conhece até a regra 1 ou 4 os cobrir.
4. **Sinal do delta de score do tick.** Em último caso, o desfecho é
   o sinal de `reward_delta` (`positive`/`negative`/`neutral`) — a
   mesma regra que a `transition-evidence` já usa hoje
   (`episode.py:~2620`). É o fallback, não a fonte principal: um
   teleporte para um destino perigoso que mata no mesmo tick tem
   `reward` negativo, mas o desfecho do teleporte em si não é a
   morte — são dois desfechos (teleporte + morte), e a regra 2
   distingue-os. Sem esta precedência, o fallback colapsaria os
   dois.

**Casos de derivação (verificados contra os emissores):**

| Evento | Derivação | `result` projetado |
|---|---|---|
| `entity.teleported` | Regra 4 (o evento não declara resultado) + `dangerous` como campo, não como desfecho | `"success"` se `reward_delta >= 0`, `"failure"` se `< 0`? — **não.** Ver nota abaixo |
| `trap.triggered` | Regra 4 | idem |
| `door.unlocked` | Regra 4 | idem |
| `door.opened` / `item.collected` / `entity.activated` | Regra 4 (compatibilidade: hoje é sempre `"success"`) | `"success"` |
| `objective.completed` | Regra 3 | `"success"` |
| `objective.failed` / `objective.attempt_failed` | Regra 3 | `"failure"` |
| `phase.won` / `goal.reached` | Regra 3 | `"success"` |
| `phase.failed` | Regra 3 | `"failure"` |
| `entity.died` (`entity_id == actor`) | Regra 2 | `"failure"` (+ `cause` como campo) |
| `entity.defeated` (`actor_entity_id == actor`) | Regra 2 | `"success"` |

**Nota honesta sobre a regra 4:** o sinal do `reward_delta` do tick
é um sinal **do tick**, não do evento. Um tick com teleporte (+0 de
score, teleporte vale 0) e uma descoberta de célula (+1) tem
`reward_delta = +1` — atribuir `"success"` ao teleporte por causa
desse +1 é uma atribuição errada (o sucesso foi da descoberta, não
do teleporte). Hoje a `transition-evidence` comete exatamente esta
atribuição ao nível do tick, e é aceitável lá porque a evidência é
agregada por contexto, não por evento. Para o desfecho por evento,
o desenho precisa de uma regra mais fina — **BIFURCAÇÃO F1**:

- **F1-a (sinal do tick, como hoje):** simples, compatível com a
  evidência, mas atribui ao evento o sinal de coisas que aconteceram
  no mesmo tick. O desfecho de `entity.teleported` seria
  `"success"`/`"failure"` pelo `reward_delta` do tick.
- **F1-b (neutro salvo declaração):** eventos sem resultado declarado
  e sem terminalidade projetam `result: "neutral"` (ou o campo
  `outcome` ausente, com o recetor a normalizar para `"unknown"`),
  e o seu valor informativo viaja nos campos
  (`dangerous`, `damage`, `cause`) e na evidência agregada — não
  num veredito. O desfecho "isto correu bem/mal" fica reservado a
  quem o declara (objetivos, morte/derrota).
- **F1-c (delta por evento):** derivar o delta atribuível ao evento
  a partir do `ScoreTracker` por evento (o `consume` já vê os
  eventos; seria preciso expor o delta por evento). É o mais
  correto e o mais invasivo: toca no `ScoreTracker` e na contagem
  de pontos por evento.

Este documento não escolhe; regista que F1-a é o que o código já faz
ao nível do tick, F1-b é o mais conservador quanto a falsas
atribuições, e F1-c é o mais correto e o único que muda outro
componente. Os testes da §5.2 cobrem os três, para a decisão ser
tomada com evidência.

### 2.4 Famílias e formato do payload projetado

O projetor emite **dois** tipos de mensagem — os mesmos dois que
hoje existem no fio — a partir de **uma** passagem pelos eventos.
A unificação é no produtor, não necessariamente no formato do fio
(**BIFURCAÇÃO F2** — ver fim da secção).

**Família 1 — `interaction-result` (o desfecho).** Um candidato por
evento projetável (sujeito a coalescência, §2.7). Payload projetado:

```json
{
  "target_id": "<id opaco do alvo, ou do próprio ator>",
  "interaction": "<nome do evento, ex. entity.teleported>",
  "result": "<success|failure|partial|neutral|unknown — só literais dos conjuntos partilhados, §2.8>",
  "cause": "<enum opaco quando o evento o declara, ex. trap | dangerous_teleporter | agent_died>",
  "source_entity_id": "<só teleporte; id opaco>",
  "destination_entity_id": "<só teleporte; id opaco>",
  "dangerous": "<só teleporte; booleano>",
  "damage": "<só armadilha; escalar>",
  "health_remaining": "<só armadilha; escalar>",
  "key_id": "<só destrancar; id opaco>",
  "objective_id": "<só objetivos/fase; rótulo opaco — ver F3>",
  "evidence_scope": "observed-event"
}
```

Só os campos relevantes para aquele evento viajam; os restantes são
omitidos (não `null`). O campo `consequence` com o payload integral
do evento — que o publicador atual copia (`episode.py:2691`) — é
**eliminado**: é ele que hoje transportaria qualquer campo futuro
com coordenadas sem passar pela allowlist. A allowlist acima é a
fonte única de campos; qualquer campo novo de um evento futuro
precisa de ser adicionado explicitamente aqui (fail-closed, §2.5).

**Família 2 — `transition-evidence` (a evidência agregada).** Um
candidato por tick, como hoje: `{context_signature, reward,
consequences: [nomes de L2 presentes no tick], outcome pelo sinal do
reward, step, evidence_scope}`. O projetor mantém-na, com uma
decisão de coerência — **BIFURCAÇÃO F4** (ver §2.7): um evento
projetado como desfecho continua a aparecer como nome nu em
`consequences`, ou sai de lá (o desfecho substitui o nome)?

**Compatibilidade com o recetor:** o payload da família 1 é o que
`_apply_collective_interaction_effect` (`episode.py:3776`) e
`SemanticKnowledgeMemory.interpret` (`semantic_knowledge.py:86`) já
entendem: `interaction`, `target_id`, `result`/`outcome`, e os
campos de contexto/consequência que `interpret` já extrai
(`target_id`, `effect`/`consequence`, `damage`, `agent_died`,
`death`, `lesson`). Os campos novos (`source_entity_id`,
`destination_entity_id`, `dangerous`, `cause`, `key_id`,
`objective_id`) viajam como contexto — `interpret` já os preserva
em `context`/`consequences` quando presentes (ver
`semantic_knowledge.py:100–130`). Nenhuma mudança no interpretador
é precisa para o projetor funcionar; se `cause` ou `dangerous`
vierem a precisar de relação própria (`used_on` vs. uma relação de
risco), isso é extensão do interpretador, fora do projetor.

**BIFURCAÇÃO F2 (formato do fio):**

- **F2-a (manter os dois tipos):** o fio continua com
  `interaction-result` e `transition-evidence`; muda só o produtor.
  Compatibilidade total com histórico, testes e `collective_chat_history`.
- **F2-b (um só tipo `outcome`):** as duas famílias colapsam num
  tipo único com `kind: interaction|evidence`. Quebra compatibilidade
  com o histórico e com os testes de chat; exige migração do
  recetor. Não recomendado por este desenho sem uma razão adicional
  — registado só para a decisão ser explícita.

**BIFURCAÇÃO F3 (`objective_id` / `zone_id` no payload):**

- **F3-a (rótulo opaco viaja):** `objective_id` (ex.
  `"reach-point-b"`) viaja como rótulo. Argumento: a missão é dada
  ao indivíduo, logo os rótulos dos objetivos já são conhecidos de
  quem os recebe; sem o rótulo, uma falha não diz *de quê*.
- **F3-b (só o tipo de desfecho viaja):** o payload leva
  `interaction` + `result`, sem `objective_id`. Argumento: o rótulo
  pode revelar estrutura da fase (quantos objetivos, em que ordem)
  a quem ainda não os atingiu. `zone_id` de `goal.reached` nunca
  viaja em nenhuma variante (identifica a zona de B).
- Em ambas as variantes, **nenhuma coordenada, célula ou vetor**
  viaja — isso não é bifurcação, é regra (R1).

### 2.5 Regras de exclusão — por regra, não por nome

A exclusão é um predicado sobre o **evento + payload projetado**,
avaliado por esta ordem. Nenhuma regra menciona nomes de eventos,
exceto R3, que menciona a fonte estrutural (o sistema de objetivos)
— e mesmo aí a condição é estrutural, não nominal.

- **R1 — Segredo espacial: excluir (o evento inteiro) se o payload
  projetado codificar localização.** Concretamente: (i) qualquer
  campo da allowlist cujo valor seja uma célula semântica em
  `_secret_semantic_cells()` (`episode.py:1141`) — incluindo
  `source/destination` resolvidos para célula (o projetor NÃO
  resolve ids para células: os ids viajam opacos, e a resolução
  para célula é proibida no projetor); (ii) qualquer campo que o
  sanitizador removeria (coordenadas, vetores, pares x/y —
  `sanitize_for_agent`, `access_policy.py:869`, e `_SPATIAL_ID_KEYS`,
  `episode.py:~150`) — se a sanitização esvaziar o payload, o
  evento é excluído (o `_validate_message` já recusaria, mas o
  projetor exclui antes, com contagem, em vez de deixar rebentar
  a publicação). A exclusão é do evento inteiro, não do campo: um
  campo secreto não é redigido para deixar passar o resto — a
  redação deixaria um buraco que sinaliza a existência do segredo.
- **R2 — Bookkeeping: excluir eventos de contabilidade do próprio
  canal.** `collective_publication.*`, `collective_chat.*` e
  similares (a determinar por prefixo de sistema, não por nome:
  eventos emitidos pelo subsistema de publicação/chat sobre si
  próprio). Sem isto, o projetor publicaria a publicação — um
  ciclo. Os `inactivity-warning` e `experience-note` já têm canal
  próprio e não passam pelo projetor (não são eventos do mundo
  visíveis em `_evaluator_events()` como desfechos — são publicações
  diretas; o projetor não os duplica).
- **R3 — Classe de acesso NÃO é critério de exclusão (a tensão
  central).** O evento pode ser `MISSION_SECRET` ou `RESTRICTED` na
  origem e ainda assim ser projetável — **desde que** o payload
  projetado (após allowlist + R1 + sanitização) seja `PUBLIC` por
  conteúdo. Fundamento: a classe do evento governa quem pode ler o
  evento **integral** (só o avaliador, com capability); a mensagem
  de chat é um artefacto **derivado**, cuja classe é re-derivada do
  seu próprio conteúdo (e o canal recusa classes restritas —
  `_validate_access_class`, `world_knowledge.py:1134`). Concretamente:
  `objective.failed`/`completed`, `phase.won`/`failed`,
  `goal.reached` são `MISSION_SECRET` na origem e **projetáveis**
  como desfecho (só `interaction` + `result` + `cause`, sem
  coordenadas, sem `zone_id`); `entity.died`, `entity.teleported`,
  `trap.triggered`, `door.unlocked` são `RESTRICTED` e projetáveis
  nos mesmos termos. O que R3 exige em troca: (i) a re-derivação tem
  de ser explícita e documentada no código (não um `access_class`
  copiado do evento); (ii) o sanitizador continua a ser o segundo
  portão (defesa em profundidade — se a allowlist deixar passar um
  campo com coordenadas, o sanitizador remove-o e o
  `_validate_message` recusa o payload esvaziado); (iii) os testes
  de segredo da §5.6 têm de provar que nenhum payload projetado
  contém coordenadas ou células secretas, em todos os eventos da
  §1.5. **Isto é o ponto que mais precisa de confirmação explícita
  de Alexandre**: é uma re-derivação deliberada de conteúdo secreto
  em conteúdo público, e só é segura com a allowlist + R1 + os
  testes. A alternativa (excluir tudo o que for `MISSION_SECRET`)
  é exatamente o buraco C-B2 — registado aqui para a decisão ser
  consciente.
- **R4 — Só desfechos do próprio indivíduo.** O projetor só projeta
  eventos em que o ator (ou o sujeito, para mortes) é o próprio
  indivíduo (`actor_id`/`agent_id`/`entity_id == agent_id`,
  conforme o evento — a mesma regra de hoje,
  `episode.py:2665–2680`). Exceção estrutural: `phase.won` e
  `phase.failed` têm `agent_id` do próprio episódio por construção.
  Num mundo multi-indivíduo, cada indivíduo projeta só os seus
  desfechos; o desfecho de outro indivíduo chega-lhe pelo chat,
  nunca pela sua própria projeção. (Ressalva latente D10.3: as
  ações de cenário `OpenDoorAction`/`UnlockDoorAction` escolhem o
  primeiro indivíduo para a checagem de inventário — o ator
  registado pode não ser o portador da chave. O projetor herda
  essa atribuição; corrigi-la é outro item.)
- **R5 — Sem duplicação de canal validado.** Eventos cuja informação
  já flui por um canal validado próprio não são re-projetados como
  conteúdo espacial: `discovery.new`/`known` (memória coletiva +
  ofertas de mapa), `final-point-found` (semeadura de B, 2 fontes),
  `teleporter-link` (ligação validada). O projetor pode projetar o
  **desfecho** da ação que os gerou (ex.: o teleporte como uso), mas
  nunca a célula, a ligação ou o conteúdo da descoberta. Na prática:
  `discovery.*` não gera `interaction-result`; a sua presença em
  `consequences` da evidência mantém-se como hoje.
- **R6 — Fail-closed para formas desconhecidas.** Um evento com
  forma de payload desconhecida (campo novo, tipo novo, `payload`
  não-dict) não é projetado como desfecho até a allowlist o cobrir;
  cai no contador `projector_excluded_unknown_shape` (§2.9) e, se
  for um evento com consequência de score, continua a aparecer só
  como nome em `consequences` da evidência (o comportamento atual
  de L2 para nomes desconhecidos — que é não aparecer). A regra é
  por campo, não por evento, para a projeção parcial: um campo
  desconhecido é descartado e contado; o evento projeta-se com os
  campos conhecidos restantes — **salvo** se o campo descartado for
  o que determina o desfecho (ex.: um `result` com valor fora dos
  conjuntos), caso em que o evento inteiro é excluído (não se
  projeta um desfecho com veredito desconhecido).

### 2.6 Dedup — emissão e receção

**Emissão (novo, componente E).** O projetor regista cada evento
projetado pela chave `(episode_id, sequence)` — `sequence` é o
ordinal do evento no barramento (`WorldEvent.sequence`,
`events.py:198`, positivo e único por barramento) — num conjunto
em memória, preservado no `reset()` junto aos conjuntos que a C-B5
já preserva (`episode.py:4785–4909`: cursor, ids de dedup de
evidência, ids de chat, aceites) e, quando há `individual_memory`,
persistido como
`projected-outcome:{episode_id}:{sequence}` (mesmo padrão das
chaves `collective-interaction-acceptance:{message_id}` e
`transition-evidence:{context_signature}`). Sem este registo, um
`reset()` re-projetaria os mesmos eventos — e, embora a receção
deduplique por `message_id` (§2.6, receção), o histórico do chat
ficaria com mensagens duplicadas e as contagens `messages_sent`
infladas. **Ponto a verificar antes de implementar** (§7.1): o
`sequence` é único por barramento/mundo; confirmar que dois
episódios (ou um `reset()` com mundo novo) não reutilizam a mesma
sequência para eventos diferentes — se reutilizarem, a chave tem de
incluir `episode_id` **e** um identificador de mundo/geração, ou
ser um hash do conteúdo.

**Receção (existente, reutilizado).** O dedup por `message_id`
já existe para os dois tipos: tipos de chat via
`_collective_chat_message_ids` (`episode.py:3980`) e
`transition-evidence` via
`_collective_transition_evidence_message_ids` (`episode.py:4087`).
O aceite é idempotente (`accept_collective_interaction_message`
devolve `True` sem duplicar se o `message_id` já está em
`_collective_interaction_acceptance`, `episode.py:3746`). O
projetor não cria nenhum novo mecanismo de dedup no recetor; só
tem de emitir payloads cujo `message_id` (atribuído pelo
`publish_message`, `world_knowledge.py:1149`) seja a identidade
de dedup — o que já acontece por construção.

**Dupla contagem entre famílias (§2.7/F4).** Hoje um teleporte
conta uma vez como nome em `consequences` (evidência) e zero vezes
como desfecho. Com o projetor, o mesmo teleporte pode contar duas
vezes — uma em cada família — em dois sensores diferentes
(`SemanticMemorySensor` para a evidência,
`CollectiveSemanticSensor` para o desfecho). Isto é coerente se as
duas famílias forem lidas como **duas vistas** (o quê aconteceu no
contexto vs. qual foi o desfecho da ação); é dupla contagem se forem
lidas como duas evidências independentes do mesmo facto. O desenho
define: as duas vistas são intencionais e documentadas, e os testes
da §5.4 afirmam a contagem exata em cada sensor — ou, se a decisão
for F4-b (o desfecho substitui o nome em `consequences`), uma só
vista. Ver §2.7.

### 2.7 Fila única com política por família — e como respeita sem-poll/sem-fila

**O problema aparente.** REGRAS §8.2 diz: "Não há fila de mensagens".
A decisão 5 pede "uma única fila com política por família". As duas
frases só são compatíveis se distinguirem duas coisas diferentes —
e o desenho assenta nessa distinção, que precisa de ser confirmada
explicitamente:

| | A fila proibida (§8.2, conflito C-2DB-2) | O staging do projetor (este desenho) |
|---|---|---|
| **Tempo de vida** | Atravessa ticks: candidatos esperam vários `decide()` até serem drenados (dreno 1/`decide()`, expiração 256 ticks) | **Um só tick**: o candidato nasce em `step()` e resolve-se no `decide()` **do mesmo tick** (ou é despachado de imediato quando não há voto neural). Nada transita para o tick seguinte |
| **Leitura** | Dreno por polling: cada `decide()` vai buscar o próximo item | Não há leitura por polling: o candidato é entregue ao decisor no próprio tick, como parte do passo; o `decide()` não vai buscar nada — recebe |
| **Perda** | Silenciosa por teto/expiração (hoje contabilizada, mas perda na mesma) | **Decidida e contabilizada**: o que o voto neural não aprova no tick é `withheld` (contado, como hoje) e some — é uma decisão do indivíduo, não uma perda do sistema |
| **Tamanho** | Cresce com a densidade de eventos (até 4 por tick, teto 32) | Limitado por construção: no máximo 1 evidência + N desfechos do tick (N pequeno — os eventos projetáveis de um tick são raros; o teto de segurança é o mesmo 32, mas como limite de sanidade, não como backlog) |

**Consequência do desenho:** a "fila única" é, na implementação, a
mesma estrutura `_pending_collective_publications` — mas com a
invariante nova **"comprimento zero no fim do tick"**: tudo o que
entra em `step()` sai em `decide()` no mesmo tick (publicado ou
retido, ambos contados). A expiração por idade deixa de existir
(nada vive o suficiente para expirar); o descarte por teto deixa de
existir como caminho normal (só como guarda de sanidade, contado
por família). Se um dia for preciso reter candidatos entre ticks
(ex.: voto neural adiado), isso é uma fila no sentido de §8.2 e
exige decisão própria — não está neste desenho.

**Política por família (no staging único).** Reutiliza
`_COLLECTIVE_PUBLICATION_FAMILY_PRIORITY` (`episode.py:103–112`) e
estende-a com uma regra para os desfechos terminais —
**BIFURCAÇÃO F5**:

- **F5-a (terminais na mesma prioridade de `interaction-result`):**
  `phase.won`/`phase.failed` disputam com os outros desfechos por
  ordem de chegada/prioridade. Simples; um terminal pode ser retido
  pelo voto neural como qualquer outro desfecho.
- **F5-b (terminais com prioridade máxima):** o desfecho terminal
  de um episódio é despachado primeiro dentro do tick (é o único
  registo do desfecho da vida — perdê-lo é perder o episódio
  inteiro no chat). O voto neural continua a poder retê-lo, mas
  nunca por ficar atrás de outros candidatos.

**Coalescência de terminais (BIFURCAÇÃO F4, o outro lado).** No tick
da vitória disparam juntos `goal.reached`, `phase.won` e
`objective.completed` (o REACH) — três eventos, um facto. E no tick
da morte podem disparar `entity.died` + `objective.failed` +
`phase.failed`. O desenho oferece:

- **F4-a (um desfecho por evento):** projeta-se cada um; o recetor
  vê 3 mensagens de sucesso no mesmo tick (contam 3× no sensor —
  os testes da §5.4 têm de afirmar isto explicitamente, para não
  ser surpresa).
- **F4-b (coalescência por tick):** o projetor funde os desfechos do
  mesmo tick e do mesmo sinal numa só mensagem `interaction-result`
  (o terminal de maior precedência vence: `phase.*` > `goal.*` >
  `objective.*` > resto), com os restantes nomes preservados em
  `consequences` da evidência. É a opção que evita inflar o sensor
  com um facto triplicado.
- Em qualquer variante, a `transition-evidence` do tick continua a
  existir (é a vista agregada por contexto, não o desfecho).

**Entrega sem polling (lado recetor — reutiliza o desenho de
`MEDICAO-E-DESENHO-ONDA2-2026-12-11.md` §3, ainda não implementado).**
O projetor não muda *quando* os recetores leem; a conformidade
§8.2 do lado da leitura vem da entrega por sequência: o banco de
chat mantém um contador de sequência global em memória (por mapa);
o episódio compara o seu cursor com a sequência — checagem O(1) em
memória, sem `SELECT` — e só lê do SQLite (`read_collective_messages`,
`after_message_id=cursor`, já incremental) quando a sequência
avançou. O mesmo para as ofertas validadas (só quando o
`knowledge_version` muda). A escrita do aceite vai direta ao DB
individual. O projetor é compatível com isto por construção: publica
no fim do tick (orientado a evento) e não depende de nenhuma
leitura por tick. A medição obrigatória é a da §5.7 (SELECTs por
tick/vivo → 0 sem novidade).

### 2.8 Aceite por família (recetor) — o que já existe e o que o projetor exige

O recetor **não muda** com o projetor, exceto nos dois pontos abaixo.
É por isto que o lado recetor da Onda 2 foi o pré-requisito certo:

| Família | Aceite hoje | Efeito no cérebro hoje | O que o projetor exige |
|---|---|---|---|
| `interaction-result` (incl. os novos desfechos) | `accept_collective_interaction_message` → registo + `_apply_collective_interaction_effect` (roteia por `message_type`, deriva `outcome` de `result`/`outcome`) → `_interpret_collective_semantic_message` → `SemanticKnowledgeMemory.interpret` | `CollectiveSemanticSensor` (4 features: presença, % sucessos, % falhas, confiança) | Emitir só literais dos conjuntos partilhados em `result` (ver abaixo); nunca `result` fora dos conjuntos |
| `transition-evidence` | Dedup por `message_id` → agregação em `_collective_context_evidence` → overlay em `semantic_memory` + registo no banco individual | `SemanticMemorySensor` (3 features) | Nada de novo — o formato não muda |
| `experience-note` / `object-property` / `npc-dialogue` | Aceite genérico (mesmo caminho) | Mesmo sensor semântico | Nada — o projetor não os emite |
| `inactivity-warning` / `repeated-cell-warning` | Guardados no banco individual (C-B8(ii)) | Nenhum (só registo) | Nada — o projetor não os emite |

**Ponto de atenção 1 — os literais de sucesso/falha estão triplicados.**
Os conjuntos de literais existem em três sítios: `_COLLECTIVE_SUCCESS_OUTCOMES`
/`_COLLECTIVE_FAILURE_OUTCOMES`/`_COLLECTIVE_PARTIAL_OUTCOMES`
(`episode.py:464–473`, usados pela normalização); os literais SQL em
`SemanticKnowledgeMemory.features()` (`semantic_knowledge.py:268–293`,
`'success','successful','opened','destroyed','killed','true'` e
`'failure','failed','no_effect','false'`); e os ramos de
`interpret()` (`semantic_knowledge.py:86–200`, que aceitam
`"success"`, `"successful"`, `"destroyed"` para a generalização de
material). Se o projetor emitir um `result` que a normalização
aceita mas o SQL de `features()` não conta (ex.: um literal novo),
o desfecho é aceite, interpretado e **invisível no sensor** — o
mesmo padrão de falha silenciosa da C-B3, noutro sítio. O desenho
exige: **uma única fonte de verdade para os literais** (um módulo
partilhado, importado pelos três sítios), como pré-requisito da
implementação — ver §6.2 (é implementável sem a decisão 5, como
refatoração sem mudança de comportamento).

**Ponto de atenção 2 — `unknown` não conta.** `_normalize_collective_outcome`
devolve `"unknown"` (ou o texto original) para valores fora dos
conjuntos. `features()` conta só os literais listados: um desfecho
`"unknown"` soma ao total mas nem a sucessos nem a falhas. O
projetor nunca deve emitir `"unknown"` como `result` — se não souber
o desfecho, emite `"neutral"` (F1-b) ou exclui o evento (R6).

### 2.9 Contabilização / observabilidade

O projetor acrescenta contadores (mesmo padrão dos contadores
C-B6/C-B8, acumulados e expostos no relatório de publicação):

- `projected_by_family`: desfechos projetados por família/tipo.
- `projector_excluded_by_rule`: exclusões por regra (R1–R6),
  discriminadas por motivo — para a exclusão por segredo ser
  auditável sem revelar o segredo (conta-se o motivo, nunca o
  conteúdo).
- `projector_fields_dropped`: campos descartados pela allowlist
  (R6), por nome de campo.
- `projector_dedup_hits`: eventos re-encontrados já projetados
  (emissão duplicada evitada).
- `projector_terminal_coalesced`: desfechos fundidos (se F4-b).
- Os contadores existentes (`published`, `withheld`,
  `discarded_by_type`, `transition_evidence_invalid`) continuam e
  passam a cobrir os novos desfechos sem mudança.

### 2.10 Bifurcações abertas do desenho (resumo neutro)

| # | Bifurcação | Opções | Onde decidir |
|---|---|---|---|
| F1 | Derivação do desfecho de eventos sem resultado declarado | a: sinal do tick; b: neutro; c: delta por evento (toca `ScoreTracker`) | Decisão 5 (desenho) |
| F2 | Formato do fio | a: manter `interaction-result` + `transition-evidence`; b: tipo único `outcome` | Decisão 5 (desenho) |
| F3 | `objective_id` no payload | a: rótulo opaco viaja; b: só tipo de desfecho | Decisão 5 (segredo) |
| F4 | Coalescência de terminais no mesmo tick | a: um desfecho por evento; b: fundir (terminal vence) | Decisão 5 (desenho) |
| F5 | Prioridade do desfecho terminal no staging | a: mesma de `interaction-result`; b: máxima | Decisão 5 (desenho) |
| F6 | L4 (`learning_effects`) | a: fora do projetor (dívida registada); b: derivar L4 do mesmo projetor | Decisão 5 ou Fase 3 (H-G5) — L4 alimenta formação de habilidade; mudar o seu conteúdo muda H-G5 |

---

## 3. O que o desenho NÃO resolve

1. **C-B11 (semântica de recém-nascido).** O projetor não decide se
   um recém-nascido relê o histórico (cursor 0, caminho
   factory/coordenador) ou só o futuro (`latest_message_id`,
   `wire_chat` em `service/live_run.py:60–78`). Interage com o
   projetor: com cursor 0, o recém-nascido recebe todos os desfechos
   projetados como história (o "chat como herança"); com
   `latest_message_id`, recebe zero. É a decisão 8 — separada.
2. **A fiação do runner 12×12.** Sem `semantic_knowledge_memory` +
   `CollectiveSemanticSensor` e sem `semantic_memory` +
   `SemanticMemorySensor` ligados no runner, o projetor publica
   mensagens que nenhum cérebro do experimento lê (ver §1.6.9).
   Ligá-las muda a interface do cérebro e é fiação do worktree de
   re-run.
3. **D3 (rota do portador da chave até à porta).** O projetor
   partilha o desfecho "porta destrancada/aberta", não a localização
   da porta (que continua proibida por D3/REGRAS §10.2). Um indivíduo
   que saiba que *alguém* abriu uma porta continua sem saber *onde*
   ela está.
4. **H-G5 (habilidade validada quase nunca se forma).** O projetor
   não afrouxa a identidade de contexto nem torna as habilidades
   herdadas visíveis à seleção. É a decisão 6 / Fase 3.
5. **D4/D9 (vida curta, pressão).** Partilhar desfechos não alonga a
   vida nem muda `valid_exploration`. A L3 continua com 3 nomes.
6. **H-G1/H-G2 (quadro errado; forma secreta por granularidade).**
   O projetor não toca no aceite de mapa nem na herança de visitas.
   (Nota: o projetor não agrava H-G2 — não projeta células.)
7. **G3 (sucesso sem reposição no temporal).** Projetar a vitória no
   chat não repõe o vencedor nem completa a coorte. É a decisão 1.
8. **L4 (`learning_effects`).** Ver F6: o projetor deixa L4 como
   está; a divergência entre as listas persiste nesse quarto
   exemplar até decisão própria.
9. **TTL/arquivamento, multi-indivíduo (D10.3), `produced_information`.**
   Fora do âmbito; ver §1.4 e §2.5/R4.
10. **O conflito C-2DB-1 (polling de leitura) só se resolve com a
    entrega por sequência (§2.7), que é um componente separado do
    projetor** — implementável sem a decisão 5 (ver §6.1), mas não
    incluído nela.

---

## 4. Riscos

### 4.1 Duplicação

- **Re-projeção após `reset()`.** Sem o registo (E) preservado no
  `reset()`, os eventos do episódio anterior seriam re-projetados
  (o cursor do chat é preservado, mas a projeção é do lado emissor
  e o `reset()` cria um episódio novo). Mitigação: componente (E)
  + teste §5.5. Residual: se o registo (E) viver só em memória e
  o processo morrer entre a projeção e a persistência, a
  re-projeção acontece na retoma — o dedup por `message_id` no
  recetor impede o duplo efeito, mas não a mensagem duplicada no
  histórico. Aceitar e documentar, ou persistir (E) no banco
  individual a cada projeção (custo: 1 escrita por desfecho).
- **Dupla contagem entre famílias.** Ver §2.6/F4: o mesmo facto em
  dois sensores. Mitigação: F4-b ou testes que fixam a contagem
  exata (F4-a). O risco se concretiza silenciosamente se os testes
  afirmarem só "chegou ao cérebro" sem afirmar os valores dos
  sensores.
- **Duplicação com o envio manual.** `send_collective_chat` aceita
  `interaction-result` manual com o mesmo conteúdo que o projetor
  emitiria. Um operador (ou teste) que envie manualmente o que o
  projetor já projeta cria duplicados que o dedup por `message_id`
  **não** apanha (são `message_id`s diferentes). Mitigação:
  documentar que o manual é para factos sem produtor automático;
  os testes da §5.2 usam o caminho automático, não o manual, para
  os desfechos cobertos.
- **Triplicação do terminal.** Ver F4: `goal.reached` + `phase.won`
  + `objective.completed` no mesmo tick. Sem coalescência, o sensor
  de sucessos soma +3 por uma vitória. Mitigação: F4-b, ou aceitar
  F4-a com testes que fixam o +3.

### 4.2 Perda em mudança de estado

- **O evento terminal do último tick.** A vitória/morte acontece no
  fim do passo; o bloco de publicação corre dentro de `step()`,
  depois dos sistemas — mas a morte detetada em
  `finalize_pending_death` (chamada pelo chamador **depois** de
  `step()`, ver `objectives.py:208–240`) emite `phase.failed`
  depois de o projetor já ter corrido. Se o projetor só corre em
  `step()`, esse `phase.failed` nunca é projetado. Mitigação
  possível (a validar na implementação): um segundo ponto de
  projeção no fecho do episódio (`close()`/finalização), com o
  dedup (E) a impedir a dupla projeção dos eventos que o `step()`
  já projetou. **Verificação prévia exigida** (§7.2): mapear, por
  leitura, todos os emissores de eventos terminais e em que ponto
  do ciclo cada um dispara, antes de fixar os pontos de projeção.
- **Morte por piso de score (sem `entity.died`).** 508/510 mortes do
  experimento parado foram por piso (`score_floor`), sem evento
  `entity.died` — a morte por piso é uma decisão de lifecycle, não
  um evento do mundo. O projetor, que lê eventos do mundo, não a
  vê. Se "toda a morte deve chegar ao chat como falha", é preciso
  um produtor de desfecho no lifecycle (ou aceitar que mortes por
  piso chegam só como `transition-evidence` com `reward` negativo
  e sem tipo). Registado como lacuna de cobertura, não como defeito
  do desenho: o projetor projeta eventos; mortes sem evento precisam
  de outro produtor.
- **Descarte no `reset()` do staging.** Se algum candidato ficar no
  staging no `reset()` (não devia, pela invariante de fim de tick
  da §2.7 — mas o `reset()` pode ser chamado a meio de um tick em
  testes/serviço), é descartado. Mitigação: a contabilidade de
  `reset_discarded` por família (C-B6) já existe e passa a cobrir
  os desfechos; o teste §5.5 afirma-a.
- **`queue_message` diferido e fim de rodada.** `publish_collective_message`
  com `deferred=True` dentro de uma rodada devolve 0 e só grava ao
  sair da rodada (`world_knowledge.py:1182–1210`); uma mensagem
  enfileirada na última rodada pode nunca ser descarregada (já
  registado na auditoria, "Correto"). O projetor deve usar
  `deferred=False` para desfechos terminais (a vitória não pode
  esperar pela próxima rodada, que pode nunca existir) — ou
  aceitar a perda. Registado como regra de implementação: desfechos
  terminais sempre com despacho imediato.

### 4.3 Emissão vs. recebimento efetivo

Publicar não é receber. A cadeia completa é: projeção → staging →
voto neural → despacho → SQLite do chat → ingestão do recetor
(polling 1×/tick hoje; sequência quando implementado) → dedup →
aceite → interpretação → sensor → cérebro. O projetor só cobre os
três primeiros elos. Os elos seguintes têm os seus próprios modos
de falha, todos fora do projetor: recetor com
`collective_receive_mode == "off"`; recetor sem
`world_knowledge_memory`; recetor sem `semantic_knowledge_memory`
(o aceite regista-se mas o sensor não tem o que ler — §1.6.9);
`message_id` fora do alcance do cursor (C-B11); TTL/expiração do
chat. **Consequência para os testes:** nenhum teste do projetor
pode afirmar "o cérebro aprendeu" a partir só da publicação — os
testes da §5 afirmam cada elo separadamente e o caminho completo
ponta a ponta, com a fiação explícita no teste.

### 4.4 Segredo de B

- **A tensão R3 é o risco principal.** Ver §2.5/R3: o projetor
  re-deriva conteúdo `PUBLIC` a partir de eventos `MISSION_SECRET`
  / `RESTRICTED`. A segurança assenta em três camadas — allowlist
  de campos, R1 (nenhuma célula/coordenada/vetor) e sanitização
  (`sanitize_for_agent` + `_validate_message` + `_validate_access_class`).
  Se uma camada falhar (ex.: um campo novo com coordenadas entra na
  allowlist por engano), as outras duas têm de a apanhar. Os testes
  da §5.6 existem para provar isto por evento, não por argumento.
- **Correlação por `target_id`/`objective_id`.** Uma rajada de
  `interaction-result` com o mesmo `target_id` (ex.: a mesma porta)
  permite inferir que *aquela* porta é relevante — mas a porta já é
  partilhada como desfecho (`door.opened`) hoje, e a sua localização
  continua proibida (D3). O risco novo é menor: a correlação
  `entity.died, cause=trap, trap_id=X` + a localização validada da
  armadilha X (as armadilhas JÁ são partilhadas como descobertas
  validadas) identifica *qual* armadilha matou — isto é aprendizagem
  pretendida sobre armadilhas, não vazamento de B. O único vetor de
  correlação que toca B: `objective.failed` com
  `objective_id="reach-point-b"` repetido por muitos indivíduos
  sinaliza que o objetivo final está a falhar — sem revelar onde
  está. Sem localização, não há rota até B. Registado como
  aceitável, a confirmar nos testes de segredo.
- **O facto da vitória.** Projetar `phase.won` revela que alguém
  venceu (e quando). Após a validação por 2 fontes, B passa a ser
  conhecimento da população por semeadura (REGRAS §4) — a vitória
  projetada não revela B antes disso; revela-o *depois* de já ser
  conhecido por via validada. A ordem importa: a projeção da vitória
  nunca pode semear B nem transportar a célula; só o facto.
- **Eventos futuros.** O risco maior é prospectivo: um evento novo
  com payload com coordenadas, projetado por engano porque o
  projetor é "genérico". A mitigação é R6 (fail-closed) + o teste
  `test_automatic_publication_never_emits_dead_types` (padrão
  existente, `CORRECAO-ONDA2-CB6-CB10` §2) estendido: nenhum caminho
  automático emite payload com coordenadas — provado
  comportamentalmente, não por grep.

### 4.5 Outros riscos

- **Regressão de desempenho.** O projetor corre por tick e itera os
  eventos do tick; o custo é O(eventos do tick), igual ao bloco
  atual — mas a allowlist + R1 + registo (E) acrescentam trabalho
  por evento. A medição da §5.7 (roteiro
  `scripts/bench_chat_ingest_2dbx.py`) tem de ser repetida
  antes/depois.
- **Mudança de semântica do `interaction-result`.** Hoje
  `interaction-result` significa "interação com sucesso". Com o
  projetor passa a significar "desfecho de interação, com sucesso
  ou falha". Leitores antigos (testes, `collective_chat_history`,
  auditoria) que assumem `result == "success"` têm de ser revistos
  — listar os usos de `interaction-result` no repo faz parte da
  implementação.
- **Acoplamento ao `ScoreTracker` (só F1-c).** Se a decisão for
  F1-c, o projetor passa a depender do delta por evento — um
  componente que hoje não existe. É o único fork que muda outro
  componente.

---

## 5. Testes do caminho completo — desenhados (NÃO implementados)

Exigência da auditoria (§4, "Arquitetura genérica proposta", e §8,
ordem 4): os testes do caminho completo existem **antes** da
implementação, porque foi a ausência deles que deixou a C-B3 passar
despercebida. Os testes abaixo são o desenho; nenhum foi escrito
nesta etapa. Harness a reutilizar: os helpers de
`tests/test_chat_vivos_c_b3_c_b4_c_b5.py` (`_episode`,
`_accepted`, `WorldKnowledgeMemory` + `SemanticKnowledgeMemory` em
`tmp_path`) e o roteiro `scripts/bench_chat_ingest_2dbx.py`.
Convenção: cada teste usa episódios reais (não mocks do projetor),
com a fiação recetora ligada explicitamente no teste
(`semantic_knowledge_memory` + `semantic_memory`), e afirma valores
dos sensores, não só presença de mensagens.

### 5.1 Grupo (a) — o projetor projeta cada desfecho (unidade por evento)

Para cada evento, emitir o evento real no mundo do emissor, correr
`step()`, e afirmar a mensagem projetada no chat (lida via
`read_collective_messages` ou `collective_chat_history` do recetor)
com o payload exato:

| # | Cenário | Afirma |
|---|---|---|
| a1 | `entity.teleported` real (pad → pad, `dangerous=False`) | 1 `interaction-result`, `interaction == "entity.teleported"`, `result` conforme F1 (ver §5.2), `source_entity_id`/`destination_entity_id` presentes, `dangerous == False`; nada de coordenadas no payload |
| a2 | `entity.teleported` para destino perigoso (`dangerous=True`) + morte no mesmo tick | 2 desfechos: teleporte e `entity.died` (`cause == "dangerous_teleporter"`); o desfecho do teleporte ≠ o da morte (regras 2 vs. 4) |
| a3 | `trap.triggered` real (com dano) | `interaction == "trap.triggered"`, `damage` e `health_remaining` presentes como escalares; `result` conforme F1 |
| a4 | `door.unlocked` real (chave possuída) | `interaction == "door.unlocked"`, `key_id` presente; `target_id` é a porta |
| a5 | `entity.defeated` real (ator = emissor) | `result == "success"` |
| a6 | `entity.died` do próprio emissor (`cause == "trap"`) | `result == "failure"`, `cause == "trap"` |
| a7 | `objective.completed` real (COLLECT da chave) | `result == "success"`; `objective_id` presente só se F3-a |
| a8 | `objective.failed` real | `result == "failure"` |
| a9 | `objective.attempt_failed` real (com `shared_objective_board`) | `result == "failure"` |
| a10 | `phase.won` real (fase completa) | `result == "success"`; sem `zone_id` no payload em nenhuma variante |
| a11 | `phase.failed` real (via `_fail`, `cause == "agent_died"`) | `result == "failure"`, `cause == "agent_died"` |
| a12 | `goal.reached` real | `result == "success"`; sem `zone_id`, sem célula |

### 5.2 Grupo (b) — derivação do desfecho (a bifurcação F1)

| # | Cenário | Afirma |
|---|---|---|
| b1 | Teleporte num tick com `reward_delta == 0` | F1-a: `result` pelo sinal (neutral); F1-b: `"neutral"`; F1-c: delta atribuível 0 → `"neutral"`. O teste é escrito nas três variantes como parametrizado, e a variante escolhida fica — as outras duas são apagadas na implementação |
| b2 | Teleporte no mesmo tick que uma descoberta de célula (+1) | F1-a atribui `"success"` ao teleporte (falsa atribuição — o teste documenta-a); F1-b mantém `"neutral"`; F1-c atribui pelo delta do evento |
| b3 | Armadilha no mesmo tick que `item.collected` (+2) | Idem b2, no sentido oposto (a armadilha não herda o sucesso da coleta) |
| b4 | Morte por teleporte perigoso no mesmo tick | O desfecho do teleporte e o da morte são distintos (a2 alargado): afirmar os dois `result`s separadamente |

### 5.3 Grupo (c) — exclusão por regra

| # | Cenário | Afirma |
|---|---|---|
| c1 | Evento com coordenada no payload (evento sintético com `cell`/`position`/`x`+`y`) | Nada projetado; contador `projector_excluded_by_rule[R1]` incrementado; nada no chat |
| c2 | Evento `MISSION_SECRET` com localização (ex.: `goal.reached` com `zone_id` que resolve para a célula de B) | Projetado SÓ sem o identificador de zona (R1+R3); o payload final não contém a célula nem o `zone_id` |
| c3 | Evento de bookkeeping (`collective_publication.published`) | Nada projetado; contador R2 incrementado |
| c4 | Evento de outro indivíduo (`actor_id != agent_id`) | Nada projetado pelo emissor (R4); o evento só chega ao outro via chat se o próprio ator o projetar |
| c5 | `discovery.new` | Nenhum `interaction-result` (R5); continua em `consequences` da evidência como hoje |
| c6 | Evento com campo desconhecido (`payload` com chave nova) | Campo descartado e contado (`projector_fields_dropped`); evento projetado com os restantes (R6); se o campo desconhecido for o `result`, evento excluído |
| c7 | `final-point-found` / B | Nunca projeta célula de B (afirmar por inspeção do payload + `_secret_semantic_cells()`); a descoberta continua pelo canal validado |

### 5.4 Grupo (d) — caminho completo evento → publicação → distribuição → recebimento com efeito

Cada teste usa emissor + recetor reais, com as duas memórias
semânticas ligadas, e afirma o sensor do recetor:

| # | Cenário | Afirma |
|---|---|---|
| d1 | Teleporte real → `step()` do emissor → `observe()` do recetor | Recetor: 1 aceite registado (`collective_interaction_acceptances`), `interaction == "entity.teleported"`; `CollectiveSemanticSensor` com presença > 0; `semantic_knowledge_memory` com a relação interpretada |
| d2 | Falha real (`entity.died` + `objective.failed`) → caminho completo | Recetor: aceites com `outcome == "failure"`; `features()[2]` (proporção de falhas) == 1.0; nada escrito no mapa do recetor (o guarda da C-B3, alargado a falhas) |
| d3 | Vitória real (`phase.won`) → caminho completo | Recetor: aceite com `outcome == "success"`; `features()[1]` == 1.0; sem célula de B no mapa nem na memória do recetor |
| d4 | Teleporte + armadilha + destrancar no mesmo tick (densidade) | Todas as mensagens chegam; a ordem de despacho respeita a prioridade por família (§2.7); `transition-evidence` do tick existe e é uma só |
| d5 | Coalescência terminal (F4) | F4-a: 3 aceites de sucesso no tick da vitória; F4-b: 1 aceite (o terminal) + os restantes nomes em `consequences`. Parametrizado como b1 |
| d6 | Recebimento sem `individual_memory` no recetor | O efeito no cérebro existe na mesma (o aceite em memória + interpretação); só o registo persistido falta (mesmo padrão dos testes (e) da C-B3) |
| d7 | Recetor com `collective_receive_mode == "off"` | Nada ingerido, nada aceite (o projetor publica; o recetor desligado não recebe — emissão ≠ recebimento, §4.3) |

### 5.5 Grupo (e) — dedup e mudança de estado

| # | Cenário | Afirma |
|---|---|---|
| e1 | Mesmo evento projetado, `reset()`, re-`step()` no mesmo episódio | 1 só mensagem no chat (registo (E) preservado no `reset()`); `projector_dedup_hits >= 1` |
| e2 | Mesma mensagem entregue 2× ao recetor (re-ingestão forçada) | 1 aceite; agregados de evidência estáveis (`reward_sum`/`count` inalterados — o padrão da C-B5) |
| e3 | Morte no último tick (piso de score) | A `transition-evidence` do tick final existe; `entity.died` sem evento não gera `interaction-result` (lacuna documentada, §4.2) |
| e4 | `phase.failed` emitido em `finalize_pending_death` (depois de `step()`) | Projetado no fecho do episódio (se o segundo ponto de projeção existir) ou registado como perda conhecida (se não existir) — o teste fixa o comportamento decidido, não o assume |
| e5 | Vitória no último tick | O `interaction-result` de `phase.won` existe no chat **depois** do episódio terminar (despacho imediato, não diferido — §4.2) |
| e6 | `reset()` com staging não vazio (forçado em teste) | Descarte contabilizado por família em `reset_discarded` |
| e7 | Substituto temporal herda o registo (E) | O substituto não re-projeta os eventos já projetados pela linhagem |

### 5.6 Grupo (f) — segredo

| # | Cenário | Afirma |
|---|---|---|
| f1 | Todos os eventos da §1.5 projetados num episódio 12×12 scriptado (seed 7) | Nenhum payload projetado contém coordenadas, células, vetores ou valores em `_secret_semantic_cells()` — verificado por re-sanitização + inspeção de chaves (`_SPATIAL_ID_KEYS`) |
| f2 | Vitória projetada | O mapa e a memória do recetor não contêm a célula de B (o facto viajou, a localização não) |
| f3 | Rajada de mortes por armadilha com o mesmo `trap_id` | O recetor sabe *que* a armadilha mata (aprendizagem pretendida), mas nada no payload identifica a célula da armadilha |
| f4 | Evento futuro com coordenada (regressão) | O teste `test_automatic_publication_never_emits_dead_types` (padrão C-B9) estendido a coordenadas: nenhum caminho automático emite payload com coordenadas — provado comportamentalmente |

### 5.7 Grupo (g) — sem-poll/sem-fila (medição)

| # | Cenário | Afirma |
|---|---|---|
| g1 | Roteiro `scripts/bench_chat_ingest_2dbx.py` (100–200 ticks × 5–10 vivos, 20 mensagens) repetido antes/depois | SELECTs ao banco geral por tick/vivo: 0 sem novidade; 1 leitura só quando a sequência avança; tempo por tick/vivo sem regressão fora do ruído (±6%, cf. `MEDICAO-E-DESENHO-ONDA2` §2.2) |
| g2 | Staging no fim do tick | Comprimento 0 após cada `decide()` (invariante da §2.7), em ticks densos (4 candidatos) e esparsos |
| g3 | Tick denso com 4 candidatos | Ordem de despacho = prioridade por família; descarte (se houver) contabilizado por família; nenhum candidato transita para o tick seguinte |

### 5.8 Testes existentes a atualizar quando o projetor chegar

- `test_automatic_publication_of_failures_awaits_decision_5`
  (`tests/test_chat_vivos_c_b3_c_b4_c_b5.py:273`) — **deve ser
  atualizado**: hoje afirma o buraco (nenhum `interaction-result`
  de `entity.died`/`objective.failed`); com o projetor passa a
  afirmar a projeção (é o teste-guarda que marca a chegada da
  decisão 5).
- `test_interaction_result_from_real_event_reaches_receiver_with_effect`
  (`:171`) — alargar aos 3 novos eventos (teleporte, armadilha,
  destrancar) como parametrização.
- `test_each_published_interaction_result_has_effect` (`:150`) —
  alargar a falhas e vitórias (o teste `:238` já cobre a receção;
  falta a emissão automática).
- Nenhum outro teste precisa de mudar: o formato do fio não muda
  (F2-a) e o recetor não muda (§2.8).

---

## 6. O que é implementável sem a decisão 5 (se houver algo)

Há pouco — e é preciso dizê-lo. O projetor **é** a decisão 5; a
maior parte dele não existe sem ela. O que é separável:

### 6.1 Entrega por sequência (sem polling) — implementável sem a decisão 5

O desenho de `MEDICAO-E-DESENHO-ONDA2-2026-12-11.md` §3 (contador
de sequência global em memória por mapa; o episódio compara o cursor
O(1) e só faz `SELECT` quando a sequência avança; o mesmo para as
ofertas validadas via `knowledge_version`) muda **quando** se lê,
não **o que** se publica. É independente do projetor, mede-se com o
roteiro da §5.7, e resolve o conflito C-2DB-1 sem tocar em nenhuma
lista fixa. É o item separável de maior valor — e o único que reduz
o custo por tick antes de qualquer decisão sobre conteúdo.

### 6.2 Unificação dos literais de sucesso/falha — implementável sem a decisão 5

Uma única fonte de verdade para os conjuntos de literais, importada
por `episode.py:464–473` (normalização), `semantic_knowledge.py:268–293`
(`features()`) e `semantic_knowledge.py:86–200` (`interpret()`).
Refatoração pura, sem mudança de comportamento, com os testes
existentes a provarem a equivalência. É pré-requisito do projetor
(§2.8, ponto 1), mas não depende dele — e elimina já hoje o risco de
um desfecho aceite e invisível no sensor.

### 6.3 Auditoria de cobertura terminal — implementável sem a decisão 5

Medição, não mudança: mapear por leitura todos os emissores de
eventos terminais (`phase.won`/`failed`, `goal.reached`,
`entity.died`, morte por piso) e em que ponto do ciclo cada um
dispara, e verificar se o bloco de publicação atual os veria no
tick em que disparam. O resultado diz se o projetor precisa do
segundo ponto de projeção no fecho do episódio (§4.2) — e é
informação necessária seja qual for a decisão.

### 6.4 O que NÃO é implementável sem a decisão 5

- Ampliar L1 com qualquer nome (é exatamente o que a decisão 5
  proíbe fazer por lista fixa — a guarda do teste `:273` existe
  para isto).
- A allowlist de campos (C), as regras R1–R6, o registo de projeção
  (E) e a invariante de fim de tick do staging — são o projetor.
- Tocar em L3 (`produced_information`) ou L4 (`learning_effects`) —
  isso é decisão 7 / Fase 3 (H-G5/D9), não decisão 5.

---

## 7. Verificações pendentes antes de implementar (para a onda de implementação)

1. **Unicidade de `WorldEvent.sequence`.** Confirmar o âmbito de
   unicidade (por barramento? por mundo? reutilizado após
   `reset()`?) para fixar a chave do registo (E) — ver §2.6.
2. **Mapa dos emissores terminais.** Ver §6.3 — fixa os pontos de
   projeção (só `step()`, ou `step()` + fecho do episódio).
3. **Usos de `interaction-result` no repo.** Listar todos os
   leitores que assumem `result == "success"` (testes, relatórios,
   `collective_chat_history`) — ver §4.5.
4. **Confirmação da re-derivação R3 com Alexandre.** A projeção de
   conteúdo derivado de eventos `MISSION_SECRET` é o ponto de maior
   sensibilidade de segredo deste desenho; a implementação não deve
   começar sem a confirmação explícita de que a re-derivação por
   allowlist + sanitização é o comportamento pretendido (e sem a
   escolha F3 sobre `objective_id`).
5. **Decisão sobre F1–F6.** As seis bifurcações da §2.10 precisam de
   escolha (ou de escolha explícita de "manter o comportamento atual
   onde houver") antes da implementação — os testes da §5.2/§5.4
   estão parametrizados para as receber.
6. **Fiação do runner.** Confirmar onde e quando se ligam
   `semantic_knowledge_memory` e `semantic_memory` no runner do
   re-run (worktree de re-run), porque sem isso o projetor não tem
   efeito observável no experimento — e a ligação muda a interface
   do cérebro.
