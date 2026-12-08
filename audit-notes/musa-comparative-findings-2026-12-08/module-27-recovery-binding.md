# Módulo 27 — Vínculo de persistência e recuperação a experimento/mapa

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `12e9799abe510587e13d40d3e754c4ad11574652`
**Data:** 2026-12-08
**Problemas:** F3, F4, F5 (`consolidacao-04-adversarial-def.md`) + C-1 (`consolidacao-03-integracao.md`)
**Status:** RESOLVIDO (F3, F4, F5, C-1) — com residuais documentados abaixo

## Problema original

Quatro falhas confirmadas pela auditoria de consolidação, todas no mesmo tema:
persistência e recuperação sem vínculo com o experimento/mapa de origem.

- **F3 — `World.restore` repõe o mundo de outro mapa/experimento sem vínculo.**
  Mundo A com objetivo em (137, 211) → `snapshot()`; mundo B com objetivo em
  (1, 1) → `B.restore(snapshot_de_A)` → o objetivo de B vira (137, 211), sem
  erro. `WorldSnapshot` só tinha `tick`, `entities`, `event_sequence` — sem
  `experiment_id`, `map_id`, `phase_id` ou digest. O `restore` substituía
  `_entities` por atacado. O portão `get_entity` continuava valendo depois
  (módulo 20), mas o mundo restaurado era o mundo ERRADO.
- **F4 — journal do EventBus restaurado noutro experimento re-entrega evento
  PUBLIC.** Bus A: handler `handler_h` falha num evento PUBLIC
  `{"origin": "exp-A", "marker": "X-7711"}` → `failures_snapshot()` (1 falha;
  o snapshot carrega o `experiment_id` do evento, mas com valor `None` — o
  bus foi criado sem contexto). Bus B (novo): `restore_failures_snapshot`
  + handler de mesmo `__qualname__` (`handler_h`, outra função, outro
  experimento) + `retry_failed()` → o handler de B recebe
  `{'origin': 'exp-A', 'marker': 'X-7711'}`; 0 falhas restantes. O retry
  localiza o handler PELO NOME, e o snapshot não tinha identidade de
  experimento/mapa para validar.
- **F5 — repositórios sem contexto não validam namespace.** Leitura direta do
  SQLite (`episode-memory.sqlite3`, `record_json` v1) devolve `goal_distance
  307` e a célula de B em claro — qualquer código/processo com o caminho do
  arquivo lê o segredo (bytes antigos não reescritos por princípio, residual
  documentado). `FileIndividualRepository` sem `experiment_id`/`namespace`
  carrega um snapshot de `exp-A`/`ns-A` sem protesto; com contexto, recusa
  (`PersistenceError: Snapshot pertence a outro experiment_id`). O mesmo
  padrão em `EpisodeMemoryRepository._validate_loaded_experiment` e
  `FileGenerationCheckpointRepository._validate_experiment`: a validação só
  existe quando o repositório é construído COM contexto — o default `None` é
  aberto. Atenuante verificado: em produção o `CoreService` constrói os
  repositórios COM `experiment_id`; `FileIndividualRepository` não tem
  chamadores em `src` (só testes) — o risco é latente, não um caminho ativo
  de produção.
- **C-1 — a regra INDIVIDUAL owner==recipient (módulo 09) só vale no caminho
  de memória/chat.** `is_deliverable()` só é usada em `read_messages` e
  `sanitize_for_agent`. `_deliver` NÃO a chama; `subscribe()` não tem
  parâmetro `recipient_id`; o envelope `WorldEvent` NÃO tem campo de
  destinatário. Qualquer handler com INDIVIDUAL no conjunto recebe TODOS os
  eventos INDIVIDUAL daquele bus. Hoje mascarado pela topologia (buses por
  membro; únicos assinantes: coletor do operador por membro e o auditor
  EpisodeRecorder). Qualquer futuro consumidor de bus partilhado, ou handler
  assinado em vários buses de membros, receberia eventos INDIVIDUAL alheios.

Refutados pela mesma auditoria (não corrigidos aqui, registados como
contexto): **R2** (o journal restaurado NÃO ressuscita payload secreto —
falha MISSION_SECRET vira `failures: []` + `excluded_secret_failures: 1`;
snapshot artesanal com evento PUBLIC declarado carregando segredo vira 0
falhas restauradas — o restore filtra por classe de CONTEÚDO, não por
declaração); **R3** (snapshot v1 de indivíduo com sensor de objetivo NÃO
ressuscita B — `GoalVectorSensor` proibido, `proximity` para `goal`
proibido); **R5** (`RunRecoveryJournal` não é canal de segredo — só
identificadores).

## Causa raiz

- **F3:** o snapshot era só estado (tick + entidades + sequência), sem
  identidade de origem e sem integridade — nada distinguia "restart do mesmo
  mundo" de "mundo de outro experimento".
- **F4:** o journal era só conteúdo (falhas + recusas + descartes), sem
  identidade do bus de origem; e o retry resolve o handler pelo nome, que é
  reutilizável entre experimentos.
- **F5:** os três validadores tinham a mesma forma — `if
  self.experiment_id is None: return` — o default sem escopo era aberto em
  vez de fechado.
- **C-1:** o envelope não modelava o destinatário, então a regra
  owner==recipient não tinha onde viver no bus.

## Reprodução (antes de corrigir)

Sonda `/tmp/m27_probe.py` (B = (137, 211); marker `X-7711`). Antes de
qualquer correção, os 4 checks estavam **REPRODUZIDO**:

- F3: restore cruzado repõe B em (137, 211) sem erro;
- F4: retry noutro bus re-entrega o evento de exp-A (marker `X-7711`);
- F5: repositório sem `experiment_id` carrega snapshot de exp-A/ns-A;
- C-1: handler de agent-b recebe o evento INDIVIDUAL de agent-a (controle:
  o handler de agent-a recebe o seu).

Depois da correção, os 4 checks estão **FECHADO**, e os controles passam
(restart do mesmo mundo aceite; recuperação num mundo vazio aceite e com
escopo adoptado; mesmo bus restaura o seu journal; repositório com o
contexto certo carrega; legado sem ids carrega sem contexto; handler do
dono recebe; auditor recebe).

## Solução

### F3 — snapshots com carimbo de escopo (`engine/world.py`, `engine/episode.py`)

- `_entities_digest(entities)`: sha256 sobre JSON canónico de resumos
  ordenados `(entity_id, entity_type, posição arredondada a 9 casas,
  rotação, escala, enabled)`. Cobre identidade/tipo/transform/enabled — a
  parte que decide onde está B. Componentes NÃO incluídos (sem serialização
  canónica): o digest detecta adulteração ao nível da entidade, não uma
  auditoria completa do estado.
- `WorldSnapshot` ganha `world_id: str = ""`,
  `experiment_id/episode_id/phase_id/phase_revision: str | None = None`,
  `entities_digest: str = ""` (todos com default — construção compatível).
- `World.__init__` ganha `self._world_id = uuid.uuid4().hex` (sobrevive a
  pickle/deepcopy como atributo comum; um mundo novo tem sempre um id novo),
  `self._phase_id` / `self._phase_revision`, e `self._restore_log: tuple = ()`
  (+ propriedade `restore_log` — o journal do mundo com os restores aceites,
  cada entrada `{tick, world_id, experiment_id, episode_id, phase_id,
  phase_revision, entities_digest}`).
- `configure_event_context` estendido com `phase_id` / `phase_revision`
  (validados como os outros); o `EpisodeRunner` passa
  `phase_id=phase.phase_id, phase_revision=phase.revision` na construção.
- `snapshot()` carimba world_id + experimento/episódio/fase/revisão + digest.
- `restore()` — regra, por ordem: (0) digest primeiro (snapshot adulterado
  recusado seja qual for o alvo); (1) mesmo `world_id` → sempre permitido
  (restart de fase do mesmo mundo); (2) divergência de escopo em qualquer
  dimensão onde ambos os lados conhecem um valor (experiment_id, episode_id,
  phase_id, phase_revision) → `ValueError`; (3) snapshot com escopo + alvo
  sem escopo + alvo NÃO vazio → recusa; (3b) snapshot com escopo + alvo
  vazio (sem entidades, tick 0) → permitido, e o alvo ADOPTA o escopo do
  snapshot; (4) ambos sem escopo + alvo não-vazio, outro objecto → recusa
  (é a sonda da auditoria); (4b) ambos sem escopo + alvo vazio → permitido.
  Um snapshot SEM carimbo (legado/construído à mão: world_id vazio, sem
  digest) é tratado como sem escopo e cai nas regras 3/4. `restore()` levanta
  `TypeError` para não-`WorldSnapshot`. O corpo antigo foi para
  `_apply_restore(snapshot)` (cheque de id duplicado, substituição de
  entidades, tick, `clear_pending`, `restore_sequence`,
  `_reset_tick_baseline` (M21), `_recent_events = ()`, append ao
  `_restore_log`).
- **Restrição que moldou a regra:** `test_world_snapshot_restore_keeps_the_gate`
  restaura num mundo VAZIO como comportamento de recuperação legítimo —
  por isso o vínculo é por ESCOPO, não por identidade de objecto apenas. A
  sonda da auditoria e esse teste são estruturalmente idênticos (ambos sem
  escopo), excepto que o alvo da sonda já tem uma entidade de objetivo —
  daí a permissão para alvo vazio e a recusa da regra 4 para alvo não-vazio
  sem escopo.

### F4 — journal vinculado ao bus (`engine/events.py`)

- `EventBus.__init__` define `self._bus_id` — uuid hex com os dígitos
  traduzidos para letras (`str.maketrans("0123456789", "abcdefghij")`):
  alfabeto só de letras porque o id é opaco e o snapshot do journal é
  despejado em asserções de ausência de segredo que procuram os trios
  "137"/"211"/"307" — um hex com dígitos daria falso positivo aleatório
  (~1,5% dos ids, provado em sonda: 3 em 200). A entropia é a mesma (128
  bits); só o alfabeto muda. Verificado: 0 em 2000 ids gerados.
- `failures_snapshot()` carimba `"bus_id"`, `"experiment_id"` e
  `"episode_id"`. O carimbo de experimento/episódio usa a **visão redigida**
  do primeiro evento (`_redacted_event`) — um `experiment_id` que denota B
  (`"exp-goal-137-211"`) vira `None` no carimbo, como já vira na visão da
  falha; o journal nunca expõe em claro um identificador que a redação
  removeu. (A primeira versão carimbava o evento cru — o teste
  `test_snapshot_does_not_resurrect_redacted_identifiers` apanhou o vazamento
  no dump do snapshot; corrigido para a visão redigida.)
- `restore_failures_snapshot(data)` recusa (`ValueError`) quando
  `data.get("bus_id")` está presente e difere do `self._bus_id`. Snapshots
  legados SEM `bus_id` são aceites como antes — o vínculo protege contra o
  restauro no bus errado, não contra a falsificação do journal (quem segura
  o journal e o adultera já segura o bus). O `experiment_id`/`episode_id`
  carimbados são proveniência para auditoria; o bus não guarda contexto
  próprio, então não são verificados aqui.
- **Correção de contabilidade encontrada pelo caminho (retry):** no
  `retry_failed`, um desfecho `"refused_declared"` só gerava registo de
  descarte quando a classe EFETIVA não era PUBLIC — mas a classe efetiva é
  calculada a partir de conteúdo+envelope, não da classe declarada. Um
  evento INDIVIDUAL de conteúdo PUBLIC (ex.: `discovery.new`) recusado no
  retry por mudança de destinatário desaparecia da fila sem registo — perda
  silenciosa. A condição passou a contar também a classe DECLARADA
  (`effective_class is not PUBLIC or event.access_class is not PUBLIC`), e
  a classe registada no descarte é o máximo entre declarada e efetiva. O
  comportamento para eventos MISSION_SECRET (caso do módulo 23) é idêntico
  ao anterior.

### F5 — repositórios sem escopo falham fechados (3 validadores)

Em cada um dos três validadores, quando o repositório é construído SEM
escopo e o documento/linha TEM escopo → recusa. Repositório sem escopo +
documento sem escopo (legado) → permite (nada a validar). Repositório com
escopo: comportamento inalterado (divergência → recusa; documento legado →
`allow_legacy` ou recusa). Escopo parcial mantém o comportamento existente
para a dimensão não declarada. NÃO há flag de escape `allow_unscoped` — a
tarefa diz falhar fechado; quem precisa ler dados de outro experimento
constrói o repositório COM esse `experiment_id`.

- `FileIndividualRepository._validate_context`
  (`persistence/individual_repository.py`): repositório sem escopo +
  documento com `experiment_id` ou `namespace` → `PersistenceError`.
  O `_validate_context` partilhado é chamado por `save` E `load` — a regra
  falha-fechado vale também na escrita (um repositório sem escopo não pode
  escrever dados com escopo que não consegue validar).
- `EpisodeMemoryRepository._validate_loaded_experiment`
  (`persistence/experience_repository.py`): repositório sem escopo + linha
  com `experiment_id` → `ValueError`.
- `FileGenerationCheckpointRepository._validate_experiment`
  (`persistence/generation_checkpoint_repository.py`): repositório sem
  escopo + checkpoint com `experiment_id` → `PersistenceError`.
- A reescrita opt-in de ficheiros legados (v1 → v2 redigido, com backup),
  sugerida pela auditoria, NÃO foi implementada — reescreve a história, o
  que a missão proíbe; registada como decisão pendente do utilizador no
  relatório final.

### C-1 — `recipient_id` no envelope (`engine/events.py`, `engine/world.py`, `engine/carry.py`, `engine/episode.py`, `service/live_run.py`)

- `WorldEvent` ganha `recipient_id: str | None = None` como ÚLTIMO campo do
  dataclass (depois de `provenance`) — todas as construções posicionais
  existentes continuam a funcionar. `"recipient_id"` entra em
  `ENVELOPE_IDENTIFIER_FIELDS` (classificado/redigido por valor como
  `actor_id`, via `_envelope_class` / `_redacted_event`); viaja em `to_dict`
  / `from_dict` (dicts legados sem a chave lêem `None`).
- `publish` ganha `"recipient_id"` no conjunto de metadados permitidos;
  `World.emit_event` ganha o parâmetro e repassa-o.
- `subscribe(..., recipient_id=None)`: a identidade para quem esta
  assinatura recebe conteúdo INDIVIDUAL; validado (texto não vazio quando
  dado); guardado como 4.º elemento da tupla — actualizados os sítios de
  3-tuplas: re-assinatura, `unsubscribe`, os dois loops de
  `_dispatch_pending_full`, o unpacking de `retry_failed` e a anotação de
  tipo de `_handlers`.
- `_deliver` ganha o parâmetro `recipient_id` (o da assinatura). Regra
  INDIVIDUAL: quando a entrega é INDIVIDUAL (declarada ou efetiva) E a
  assinatura tem `recipient_id` não-None E `event.recipient_id !=
  recipient_id` da assinatura → recusa silenciosa, devolve
  `"refused_declared"` (endereçamento, não evento de segurança — sem registo
  no journal; o handler simplesmente não é o destinatário). Uma assinatura
  com `recipient_id=None` + capability válida é o AUDITOR (recebe todo o
  INDIVIDUAL — é assim que o EpisodeRecorder continua a funcionar). Um
  detentor de capability COM `recipient_id` fica vinculado a esse
  destinatário. Handlers sem capability nunca recebem conteúdo INDIVIDUAL de
  qualquer forma (M23) — por isso o âmbito operativo da regra é os
  detentores de capability. Um evento INDIVIDUAL com `recipient_id=None`
  (o publicador não o declarou) só chega ao auditor — falha fechada. Ordem
  no `_deliver`: depois do cheque de classe declarada, calcula
  conteúdo/envelope/efetiva, depois o cheque de destinatário, depois o
  cheque de capability/conteúdo, depois `handler(event)`.
- Os 9 sítios de publicação INDIVIDUAL passam `recipient_id`: `carry.py` ×3
  (`recipient_id=agent.entity_id`: `item.picked_up`/`item.dropped`/
  `item.pushed`); `episode.py` ×6 (`recipient_id=self.agent_id`:
  `memory.action_replayed` coletiva e episódica,
  `collective_map_message.accepted/ignored`,
  `collective_publication.expired`, `collective_publication.<decision>`,
  `discovery.new`/`discovery.known`).
- Coletor do LiveRun (`service/live_run.py::_attach_collectors`): passa
  `recipient_id=member_id` (defesa em profundidade — o bus dele já é por
  membro; com capability + recipient fica vinculado ao seu membro).
  `EpisodeRecorder.attach`: SEM alteração (assina FULL + capability, sem
  recipient_id → auditor).
- `authorized_event_view` (visões de `dispatch_pending`/`recent_events`)
  NÃO mudou — a visão devolvida é a visão autorizada do chamador (M23); a
  regra de destinatário governa a ENTREGA a handlers. Fronteira deliberada:
  um chamador com capability é o avaliador, o mesmo modelo de confiança do
  bypass do auditor. O `recipient_id` continua visível na visão redigida
  como o `actor_id` (identidade de envelope; em todos os publicadores
  atuais é igual ao actor id, por isso não acrescenta informação nova).

## Arquivos alterados

Produção (9):

- `src/neural_link_game/engine/world.py` — carimbo de escopo no snapshot,
  `world_id`, `restore_log`, regra de `restore`, `phase_id`/`phase_revision`
  no contexto.
- `src/neural_link_game/engine/events.py` — `bus_id` (F4), carimbo do
  journal + recusa por `bus_id`, `recipient_id` no envelope/assinatura/
  entrega/retry, correção da contabilidade de descarte no retry.
- `src/neural_link_game/engine/episode.py` — contexto de fase no mundo;
  `recipient_id=self.agent_id` nos 6 sítios INDIVIDUAL.
- `src/neural_link_game/engine/carry.py` — `recipient_id=agent.entity_id`
  nos 3 sítios INDIVIDUAL.
- `src/neural_link_game/service/live_run.py` — coletor com
  `recipient_id=member_id`.
- `src/neural_link_game/persistence/individual_repository.py` — F5.
- `src/neural_link_game/persistence/experience_repository.py` — F5.
- `src/neural_link_game/persistence/generation_checkpoint_repository.py` — F5.
- (nenhum ficheiro de produção adicional)

Testes (11):

- `tests/test_musa_recovery_binding.py` — novo, 20 testes (F3: 6, F4: 4,
  F5: 5, C-1: 5).
- `tests/test_event_failure_journal.py` — migração intencional: round-trip
  do journal no mesmo bus (restore aditivo; contagens ajustadas).
- `tests/test_musa_eventbus_content_check.py` — migração intencional:
  round-trip de recusas no mesmo bus (2 recusas após restore aditivo).
- `tests/test_musa_eventbus_journal_redaction.py` — migração intencional:
  3 testes de round-trip no mesmo bus (contagens aditivas).
- `tests/test_musa_data_boundary_audit.py` — migração intencional:
  `test_secret_content_failure_is_excluded_from_snapshot` restaura no
  mesmo bus (nada ressuscitado; retry após unsubscribe descarta).
- `tests/test_musa_error_message_redaction.py` — migração intencional:
  round-trip no mesmo bus; sem alteração de asserções de segredo.
- `tests/test_musa_retry_queue.py` — migração intencional: 2 testes de
  round-trip no mesmo bus (falhas e registos de descarte, contagens
  aditivas).
- `tests/test_musa_envelope_identifiers.py` — migração intencional:
  `test_snapshot_does_not_resurrect_redacted_identifiers` restaura no
  mesmo bus (o retry entrega primeiro a original integral ao handler
  autorizado, depois a cópia restaurada redigida).
- `tests/test_event_envelope.py` — migração intencional: `to_dict()`
  esperado ganha `"recipient_id": None`.

Relatório: `audit-notes/musa-comparative-findings-2026-12-08/module-27-recovery-binding.md` (este ficheiro).

## Testes novos (20, todos a passar)

`tests/test_musa_recovery_binding.py`:

- F3 (6): restore cruzado recusado (B continua (1, 1) no alvo); restart do
  mesmo mundo aceite; recuperação num mundo vazio aceite e adopta o escopo
  (`experiment_id`/`episode_id`/`phase_id`/`phase_revision`); divergência
  de escopo recusada; digest adulterado recusado; restore registado no
  `restore_log` (world_id + digest).
- F4 (4): restore de journal noutro bus recusado (`ValueError`, 0 falhas no
  bus B); mesmo bus restaura o seu journal e o retry funciona (marker
  `X-7711` re-entregue no bus de origem); snapshot legado sem `bus_id`
  continua a restaurar; snapshot carrega proveniência
  (`experiment_id`/`episode_id`).
- F5 (5): repositório de indivíduos sem contexto recusa snapshot de
  exp-A/ns-A (`PersistenceError`); continua a carregar legado sem ids;
  continua a recusar cross-experiment com contexto; repositório de
  checkpoints sem contexto recusa checkpoint de exp-A; continua a carregar
  legado sem ids.
- C-1 (5): INDIVIDUAL só chega ao destinatário correspondente (handler de
  agent-b: 0; de agent-a: 1; auditor: 1); INDIVIDUAL sem `recipient_id` no
  envelope só chega ao auditor; cheque de destinatário reaplicado no retry
  (re-assinar com outro destinatário → sem re-entrega, falha some com
  registo de descarte `authorization_lost`); `subscribe` recusa
  `recipient_id` em branco; round-trip do envelope preserva `recipient_id`.

## Testes executados

- Sonda `/tmp/m27_probe.py`: 4 checks FECHADO após a correção (todos os
  controlos passam).
- Novo ficheiro: 20 passed.
- Ficheiros afectados (migrações): 97 passed (failure journal, content
  check, journal redaction, data boundary, recovery binding), depois 198
  passed nos restantes ficheiros afectados.
- Suíte completa: **2.728 passed, 68 subtests passed, 0 falhas** (191.85s,
  execução final limpa após a correção do `to_dict()` do envelope).

## Descobertas durante a migração (registadas como parte do módulo)

1. **O `bus_id` aleatório quebrava asserções de ausência de segredo.**
   Um uuid hex contém "137"/"211"/"307" em ~1,5% dos casos (provado: 3 em
   200 snapshots). O teste `test_bare_secret_numbers_without_delimiters_are_not_exposed`
   passou a falhar de forma intermitente (1 em 6–12 execuções). Causa provada:
   o `bus_id` no dump do snapshot. Correção na origem: alfabeto só de letras
   para o `bus_id` (ver F4 acima); verificado 0 em 2000 ids. A mesma classe
   de falso positivo já tinha sido tratada no módulo 26 (timestamp de parede
   e `record_id` hex) — a lição é a mesma: identificadores opacos aleatórios
   não podem ser despejados inteiros em asserções que procuram trios de
   dígitos. O `world_id` e os digests sha256 mantêm hex — nenhum teste os
   despeja em asserções de segredo.
2. **O carimbo de experimento do journal vazava o identificador secreto.**
   A primeira versão de `failures_snapshot()` carimbava
   `first_event.experiment_id` cru — e o teste de envelope usa
   `experiment_id="exp-goal-137-211"` (deliberadamente secreto). O dump do
   snapshot continha "137". Corrigido: o carimbo usa a visão redigida.
3. **Contabilidade de descarte no retry era cega à classe declarada** (ver
   F4 acima): um evento INDIVIDUAL de conteúdo PUBLIC recusado no retry
   desaparecia sem registo. Corrigido no `retry_failed` (a classe declarada
   também conta para o descarte).

## Limitações restantes

- **O arquivo integral continua a existir.** `_read_all_messages_unfiltered`
  (M24) e o depósito durável continuam a existir por desenho; os bytes
  históricos v1 continuam crus em disco (append-only, por princípio). A
  fronteira fechada aqui são as superfícies de leitura/restauro, não o
  armazenamento cru.
- **O vínculo do journal é contra o restauro no bus errado, não contra a
  falsificação.** Quem segura o journal pode remover o `bus_id` (vira
  "legado" e é aceite) — o vínculo não é uma prova criptográfica. O
  `experiment_id`/`episode_id` carimbados são proveniência, não verificação
  (o bus não guarda contexto próprio).
- **Um bus reutilizado entre experimentos restauraria o journal do
  experimento anterior** (mesmo `bus_id`). O operador não deve reutilizar
  um bus entre experimentos; os eventos no journal são só PUBLIC de qualquer
  forma.
- **O digest do snapshot cobre entidades, não componentes.** Uma adulteração
  só nos componentes de uma entidade não é detectada pelo digest.
- **`_messages` e os atributos privados continuam acessíveis por convenção
  Python** (fronteira do processo, como C3): a superfície pública filtra; o
  acesso direto ao atributo não é impedido.
- **A visão de `dispatch_pending`/`recent_events` não aplica o
  destinatário** (fronteira deliberada, ver C-1): um chamador com capability
  é o avaliador.
- **Reescrita opt-in de ficheiros legados (v1 → v2 redigido, com backup)
  NÃO implementada** — decisão pendente do utilizador (reescreve a história).
- **O `world_id` não impede a falsificação do snapshot**: quem constrói um
  `WorldSnapshot` à mão com o `world_id` do alvo e o digest correcto pode
  restaurar — o vínculo é contra a confusão acidental/operacional, não
  contra um adversário com acesso total ao processo (fronteira do processo).

## Tabela (actualização)

| Item | Antes | Depois |
|---|---|---|
| F3 — restore cruzado | CONFIRMADO | **RESOLVIDO** |
| F4 — journal restaurado noutro experimento | CONFIRMADO | **RESOLVIDO** |
| F5 — repositórios sem contexto | CONFIRMADO | **RESOLVIDO** |
| C-1 — INDIVIDUAL sem destinatário no bus | CONFIRMADO | **RESOLVIDO** |
| R2/R3/R5 | REFUTADO (auditoria) | sem alteração |
