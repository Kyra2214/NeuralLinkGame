# Módulo 18 — dispatch_pending: autorização no retorno

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–17 (branch da Musa em `5391e530`; Manus em `004c4e9a`, verificado antes de implementar e antes do push)
**Commit correspondente:** `79b65ba05044c6fac7d1a5b89506d82ea097a66b`

## Problema original

`EventBus.dispatch_pending()` (`engine/events.py:819`, antes deste
módulo) devolvia a tupla de `WorldEvent` inteiros a qualquer chamador
que segurasse o barramento — sem filtro, sem declaração de
autorização, sem distinguir classe declarada de classe de conteúdo.
Um evento declarado PUBLIC com `goal_distance` ou a célula de B no
payload chegava em claro ao chamador mesmo que nenhum handler
estivesse autorizado a recebê-lo: a entrega aos handlers era
filtrada (módulos 06/10), mas o retorno ao chamador não era. Era um
bypass em processo da regra de entrega — a mesma fronteira que o
módulo 17 fechou em `World.recent_events` pelo lado do mundo — e
estava documentada como limitação nos relatórios dos módulos 13
(§ Limitações, item 4), 15 (item 5), 16 e 17 (§ Limitações, item 1).

## Causa técnica

Revalidado linha por linha e empiricamente com sonda (valores
137/211/307) antes de implementar:

1. **O retorno era o tuplo interno despachado** (`events.py:819–831`,
   antes): `dispatched.append(event)` com o evento inteiro e
   `return tuple(dispatched)` — nenhuma visão, nenhuma autorização.
   O método fazia duas coisas distintas sem distingui-las: entregar
   aos handlers (filtrado) e devolver ao chamador (sem filtro).
2. **Os únicos chamadores de produção eram internos ao motor — e um
   deles lia sem declarar nada** (lista completa abaixo,
   § Chamadores encontrados):
   - `engine/world.py:181` — `finish_step()`: guardava o retorno em
     `self._recent_events` (tuplo interno, fronteira do processo) e
     devolvia a visão autorizada por `recent_events_for()` — o
     retorno integral era necessário internamente, mas o método
     público não distinguia uso interno de uso externo.
   - `engine/world.py:199` — `dispatch_reported_events()`: o mesmo
     padrão — guardava os inteiros no tuplo interno e devolvia a
     visão autorizada.
   - `engine/episode.py:1212` — ramo `step_limit`: `timeout_events =
     self.world.events.dispatch_pending()` alimentava
     `ScoreTracker.consume` **sem declarar autorização**. Era a
     interseção concreta registrada no relatório do módulo 17. O
     ramo irmão `time_limit` (`episode.py:1181`) já usava o caminho
     autorizado (`dispatch_reported_events(allowed_access=
     _EVALUATOR_ACCESS)`) — a inconsistência era o sintoma visível
     do problema.
3. **Nenhum outro leitor em produção.** `service/live_run.py:142`
   segura o barramento (`member.episode.world.events`) mas só assina
   handlers — não chama `dispatch_pending()`. Não há chamadas em
   `lab/` ou `examples/`. Os demais usos são testes, que em geral
   ignoram o retorno (só dois o inspecionam — nomes e contagem, ver
   § Testes existentes).
4. **O conteúdo secreto nem sempre está na classe declarada** — o
   mesmo fato medido no módulo 17: um evento declarado PUBLIC com
   `goal_distance`/`cell` no payload tem classe de CONTEÚDO
   MISSION_SECRET (política unificada do módulo 01, via
   `_content_class()`). Por isso a correção não pode filtrar por
   rótulo: precisa da mesma regra de entrega do `_deliver`.

## Chamadores encontrados e sua classificação

Auditoria completa de `dispatch_pending` em `src`, `tests`,
`examples`/`lab`/`service` (grep). Não há chamadores em `lab/`,
`examples/` ou `service/` (só a assinatura de handlers em
`service/live_run.py:142`).

| # | Chamador | O que faz com o retorno | Classificação |
|---|---|---|---|
| 1 | `engine/world.py:181` — `finish_step()` | Guarda os eventos inteiros em `_recent_events` (tuplo interno); o retorno público é a visão autorizada via `recent_events_for()` | **Legítimo, interno** — passa a usar o despacho interno completo (`dispatch_pending_for(frozenset(AccessClass))`, ver § Solução). O tuplo interno continua com os inteiros (fronteira do processo, módulos 13–15/17) |
| 2 | `engine/world.py:199` — `dispatch_reported_events()` | Idem: inteiros para o tuplo interno; retorno público autorizado | **Legítimo, interno** — mesmo tratamento do item 1 |
| 3 | `engine/episode.py:1212` — ramo `step_limit` | Alimenta `ScoreTracker.consume` (avaliador) | **Legítimo, autorizado explicitamente** — passa a declarar `_EVALUATOR_ACCESS` no ponto de chamada, como o ramo irmão `time_limit` já fazia |
| 4 | `tests/test_event_dispatch_failures.py:18` | Assertam só os nomes dos eventos despachados | **Compatível** — nomes continuam visíveis na visão redigida; nenhuma mudança necessária |
| 5 | `tests/test_musa_access_class.py:55` | Assertam só a contagem (5 eventos despachados) | **Compatível** — o evento nunca some do retorno; nenhuma mudança necessária |
| 6 | Demais testes (`test_musa_eventbus_content_check.py`, `test_musa_eventbus_journal_redaction.py`, `test_musa_error_message_redaction.py`, `test_event_failure_journal.py`, `test_event_envelope.py`, `test_individual_map.py:124`) | Ignoram o retorno (o despacho é o efeito; a entrega é verificada nos handlers / no journal / no recorder) | **Compatíveis** — nenhuma mudança necessária |
| — | Chamadores sem declaração (qualquer código futuro que segure o barramento) | — | **Não autorizados** — recebem a visão redigida por padrão |

Nenhum chamador **não autorizado** existia em produção: os três
chamadores de produção eram legítimos (dois internos ao `World`, um
avaliador). O que o módulo fecha é o retorno sem declaração — o
padrão passa a ser fechado, e cada chamador legítimo agora carrega
sua autorização visível no ponto de chamada.

## Solução implementada

### Política de acesso adotada

**Padrão fechado, conteúdo decide, evento nunca some, entrega
intocada.** Os quatro princípios são os do módulo 17, aplicados ao
retorno do barramento:

- **Sem declaração explícita, só conteúdo PUBLIC.**
  `dispatch_pending()` (e `dispatch_pending_for()`) devolve a visão
  autorizada de cada evento (`authorized_event_view()`, reutilizada
  — não há segunda classificação nem segunda redação): cada metade
  (payload, consequence) cuja classe de CONTEÚDO não é PUBLIC vira
  o marcador `{"redacted": True}`. Nome, sequência, tick, ids,
  classe declarada e provenance continuam visíveis. É o mesmo padrão
  fechado do módulo 06 (`subscribe` sem `allowed_access` só recebe
  PUBLIC) e do módulo 17 (`recent_events` sem declaração).
- **Autorização declarada no ponto de chamada.**
  `dispatch_pending(allowed_access=...)` /
  `dispatch_pending_for(allowed_access)` devolve o evento inteiro
  somente pela regra de entrega do `EventBus` (módulos 06/10):
  classe DECLARADA no conjunto permitido **e** classe do CONTEÚDO
  até o teto do conjunto. Fora disso, a visão redigida.
- **A entrega aos handlers não muda.** O despacho continua
  entregando a cada handler pela regra de `_deliver`, com a classe
  do conteúdo calculada uma vez por evento — o que muda é só o que
  volta ao chamador. Um handler PUBLIC continua não recebendo o
  segredo e um handler autorizado continua recebendo o evento
  inteiro, independentemente do retorno (teste 12).
- **O evento nunca some.** Um chamador sem autorização continua
  vendo que o evento aconteceu (nome, sequência, tick) — o que some
  é o conteúdo secreto, não o fato. A contagem de eventos
  despachados não muda (teste 5 de `test_musa_access_class.py`
  continua verde sem alteração).
- **Despacho interno separado, com nome e dono.**
  `_dispatch_pending_full()` é o corpo antigo do método — esvazia a
  fila, entrega aos handlers, devolve os eventos inteiros — e só
  `engine/world.py` o usa, via `dispatch_pending_for(frozenset
  (AccessClass))`. A separação é deliberada: o `World` precisa dos
  inteiros para o tuplo interno `_recent_events` (fronteira do
  processo, módulos 13–15/17), e escondê-lo atrás de um método
  privado com docstring de dono impede que um chamador futuro o
  use como atalho sem declarar autorização. Nada fora de
  `engine/world.py` o chama (verificado por grep).
- **Validação ansiosa.** `normalize_allowed_access()` (módulo 17)
  valida o conjunto antes de despachar: `None` vira `{PUBLIC}`;
  conjunto vazio, string solta ou membro que não é `AccessClass`
  levanta `ValueError` — inclusive com a fila vazia, para que uma
  autorização inválida não seja aceita silenciosamente num tick sem
  eventos (teste 13).

### Por que o ramo `step_limit` declara `_EVALUATOR_ACCESS`

É o mesmo papel do ramo `time_limit` e das 11 leituras de
`recent_events` do runner (módulo 17): o `ScoreTracker` é função do
AVALIADOR — calcula o escore a partir de `collision.resolved`
(conteúdo MISSION_SECRET pelo vetor `"normal"`) e de
`discovery.new` (+2). Com a visão redigida, a colisão não seria
contada (módulo 17, teste 11) e o escore do episódio terminado por
limite de passos ficaria errado. A autorização é a constante de
módulo já existente (`_EVALUATOR_ACCESS = frozenset(AccessClass)`),
com o papel documentado em comentário no ponto de chamada. Nada do
que o `ScoreTracker` lê chega ao indivíduo sem passar por um portão
— o escore é um escalar, como no módulo 17.

### Mudanças por arquivo

- **`engine/events.py`**: `dispatch_pending(allowed_access=None)`
  passa a devolver a visão autorizada (padrão fechado); novo
  `dispatch_pending_for(allowed_access)` (espelho de
  `recent_events_for`, módulo 17); o corpo antigo vira
  `_dispatch_pending_full()` (interno, só `engine/world.py`).
- **`engine/world.py`**: `finish_step()` e
  `dispatch_reported_events()` passam a despachar pelo caminho
  interno completo (`dispatch_pending_for(frozenset(AccessClass))`)
  com o motivo em comentário — o tuplo interno `_recent_events`
  continua com os eventos inteiros; o retorno público continua
  sendo a visão autorizada (inalterado).
- **`engine/episode.py`**: ramo `step_limit` (`:1212`) declara
  `allowed_access=_EVALUATOR_ACCESS` no ponto de chamada, com o
  papel documentado — o `ScoreTracker` continua recebendo o evento
  inteiro.
- **`tests/test_musa_dispatch_pending_return.py`**: novo — 18 testes.

## Arquivos alterados/criados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/engine/events.py` | `dispatch_pending()` com visão autorizada; `dispatch_pending_for()`; `_dispatch_pending_full()` interno |
| `src/neural_link_game/engine/world.py` | `finish_step()` / `dispatch_reported_events()` pelo despacho interno completo |
| `src/neural_link_game/engine/episode.py` | Ramo `step_limit` com `_EVALUATOR_ACCESS` declarado |
| `tests/test_musa_dispatch_pending_return.py` | Novo — 18 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-18-dispatch-pending-return.md` | Este relatório |

## Mudanças intencionais em testes existentes

**Nenhuma.** Os dois testes existentes que inspecionam o retorno
(`test_event_dispatch_failures.py:18–19`, só nomes;
`test_musa_access_class.py:55–56`, só contagem) continuam verdes sem
alteração — nomes e contagem são preservados pela visão redigida.
Nenhum outro teste precisou de mudança.

## Testes novos

`tests/test_musa_dispatch_pending_return.py` — **18 testes**, todos
provando conteúdo com valores secretos distintivos (coordenadas
137/211, `goal_distance` 307), buscando os valores no repr e nos
`to_dict()` das saídas:

| # | Teste | Prova |
|---|---|---|
| 1 | Chamador padrão não recebe conteúdo secreto | payload e consequence `{"redacted": True}`; "137"/"211"/"307"/`"goal_distance"` ausentes de repr + `to_dict()` |
| 2 | Chamador padrão continua vendo nomes, sequências, conteúdo PUBLIC e metadados | payload limpo intacto; nomes, sequências 1–3 e classes declaradas preservados |
| 3 | Chamador PUBLIC explícito == padrão | `dispatch_pending(allowed_access={PUBLIC})` idêntico ao padrão (dois barramentos — o despacho esvazia a fila) |
| 4 | A classe do CONTEÚDO decide, não o rótulo | MISSION_SECRET declarado com conteúdo PUBLIC visível; PUBLIC declarado com conteúdo secreto redigido |
| 5 | A fila é esvaziada e o segundo despacho é vazio | 3 eventos no primeiro, `()` no segundo |
| 6 | Redação por metade: payload secreto + consequence PUBLIC | só o payload vira marcador; "307" ausente |
| 7 | Redação por metade: payload PUBLIC + consequence secreta | só a consequence vira marcador; "307" ausente |
| 8 | Valores secretos aninhados não vazam | `route`/`meta`/`path` aninhados com 137/211/307 — payload e consequence redigidos; valores ausentes do dump |
| 9 | Chamador autorizado vê o aninhado intacto | `route`/`meta`/`path` com 137/211/307 preservados |
| 10 | Chamador autorizado (todas as classes) recebe o evento inteiro | payload + consequence com 137/211/307; sequência/tick iguais aos da visão redigida (correlação) |
| 11 | `dispatch_pending_for` == forma com keyword | idêntico com `FULL` e com o padrão |
| 12 | A entrega aos handlers não muda com a mudança do retorno | handler PUBLIC não recebe o segredo; handler autorizado recebe o evento inteiro; retorno ao chamador continua redigido |
| 13 | Autorização inválida é rejeitada | conjunto vazio, string solta, membro não-`AccessClass` → `ValueError` (inclusive com a fila vazia — validação ansiosa) |
| 14 | Retry público continua funcionando | handler PUBLIC falha uma vez; `retry_failed()` reentrega o evento inteiro; o retorno do despacho trouxe o payload limpo |
| 15 | Falhas parciais continuam diagnosticáveis | handler autorizado falha num evento, o outro handler recebe o seu; retorno traz os dois eventos; `bus.failures` com `error_type` estruturado e sem "307" no repr/`to_dict()` |
| 16 | Experimentos não se misturam no retorno | eventos de `exp-A`/`exp-B` com `episode_id` próprios e payloads separados; segredo de A ausente de todo o retorno |
| 17 | `finish_step` mantém os inteiros para o avaliador | `recent_events_for(FULL)` após `finish_step` traz o payload inteiro; `recent_events` padrão redigido (regressão do caminho interno de `world.py`) |
| 18 | `dispatch_reported_events` mantém a visão do avaliador | padrão redigido; com `FULL`, inteiro |

## Testes executados

```text
cd ~/workspace/nlg-musa-worktree
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest tests/test_musa_dispatch_pending_return.py -q
# 18 passed

PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q
# 2547 passed, 33 subtests passed, 0 falhas (base 2529 + 18 novos)
```

`git diff --check` limpo. Nenhum teste existente foi alterado.
Incidente de ambiente durante a verificação (não é regressão):
a primeira suíte completa registrou 274 falhas com
`PersistenceError: [Errno 28] No space left on device` — o tmpfs
de `/tmp` (512 MB) estava 100% cheio com artefatos antigos do
pytest (`/tmp/pytest-of-root`, 512 MB). Após limpar esse diretório
efêmero, a suíte completa passou verde (2.547 passed). O `/tmp`
enche de novo a cada suíte completa; é um limite do ambiente, não
do código.

## Limitações restantes

1. **`world.events` continua sendo um acesso direto ao barramento**
   (fronteira do processo, módulos 13–15): quem alcança o
   barramento pode chamar `subscribe()`/`publish()` e
   `_dispatch_pending_full()` (método privado, sem barreira de
   linguagem — Python não impõe privacidade). O que este módulo
   garante é que a superfície **pública** do despacho — o retorno
   de `dispatch_pending()` — não entrega conteúdo secreto sem
   autorização declarada. Fechar o atributo `world.events` em si é
   follow-up, não parte deste módulo.
2. **O tuplo interno `_recent_events` guarda os eventos inteiros em
   memória** (módulo 17, item 2 — inalterado): quem tem acesso à
   memória do processo vê o payload. O que os módulos 17/18
   garantem é que nenhuma superfície legível — propriedade, retorno
   de passo, retorno de despacho — o exponha sem autorização
   declarada.
3. **Identificadores do envelope não são classificados** (limitação
   já registrada nos módulos 10/13/16/17): a redação cobre payload
   e consequence, não a identidade — um identificador que codifique
   B (`zone_id`, `entity_id`) continua visível na visão redigida.
   O tema geral é do módulo 19.
4. **O nome do evento continua visível na visão redigida**
   (`goal.reached`, `phase.won`): revela *que* algo aconteceu, não
   *onde* — o mesmo residual do escalar +2 de vitória (módulos
   02–04). Não há redação que preserve o fluxo de controle e
   esconda o nome.
5. **`entities` / `get_entity()` / `get_transform()` continuam sem
   autorização** (módulo 17, item 6 — inalterado): a posição de B é
   alcançável por quem segura o `World` — a exclusão hoje é por
   sensor, não pelo ponto de acesso. Follow-up fora deste módulo.
6. **Fronteiras fora do escopo, documentadas como follow-up (não
   corrigidas aqui):** identificadores do envelope — módulo 19. A
   regressão F3.17 continua aberta.
