# Módulo 10 — EventBus verifica o conteúdo na entrega

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08; módulos 01 (política unificada),
06 (`AccessClass` no ponto de acesso) e 09 (marcador inválido fail-closed)
**Commit correspondente:** `077d22ed071a8b4b5d7b8e0d5d83defed242ba96` (push único final, módulos 09–12, 2026-12-08)

## Problema original

Não havia nenhuma verificação de conteúdo em `engine/events.py`. `_deliver`
só testava `event.access_class in allowed` e entregava. Um produtor que
publicava `access_class=PUBLIC` com `goal_distance` ou a localização de B no
payload entregava o segredo a qualquer consumidor autorizado a PUBLIC. A
classificação declarada nunca era confrontada com o conteúdo — o rótulo era
a única defesa, e o rótulo é uma afirmação do produtor, não uma verificação.

## Causa técnica

A classificação era produzida na emissão e consultada só como rótulo na
entrega (módulo 06). Nenhum ponto do barramento classificava o payload; a
política unificada do módulo 01 (`memory/access_policy.py`) existia, mas só
era usada nos caminhos de memória coletiva/chat — nunca no EventBus.

## Solução implementada

### 1. Verificação por entrega, no `_deliver` (decisão documentada)

A verificação acontece **por entrega**, em `EventBus._deliver`, comparando
a classe do conteúdo com a autorização de cada handler. A verificação por
entrega é a exigência mínima — e a única implementada — pelos motivos:

- **Handlers diferentes têm autorizações diferentes.** A mesma publicação
  precisa ser entregue ao arquivo de auditoria (todas as classes) e
  recusada à visão do operador (PUBLIC+INDIVIDUAL+RESTRICTED). Uma
  verificação única por publicação não distingue os dois.
- **Elevar a classe efetiva no `publish` foi rejeitado.** Reescrever a
  classe declarada no envelope falsificaria a afirmação do produtor no
  registro de auditoria (`EpisodeRecorder` guarda o envelope), mudaria a
  classe visível em `world.recent_events` para leitores diretos (ex.:
  `ScoreTracker.consume`) e recusaria a entrega até a handlers autorizados
  para o conteúdo. O envelope continua sendo o que o produtor declarou;
  o barramento aplica a política na entrega, sem reescrever a declaração.
- A classe do conteúdo é calculada **uma vez por evento** em
  `dispatch_pending` (e uma vez por entrada em `retry_failed`) e passada a
  `_deliver`; `_deliver` a recalcula só quando chamado sem ela.

### 2. Regra de entrega: declaração por conjunto, conteúdo por teto

A entrega exige as duas autorizações:

- **Classe declarada** (`event.access_class ∈ allowed`): filtro por
  conjunto, como no módulo 06 — o handler só recebe eventos das classes
  que declarou.
- **Classe do conteúdo** (`rank(classe do conteúdo) ≤ rank(máximo de
  allowed)`): a autorização de conteúdo é um **teto**, não um conjunto
  exato. Quem pode receber RESTRICTED pode receber conteúdo PUBLIC ou
  INDIVIDUAL, mas não MISSION_SECRET.

O teto — e não a pertinência ao conjunto — é exigido pela suíte existente:
um handler só RESTRICTED precisa continuar recebendo eventos RESTRICTED de
conteúdo PUBLIC (é o que afirma
`tests/test_event_failure_journal.py`, que registra o erro do handler).
Com pertinência exata ao conjunto, esse caso seria recusado como
"conteúdo PUBLIC fora de {RESTRICTED}" — um falso positivo que quebraria o
journal de falhas. A primeira versão deste módulo usou pertinência exata e
quebrou 2 testes existentes; a regra foi corrigida para o teto em vez de
alterar os testes.

### 3. Classificação reutilizada, sem segunda classificação

`_content_class(event)` classifica **payload + consequence** (a mais
restritiva vence) com `classify_payload()` do módulo 01 — não existe
segunda denylist, segunda lista de formas nem segunda regra de texto aqui.
Consequências:

- Chaves da denylist (`goal_distance`, `cell`, `bearing`, ...), formas
  espaciais (dicionário só de coordenadas, vetor numérico de 2+ números,
  texto livre com coordenadas) e marcador `access_class` inválido
  classificam como MISSION_SECRET, exatamente como no módulo 01/09.
- Escalares seguros (contagens, identificadores, `status`, `tick`,
  `items: [1]`) continuam PUBLIC pelas mesmas regras — eventos PUBLIC
  legítimos de contabilidade não são reclassificados como segredo.
- A `consequence` do envelope também é conteúdo: segredo nela não vaza
  por um payload limpo.
- A única duplicação é a **ordem** das classes (`_CLASS_RANK`, em
  `events.py`, espelhando `access_policy._CLASS_RANK`): é só a ordem, não
  uma classificação, e está documentada como tal no código.
- A importação de `classify_payload` é **preguiçosa** (resolvida uma vez,
  dentro de `_content_class`): `memory.access_policy` importa
  `AccessClass` deste módulo, e um import no topo seria circular.

### 4. Recusa silenciosa, mas registrada — distinguível de erro de handler

A recusa por conteúdo é silenciosa como a de autorização (módulo 06): não
é falha, não vira exceção, não entra no journal de retry. Mas é registrada
no **journal próprio de recusas de conteúdo**:

- `EventBus.content_refusals` → tupla de `DispatchFailure` com
  `error_type == "ContentRefused"` e `error_message` com a classe do
  conteúdo, a classe declarada e o conjunto permitido do handler — sem
  nunca incluir conteúdo do payload no registro.
- `failures_snapshot()` inclui as recusas sob a chave aditiva
  `content_refusals` (schema continua versão 1); `restore_failures_snapshot`
  as restaura; snapshots antigos, sem a chave, continuam válidos.
- `retry_failed()` nunca retrya uma recusa de conteúdo (ela não está em
  `_failures`) e não duplica o registro: um retry de erro de handler que
  encontre o handler sem autorização para o conteúdo registra uma recusa
  em vez de falhar de novo — e a falha some do journal de retry.
- A recusa por classe declarada (módulo 06) continua sem registro: só é
  recusa de conteúdo o bloqueio decidido pelo conteúdo, quando a classe
  declarada já autorizava a entrega.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/events.py` | `_CLASS_RANK`; `_content_class()` (lazy import de `classify_payload`); `_failure_from_dict()`; `_content_refusals` + propriedade `content_refusals`; verificação de conteúdo em `_deliver` (teto por handler); cálculo uma vez por evento em `dispatch_pending` e por entrada em `retry_failed`; `failures_snapshot`/`restore_failures_snapshot` com `content_refusals` |
| `tests/test_musa_eventbus_content_check.py` | **criado** — 14 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-10-eventbus-content-check.md` | **criado** — este documento |

Nenhum teste existente foi alterado.

## Testes novos

`tests/test_musa_eventbus_content_check.py` — 14 testes:

1. Evento PUBLIC com `goal_distance` não é entregue a handler PUBLIC
   (só ao handler de todas as classes); recusa registrada com
   `error_type == "ContentRefused"`.
2. Evento PUBLIC com payload limpo é entregue; sem recusa nem falha.
3. Escalares contábeis seguros (`individual_id`, `discovery_id`,
   `context_id`, `globally_validated`, `count`, `score`, `tick`,
   `items: [1]`) não são reclassificados como segredo.
4. Evento MISSION_SECRET não é entregue a handler PUBLIC — recusa pela
   classe declarada (módulo 06), sem registro de recusa de conteúdo.
5. Produtor que declara PUBLIC mas carrega célula/coordenadas/vetor não
   vaza por nenhum handler sem MISSION_SECRET (PUBLIC nem operador);
   só o handler de todas as classes recebe; 6 recusas registradas.
6. Caso de produção: evento `discovery.new` INDIVIDUAL com
   `metadata`/`consequence.cell` é recusado à visão do operador e entregue
   só ao arquivo de auditoria.
7. Marcador `access_class` inválido no payload (`"misson_secret"`,
   `"top_secret_2077"`, aninhado) não é entregue a handler PUBLIC.
8. Texto livre com coordenadas (`"destino (3, 4)"`) não é entregue a
   handler PUBLIC.
9. Segredo na `consequence` do envelope não vaza por payload limpo.
10. Recusa de conteúdo é distinguível de erro de handler no mesmo
    despacho (falhas `RuntimeError` vs. recusa `ContentRefused`, com o
    payload da recusa no registro).
11. Recusa de conteúdo nunca cria falha retryável: `retry_failed() == ()`,
    handler nunca chamado, registro não duplicado.
12. Recusas sobrevivem ao round-trip do journal (`failures_snapshot` /
    `restore_failures_snapshot`); snapshot antigo sem a chave é válido.
13. Retry de erro de handler continua funcionando; se o handler perde a
    autorização para o conteúdo, o retry recusa em vez de falhar de novo.
14. Caso de produção (`collision.resolved`): vetor numérico no payload é
    forma sensível — conteúdo MISSION_SECRET, recusado a handler só
    RESTRICTED, entregue ao arquivo de auditoria.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_eventbus_content_check.py \
    tests/test_musa_access_class.py tests/test_event_dispatch_failures.py \
    tests/test_event_failure_journal.py tests/test_event_envelope.py \
    tests/test_live_run.py tests/test_episode_trajectory_recording.py \
    tests/test_experiment_repository.py
# 71 passed

PYTHONPATH=src python -m pytest -q tests/
# 2435 passed, 33 subtests passed in 96.92s
```

Suíte completa verde: 2.435 passed (base do módulo 09: 2.421; +14 testes
novos deste módulo), 33 subtests passed, 0 falhas.

Durante o trabalho, a primeira versão da regra (pertinência exata da
classe do conteúdo ao conjunto permitido) quebrou 2 testes existentes
(`test_event_failure_journal.py::test_event_bus_failure_journal_round_trip_and_retry`
e `test_musa_access_class.py::test_event_bus_declared_handler_receives_its_classes`):
um handler só RESTRICTED deixava de receber eventos RESTRICTED de conteúdo
PUBLIC. A regra foi corrigida para o teto de autorização (ver §"Solução",
item 2) em vez de alterar os testes. Também foi corrigido um erro do
próprio arquivo de testes novo (o auxiliar `_bus_with` assinava `"x"` e
dois testes publicavam outros nomes de evento), sem tocar no código de
produção.

Também executados: `python -m compileall -q` nos arquivos tocados e
`git diff --check` — aprovados.

## Adendo — correção do journal (módulo 13, 2026-12-08)

A afirmação deste relatório ("nunca incluir conteúdo do payload no
registro", § Solução item 4) valia só para `error_message`, não para o
registro: o `DispatchFailure` da recusa guardava o `WorldEvent` inteiro,
e o payload secreto vazava por `content_refusals`, `failures_snapshot()`
e `restore_failures_snapshot()`. O módulo 10 ficou PARCIAL por isso. O
módulo 13 corrigiu o journal: recusas viraram SÓ METADADOS
(`ContentRefusal`, sem campo de evento); `.failures` e o retorno de
`retry_failed()` devolvem visões redigidas; o snapshot exclui falhas de
conteúdo não-PUBLIC (`excluded_secret_failures`); a restauração descarta
payload secreto inclusive de snapshots legados. Detalhes e provas em
`module-13-eventbus-journal-redaction.md`. O teste 10 deste módulo foi
atualizado como mudança intencional: a asserção de presença do payload
no registro virou asserção de ausência.

## Limitações restantes

1. **A visão ao vivo do operador perde as linhas de descoberta.**
   `discovery.new/known` é declarado INDIVIDUAL mas carrega `metadata`
   com `consequence.cell` (conteúdo MISSION_SECRET), então o coletor do
   `LiveRunService` (PUBLIC+INDIVIDUAL+RESTRICTED) deixa de recebê-lo e
   `_digest_events` não produz mais linhas de "descoberta". Verificado
   empiricamente: uma geração ao vivo completa (60 passos, 3 membros)
   produz só linhas `sistema`/`fim`, zero `descoberta`. A suíte continua
   verde porque nenhum teste exige essas linhas, mas a experiência do
   operador muda: o contador de células inéditas some do chat ao vivo.
   O caminho correto é no produtor, não no barramento: o evento de
   descoberta deveria ser publicado no bus sem o `metadata` (o score já
   projeta só os campos de contabilidade — módulo 06 — e o coletor só usa
   o `discovery_id`, que é a identidade, não o conteúdo). Enquanto o
   produtor carregar a célula no payload, o barramento está certo em
   recusar. **Follow-up:** emitir `discovery.new/known` no bus com
   payload projetado (identidade + validação), mantendo o `metadata`
   completo só onde ele já é consumido fora do bus.
2. **`collision.resolved` também é recusado ao coletor do operador.**
   O payload carrega `"normal": [x, y]` — vetor numérico, forma sensível
   pelas regras do módulo 01 — então o conteúdo é MISSION_SECRET embora o
   evento seja declarado RESTRICTED. O coletor não digere colisões, então
   não há perda visível hoje; mas o mesmo padrão (campo vetorial legítimo
   de física classificado como segredo) vale para qualquer consumidor
   futuro que precise da normal de colisão sem autorização MISSION_SECRET.
   **Follow-up:** decidir se a normal de colisão é segredo (hoje é, pela
   regra de forma) ou se o produtor deve publicar o evento sem ela.
3. **O journal de recusas de conteúdo é append-only por vida do bus**,
   como o journal de falhas existente: cada descoberta recusada ao
   coletor acrescenta um registro por bus de membro. Em gerações longas
   com muitas descobertas, o journal acumula — é auditoria, não vazamento,
   mas não há hoje poda nem agregação por (evento, handler).
4. **A verificação cobre payload + consequence, não o envelope inteiro.**
   Campos de identidade do envelope (`actor_id`, `target_id`,
   `decision_id`, `action_id`) não são classificados: um identificador
   que codifique B (ex.: `target_id="goal-cell:3:4"`) não seria barrado
   aqui. A identidade da descoberta (`discovery_id="spatial-cell:3:7"`)
   é tratada como identidade, não conteúdo, pelo desenho dos módulos
   anteriores — o mesmo vale para esses campos.
5. **Limites herdados da política do módulo 01**: texto livre sem
   delimitadores nem rótulo, coordenadas por extenso, coordenadas
   repartidas entre campos e um único escalar sob chave desconhecida não
   são classificados como segredo; um produtor que esconda B nessas
   formas continua passando. Ver o relatório do módulo 01.
6. **A classe DEBUG continua sem política própria** além da declaração
   explícita (limitação já registrada no módulo 06): aqui ela é apenas
   tratada pelo teto de autorização como as demais classes.
