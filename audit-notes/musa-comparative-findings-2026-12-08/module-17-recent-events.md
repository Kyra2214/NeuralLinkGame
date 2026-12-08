# Módulo 17 — World.recent_events: autorização no ponto de acesso

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–16 (branch da Musa em `a4cc42b7`; Manus em `004c4e9a`, verificado antes de implementar e antes do push)
**Commit correspondente:** `5391e53019027e7683314e9b26fc9c606925b087`

## Problema original

`World.recent_events` (`engine/world.py:50–51`) devolvia os
`WorldEvent` inteiros a qualquer leitor direto — sem filtro, sem
declaração de autorização, sem distinguir classe declarada de classe
de conteúdo. Um evento declarado PUBLIC com `goal_distance` ou a
célula de B no payload chegava em claro a sensores, objetivos,
cenário, runner e a qualquer leitor futuro. Os retornos de
`finish_step()`/`step()`/`dispatch_reported_events()` (`world.py:135`,
antes deste módulo) devolviam o mesmo tuplo interno inteiro: eram o
mesmo acesso por outro nome. Era o último caminho de leitura ao vivo
com o segredo em claro, documentado como limitação nos relatórios dos
módulos 06 (§ Limitações, item 3), 13 (§ Limitações, item 4) e 16
(§ Limitações, item 7). O `dispatch_pending()` (`engine/events.py`)
é a mesma fronteira pelo lado do barramento — tratado no módulo 18,
não aqui; as interseções estão registradas abaixo.

## Causa técnica

Revalidado linha por linha e empiricamente com sonda (valores
137/211/307) antes de implementar:

1. **A propriedade não filtrava nada** (`world.py:50–51`):
   `return self._recent_events` — o tuplo interno, com payload e
   consequence integrais. Nenhum chamador precisava declarar nada.
2. **Os retornos de passo devolviam o tuplo interno**
   (`world.py:135`, antes): `finish_step()` retornava
   `self._recent_events` e `dispatch_reported_events()` retornava os
   eventos recém-despachados — ambos inteiros.
3. **Todos os leitores liam a propriedade diretamente** (lista
   completa abaixo, § Leitores diretos encontrados): 1 sensor, 11
   pontos no runner, 4 nos objetivos, 2 no cenário — e o harness de
   testes de física. Nenhum deles declarava autorização; todos
   recebiam tudo.
4. **O conteúdo secreto nem sempre está na classe declarada.**
   Medido com `classify_payload` (política unificada do módulo 01):
   `collision.resolved` com `{"normal": [x, y]}` classifica como
   MISSION_SECRET — o vetor numérico é dado espacial — embora seja
   declarado RESTRICTED; sem `"normal"` é PUBLIC. É por isso que a
   redação por metade não basta sozinha para os consumidores
   legítimos desse evento: a metade inteira do payload vira
   `{"redacted": True}` e `entity_a`/`entity_b` somem junto com o
   vetor. Os demais eventos lidos pelos consumidores legítimos
   (`entity.died`, `item.collected`, `door.opened`,
   `entity.activated`, `objective.completed`, `discovery.new`,
   `goal.reached`, `entity.created`, `world.step`, `phase.failed`)
   têm conteúdo PUBLIC.

## Leitores diretos encontrados e sua classificação

Auditoria completa de `recent_events` em `src`, `tests` e
`examples`/`lab` (grep por `recent_events`, `finish_step`,
`dispatch_reported_events`, `dispatch_pending`). Não há leitores em
`lab/` ou `examples/` (só o nome do método em
`lab/episode_benchmarks.py:75`, como rótulo de cronômetro, sem
chamada ao mundo).

| # | Leitor | O que lê | Classificação |
|---|---|---|---|
| 1 | `domain/sensors.py:213` — `ContactSensor.read` | `entity.died` (`entity_id` == observador), `collision.resolved` (`entity_a`/`entity_b`) | **Legítimo, autorizado explicitamente** — conjunto mínimo `{RESTRICTED, MISSION_SECRET}` (ver § Solução). É o único leitor do lado do indivíduo |
| 2 | `engine/episode.py:907` — `ScoreTracker.consume(world.recent_events, ...)` | `discovery.new/known` (`individual_id`), `entity.died` (`entity_id`), `collision.resolved` (`entity_a`/`entity_b`) | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 3 | `engine/episode.py:954, 977, 998, 1019` — laços de `report_discovery` | `item.collected` / `door.opened` / `entity.activated` / `objective.completed` (`agent_id`/`actor_entity_id`, `item_id`/`entity_id`/`objective_id`) | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 4 | `engine/episode.py:1055` — `relevant_interaction` | nomes + `agent_id`/`actor_entity_id` dos 4 eventos de interação | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 5 | `engine/episode.py:1094, 1395` — `produced_information(...)` | `item.collected`/`door.opened`/`entity.activated` do próprio agente | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 6 | `engine/episode.py:1203, 1226` — `learning_effects` / `consequence_kinds` | só nomes de eventos | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 7 | `engine/episode.py:1280` — registro local `interaction-result` | `item.collected`/`door.opened`/`entity.activated` (`entity_id`/`item_id`/`key_id`) | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 8 | `engine/episode.py:1181, 2698` — `dispatch_reported_events()` → `ScoreTracker.consume` | eventos de timeout / reportados do passo | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo, via `allowed_access` no retorno |
| 9 | `engine/objectives.py:68, 267, 316, 336` — `ObjectiveSystem.update` / `_condition_match` | `entity.died` (`entity_id`), `collision.resolved` (AVOID), condições de evento (`entity_id`), condição de colisão | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 10 | `engine/scenario.py:253, 597` — `EventCondition.evaluate`, `_apply_event_transitions` | `entity.died` (`entity_id`), `goal.reached` (`zone_id`), evento arbitrário por nome | **Legítimo, autorizado explicitamente** — avaliador, conjunto completo |
| 11 | `tests/test_interactions_scenario_sensors_physics.py:368` — helper `_events` | payload de `collision.resolved` (`cause`, `entity_a`/`entity_b`) e de `entity.died` | **Legítimo, autorizado explicitamente** — harness de verificação da física (operador/auditor), conjunto completo, declarado no ponto de leitura |
| 12 | `service/live_run.py:142` — coletor ao vivo (`_attach_collectors`) | eventos via `world.events` (assinatura `"*"`) | **Já autorizado** — assina com `{PUBLIC, INDIVIDUAL, RESTRICTED}` desde antes (módulo 10); não lê `recent_events`. Não alterado |
| 13 | `engine/episode.py:400` — `EpisodeRecorder.attach` | eventos via `world.events` (assinatura `"*"`) | **Já autorizado** — assina com todas as classes e persiste a visão redigida (módulo 16). Não alterado |
| — | Leitores sem declaração (qualquer código futuro, depuração, lab, exemplos) | — | **Não autorizados** — recebem a visão redigida por padrão |

Nenhum leitor **não autorizado** existia em produção: todos os
leitores de produção eram legítimos. O que o módulo fecha é o acesso
sem declaração — o padrão passa a ser fechado, e cada leitor legítimo
agora carrega sua autorização visível no ponto de chamada.

## Outros pontos de acesso direto ao World (verificados)

- **`finish_step()` / `step()` / `dispatch_reported_events()`**
  (`world.py`): equivalentes da propriedade — devolviam o tuplo
  interno inteiro. **Corrigidos neste módulo**: retornam a visão
  autorizada (padrão redigido; `allowed_access` opcional).
- **`World.events`** (o barramento, atributo público): dá acesso
  direto a `dispatch_pending()`, `subscribe()` e `publish()`.
  **Não corrigido aqui — interseção com o módulo 18**, que trata
  `dispatch_pending()`. Até lá, `world.events` continua sendo um
  bypass em processo para quem o alcança (fronteira do processo,
  módulos 13–15). O único uso em produção além do recorder e do
  coletor é `episode.py:1212` (`timeout_events =
  self.world.events.dispatch_pending()` no ramo `step_limit`,
  alimenta `ScoreTracker.consume`) — deixado como está, para o
  módulo 18 fechar; registrado aqui como interseção, não corrigido
  de passagem.
- **`entities` / `get_entity()` / `get_transform()`** (`world.py`):
  devolvem entidades com `transform` — posição de TODAS as
  entidades, inclusive a zona de B. **Fora do escopo** (o módulo
  trata getters de eventos/payloads/consequences), mas registrado:
  a exclusão de B já é imposta por sensor (`ProximitySensor` ignora
  entidades-goal, `sensors.py:269`; `RaySensor` ignora `"goal"` e
  `_is_goal_entity`, `sensors.py:328,388–389`; `goal_vector` e
  proximidade de goal são proibidos na construção,
  `sensors.py:670–679`; `WorldBoundsSensor`/`BodyDimensionsSensor`
  leem só a própria entidade). Uma autorização por entidade é
  follow-up, não parte deste módulo.
- **`snapshot()`** (`world.py`): só `tick`, entidades e
  `event_sequence` — nenhum evento, payload ou consequence. Sem
  correção necessária.
- **`World` não tem `__repr__`** próprio: o repr padrão não expõe
  atributos. Sem correção necessária.
- **`ScoreTracker.events`** (eventos de score): já projetados para
  campos contábeis pelo módulo 06 — sem conteúdo de evento. Sem
  correção necessária.
- **`lab/repository.py:93`** (`result.events`): eventos de score do
  `EpisodeResult`, não `WorldEvent`. Sem correção necessária.

## Solução implementada

### Política de acesso adotada

**Padrão fechado, conteúdo decide, evento nunca some.**

- **Sem declaração explícita, só conteúdo PUBLIC.**
  `World.recent_events` (propriedade) e os retornos de
  `finish_step()`/`step()`/`dispatch_reported_events()` devolvem a
  visão redigida por metade (`redacted_event()`, reutilizada — não
  há segunda redação): cada metade (payload, consequence) cuja
  classe de CONTEÚDO não é PUBLIC vira `{"redacted": True}`. Nome,
  sequência, tick, ids, classe declarada e provenance continuam
  visíveis. É o mesmo padrão fechado do módulo 06 (`subscribe` sem
  `allowed_access` só recebe PUBLIC) — coerência exigida pela
  tarefa, sem razão documentada para divergir.
- **Autorização declarada no ponto de chamada.**
  `World.recent_events_for(allowed_access)` (e o parâmetro
  `allowed_access=` de `finish_step`/`step`/
  `dispatch_reported_events`) devolve o evento inteiro somente pela
  regra de entrega do `EventBus` (módulos 06/10), agora exposta
  como `authorized_event_view()` em `engine/events.py`: classe
  DECLARADA no conjunto permitido **e** classe do CONTEÚDO até o
  teto do conjunto. Fora disso, a visão redigida. Não existe
  segunda classificação: a classe do conteúdo vem de
  `classify_payload()` (módulo 01) via `_content_class()` — a mesma
  função que `_deliver` usa.
- **O evento nunca some.** Um leitor sem autorização continua
  vendo que o evento aconteceu (nome, sequência, tick) — o que some
  é o conteúdo secreto, não o fato. Leitores que decidem fluxo pelo
  nome (`entity.died` falha a fase, `collision.resolved` conta
  contato) não perdem o sinal; e eventos desconhecidos não
  desaparecem silenciosamente (regra da missão).
- **A classe declarada barra a entrega inteira, não a visibilidade
  do conteúdo público.** Um evento declarado MISSION_SECRET com
  conteúdo PUBLIC continua visível na visão padrão (o conteúdo é
  que decide — módulos 01/09); um evento declarado PUBLIC com
  conteúdo secreto é redigido (o rótulo não abre o conteúdo —
  módulo 10). Por isso a visão redigida de um evento de conteúdo
  PUBLIC é o próprio evento — exatamente como nas superfícies
  legíveis dos módulos 13/15/16 (o snapshot do journal inclui
  falhas de conteúdo PUBLIC com o `to_dict` integral). A decisão
  foi documentada em `authorized_event_view()`: a fronteira que
  este módulo garante é o CONTEÚDO secreto; a classe declarada
  decide quem recebe o envelope inteiro.
- **Validação ansiosa.** `normalize_allowed_access()` (`events.py`)
  valida o conjunto declarado — `None` vira `{PUBLIC}`; conjunto
  vazio, string solta ou membro que não é `AccessClass` levanta
  `ValueError`. A validação acontece antes de iterar os eventos:
  validar só ao encontrar o primeiro evento aceitaria
  silenciosamente uma autorização inválida num tick sem eventos
  (foi um teste que revelou isso — ver § Testes novos).

### Por que o ContactSensor precisa de MISSION_SECRET (a autorização sensível)

O `ContactSensor` é o único leitor do lado do indivíduo — sua saída
vai direto para o cérebro — e é o único cuja autorização inclui
MISSION_SECRET. A razão é medida, não assumida: `collision.resolved`
tem conteúdo MISSION_SECRET por causa do vetor `"normal"` (dois
floats sob chave espacial, na denylist do módulo 01), embora o
sensor só precise de `entity_a`/`entity_b`. Com a visão redigida, a
redação por metade esconderia os identificadores junto com o vetor
e o sensor deixaria de detectar colisões. O conjunto declarado é o
mínimo que cobre os emissores de produção — `{RESTRICTED,
MISSION_SECRET}`: os dois eventos lidos são declarados RESTRICTED
(física e cenário), e o teto MISSION_SECRET cobre o conteúdo. É
autorização do CÓDIGO do sensor, não do indivíduo: a saída é um
único bit (contato ou não), nenhum campo do payload é encaminhado ao
cérebro, e um evento declarado PUBLIC com conteúdo secreto NÃO chega
inteiro aqui (PUBLIC não está no conjunto — a regra do módulo 10
continua valendo). Estreitar mais exigiria redação por campo (só os
identificadores de um evento de conteúdo secreto), que a redação por
metade reutilizada não expressa — registrado como follow-up
(§ Limitações, item 3), não como bypass silencioso.

### Por que runner, objetivos e cenário declaram o conjunto completo

São funções do AVALIADOR, não entradas do indivíduo: o runner
define a missão e calcula o escore; os objetivos decidem o sucesso
da missão; o cenário aplica transições de estado. Todos precisam
ver `collision.resolved` (conteúdo MISSION_SECRET) e/ou
`goal.reached` (declarado MISSION_SECRET), e as condições de evento
dos objetivos/cenário podem nomear qualquer evento — um conjunto
mínimo por nome seria frágil e mentiria sobre o papel. A autorização
completa é declarada em cada ponto de leitura, com o papel
documentado numa constante de módulo (`_EVALUATOR_ACCESS`) — o mesmo
padrão da assinatura de auditoria do `EpisodeRecorder` (módulo 16:
`allowed_access=frozenset(AccessClass)` com o papel documentado).
Não é bypass: nada do que esses leitores leem chega ao indivíduo
sem passar por um portão — sensores (saída escalar), escore
(escalar), memória coletiva (sanitizada, módulo 01) e chat
(sanitizado, módulos 01/04). O que o módulo fecha é o acesso SEM
declaração.

### Mudanças por arquivo

- **`engine/events.py`**: `authorized_event_view(event,
  allowed_access=None)` — a regra de `_deliver` como função
  pública reutilizável (declarado no conjunto + conteúdo até o
  teto → inteiro; fora disso, visão redigida por metade);
  `normalize_allowed_access()` — normalização/validação ansiosa do
  conjunto declarado.
- **`engine/world.py`**: propriedade `recent_events` passa a
  devolver a visão redigida (padrão fechado); novo
  `recent_events_for(allowed_access)`; `finish_step()`/`step()`/
  `dispatch_reported_events()` ganham `allowed_access=` opcional e
  retornam a visão autorizada em vez do tuplo interno. O tuplo
  interno `_recent_events` continua guardando os eventos inteiros
  (o barramento vivo é fronteira do processo, módulos 13–15) — o
  que muda é o que sai pelo ponto de acesso.
- **`contracts.py`**: `WorldPort.recent_events_for()` entra no
  protocolo — sensores e subsistemas que leem eventos declaram a
  autorização no contrato, não por acesso implícito. Nenhum
  `isinstance(WorldPort)` existe no código; nenhum double de teste
  implementa o protocolo (verificado por grep).
- **`domain/sensors.py`**: `ContactSensor` lê via
  `recent_events_for(_CONTACT_SENSOR_ACCESS)` com o conjunto mínimo
  `{RESTRICTED, MISSION_SECRET}` e o comentário de justificativa.
- **`engine/episode.py`**: constante `_EVALUATOR_ACCESS` com o
  papel documentado; 11 leituras de `recent_events` viram
  `recent_events_for(_EVALUATOR_ACCESS)`; 2 chamadas a
  `dispatch_reported_events()` ganham `allowed_access`.
  `episode.py:1212` (`world.events.dispatch_pending()`, ramo
  `step_limit`) NÃO foi alterado — interseção do módulo 18.
- **`engine/objectives.py` / `engine/scenario.py`**: constantes
  `_EVALUATOR_ACCESS` com o papel documentado; 4 + 2 leituras
  viram `recent_events_for(_EVALUATOR_ACCESS)`.
- **`tests/test_interactions_scenario_sensors_physics.py`**: o
  helper `_events` declara autorização completa no ponto de leitura
  (ver § Mudanças intencionais em testes existentes).

## Arquivos alterados/criados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/engine/events.py` | `authorized_event_view()`, `normalize_allowed_access()` |
| `src/neural_link_game/engine/world.py` | `recent_events` redigida por padrão; `recent_events_for()`; `allowed_access` em `finish_step`/`step`/`dispatch_reported_events` |
| `src/neural_link_game/contracts.py` | `WorldPort.recent_events_for()` |
| `src/neural_link_game/domain/sensors.py` | `ContactSensor` com `_CONTACT_SENSOR_ACCESS` |
| `src/neural_link_game/engine/episode.py` | `_EVALUATOR_ACCESS`; 11 leituras + 2 `dispatch_reported_events` autorizados |
| `src/neural_link_game/engine/objectives.py` | `_EVALUATOR_ACCESS`; 4 leituras autorizadas |
| `src/neural_link_game/engine/scenario.py` | `_EVALUATOR_ACCESS`; 2 leituras autorizadas |
| `tests/test_musa_recent_events.py` | Novo — 13 testes |
| `tests/test_interactions_scenario_sensors_physics.py` | Helper `_events` com autorização declarada (intencional, ver abaixo) |
| `audit-notes/musa-comparative-findings-2026-12-08/module-17-recent-events.md` | Este relatório |

## Mudanças intencionais em testes existentes

**Uma** mudança, no helper `_events` de
`tests/test_interactions_scenario_sensors_physics.py` — não em
asserções. Antes do módulo, o helper lia `world.recent_events` e
três testes de física (`test_circle_circle_scenario_collides_and_separates`,
`test_circle_wall_scenario_stops_at_the_wall`,
`test_world_bounds_scenario_clamps_inside_bounds`) assertavam
`event.payload["cause"]` / `["entity_a"]` de `collision.resolved`.
Depois do módulo, a propriedade devolve o payload redigido (o
conteúdo é MISSION_SECRET por causa do vetor `"normal"`) e os três
testes falhavam com `KeyError: 'cause'`. O helper é o harness de
verificação da física — papel de operador/auditor — e passou a
declarar a autorização completa no ponto de leitura
(`recent_events_for(frozenset(AccessClass))`), com o motivo em
comentário. Nenhuma asserção foi alterada; nenhum outro teste
existente precisou de mudança (os demais leitores de teste só usam
nomes, `access_class` ou payloads de conteúdo PUBLIC).

## Testes novos

`tests/test_musa_recent_events.py` — **13 testes**, todos provando
conteúdo com valores secretos distintivos (coordenadas 137/211,
`goal_distance` 307), buscando os valores no repr e nos `to_dict()`
das saídas:

| # | Teste | Prova |
|---|---|---|
| 1 | Leitor sem autorização (padrão) não recebe conteúdo secreto | payload `{"redacted": True}`; "137"/"211"/"307"/`"goal_distance"` ausentes de repr + `to_dict()` |
| 2 | Leitor padrão continua vendo conteúdo PUBLIC e metadados | payload limpo intacto; nome, sequência, tick e classe declarada preservados |
| 3 | Leitor PUBLIC explícito == padrão | `recent_events_for({PUBLIC})` idêntico à propriedade |
| 4 | A classe do CONTEÚDO decide, não o rótulo | MISSION_SECRET declarado com conteúdo PUBLIC visível; PUBLIC declarado com conteúdo secreto redigido |
| 5 | Redação por metade: payload secreto + consequence PUBLIC | só o payload vira marcador; "307" ausente |
| 6 | Redação por metade: payload PUBLIC + consequence secreta | só a consequence vira marcador; "137"/"211" ausentes |
| 7 | Leitor autorizado (todas as classes) recebe o evento inteiro | payload + consequence com 137/211/307; sequência/tick iguais aos da visão redigida (correlação) |
| 8 | `finish_step`/`step`/`dispatch_reported_events` | padrão redigido; com `allowed_access` completo, inteiro — nos três métodos |
| 9 | Autorização inválida é rejeitada | conjunto vazio, string solta, membro não-`AccessClass` → `ValueError` (inclusive num tick sem eventos — validação ansiosa) |
| 10 | `ScoreTracker.consume` com visão autorizada | `collision.resolved` com `"normal"` conta 1 colisão; `discovery.new` soma +2 |
| 11 | `ScoreTracker.consume` com visão padrão (documentação do comportamento) | colisão NÃO contada (payload redigido); descoberta PUBLIC soma +2 — é por isso que o runner declara a autorização |
| 12 | `ContactSensor` continua detectando | colisão com o observador → `(1.0,)`; colisão de outro → `(0.0,)`; morte do observador → `(1.0,)` |
| 13 | `ObjectiveSystem` e `ScenarioSystem` continuam funcionando | `entity.died` RESTRICTED falha a fase; `EventCondition` casa `door.opened`; `_apply_event_transitions` derrota a entidade |

## Testes executados

```text
cd ~/workspace/nlg-musa-worktree
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest tests/test_musa_recent_events.py -q
# 13 passed

PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q
# 2529 passed, 33 subtests passed, 0 falhas (base 2516 + 13 novos)
# Antes da correção intencional no helper de física: 3 falhas
# (KeyError: 'cause' nos 3 testes de collision.resolved) — ver § Mudanças intencionais.
```

`git diff --check` limpo. Nenhum teste existente foi alterado para
passar além do helper documentado acima. O comportamento do runner é
coberto indiretamente pela suíte existente (testes de episódio,
integração e coletiva passam com as 11 leituras autorizadas).

## Limitações restantes

1. **`world.events` continua sendo um bypass em processo**
   (fronteira do processo, módulos 13–15): quem alcança o barramento
   chama `dispatch_pending()` e recebe os eventos inteiros — é o
   módulo 18. A interseção concreta é `episode.py:1212`
   (`dispatch_pending()` direto no ramo `step_limit`, alimenta
   `ScoreTracker.consume`). Até o módulo 18, a proteção de
   `recent_events` vale para os leitores da propriedade/métodos do
   `World`, não para quem segura o barramento.
2. **O tuplo interno `_recent_events` guarda os eventos inteiros em
   memória.** Como a fila de retry (módulos 13–15): quem tem acesso
   à memória do processo vê o payload. O que este módulo garante é
   que nenhuma superfície legível — propriedade, retorno de passo,
   `WorldPort` — o exponha sem autorização declarada.
3. **O `ContactSensor` tem autorização MISSION_SECRET** (ver
   § Solução): é a autorização mais larga do lado do indivíduo, e
   existe porque a redação por metade não expressa "só os
   identificadores de um evento de conteúdo secreto". A saída é um
   bit e nenhum campo chega ao cérebro, mas estreitar exigiria
   redação por campo ou uma decisão de política de que o vetor
   `"normal"` de colisão é dado tátil observável (PUBLIC) — nenhuma
   das duas foi feita aqui; mudar o classificador do módulo 01 de
   passagem afetaria o coletor ao vivo (módulo 10) e seria
   reclassificação silenciosa.
4. **Identificadores do envelope não são classificados** (limitação
   já registrada nos módulos 10/13/16): a redação cobre payload e
   consequence, não a identidade — um identificador que codifique B
   (`zone_id`, `entity_id`) continua visível na visão redigida. O
   tema geral é do módulo 19.
5. **O nome do evento continua visível na visão redigida**
   (`goal.reached`, `phase.won`): revela *que* algo aconteceu, não
   *onde* — o mesmo residual do escalar +2 de vitória (módulos
   02–04). Não há redação que preserve o fluxo de controle (falha
   de fase, contagem de contato) e esconda o nome.
6. **`entities` / `get_entity()` / `get_transform()` continuam sem
   autorização** (ver § Outros pontos de acesso): a posição de B é
   alcançável por quem segura o `World` — a exclusão hoje é por
   sensor, não pelo ponto de acesso. Follow-up fora deste módulo.
7. **Fronteiras fora do escopo, documentadas como follow-up (não
   corrigidas aqui):** `dispatch_pending()` (`engine/events.py`) —
   módulo 18; identificadores do envelope — módulo 19. A regressão
   F3.17 continua aberta.
