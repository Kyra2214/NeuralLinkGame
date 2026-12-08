# Módulo 23 — Autorização não-autodeclarada nos pontos de acesso total

**Data:** 2026-12-08
**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** 28f4795cffa4d1d8cebbfc253d16224056bdda94 (verificado no GitHub)
**Problema original:** frentes C1/C2 do relatório ABC + D2/D3 do relatório DEF
da auditoria adversarial de consolidação (etapa 4). `_dispatch_pending_full()`
devolve o evento secreto integral a qualquer detentor do bus;
`subscribe(allowed_access=FULL)` auto-autoriza o recebimento; sensores
recebem o `World` real e podem chamar `recent_events_for(FULL)` /
`_dispatch_pending_full()`; qualquer produtor pode assinar DEBUG /
MISSION_SECRET e `require_context` só exige presença/tipo da classe.

## Causa raiz

O conjunto declarado (`allowed_access`, `_EVALUATOR_ACCESS = frozenset(AccessClass)`)
era, ao mesmo tempo, *o quê* se pede e *quem* autoriza. Não havia nenhum papel
distinto do pedido: qualquer código com uma referência ao bus, ao mundo ou ao
produtor podia declarar FULL para si mesmo — a autorização era uma string de
intenção, não uma capability. Três consequências:

1. **C1 — dispatch integral sem papel.** `_dispatch_pending_full()` era um
   método público sem nenhum parâmetro de autorização: qualquer detentor do bus
   drenava a fila integral.
2. **C2/D2 — leitura integral autodeclarada.** `subscribe(allowed_access=FULL)`,
   `dispatch_pending_for(FULL)` e `recent_events_for(FULL)` aceitavam o conjunto
   como prova suficiente. O `ContactSensor` é o exemplo vivo: ele declara
   `{RESTRICTED, MISSION_SECRET}` e recebia eventos inteiros por isso.
3. **D3 — assinatura de classe restrita pelo produtor.** `publish` com
   `access_class=DEBUG/MISSION_SECRET` só passava por `require_context`, que
   verifica presença e tipo da classe — nunca *quem* assina. Qualquer produtor
   podia carimbar um evento como MISSION_SECRET (ou, pior, um evento secreto
   como DEBUG) sem ser o avaliador.

## Reprodução (antes da correção)

Sonda `/tmp/m23_probe.py` (B = (137, 211), `goal_distance` = 307), executada
contra a worktree com os módulos 21–22 aplicados, antes de qualquer mudança
deste módulo. Todos os 8 ataques REPRODUZIDOS:

| Cheque | Resultado |
|---|---|
| C1 `_dispatch_pending_full()` sem capability devolve o evento integral | REPRODUZIDO |
| C2 `subscribe(FULL)` sem capability recebe o segredo | REPRODUZIDO |
| C2 `dispatch_pending_for(FULL)` sem capability devolve integral | REPRODUZIDO |
| D2 `recent_events_for(FULL)` sem capability devolve integral | REPRODUZIDO |
| D3 `publish` DEBUG no bus padrão | REPRODUZIDO |
| D3 `publish` MISSION_SECRET com só presença/tipo de contexto | REPRODUZIDO |
| D3 `world.emit_event` MISSION_SECRET | REPRODUZIDO |
| Controles (avaliador legítimo, visão padrão redigida) | OK |

Após a correção, a mesma sonda (setup com a capability do avaliador; só os
ataques usam chamadas de detentor comum) reporta FECHADO em todos os ataques
e OK em todos os controles.

## Solução

### 1. A capability do avaliador — `engine/events.py`

- Token privado do módulo: `_EVALUATOR_TOKEN = object()`.
- `EvaluatorAuthorization` (slots, sem dados além do papel): o `__init__`
  recusa qualquer token que não seja `_EVALUATOR_TOKEN`; `is_evaluator_authorization`
  exige `isinstance` **e** identidade do token.
- `issue_evaluator_authorization()` é o único emissor. `__copy__` /
  `__deepcopy__` devolvem `self` e `__reduce__` re-emite a partir do token do
  módulo — ver "Descoberta durante a migração" abaixo: a retomada de
  experimento serializa a população inteira (mundos e barramentos incluídos)
  por pickle, e sem isto a capability morria na desserialização.
- **Residual honesto, documentado no código:** em Python não há privacidade
  real — código determinado em processo pode importar o emissor ou ler
  atributos privados. A capability fecha a **auto-autorização pela API
  pública** (não é mais expressível com valores públicos como
  `frozenset(AccessClass)`), torna o papel explícito e auditável
  (`grep issue_evaluator_authorization` mostra todos os detentores). A
  fronteira do processo (C3) permanece como documentado nos módulos 13–15/17/20.

### 2. Regras nos pontos de acesso

- `subscribe(event_name, handler, *, allowed_access=None, authorization=None)`:
  qualquer conjunto com classe acima de PUBLIC sem capability válida →
  `ValueError` (recusa observável). Os handlers passam a ser guardados como
  3-tuplas `(handler, allowed, authorization)`; a re-assinatura substitui a
  tupla (comportamento do módulo 15 preservado); `unsubscribe` atualizado.
- `authorized_event_view(event, allowed_access=None, authorization=None)`:
  evento integral só se a classe declarada está no conjunto **e** (a classe
  efetiva é PUBLIC **ou** (capability válida **e** o teto do conjunto cobre a
  classe efetiva)). Sem capability, o teto efetivo é PUBLIC — um detentor
  comum que declare FULL recebe visões redigidas. É por isso que o
  `ContactSensor` continua funcionando sem capability: ele só consome eventos
  de conteúdo PUBLIC (`entity.died` / `collision.resolved` por nome e por
  ids); eventos de conteúdo secreto chegam redigidos e não geram falso
  positivo (`{"redacted": True}` não tem os ids procurados).
- `dispatch_pending(allowed_access=None, authorization=None)` /
  `dispatch_pending_for(...)`: devolvem a visão autorizada do chamador
  (redigida sem capability, integral com ela). O dreno interno chama
  `_dispatch_pending_full(authorization=self._evaluator_authorization)` — o
  bus detém a sua própria capability privada, emitida no `__init__`, usada só
  para o seu próprio dreno.
- `_dispatch_pending_full(authorization=None)`: exige capability válida,
  senão `ValueError`.
- `publish`: `authorization` entra na lista de metadados permitidos (é
  consumida no publish e removida antes da construção do `WorldEvent` — não é
  campo do evento). Assinar DEBUG ou MISSION_SECRET sem capability válida →
  `ValueError`. Assinar PUBLIC/INDIVIDUAL/RESTRICTED continua sendo só
  declaração (o conteúdo continua verificado na entrega, módulos 06/10/19).
  O default de `require_context` **não** foi alterado (fora do escopo: virar
  o default quebraria mundos standalone/legados — decisão documentada).
- `_deliver(..., authorization=None, ...)`: **re-valida a autorização
  guardada a cada entrega e a cada retry** — se a classe efetiva é acima de
  PUBLIC e a autorização guardada não é uma capability válida, a entrega vira
  recusa de conteúdo (só metadados, nunca entrada de retry). `retry_failed`
  desempacota as 3-tuplas e passa a autorização guardada a `_deliver`. A
  re-assinatura com conjunto menor continua revogando o acesso (módulo 15);
  a perda da autorização no retry é registada como `dropped_secret_failures`
  com motivo `authorization_lost`.

### 3. Quem emite a capability (lado do avaliador)

- `World` (`engine/world.py`): emite a sua própria capability privada no
  `__init__` (nunca exposta); `recent_events_for`, `finish_step`,
  `dispatch_reported_events` e `step` repassam `authorization`; os drenos
  internos usam a capability do mundo; `finish_step` publica o evento DEBUG
  `world.step` com ela; `emit_event(..., authorization=None)` repassa ao
  publish.
- `EpisodeRunner` (`engine/episode.py`): emite `self._evaluator_authorization`
  no `__init__` (o runner **é** o avaliador); passa-a aos construtores de
  `ObjectiveSystem` e `PhysicsSystem` e a `recorder.attach(...)`; o helper
  `_evaluator_events()` substitui os 11 sítios
  `self.world.recent_events_for(_EVALUATOR_ACCESS)`; `dispatch_reported_events`
  (2 sítios) e `dispatch_pending` (1 sítio) passam a capability.
  `_EVALUATOR_ACCESS = frozenset(AccessClass)` permanece como o conjunto
  declarado ("o quê"); a capability é o "quem".
- `ObjectiveSystem` (`engine/objectives.py`): `__init__` ganha
  `authorization=None` (guardado como `self._authorization`); os 8 sítios de
  `emit_event` MISSION_SECRET passam-na; os 4 sítios `recent_events_for`
  passam-na. `get_entity_for` inalterado (fora do escopo, ver Residual).
- `PhysicsSystem` (`engine/physics.py`): `__init__(bounds=None,
  authorization=None)`; os emits `goal.reached` e `zone.enter` (MISSION_SECRET
  quando a zona é GOAL) passam-na.
- `ScenarioSystem` / `EventCondition` (`engine/scenario.py`): **sem mudança**
  — só consomem eventos de conteúdo PUBLIC por nome (`entity.died` →
  `entity_id`, `goal.reached` → `zone_id`, ambos payloads PUBLIC), então a
  visão redigida basta.
- `EpisodeRecorder.attach(event_bus, authorization=None)`
  (`engine/recording.py`): o subscribe FULL agora passa a capability; sem ela
  o attach é recusado.
- `LiveRun` (`service/live_run.py`): emite a sua capability no `__init__` e
  passa-a em `_attach_collectors` (subscribe {PUBLIC, INDIVIDUAL, RESTRICTED}).
  `TemporalLiveRun.__init__` **não** chama `super().__init__()` (atribui os
  atributos ele próprio), então emite a capability no seu próprio `__init__`
  — sem isto `_attach_collectors` levantaria `AttributeError`.
- `CoreService` (`service/core_service.py`): emite a sua capability no
  `__init__` e passa-a ao `ObjectiveSystem` e ao `PhysicsSystem` que constrói
  em `_phases_test_start` (playtest manual — o serviço é operador/avaliador).
- `WorldPort` (`contracts.py`): a assinatura de `recent_events_for` no
  protocolo ganha `authorization: Any = None` + nota do módulo 23.

### 4. `collision.resolved`: participantes no payload, geometria na consequence

Durante a migração, o `ContactSensor` deixou de detectar colisões: o payload
de `collision.resolved` continha o vetor `normal` (lista de 2 floats), que a
classificação unificada trata como forma sensível (falha fechada, módulo 01) —
o evento inteiro virava MISSION_SECRET e, sem capability, o sensor recebia o
payload redigido. A correção é uma divisão por metades, não uma exceção na
classificação:

- `physics.py` publica agora os participantes no payload (`entity_a`,
  `entity_b`, `penetration`, `cause` — conteúdo PUBLIC) e a geometria na
  consequence (`{"normal": [x, y]}`). A redação é por metade (módulo 16):
  sem capability, o sensor vê os participantes e o avaliador (com capability)
  vê também a geometria.
- Nenhum leitor em `src` lia `payload["normal"]` — o `ScoreTracker` só lê
  `entity_a`/`entity_b`. O comentário em `episode.py:1219` que afirmava o
  contrário está desatualizado (o código nunca leu o normal).
- **Mudança intencional de comportamento, documentada em teste:** a visão
  padrão agora **conta** a colisão (os participantes são PUBLIC) mas **não
  vê** a geometria (`consequence == {"redacted": True}`). O teste do módulo 17
  em `test_musa_recent_events.py` foi atualizado de `collisions == 0` para
  `collisions == 1` na visão padrão, com o comentário reescrito e a asserção
  da consequence redigida.

### 5. Regra pré-existente que mordeu um teste (não é bug do módulo)

`classify_field("x", 1)` / `classify_field("y", 1)` é MISSION_SECRET pela
classificação unificada do módulo 01 (um campo `x`/`y` numérico isolado é
componente de coordenada). Um teste do módulo 23 que publicava `{"x": 1}` para
um handler PUBLIC era recusado por conteúdo — comportamento pré-existente,
idêntico sob o `_deliver` antigo. O payload do teste passou a
`{"marker": 1}`.

## Descoberta durante a migração (correção de produção)

**A capability morria no pickle/deepcopy.** A retomada de experimento
serializa a população inteira por pickle (`test_experiment_lifecycle.py`:
`pickle.dumps(population)` / `pickle.loads`) — mundos e barramentos incluídos.
O token é um `object()` privado do módulo: o deepcopy/pickle devolvia um
objeto distinto e `is_evaluator_authorization` falhava, então o `World`
restaurado levantava `ValueError` no `finish_step` (o evento DEBUG
`world.step`). Reproduzido isoladamente antes da correção (deepcopy e pickle
devolviam capability inválida; `finish_step` levantava `ValueError`).
Correção em `EvaluatorAuthorization`: `__copy__` / `__deepcopy__` devolvem
`self` e `__reduce__` re-emite a partir do token do módulo. Isto não cria
autoridade nova: quem despickla já executa código arbitrário (o pickle não é
fronteira de segurança), e só quem já detinha a capability a recupera. O token
estrangeiro continua recusado (teste mantido).

## Testes novos

`tests/test_musa_non_self_declared_authorization.py` — **18 testes**,
todos passando:

- Capability selada: token estrangeiro / `None` recusados;
  `is_evaluator_authorization` falso para frozenset/object/None; cópia e
  pickle da capability genuína continuam válidos (ver secção anterior).
- C1: `_dispatch_pending_full` recusado sem capability (None / frozenset) e
  funciona com ela; o dispatch público continua drenando/entregando sem
  capability.
- C2: subscribe FULL / {PUBLIC, RESTRICTED} recusado sem capability,
  PUBLIC-only funciona, FULL com capability recebe o segredo integral;
  `dispatch_pending_for(FULL)` redigido sem / integral com capability.
- D2: `recent_events_for(FULL)` redigido sem / integral com capability;
  `ContactSensor` continua a funcionar sem capability (`entity.died` → (1.0,),
  outro agente → (0.0,), evento secreto não gera falso contacto).
- D3: publish DEBUG / MISSION_SECRET recusado sem capability (bus padrão,
  bus com `require_context`, `world.emit_event`), funciona com capability;
  assinar PUBLIC/INDIVIDUAL/RESTRICTED não precisa de capability.
- Retry re-valida a autorização guardada: handler flaky com capability é
  retryado; re-assinatura só PUBLIC → sem re-entrega, `dropped_secret_failures`
  com motivo `authorization_lost`.
- `EpisodeRecorder` anexa com capability (persiste a visão redigida) e o
  attach sem capability é recusado.

## Migração de testes existentes (mudanças intencionais)

Padrão aplicado por ficheiro: `AUTH = issue_evaluator_authorization()` ao
nível do módulo (os testes atuam como avaliador) + `authorization=AUTH` nos
sítios de subscribe com conjunto restrito, publish DEBUG/MISSION_SECRET e
leitura de visão integral. Re-subscrições só PUBLIC ficam sem capability
(é o cenário "autorização perdida"). Ficheiros migrados:

`test_event_failure_journal.py`, `test_musa_error_message_redaction.py`,
`test_musa_retry_queue.py`, `test_musa_dispatch_pending_return.py`,
`test_musa_eventbus_content_check.py`, `test_musa_eventbus_journal_redaction.py`,
`test_musa_recent_events.py`, `test_musa_episode_recorder.py`,
`test_musa_alternate_spatial_representations.py`,
`test_musa_envelope_identifiers.py`, `test_musa_data_boundary_audit.py`,
`test_objective_conditions.py`,
`test_interactions_scenario_sensors_physics.py`, `test_event_envelope.py`,
`test_musa_access_class.py`, `test_scenario_interaction_actions.py`,
`test_shared_objective_system.py`.

Armadilha encontrada na migração: substituição em bloco pode duplicar o
argumento (`authorization=AUTH, authorization=AUTH` → `SyntaxError: keyword
argument repeated`) — substituir sempre o padrão mais específico primeiro e
conferir as contagens.

## Testes executados

- Sonda `/tmp/m23_probe.py`: 13/13 FECHADO/OK após a correção (ver tabela acima).
- Testes novos do módulo: 18 passed.
- Suíte completa: **2.672 passed, 66 subtests passed, 0 falhas** (base após o
  módulo 22: 2.654; +18 testes novos). Nenhum teste foi removido, nenhuma
  verificação desativada.

## Arquivos alterados

**Produção (9):**

- `src/neural_link_game/engine/events.py` — capability, `subscribe` /
  `_deliver` / `publish` / `dispatch` / `authorized_event_view`,
  `__copy__` / `__deepcopy__` / `__reduce__` da capability.
- `src/neural_link_game/engine/world.py` — capability privada do mundo,
  repasse de `authorization` em `recent_events_for` / `finish_step` /
  `dispatch_reported_events` / `step` / `emit_event`.
- `src/neural_link_game/engine/episode.py` — capability do runner,
  `_evaluator_events()`, repasse em `ObjectiveSystem` / `PhysicsSystem` /
  `recorder.attach` / `dispatch_reported_events` / `dispatch_pending`.
- `src/neural_link_game/engine/objectives.py` — `authorization` no construtor
  e nos 8 emits MISSION_SECRET + 4 leituras.
- `src/neural_link_game/engine/physics.py` — `authorization` no construtor e
  nos emits `goal.reached` / `zone.enter`; divisão por metades de
  `collision.resolved` (normal → consequence).
- `src/neural_link_game/engine/recording.py` — `attach(event_bus,
  authorization=None)`.
- `src/neural_link_game/service/live_run.py` — capability do `LiveRun` e do
  `TemporalLiveRun`, repasse em `_attach_collectors`.
- `src/neural_link_game/service/core_service.py` — capability do serviço,
  repasse ao `ObjectiveSystem` / `PhysicsSystem` do playtest manual.
- `src/neural_link_game/contracts.py` — `authorization` no protocolo
  `WorldPort.recent_events_for`.

**Testes (18):** o ficheiro novo acima + os 17 ficheiros migrados listados na
secção anterior.

**Relatório:** este ficheiro.

## Limitações restantes

- **O papel do avaliador não é privacidade de processo.** Código em processo
  determinado pode importar `issue_evaluator_authorization` ou ler atributos
  privados (`world._evaluator_authorization`). A capability fecha a
  auto-autorização pela API pública e torna o papel auditável; não é um
  limite criptográfico nem de processo (C3, como nos módulos 13–15/17/20).
- **Fora do escopo (registar como seguimento):** os pontos de acesso a
  entidades (`get_entity_for` / `entities_for` / `remove_entity_for` /
  `set_transform_for` / `get_transform_for` com frozensets) são da mesma
  família, mas outra superfície — não eram achados confirmados de C1/C2/D2/D3.
  Um sensor com o mundo pode continuar a chamar
  `world.get_entity_for("goal", frozenset(AccessClass))` — esse caminho era o
  desenho de conjunto declarado do módulo 20, não um dos achados confirmados
  deste módulo. O tipo de capability é reutilizável para um módulo de
  seguimento.
- **`require_context` continua só presença/tipo por default.** A decisão de
  não virar o default foi deliberada (mundos standalone/legados); a assinatura
  de classe restrita é agora travada pela capability, que é o controlo
  relevante.
- **A visão padrão conta colisões.** É consequência intencional da divisão por
  metades (secção 4): os participantes são PUBLIC. A geometria (normal)
  continua oculta sem capability.
- **Clip silencioso não se aplica aqui;** a recusa é sempre observável
  (`ValueError`), nunca silenciosa — um produtor ou leitor sem o papel falha
  alto em vez de receber dados degradados.
