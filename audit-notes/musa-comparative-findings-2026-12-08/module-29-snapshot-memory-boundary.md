# Módulo 29 — World.snapshot() e retenção em memória

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `ad538b5ef4d343f18f51dab71a228e65ccdfd4c3`
**Data:** 2026-12-08
**Problemas:** C3, C4 (`consolidacao-04-adversarial-abc.md`)
**Status:** C4 RESOLVIDO · C3 DELIMITADO (fronteira do processo, documentada — não declarada fechada)

## Problema original

- **C4 — `World.snapshot()` integral contém B com posição.** Mundo com
  entidade-objetivo em (137, 211) → `snapshot().entities == [('goal',
  Vector2(x=137.0, y=211.0))]`; o `repr` do snapshot imprime a posição em
  claro. Controles que funcionam: `world.entities` padrão exclui B (`[]`) e
  `get_entity("goal")` sem autorização levanta `ValueError` — o portão de
  entidades do módulo 20 está correto; o snapshot é que é uma segunda porta,
  integral por desenho para o avaliador (`engine/runner.py:40`,
  `engine/objectives.py:475`). Correção sugerida pela auditoria: oferecer
  `snapshot()` redigido por padrão (sem a entidade-objetivo ou com o seu
  transform zerado) e um `snapshot_for(token)` integral só para o avaliador;
  auditar e fixar a lista de chamadores autorizados em vez de confiar na
  convenção.
- **C3 — fila interna, journal de falhas e `_recent_events` guardam o evento
  inteiro.** `bus._queue` antes do despacho:
  `[{'goal_distance': 307, 'cell': {'x': 137, 'y': 211}}]`; após handler
  autorizado falhar, `bus._failures[0].event.payload` é o payload secreto
  integral; `world._recent_events` após `finish_step(FULL)`: evento secreto
  integral. Controle: as superfícies públicas redigem — `bus.failures`
  devolve `[{'redacted': True}]` e `world.recent_events` padrão devolve o
  marcador. Ou seja: o segredo está íntegro em três objetos alcançáveis por
  atributo, e só as propriedades o escondem. É a "fronteira do processo"
  documentada nos módulos 13–15/17/20 — aqui reproduzida como acesso real,
  não como afirmação de arquitetura. Correção sugerida: não guardar o evento
  integral onde ele não é necessário (fila de retry só com metadados + blob
  selado, reidratado só no retry autorizado); ou aceitar formalmente o modelo
  "qualquer código em processo com a referência vê B" e documentar quais
  componentes podem segurar a referência (cérebros e sensores, não).
- Contexto (C6b, mesma constatação): `WorldEvent.to_dict()` devolve o evento
  integral a quem segura o objeto — mas quem segura o objeto já tem
  `.payload` direto, então o `to_dict` não acrescenta um canal novo; é a
  mesma fronteira do processo. `publish`/`emit_event` também devolvem o
  objeto integral ao produtor (que já conhece o conteúdo que publicou).

## Causa raiz

- **C4:** `snapshot()` era integral por desenho e restaurável por qualquer
  detentor do mundo — sem parâmetro de autorização e sem distinção entre a
  visão e o estado restaurável.
- **C3:** a entrega e o retry precisam do evento integral em memória (o
  handler lê o conteúdo; o retry re-entrega o mesmo evento). A retenção é
  estrutural ao desenho, não um descuido local — por isso o módulo 29 a
  delimita e mede, em vez de fingir fechá-la.

## Reprodução (antes de corrigir)

Sonda `/tmp/m29_probe.py` (B = (137, 211); `goal_distance` = 307). Antes de
qualquer correção:

- **C4 (3 checks REPRODUZIDO):** `snapshot().entities` contém B em
  (137, 211); o `repr` do snapshot imprime B em claro; o snapshot padrão é
  restaurável num mundo vazio (a segunda porta integral).
- **C3 (3 checks REPRODUZIDO, por desenho):** `bus._queue` guarda o evento
  integral antes do despacho; `bus._failures[0].event` guarda o payload
  secreto integral; `world._recent_events` guarda o evento secreto
  integral. Controlos: as superfícies públicas redigem (`bus.failures` →
  `{'redacted': True}`; `world.recent_events` padrão → marcador).

Depois da correção: os 3 checks C4 estão **FECHADO** (o snapshot padrão
exclui B e não é restaurável; `snapshot_for` sem capability é recusado; o
integral com capability restaura B). Os 3 checks C3 continuam
**REPRODUZIDO** — é a fronteira do processo, deliberadamente não fechada
por API; o que o módulo prova sobre ela são os seus limites (ver Testes).

## Solução

### C4 — snapshot redigido por padrão, integral só para o avaliador

- `WorldSnapshot` ganha o campo `redacted: bool = False` (último, com
  default — construções existentes não mudam).
- `World.snapshot()` passa a devolver a **visão redigida**: as entidades de
  objetivo são excluídas — a mesma regra da propriedade `entities`
  (módulo 20, `is_goal_entity`) — e o snapshot vem marcado `redacted=True`.
  O digest é calculado sobre a lista visível (auto-consistente). O `repr`
  não imprime B.
- `World.snapshot_for(authorization)` devolve o snapshot **integral**
  (`redacted=False`) só com a capability válida do avaliador; sem ela, a
  recusa é observável (`ValueError`). A capability interna do mundo NUNCA é
  usada aqui — cada chamador apresenta a sua própria (usá-la serviria o
  chamador, não o mundo).
- `World.restore()` recusa snapshots redigidos (`ValueError`, antes do
  cheque de digest — o digest da visão redigida é auto-consistente, por
  isso o motivo tem de ser o flag): um snapshot redigido não é o mundo
  inteiro e não é restaurável.
- Chamadores legítimos auditados e fixados (eram 2, ambos do avaliador):
  - `SimulationRunner` (`engine/runner.py`): ganha a sua própria capability
    em `__init__` e usa `snapshot_for` em `start()` (o restart repõe o
    mundo inteiro, incluindo B).
  - `ManualPhaseSession` (`engine/objectives.py`): ganha o parâmetro
    `authorization` e usa `snapshot_for`; o `CoreService` (playtest manual)
    passa a sua capability (`service/core_service.py:345`).
  - `service/core_service.py:688` (`session.live.snapshot()`) NÃO é
    `WorldSnapshot` — é o frame do LiveRun; fora do âmbito.

### C3 — fronteira do processo delimitada (sem fingir fecho)

Decisão documentada: **nenhuma redução adicional é viável sem quebrar a
entrega ou o retry** — e as reduções que existem já estavam aplicadas:

- `bus._queue`: o evento integral é necessário para a entrega (o handler lê
  o conteúdo). A fila é transitória: esvazia-se no `dispatch_pending`.
- `bus._failures`: o retry re-entrega o MESMO evento — sem ele não há retry.
  O limite de retenção do módulo 15 já se aplica: falhas de conteúdo
  não-PUBLIC são descartadas após `_MAX_SECRET_FAILURE_ATTEMPTS = 3`
  tentativas falhadas, com registo SÓ METADADOS; o evento integral sai de
  `_failures`. Um teto de CONTAGEM de falhas foi considerado e rejeitado:
  descartaria falhas retryáveis que nunca foram tentadas, quebrando o
  retry — o teto por tentativas (já existente) é o limite correcto.
- `world._recent_events`: guarda só os eventos do tick actual — é
  substituído a cada `finish_step`, não acumula. Os leitores avaliadores
  (`recent_events_for(FULL)`) precisam dos eventos inteiros.
- `WorldEvent.to_dict()` (C6b): quem segura o objeto já tem `.payload` —
  não é um canal novo; `publish`/`emit_event` devolvem o objeto ao produtor,
  que já conhece o conteúdo que publicou.
- **O que isto NÃO é:** a fronteira do processo não está fechada e não é
  observável por API — qualquer código em processo com a referência ao bus,
  ao mundo ou ao evento vê B. Os testes abaixo fixam os limites observáveis
  (a fila drena; o tuplo é por tick; a falha secreta sai após 3 tentativas;
  as superfícies públicas redigem) e o inventário de quem pode segurar a
  referência: sistemas do avaliador (`EpisodeRunner`, `ObjectiveSystem`,
  `SimulationRunner`, `ManualPhaseSession`, `EpisodeRecorder`) — nunca
  cérebros ou sensores, que só recebem as visões (`entities`,
  `recent_events`, `dispatch_pending` sem capability).

## Arquivos alterados

Produção (4):

- `src/neural_link_game/engine/world.py` — `WorldSnapshot.redacted`,
  `snapshot()` redigido, `snapshot_for()`, `_build_snapshot()`, recusa de
  redigido em `restore()`.
- `src/neural_link_game/engine/runner.py` — capability própria do
  `SimulationRunner`, `snapshot_for` em `start()`.
- `src/neural_link_game/engine/objectives.py` — parâmetro `authorization`
  em `ManualPhaseSession`, `snapshot_for` no snapshot inicial.
- `src/neural_link_game/service/core_service.py` — playtest manual passa a
  capability à sessão.

Testes (5):

- `tests/test_musa_snapshot_memory_boundary.py` — novo, 11 testes.
- `tests/test_clock_runner_world.py` — migração intencional: o snapshot
  restaurável vem de `snapshot_for`.
- `tests/test_musa_data_boundary_audit.py` — migração intencional:
  `test_world_snapshot_restore_keeps_the_gate` usa `snapshot_for(AUTH)`.
- `tests/test_musa_content_classification_consistency.py` — migração
  intencional: o teste de rewind do tick usa `snapshot_for`.
- `tests/test_musa_recovery_binding.py` — migração intencional: os 6 sítios
  de restore (módulo 27) usam `snapshot_for(AUTH)`.

Relatório: `audit-notes/musa-comparative-findings-2026-12-08/module-29-snapshot-memory-boundary.md` (este ficheiro).

## Testes novos (11, todos a passar)

`tests/test_musa_snapshot_memory_boundary.py`:

- C4 (6): o snapshot padrão exclui a entidade-objetivo (`["agent-a"]`, sem
  "137"/"211"/"307" no `repr`); o snapshot padrão não é restaurável
  (`ValueError`, mundo vazio continua vazio); `snapshot_for` sem capability
  recusado (incluindo com `FULL` declarado — conjunto não é capability);
  `snapshot_for` com capability é integral e restaurável (B em (137, 211));
  o digest do snapshot redigido é auto-consistente; o restart do
  `SimulationRunner` continua a funcionar.
- C3 (5): a fila drena no despacho (`_queue` vazia depois); `_recent_events`
  guarda só o tick actual (o evento secreto sai no tick seguinte);
  superfícies públicas redigem enquanto os internos retêm (o snapshot do
  journal não contém o segredo); a falha secreta sai da memória após 3
  tentativas (`attempts_exhausted`, registo SÓ METADADOS); `to_dict()` não é
  um canal novo (o produtor já conhece o conteúdo).

## Testes executados

- Sonda `/tmp/m29_probe.py`: C4 FECHADO após a correção; C3 documentado
  como fronteira (ver Limitações).
- Novo ficheiro: 11 passed.
- Ficheiros afectados (migrações): 111 passed.
- Suíte completa: **2.755 passed, 68 subtests passed, 0 falhas** (363.63s, execução final limpa).

## Limitações restantes

- **A fronteira do processo não está fechada.** `bus._queue`,
  `bus._failures[0].event`, `world._recent_events` e qualquer `WorldEvent`
  em memória guardam o conteúdo integral. Quem segura a referência (código
  em processo) vê B. Isto não é observável por API e não é corrigível sem
  re-arquitectar a entrega (ex.: blob selado reidratado só no retry
  autorizado, como sugerido pela auditoria) — fora do âmbito deste módulo;
  registado como limitação explícita, não como resolução.
- **O `repr` do snapshot integral imprime B.** É um dataclass integral do
  avaliador; nenhuma trilha de produção o emite (não há `print`/`logger` de
  snapshots ou entidades em `src`). Um `repr` do snapshot REDIGIDO não
  imprime B (testado).
- **O digest do snapshot redigido não vincula ao mundo real.** É calculado
  sobre a lista visível — é auto-consistente, não uma prova de origem. A
  protecção contra restauro vem do flag `redacted`, não do digest.
- **`snapshot_for` confia na capability como os outros pontos do módulo
  23.** Em Python não há privacidade real — código determinado em processo
  pode importar o emissor. O que o portão fecha é a auto-autorização pela
  API pública, como nos módulos 23/27.
- **Um teto de contagem de falhas NÃO foi aplicado** (ver C3 acima):
  descartaria falhas retryáveis por tentadas — o limite por tentativas do
  módulo 15 mantém-se como o limite de retenção.

## Tabela (actualização)

| Item | Antes | Depois |
|---|---|---|
| C4 — `World.snapshot()` integral | CONFIRMADO | **RESOLVIDO** |
| C3 — retenção em memória | CONFIRMADO | **DELIMITADO** (fronteira do processo documentada; limites observáveis testados) |
