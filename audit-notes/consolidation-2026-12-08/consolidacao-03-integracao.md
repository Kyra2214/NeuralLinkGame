# Auditoria de integração — Etapa 3 (consolidação 03)

**Data:** 2026-12-08
**Branch consolidada:** `fix/musa-comparative-findings-2026-12-08`, HEAD `1c6888b0`
**Base Manus:** `fix/key-door-chat-stall-audit-2026-12-07`, HEAD `004c4e9a` (80 commits)
**Branch -v2 da Manus (referência, não integrada):** `fix/key-door-chat-stall-audit-2026-12-07-v2`, HEAD `57903402`
**Método:** somente leitura no clone `~/workspace/nlg-audit-compare`; testes rodados
numa worktree temporária `/tmp/nlg-integracao` (removida ao final). Nenhum arquivo
do repo foi alterado; nenhum commit/push/PR/merge.

## 0. Prova do merge no-op

| Verificação | Resultado |
|---|---|
| `git merge-base` Manus × consolidada | `004c4e9a` (o próprio HEAD da Manus) |
| `git merge-base --is-ancestor origin/fix/key-door-chat-stall-audit-2026-12-07 origin/fix/musa-comparative-findings-2026-12-08` | **YES** — a Manus é ancestral direta da consolidada |
| HEAD da Manus no momento da auditoria | `004c4e9a` — sem avanço desde o início do trabalho da Musa |
| `git diff --check origin/fix/key-door-chat-stall-audit-2026-12-07 origin/fix/musa-comparative-findings-2026-12-08` | limpo (saída vazia, exit 0) |
| Diff Manus → consolidada | 97 arquivos, +15.992/−424 (15 commits da Musa: módulos 01–20 + 3 pushes de SHA) |

Não há conflito textual porque não há divergência: a consolidada **é** a Manus +
os commits da Musa. A auditoria abaixo procura conflitos **semânticos**.

## 0.1 Validação — suíte completa

```text
cd /tmp/nlg-integracao   # worktree de origin/fix/musa-comparative-findings-2026-12-08 (1c6888b0)
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q
# 2619 passed, 66 subtests passed in 211.59s (0:03:31) — EXIT=0, 0 falhas
```

Base esperada (2.619 passed, 66 subtests, 0 falhas): **confirmada exatamente**.

Subset direcionado de integração/regressão (EventBus, journal, retry, recent_events,
dispatch_pending, envelope, validação de fase):

```text
PYTHONPATH=src ... -m pytest -q tests/test_musa_eventbus_content_check.py \
  tests/test_musa_eventbus_journal_redaction.py tests/test_musa_retry_queue.py \
  tests/test_musa_recent_events.py tests/test_musa_dispatch_pending_return.py \
  tests/test_event_failure_journal.py tests/test_event_envelope.py \
  tests/test_phase_validation_edges.py tests/test_grid_phase.py
# 192 passed in 1.50s
```

## 1. EventBus e políticas de acesso — ⚠️ CONTRADIÇÃO (latente)

**Veredicto do ponto: CONTRADIÇÃO parcial** — uma divergência real, mascarada
pela topologia atual (ver C-1). Todo o resto deste ponto é COERENTE.

| Checagem | Evidência | Veredicto |
|---|---|---|
| Classificação única de conteúdo | `engine/events.py::_content_class` delega a `memory/access_policy.py::classify_payload` (import preguiçoso, sem segunda classificação); envelope via `classify_identifier` (módulo 19); classe efetiva = max(conteúdo, envelope) em `_deliver` | COERENTE |
| Tabelas de ordem duplicadas | `_CLASS_RANK` em `engine/events.py:28` e `memory/access_policy.py:358` — verificadas idênticas: PUBLIC 0, INDIVIDUAL 1, RESTRICTED 2, DEBUG 3, MISSION_SECRET 4 | COERENTE (redundância inócua, valores iguais) |
| Assinatura fail-closed | `engine/events.py:895` `subscribe()`: sem declaração, só PUBLIC; re-assinatura substitui o conjunto (módulo 15) | COERENTE |
| Verificação de conteúdo na entrega | `engine/events.py:1057` `_deliver`: classe declarada por conjunto + teto da classe efetiva; recusa registrada como `ContentRefusal` só-metadados (módulo 13) | COERENTE |
| **Decisão INDIVIDUAL divergente (C-1)** | `is_deliverable()` (owner==recipient) só é usada no caminho de memória/chat (`memory/world_knowledge.py:46-65`, `read_messages:1228-1285`, `sanitize_for_agent` em `memory/access_policy.py:678-751`). `_deliver` **não** a chama; `subscribe()` não tem parâmetro `recipient_id`; o envelope `WorldEvent` **não tem campo recipient** (campos: sequence, tick, name, payload, experiment/episode/actor/target/decision/action_id, consequence, access_class, schema_version, provenance). Qualquer handler com INDIVIDUAL no conjunto recebe **todos** os eventos INDIVIDUAL daquele bus | **CONTRADIÇÃO** |
| Consumidores de `.failures` / `content_refusals` / `retry_failed` / snapshot | Nenhum consumidor de produção fora do próprio `EventBus` (`engine/events.py:885,1078,1131,1259,1361-1448` — só internos); snapshot/restore só-metadados | COERENTE |
| Chamadores de `dispatch_pending()` | Só `engine/world.py` (internos, `dispatch_pending_for` com conjunto completo) e `engine/episode.py:1219` (ramo `step_limit`, `_EVALUATOR_ACCESS` declarado). Nenhum chamador espera payload secreto sem declarar | COERENTE |
| `world.events` direto | `service/live_run.py:142` (coletor do operador, por bus de membro) e `engine/episode.py:415` (`recorder.attach`); `_dispatch_pending_full()` é convenção documentada, não barreira de linguagem — residual conhecido (C-5) | COERENTE c/ ressalva |
| DEBUG | `world.step` emitido DEBUG (`engine/world.py:305`); só assinantes com conjunto completo (recorder, despacho do avaliador) o veem; coletor do operador exclui DEBUG | COERENTE |

## 2. Contratos de eventos e envelopes; classificação e sanitização — COERENTE

| Checagem | Evidência | Veredicto |
|---|---|---|
| Sanitizador único | `_sanitize_collective_payload = sanitize_for_agent` (`memory/world_knowledge.py:43`); `_agent_safe_payload = sanitize_for_agent` (`memory/collective_memory.py:98`); sem sanitizadores paralelos vivos (`grep "def _sanitize\|def sanitize"` só encontra `sanitize_for_agent`) | COERENTE |
| Visão única de evento | `redacted_event()` / `authorized_event_view()` em `engine/events.py:728,767` — uma só política de redação por metade, reutilizada por journal (13/15), gravação (16), `recent_events` (17) e `dispatch_pending` (18) | COERENTE |
| Identificadores | `classify_identifier()` (`memory/access_policy.py:631`) reutiliza parsers do módulo 11, varredura do módulo 01 e denotação do módulo 08; classe efetiva na entrega, retenção e restauração | COERENTE |
| `WorldEvent.to_dict()` devolve payload inteiro | Nenhum chamador de produção o serializa para disco fora de `redacted_event(event).to_dict()` (`engine/recording.py::_record_event`); `EpisodeResult.events` vem de `recorder.to_dict()` (`engine/episode.py:2899-2910`) | COERENTE |
| Escalar solto sob chave desconhecida continua PUBLIC | Limitação documentada do módulo 01, inalterada pela integração | NÃO VERIFICADO (fora do escopo desta etapa; sem caminho novo) |

## 3. Memória individual e coletiva; herança e transferência — COERENTE

| Checagem | Evidência | Veredicto |
|---|---|---|
| Leitura do agente | `read_messages()` (`memory/world_knowledge.py:1228-1285`): filtro SQL por `recipient_id`, `_envelope_visible_to_reader()` delegando a `is_deliverable()`, sanitização com `recipient_id`/`owner_id` | COERENTE |
| `read_all_messages()` | `memory/world_knowledge.py:652`: devolve todas as linhas (inclusive INDIVIDUAL alheias) **mas** com payload sanitizado sem contexto de destinatário (INDIVIDUAL some — fail-closed, módulo 09). Chamadores: operador (`service/live_run.py:233`), exemplo (`examples/run_a_to_b_population.py:121`), benchmark (`lab/storage_benchmark.py:76`). Só metadados `sender_id`/`recipient_id` ficam visíveis | COERENTE |
| `pending_rewards()` | Consumidores (`evolution/coordinator.py:216`, `examples/run_a_to_b_population.py:192`) leem só `record_id`, `individual_id`, `episode_id`, `tick`, `amount` — os campos sanitizados do módulo 02 | COERENTE |
| Herança / célula-objetivo | Filtro do módulo 04 verificado presente; `decision.distance` dos eventos `memory.action_replayed` (`engine/episode.py:1557,1595`) é distância em espaço de observação (`memory/decision.py:81-82,162-163`), **não** distância a B | COERENTE |
| Guarda `next_observation` | `engine/episode.py:2554-2560` (`report_discovery`): remoção na entrada, para qualquer produtor | COERENTE |

## 4. Sensores e interfaces semânticas; objetivos, recompensas, vitória — COERENTE

| Checagem | Evidência | Veredicto |
|---|---|---|
| `GoalVectorSensor` banido | `domain/sensors.py`: `read()` e `nearest_target()` levantam `ValueError` ("GoalVectorSensor é proibido") — comportamento da Manus preservado; nenhum caminho da Musa o reabilita | COERENTE |
| Contratos de interface | `allow_legacy_interface` só com flag explícito (`domain/individual.py:145-177`, `evolution/brain_upgrade.py:29-52`, `examples/run_a_to_b_population.py:105-111`); duas auto-permissões estreitas e documentadas: re-anexo do mesmo cérebro já aceito no restart (`engine/episode.py:2855`, comentário explícito) e restore de snapshot que carrega `interface_contracts` com assinatura verificada (`domain/individual_snapshot.py:260-278`) | COERENTE |
| `ContactSensor` | `domain/sensors.py:224,234`: conjunto `{RESTRICTED, MISSION_SECRET}` porque `collision.resolved` é MISSION_SECRET pelo vetor `"normal"`; saída é 1 bit; nenhum campo do payload vai ao cérebro — residual documentado, não bypass | COERENTE c/ ressalva (C-7) |
| Score | `ScoreTracker.consume` (`domain/scoring.py:100-144`) recebe eventos inteiros via despacho do avaliador mas projeta para `_ACCOUNTING_FIELDS` (só `individual_id`, `discovery_id`, `context_id`, `globally_validated`, `entity_id`); `path.wrong` sem efeito (módulo 05) | COERENTE |
| Vitória | Escalar +2 e `phase_state: "won"` continuam sinalizando *que* houve vitória; linha de chat `"phase-solution": "Encontrei a solução da fase!"` (`service/live_run.py`) idem — *onde* não vaza; residual documentado | COERENTE c/ ressalva (C-8) |

## 5. EpisodeRecorder e persistência; snapshots, recuperação, isolamento — COERENTE

| Checagem | Evidência | Veredicto |
|---|---|---|
| Gravação | `_record_event` persiste `redacted_event(event).to_dict()` (`engine/recording.py`); `attach` com conjunto completo é papel de auditoria, não entrega ao agente; `load_episode_record()` redige legados v1 e marca `legacy_unredacted` | COERENTE |
| Leitores de registro | `lab/repository.py:87-98` lê `result.events` (do recorder, já redigido) e `record_json` | COERENTE |
| `World.snapshot()` / `restore()` | Snapshot integral incl. B por desenho (avaliador); chamadores só `engine/runner.py:40` e `engine/objectives.py:475` (restart do avaliador); nenhum sensor/cérebro o recebe. (`service/core_service.py:678` é `LiveRunService.snapshot()` — quadro do operador com trajetórias do próprio agente + chat, outro método) | COERENTE |
| Journal/snapshot do EventBus | Falhas secretas excluídas do snapshot (`excluded_secret_failures`), restore descarta segredo inclusive de legados; retenção limitada com `SecretFailureDrop` (módulo 15) | COERENTE |
| F3.17 | `allow_legacy_namespace_adoption=True` **presente** em `service/core_service.py:971` (e `memory/world_knowledge.py:222-230`) — pré-existente, fora do escopo, nem corrigido nem agravado pela integração | CONTRADIÇÃO pré-existente (C-3) |

## 6. Editor, entidades, portas, chaves e interações — ⚠️ CONTRADIÇÃO (ausência)

**Veredicto do ponto: CONTRADIÇÃO** — exclusivamente pela ausência da validação
key-door da -v2 (C-2). Os portões de entidades do módulo 20 estão coerentes.

| Checagem | Evidência | Veredicto |
|---|---|---|
| Acesso a entidades | `World.entities` exclui B por padrão; `entities_for`/`get_entity_for` com `_EVALUATOR_ACCESS` em física, objetivos (`engine/objectives.py:36,391-398`), cenário (`engine/scenario.py:33,128-563`) e `WorldPort` (`contracts.py`); iterações de `world.entities` no cenário filtram `entity_type == "individual"` ou componentes — nunca B | COERENTE |
| `phase_loader.py` | Usa `get_entity(starts[0])` (`:89`) e `world.entities` (`:93,145`) só para start/agente/aliases `$agent`; objetivos coletados das definições (`:80-84`), nunca via `get_entity("goal")` | COERENTE |
| `_phase_test_snapshot` | `service/core_service.py:370,392,418`: `world.entities` (sem B) + `get_entity(agent)` — sessão manual do operador; posição de B não exposta | COERENTE |
| **Validação key-door da -v2 ausente (C-2)** | Ver §6.1 | **CONTRADIÇÃO** |

### 6.1 O que a -v2 contém e o que faz falta

A -v2 **não** deriva da Manus v1: sua base é `main` (`962c421b`), com 5 commits
sobre ela. Só 2 tocam código de produção; os outros 3 são testes:

| Commit -v2 | Conteúdo |
|---|---|
| `56fe602a` `fix(validation)` | `src/neural_link_game/domain/phase_validation.py` — validação key-door: `key_id` não vazio obrigatório p/ chave e porta (`reference.key_id_required`); porta exige **exatamente uma** chave (`reference.door_key_pair`); chave exige **exatamente uma** porta (`reference.key_door_pair`); remove a checagem duplicada de `reference.door_key` |
| `a5b51665` `fix(android)` | `EditorDraft.kt` — checagem de prontidão no editor (mesma regra 1:1, `ReadinessIssue`) |
| `df12f6c0` / `3958f658` / `57903402` | Testes: `test_phase_validation_edges.py`, `test_grid_phase.py`, `EditorDraftEditingTest.kt` |

Na consolidada, `phase_validation.py` é **idêntico** ao da Manus v1 e ao de `main`
(`git diff 962c421b origin/fix/key-door-chat-stall-audit-2026-12-07 -- <arquivo>` vazio):
só existe `reference.door_key` (porta órfã), **duplicado** em dois blocos
(linhas ~249 e ~298). Faltam: chave órfã, `key_id` vazio, chave duplicada
(duas chaves com o mesmo `key_id` passam), porta com duas chaves (passa).
O `EditorDraft.kt` consolidado também não tem a checagem (grep por
"precisa de exatamente uma" vazio). Os testes da -v2 não existem na consolidada.

**Portabilidade:** o arquivo Python é byte-idêntico entre `main` e a consolidada,
logo o commit `56fe602a` aplica-se limpo sobre a consolidada. O `EditorDraft.kt`
precisa de conferência equivalente (a Manus pode ter mexido no editor — não
verificado aqui). **Não integrado, conforme a tarefa (decisão pendente do usuário).**

## 7. Fluxo de descobertas e resultados para o chat — COERENTE c/ ressalva

| Checagem | Evidência | Veredicto |
|---|---|---|
| Digest de eventos | `service/live_run.py:171-196` `_digest_events`: só `discovery.new` (com `individual_id == member_id`) e `entity.died`; payload lido é o evento entregue ao coletor do operador (assinatura por bus de membro, `{PUBLIC, INDIVIDUAL, RESTRICTED}` — `live_run.py:142-150`); `discovery_id` `spatial-cell:{x}:{y}` é identidade pública por desenho (módulo 04 garante que a célula-objetivo nunca vira descoberta) | COERENTE |
| Linhas de descoberta zeradas | `_digest_events` só digere `discovery.new`; o segundo observador recebe `discovery.known`, que nunca é digerido — causa pré-existente à base `004c4e9a` (módulo 11). Continua zerado na consolidada; follow-up pendente de decisão do usuário (contar primeira visão por membro) | NÃO VERIFICADO como defeito de integração — gap funcional pré-existente (C-4) |
| `repeated-cell-warning` sem produtor | Ramo consumidor em `service/live_run.py:243-250` e `engine/episode.py:2186-2199`; **nenhum produtor** em `src` (só a allowlist em `memory/experience_deposit.py:24` e testes). Ramo dormente — não vaza nada, mas nunca dispara | OBSERVAÇÃO (C-6) |
| Publicação coletiva | `publish_collective_message` (`engine/episode.py:2301`) → `world_knowledge.publish_message` (default PUBLIC; RESTRICTED/MISSION_SECRET/DEBUG recusados; INDIVIDUAL exige `recipient_id` — `memory/world_knowledge.py:1087-1089`); tipos de chat restritos a 4 fatos sem coordenadas (`episode.py:2075-2082`) | COERENTE |
| `discovery.new` no bus | Payload projetado (só `individual_id`, `discovery_id`, `context_id`, `globally_validated` — `engine/episode.py:2655-2670`); `metadata` com a célula fica na memória individual/coletiva, fora do bus | COERENTE |

## Conflitos semânticos encontrados

| # | Conflito | Gravidade | Estado |
|---|---|---|---|
| **C-1** | **Decisão INDIVIDUAL divergente entre bus e memória.** `is_deliverable()` (owner==recipient, módulo 09) vale só no caminho de memória/chat; o `EventBus._deliver` (`engine/events.py:1057`) entrega INDIVIDUAL a qualquer handler com INDIVIDUAL no conjunto, sem checar destinatário — e o envelope nem tem campo `recipient_id`. Hoje mascarado pela topologia (buses por membro; únicos assinantes: coletor do operador por membro e EpisodeRecorder auditor). Qualquer futuro consumidor de bus compartilhado, ou handler assinado em vários buses de membros, receberia eventos INDIVIDUAL alheios. | **Média** (latente) | Confirmado |
| **C-2** | **Validação key-door da -v2 ausente na consolidada** (§6.1): sem `key_id_required` / `door_key_pair` / `key_door_pair` (Python) e sem a checagem de prontidão no `EditorDraft.kt`. Fase com chave órfã, `key_id` vazio ou pares duplicados/ambíguos passa na validação e pode ser salva/marcada pronta. | **Média-baixa** | Confirmado — integração pendente de decisão do usuário |
| **C-3** | **F3.17 presente**: `allow_legacy_namespace_adoption=True` (`service/core_service.py:971`) — bypass de adoção retroativa de namespace. Pré-existente, fora do escopo A–H e desta etapa. | Baixa (conhecida) | Confirmado |
| **C-4** | **Linhas de descoberta ao vivo zeradas**: `_digest_events` só digere `discovery.new`; `discovery.known` nunca vira linha. Pré-existente à base; follow-up pendente de decisão do usuário. | Baixa (funcional) | Confirmado |
| **C-5** | **Retenção em memória do processo**: `_recent_events` (`engine/world.py:36,307-312`) e fila de retry guardam eventos inteiros; `world.events` acessível diretamente (`subscribe`/`publish`, `_dispatch_pending_full()` por convenção). Nenhuma superfície legível expõe o conteúdo (verificado ponto a ponto) — fronteira do processo, residual documentado. | Baixa (residual) | Confirmado |
| **C-6** | **`repeated-cell-warning` sem produtor**: ramos consumidores dormentes (`live_run.py:243-250`, `episode.py:2186-2199`). Não vaza; nunca dispara. | Baixa (higiene) | Confirmado |
| **C-7** | **`ContactSensor` com autorização MISSION_SECRET** (`domain/sensors.py:224`): conjunto mínimo que cobre `collision.resolved` (vetor `"normal"`). Saída é 1 bit; residual documentado; estreitar exigiria redação por campo. | Baixa (residual) | Confirmado |
| **C-8** | **Vitória sinaliza *que* houve vitória**: escalar +2, `phase_state: "won"`, linha de chat `"Encontrei a solução da fase!"`. O *onde* não vaza. Residual documentado, PARCIAL. | Baixa (residual) | Confirmado |

**Verificado e sem divergência (não-problemas):** tabelas `_CLASS_RANK` idênticas;
classificação única (`classify_payload`/`classify_identifier` reutilizados, sem
segunda classificação); sanitizador único (`sanitize_for_agent`); visão única de
evento (`redacted_event`/`authorized_event_view`); nenhum consumidor ignora os
novos contratos (todos os chamadores de `dispatch_pending`, `recent_events`,
`.failures`, `entities`/`get_entity` e `to_dict` verificados); `GoalVectorSensor`
continua banido; `decision.distance` é distância em espaço de observação;
contrato cooperativo obrigatório com quantização; `World.snapshot()` só no
avaliador; auto-permissões de interface legada estreitas e documentadas.

## Resumo

- **Problemas encontrados: 8. Confirmados: 8** (todos verificados contra o código;
  nenhum falso alarme; nenhum vazamento novo de B).
- **A integração está coerente no essencial:** merge provado no-op (Manus é
  ancestral direta da consolidada, `git diff --check` limpo), suíte completa
  **2.619 passed, 66 subtests, 0 falhas**, e nenhum comportamento das duas
  implementações se contradiz nos pontos 2, 3, 4, 5 e 7.
- **Ressalvas:** 1 divergência semântica latente a corrigir (**C-1**: a regra
  INDIVIDUAL owner==recipient não vale no `EventBus` — hoje mascarada por
  buses por membro); 1 ausência por decisão pendente (**C-2**: validação
  key-door da -v2, portável sem conflito para o Python); 6 residuais já
  documentados e inalterados pela integração (C-3 a C-8).
