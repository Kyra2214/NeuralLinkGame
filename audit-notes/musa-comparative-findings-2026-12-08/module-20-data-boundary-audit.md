# Módulo 20 — Auditoria de todas as fronteiras de dados

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–19 (branch da Musa em `d1e16a08`; Manus em `004c4e9a`, verificado antes de implementar e antes do push)
**Commit correspondente:** `8d63a5e4ff16ae65c6c6c0b944699dd5b42caf51`

## Problema original

Último módulo da missão de fechamento integral (14–20). A auditoria
comparativa e os módulos 14–19 fecharam fronteiras uma a uma — journal
(13), erro (14), retry (15), gravação (16), leitura direta de eventos
(17), retorno do despacho (18), identificadores do envelope (19) — mas
nenhum deles varreu **todas** as fronteiras de dados de uma vez, e dois
follow-ups ficaram registrados como abertos:

1. **`entities` / `get_entity()` / `get_transform()` expunham posições
   inclusive de B.** A exclusão de B era por sensor
   (`domain/sensors.py:245`, `_is_goal_entity`): qualquer leitor com
   acesso ao `World` lia a posição de B diretamente — entidade, transform
   e iteração completa. Um caminho de leitura que não passa por sensor
   nem por evento não passava por nenhuma política.
2. **Identificadores de payload (`entity_id: "goal"`, `zone_id: "goal"`)
   continuavam PUBLIC pela política de conteúdo** — follow-up da
   política de conteúdo registrado no módulo 19. O envelope era
   classificado por valor desde o módulo 19, mas o payload tratava
   `entity_id` como chave escalar comum: o produtor real
   `add_entity` (`engine/world.py:146`) emite `entity.created`
   RESTRICTED com `{"entity_id": "goal", "entity_type": "goal"}` e o
   conteúdo era PUBLIC — qualquer handler RESTRICTED (e qualquer visão
   redigida, que só redige o não-PUBLIC) via o identificador de B em
   claro.

O escopo deste módulo é a varredura recursiva de todos os caminhos de
publicação/entrega de eventos, filas e retries, recusas e falhas,
snapshots e checkpoints, exportação e importação, recuperação após
falha, logs e arquivos de auditoria, memória individual e coletiva,
comunicação entre indivíduos, conhecimento herdado, mapas espaciais e
células, sensores e observabilidade, interfaces de operador e
ferramentas de depuração — procurando o dado original **e**
representações equivalentes (coordenadas absolutas e relativas,
distâncias e vetores, direção, células e índices de mapa, próximos
passos e observações, descrições em texto, valores numéricos
codificados, estruturas aninhadas, identificadores correlacionáveis,
dados transformados ou agregados).

## Causa técnica

Auditoria com sonda (valores secretos distintivos 137/211/307, posição
de B (137.0, 211.0)) antes de implementar:

1. **Acesso a entidades sem autorização** (`engine/world.py`, antes):
   `entities` devolvia a tupla completa (inclusive a entidade-objetivo);
   `get_entity("goal")` e `get_transform("goal")` devolviam a entidade e
   o transform com a posição de B; `set_transform`/`remove_entity`
   permitiam mover/remover B sem nenhuma declaração. Nenhum desses
   métodos recebia autorização, e o contrato `WorldPort`
   (`contracts.py`) não tinha variante autorizada. A única barreira era
   a dos sensores — e sensores são só um dos leitores do mundo.
2. **Identificadores de payload sem classificação por valor**
   (`memory/access_policy.py`, antes): `classify_field` tratava chaves
   de identidade como escalares comuns. `entity_id: "goal"` era PUBLIC
   porque `"goal"` como escalar livre não casa com nenhuma regra de
   conteúdo. O módulo 19 classificava identificadores do **envelope**
   (`target_id`, `actor_id`, …) por valor; o payload não tinha a regra
   equivalente. Consequência direta: `entity.created` da entidade-objetivo
   tinha conteúdo PUBLIC apesar de declarar RESTRICTED.
3. **Os leitores legítimos do mundo (avaliador) usavam os métodos sem
   autorização.** `engine/physics.py` iterava `world.entities` para
   detectar zonas (é ele que emite `goal.reached`); `engine/objectives.py`
   e `engine/scenario.py` liam entidades por id. Fechar o padrão sem
   migrar esses leitores quebraria a detecção de zona e de objetivo —
   a correção precisava distinguir o padrão fechado da autorização
   declarada do avaliador, no mesmo padrão do módulo 17.

**Produtores auditados (valores de produção):** entidades-objetivo têm
`entity_type == "goal"` e ids como `"goal"`, `"return-goal"`, `"exit"`
(`examples/reference_maps.py`); `goal.reached` carrega
`{"entity_id": <indivíduo>, "zone_id": <id da entidade-objetivo>}`
declarado MISSION_SECRET (`engine/physics.py:587`); `zone.enter` de zona
GOAL é declarado MISSION_SECRET; `entity.created` é RESTRICTED com
`{"entity_id", "entity_type"}` (`engine/world.py:146`).

## Inventário de fronteiras auditadas

Valores de produção verificados como opacos, ou já fechados por módulo
anterior — sem mudança, salvo indicação. "Provado" = teste executável
neste módulo; "inspecionado" = leitura de código sem teste
comportamental novo.

| Fronteira | Arquivo:linha | Veredicto |
|---|---|---|
| `World.entities` (iteração completa) | `engine/world.py:96` | **CORRIGIDO** — padrão exclui entidades-objetivo; `entities_for()` com autorização declarada |
| `World.get_entity()` / `get_transform()` | `engine/world.py:184,224` | **CORRIGIDO** — recusam B com `ValueError` observável; `get_entity_for()` / `get_transform_for()` autorizados |
| `World.set_transform()` / `remove_entity()` | `engine/world.py:241,151` | **CORRIGIDO** — mesmo gate; variantes `_for` autorizadas |
| `World.snapshot()` / `restore()` | `engine/world.py:346,371` | Sem mudança — FULL por desenho, superfície só do avaliador (`engine/runner.py:40`, `engine/objectives.py:475`); o gate volta a valer após `restore()` (provado) |
| `World.events` (atributo direto) | `engine/world.py:37` | **LIMITAÇÃO explícita** — dá acesso ao barramento (`subscribe`/`publish`); a barreira é a regra de entrega, não o atributo (ver Limitações) |
| `World._recent_events` (tuplo interno) | `engine/world.py:36,312,335` | **LIMITAÇÃO explícita** — guarda eventos inteiros em memória; fronteira do processo (ver Limitações) |
| `World.recent_events` / `finish_step` | `engine/world.py:56,72` | Já fechado (módulo 17) — visão redigida por padrão; revalidado |
| `GoalVectorSensor.read` / `nearest_target` | `domain/sensors.py:263,267` | Já fechado — levanta `ValueError`; revalidado |
| `ProximitySensor` / `RaySensor` (filtro de B) | `domain/sensors.py:292,412` | Já fechado — `_is_goal_entity` agora delega a `is_goal_entity` (sem duplicar a regra) |
| `build_sensors_from_config` | `domain/sensors.py:631` | Já fechado — tipo desconhecido rejeitado; `allow_goal_guidance=true` rejeitado; revalidado |
| `ContactSensor` | `domain/sensors.py:228` | Sem mudança deliberada — precisa de MISSION_SECRET porque `collision.resolved` é MISSION_SECRET pelo vetor `"normal"` (residual do módulo 17; reclassificar seria reclassificação silenciosa) |
| `entity.created` (produtor real) | `engine/world.py:146` | **CORRIGIDO (conteúdo)** — para B o conteúdo passa a MISSION_SECRET pela regra 9; recusado a handlers só RESTRICTED (módulo 10) |
| `goal.reached` / `zone.enter` (GOAL) | `engine/physics.py:587` | Já fechado — declarado MISSION_SECRET; a física continua detectando a zona pelo acesso do avaliador (provado) |
| Identificadores de payload | `memory/access_policy.py:298,529,546,678` | **CORRIGIDO** — regra 9: valor classificado por `classify_identifier` sob chaves de identidade |
| `CollectiveMemory.search()` / `export_json()` (bruto) | `memory/collective_memory.py:745,813` | Sem mudança — superfícies só de operador/laboratório (`lab/repository.py:171`); o caminho do agente passa por `query_for_agent` (provado) |
| `query_collective_memory` → `query_for_agent` → `filter_collective` | `engine/episode.py:2507`, `memory/collective_memory.py:564`, `memory/decision.py:214` | Já fechado (módulos 01/09) — sanitizado; caminhos indiretos (descoberta, chat, INDIVIDUAL dirigido) provados sem B |
| Chat `read_messages` / `read_recent_messages` | `memory/world_knowledge.py` | Já fechado (módulo 09) — visibilidade de envelope + sanitização; provado |
| Chat `read_all_messages` | `memory/world_knowledge.py` | Sem mudança — sanitiza o payload mas não aplica visibilidade de envelope; superfície só de operador/arquivo (`live_run.py:233`, `lab/storage_benchmark.py:76`, `examples/run_a_to_b_population.py:121`) — fixado como tal no teste |
| `record_cell_observation` (escritores de produção) | `engine/episode.py:1688,1801` (guardas em `:1680,1794`) | Já fechado (módulo 04) — célula secreta recusada; revalidado |
| `spatial_map_knowledge` (filtro de herança) | `engine/episode.py:1738,1767–1780` | Já fechado (módulos 04/11) — filtra células secretas incl. legadas/importadas, em todos os formatos alternativos (provado) |
| `_record_spatial_visit` | `engine/episode.py:1783` | Já fechado (módulo 04) — recusa células secretas |
| `report_discovery` | `engine/episode.py:2528` | Já fechado (módulo 03) — descarta `next_observation` |
| `ExperienceRepository` e demais repositórios de persistência | `persistence/` | Já fechado (módulo 06) — validam `experiment_id` no load/save; export/import preservam a classificação (provado) |
| `RunRecoveryJournal` | `persistence/run_recovery.py:10` | Inspecionado — só ids de geração/checkpoint; sem conteúdo de evento |
| `lab/replay.py` | `lab/replay.py` | Inspecionado — repete só ações, não eventos nem payloads |
| `SemanticKnowledgeMemory.features()` / `SemanticMemory.features()` | `memory/` | Inspecionado — agregados puros, sem posição |
| `IndividualSnapshot` | `domain/individual_snapshot.py` | Inspecionado — só a posição do próprio indivíduo |
| `ScoreTracker.consume` | `domain/scoring.py:100` | Inspecionado + provado — só 4 nomes conhecidos; nome desconhecido ignorado (pontuação, não autorização) |
| `EventBus.publish` | `engine/events.py` | Já fechado — rejeita chaves de metadados desconhecidas; exige contexto+classe quando `require_context`; aceita qualquer nome de evento, mas o conteúdo é classificado pela mesma política (tipo desconhecido não escapa — provado) |
| `world.snapshot()` (avaliador) | `engine/runner.py:40`, `engine/objectives.py:475` | Inspecionado — só o avaliador; sem leitor do lado do indivíduo |
| `print` / `logger` de entidades/snapshots em `src` | `src/` | Inspecionado — nenhum; só o CLI `__main__.py` imprime manifestos/relatórios |
| Test doubles de `WorldPort` | `tests/` | Inspecionado — nenhum double implementa `WorldPort` |
| `carry.py` / `phase_loader.py` (leitores de entidades) | `engine/` | Sem mudança — filtram indivíduo/Carryable; B não tem nenhum dos dois (verificado) |
| `EpisodeRecorder` (arquivos legados em disco) | `engine/recording.py:51,186–189` | **LIMITAÇÃO explícita** — arquivos antigos continuam com o segredo em disco (não reescritos, por princípio); escrita e leitura novas redigidas (módulo 16) |
| Fila interna de retry do EventBus | `engine/events.py` (módulo 15) | **LIMITAÇÃO explícita** — guarda o evento inteiro em memória; fronteira do processo (ver Limitações) |
| Regressão F3.17 | `service/core_service.py:971`, `memory/world_knowledge.py:222–230` | **ABERTA, revalidada** — `allow_legacy_namespace_adoption=True` continua presente; fora do escopo A–H, precisa de decisão separada do usuário |

## Solução implementada

### Correção 1 — Acesso a entidades com autorização declarada

- `engine/entity.py:10` — nova função pública `is_goal_entity(entity)`:
  `entity_type == "goal"` ou `CircularZone` de kind GOAL. É a definição
  única de "entidade-objetivo"; `domain/sensors.py:245`
  (`_is_goal_entity`) agora delega a ela — sem segunda regra divergente.
- `engine/world.py:96` — `entities` exclui entidades-objetivo por
  padrão. `entities_for(allowed_access)` (`:119`) devolve a tupla
  completa só quando `MISSION_SECRET` está no conjunto normalizado; a
  autorização é validada com avidez por `normalize_allowed_access`
  (conjunto vazio, string solta ou membro que não é `AccessClass` →
  `ValueError` antes de qualquer leitura).
- `engine/world.py:184,224,241,151` — `get_entity` / `get_transform` /
  `set_transform` / `remove_entity` recusam entidades-objetivo com
  `ValueError` observável ("…autorização declarada…", sem posição na
  mensagem); entidade ausente continua `KeyError` (a recusa não vaza
  existência por outro caminho). Variantes autorizadas
  `get_entity_for` / `get_transform_for` / `set_transform_for` /
  `remove_entity_for` (`:196,233,250,162`) recebem o conjunto declarado.
- `engine/world.py:346` — `snapshot()` continua FULL por desenho, com
  docstring que o documenta como superfície só do avaliador; `restore()`
  (`:371`) mantém o gate depois.
- `contracts.py:80,106,114,124,134` — `WorldPort` estendido com as
  cinco variantes `_for`, com docstrings que registram o padrão fechado.
- Leitores do avaliador migrados no padrão do módulo 17
  (`_EVALUATOR_ACCESS = frozenset(AccessClass)`): `engine/physics.py:25,66,87`
  (as duas iterações de `update`/`_update_substep` — a detecção de zona
  em `_process_zones` usa essa tupla, então `goal.reached` continua
  disparando); `engine/objectives.py:36` (`_get_entity` →
  `get_entity_for`); `engine/scenario.py` (os 10 sítios de
  `world.get_entity(...)`, inclusive o teletransportador e a zona de
  `goal.reached`). Iterações que filtram `entity_type == "individual"`
  ficaram na visão padrão. Sensores continuam na visão padrão
  (lado do indivíduo).

### Correção 2 — Identificadores de payload classificados por valor (regra 9)

- `memory/access_policy.py:298` — `_IDENTITY_KEYS` (12 chaves:
  `entity_id`, `zone_id`, `target_id`, `actor_id`, `actor_entity_id`,
  `target_entity_id`, `agent_id`, `individual_id`, `item_id`, `key_id`,
  `entity_type`, `zone_kind`).
- `memory/access_policy.py:529` — `_identifier_value_is_secret(value)`:
  string → `classify_identifier`; lista/tupla → algum item; dict →
  `classify_payload != PUBLIC`. Reuso das primitivas existentes, sem
  segunda classificação.
- `memory/access_policy.py:546` — `classify_field`: valor string sob
  chave de identidade → `classify_identifier(value)`; lista → secreto
  se algum item for secreto, senão `classify_payload`; dict e escalares
  não-string caem nas regras existentes. `sanitize_for_agent` (`:678`,
  `:716`) descarta campos de identidade cujo valor é secreto.
- Consequência: `entity.created` da entidade-objetivo passa a ter
  conteúdo MISSION_SECRET (declarado RESTRICTED) — recusado a handlers
  só RESTRICTED pela entrega do módulo 10; gravador (FULL) e leitores
  do avaliador não afetados.

Deliberadamente **não** coberto (fronteira documentada, não esquecimento):
`discovery_id` (identidade espacial pública por desenho, módulo 16 — a
célula-objetivo nunca vira descoberta, módulo 04); `objective_id`
(rótulo de definição de fase, ex. `"reach-goal"`, continua PUBLIC);
rótulos de escopo (`episode_id`/`experiment_id`/`map_id`/`context_id`);
escalar secreto solto sob chave que não é de identidade continua PUBLIC
(mesma limitação documentada do módulo 01).

### Mudanças intencionais em testes existentes (premissa fechada pelo módulo 20)

Três arquivos tiveram fixtures/harness atualizados porque o conteúdo
que usavam como "público" deixou de ser público pela regra 9 — não é
enfraquecimento, é a premissa do teste mudando junto com a política:

- `tests/test_musa_recent_events.py` — fixture
  `_world_with_mixed_events`: payload de `goal.reached`
  `{"entity_id": "agent", "zone_id": "goal"}` →
  `{"entity_id": "agent", "zone_id": "door-1"}` (conteúdo genuinamente
  PUBLIC) + assertiva do teste 4 atualizada, com comentários citando o
  módulo 20.
- `tests/test_musa_dispatch_pending_return.py` — mesma fixture/assertiva
  (`_bus_with_mixed_events`).
- `tests/test_objective_conditions.py:99` — o harness de operador passa
  a declarar autorização:
  `world.get_entity("goal")` →
  `world.get_entity_for("goal", frozenset(AccessClass))`.

## Limitações explícitas e riscos residuais

1. **`world.events` acessível diretamente** (`engine/world.py:37`).
   O atributo em si não é barreira: dá acesso ao barramento
   (`subscribe`/`publish`, inclusive o método interno
   `_dispatch_pending_full()`). O que protege é a regra de entrega
   (módulos 06/10/19) — um handler sem autorização não recebe o
   segredo mesmo inscrito. Fechar o atributo seria quebrar a API do
   barramento para o próprio `World`; a barreira correta é a entrega,
   e ela está testada. Risco residual: código em processo com acesso ao
   `World` pode se inscrever e receber eventos PUBLIC — por desenho,
   não é vazamento de B.
2. **Eventos inteiros em memória** — `_recent_events`
   (`engine/world.py:36,312,335`) e a fila interna de retry
   (`engine/events.py`, módulo 15) guardam o `WorldEvent` completo.
   Fronteira do processo: qualquer leitor em processo com acesso ao
   objeto lê o segredo. Mitigado nas superfícies (visão redigida,
   snapshot com exclusão, restore sem ressurreição), mas o objeto
   interno continua íntegro — igual ao evento interno do módulo 19.
   Risco residual: um dump de memória ou um `repr` acidental do objeto
   interno exporia B; nenhum caminho de API o faz.
3. **Arquivos legados do EpisodeRecorder com o segredo em disco**
   (`engine/recording.py:51,186–189`). Não reescritos, por princípio
   (não alterar bancos históricos). A escrita nova é redigida e a
   leitura canônica redige legados (módulo 16). Risco residual: quem ler
   o arquivo bruto antigo vê B; é dado histórico, não dado entregue ao
   indivíduo.
4. **Nome do evento, sequência e tick visíveis na visão redigida.**
   Ordinais de ordem e tempo, necessários à correlação, ao diagnóstico
   e ao fluxo de controle (`entity.died` falha a fase,
   `collision.resolved` conta contato). Revelam *que* algo aconteceu,
   não *onde*. Residual aceito desde os módulos 17/18.
5. **`discovery_id` `"spatial-cell:{x}:{y}"` em claro por desenho**
   (módulo 16). Identidade pública de célula; a célula-objetivo nunca
   vira descoberta (módulo 04). A trajetória vitoriosa permite inferir
   a vizinhança de B (residual do módulo 16, inalterado).
6. **`ContactSensor` precisa de MISSION_SECRET**
   (`domain/sensors.py:228–234`). Não estreitado neste módulo:
   reclassificar `collision.resolved` seria reclassificação silenciosa;
   o sensor lê com o mínimo `{RESTRICTED, MISSION_SECRET}` desde o
   módulo 17.
7. **F3.17 continua aberta** (`service/core_service.py:971` passa
   `allow_legacy_namespace_adoption=True` em `_new_session`;
   semântica em `memory/world_knowledge.py:222–230`: carimba um novo
   `experiment_id` num banco com histórico pré-existente). Revalidada
   presente neste módulo. Fora do escopo A–H; precisa de decisão
   separada do usuário.
8. **Escalar secreto solto sob chave que não é de identidade continua
   PUBLIC** (limitação do módulo 01, inalterada): a regra 9 cobre
   chaves de identidade e estruturas aninhadas sob elas, não qualquer
   escalar em qualquer chave.

## Arquivos alterados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/engine/entity.py` | `is_goal_entity()` pública |
| `src/neural_link_game/engine/world.py` | `entities` fechada por padrão; `entities_for`/`get_entity_for`/`get_transform_for`/`set_transform_for`/`remove_entity_for`; recusa observável |
| `src/neural_link_game/contracts.py` | `WorldPort` com as cinco variantes `_for` |
| `src/neural_link_game/domain/sensors.py` | `_is_goal_entity` delega a `is_goal_entity` |
| `src/neural_link_game/engine/physics.py` | Leitores do avaliador com `_EVALUATOR_ACCESS` |
| `src/neural_link_game/engine/objectives.py` | `_get_entity` com `_EVALUATOR_ACCESS` |
| `src/neural_link_game/engine/scenario.py` | 10 sítios com `get_entity_for(..., _EVALUATOR_ACCESS)` |
| `src/neural_link_game/memory/access_policy.py` | Regra 9: `_IDENTITY_KEYS`, `_identifier_value_is_secret`, `classify_field`, `sanitize_for_agent` |
| `tests/test_musa_data_boundary_audit.py` | Novo — 49 testes |
| `tests/test_musa_recent_events.py` | Fixture: `goal.reached` com conteúdo genuinamente PUBLIC |
| `tests/test_musa_dispatch_pending_return.py` | Idem |
| `tests/test_objective_conditions.py` | Harness declara autorização (`:99`) |
| `audit-notes/musa-comparative-findings-2026-12-08/module-20-data-boundary-audit.md` | Este relatório |

## Testes novos

`tests/test_musa_data_boundary_audit.py` — 49 testes, estilo
`unittest`, valores secretos distintivos 137/211/307 e posição de B
(137.0, 211.0), assertiva por conteúdo efetivamente serializado e
entregue (não só remoção de chave):

| Classe | Testes | O que prova |
|---|---|---|
| `EntityAccessTests` | 17 | Visão padrão exclui B; `entities_for` (incl. rejeição ávida de autorização inválida); recusa observável de get/get_transform/set/remove + variantes autorizadas; reconhecimento por kind de zona; física continua detectando a zona-objetivo; sensores continuam cegos (incl. `ProximitySensor(("goal",))` → (1.0, 0.0) e raio único que atravessa B com controle de armadilha); `WorldPort`; snapshot/restore mantém o gate |
| `PayloadIdentifierPolicyTests` | 8 | Tabela por chave de valor; estruturas aninhadas/combinadas; exclusões de escopo/definição; `sanitize_for_agent` descarta; `classify_field`; `entity.created` de B é MISSION_SECRET; recusa a handler PUBLIC com registro no journal |
| `UnknownEventTypeTests` | 6 | Tipo novo `"telemetry.beacon"` com conteúdo secreto: recusado observavelmente + presente-mas-redigido no retorno + recusa registrada; tipo novo com conteúdo PUBLIC flui; tipo novo com identificador secreto recusado; chave de metadado desconhecida → `ValueError`; tipo de sensor desconhecido → `ValueError`; `ScoreTracker` ignora nomes desconhecidos |
| `CollectiveMemoryIndirectTests` | 6 | Descoberta e chat com identificador secreto sanitizados para outros agentes (com controles opacos); mensagem INDIVIDUAL dirigida invisível a terceiros; `read_all_messages` fixado como sanitizado-mas-só-de-operador |
| `MapInheritanceTests` | 2 | Registros legados de célula-objetivo em formatos alternativos (dict, `block_id "x:y"`, lista, só `knowledge_key`) filtrados de `spatial_map_knowledge`/mapa; célula legítima semeada; corrida vitoriosa nunca registra a célula-objetivo |
| `ExportImportTests` | 3 | Export→import coletivo preserva a classificação + import entre experimentos recusado; documento episódico preserva a classificação + import entre experimentos recusado |
| `RecoveryTests` | 3 | Falha de conteúdo secreto excluída do snapshot (`excluded_secret_failures: 1`), nada ressuscitado no retry; snapshot legado com identificador secreto de payload descartado no restore; snapshot legado com envelope secreto restaurado mas recusado no retry PUBLIC |
| `PublicKnowledgeAndRetryTests` | 4 | Retry público com ids opacos; falhas parciais diagnosticáveis (mensagem estruturada com sequência/tick/classe); conhecimento público disponível; visões autorizadas coerentes com a entrega |

## Testes executados

```text
cd ~/workspace/nlg-musa-worktree
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest tests/test_musa_data_boundary_audit.py -q
# 49 passed

PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest tests/test_musa_recent_events.py tests/test_musa_dispatch_pending_return.py tests/test_objective_conditions.py tests/test_interactions_scenario_sensors_physics.py tests/test_musa_collective_sanitization.py tests/test_musa_envelope_identifiers.py tests/test_musa_eventbus_journal_redaction.py -q
# 151 passed, 33 subtests passed

PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q
# 2619 passed, 66 subtests passed, 0 falhas (base 2570 + 49 testes novos)
```

`git diff --check` limpo. Durante a implementação, a suíte completa
falhou uma vez em `tests/test_code_docs_separation.py` porque os dois
snapshots legados do arquivo novo usavam `"exp-1"` — identificador de
experimento numerado, proibido no código pelo verificador estático
(`scripts/check_code_docs_separation.py`). Corrigido trocando para
`"exp-legacy"` (não numerado); nenhuma lógica de teste mudou. A
re-execução completa ficou verde.

## O que foi comprovado por testes, inspecionado e sem validação comportamental

- **Provado por testes executáveis (49 novos + suíte completa verde):**
  as duas correções (acesso a entidades, identificadores de payload),
  a migração dos leitores do avaliador (a física continua emitindo
  `goal.reached`; sensores continuam cegos), tipos de eventos
  desconhecidos sob a mesma política, caminhos indiretos da memória
  coletiva, mapas/herança em formatos alternativos, export/import,
  recuperação, retry público e falhas parciais diagnosticáveis.
- **Inspecionado estaticamente (leitura de código, sem teste
  comportamental novo):** `RunRecoveryJournal` (só ids),
  `lab/replay.py` (só ações), `features()` (agregados puros),
  `IndividualSnapshot` (só o próprio indivíduo), `world.snapshot()`
  como superfície só do avaliador, ausência de `print`/`logger` de
  entidades em `src`, ausência de doubles de `WorldPort`,
  `carry.py`/`phase_loader.py` seguros na visão padrão.
- **Sem validação comportamental:** a fronteira do processo (eventos
  inteiros em memória, `_recent_events` e fila de retry) é uma
  afirmação de arquitetura, não um comportamento testável por
  API — nenhum teste observa o objeto interno; o que os testes
  provam é que nenhuma superfície legível o expõe. Idem para os
  arquivos legados em disco: a leitura canônica redige, mas o
  conteúdo bruto do arquivo antigo não é reescrito nem testado
  byte a byte.

## Confirmação de integridade

- `main` (`962c421b`) e branch do Manus
  (`fix/key-door-chat-stall-audit-2026-12-07`, `004c4e9a`) intactas —
  verificadas via `git fetch` no clone antes de implementar e antes
  do push; nenhum commit, merge ou PR.
- Nenhum teste reduzido, nenhuma verificação desativada, nenhum
  critério enfraquecido. As três mudanças em testes existentes são
  premissas que mudaram junto com a política (conteúdo que deixou de
  ser PUBLIC; harness que declara autorização), documentadas acima.
- Nenhum banco histórico alterado; nenhum dado apagado.

## Proposta de atualização do plano (não editado — o MASTER-PLAN vive na branch do Manus)

Proposta a registrar no plano, sem editar o arquivo: o plano previa a
correção por sensor da exposição de B; a auditoria do módulo 20 mostrou
que a exposição era por **acesso a entidades**, não por sensor — a
correção correta é o gate de autorização em `World` (módulo 20),
com `is_goal_entity` como definição única. E a política de conteúdo
ganha a regra 9 (identificadores de payload por valor), fechando o
follow-up registrado no módulo 19.
