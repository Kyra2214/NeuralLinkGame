# Módulo 03 — Exploração e comportamento

**Frente 3 da investigação forense do experimento 12×12 (chave, porta e teleporte)**
Experimento: `key-door-teleport-12x12-2026-12-09` · 21 de 35 gerações · 630 indivíduos · mapa 12×12 (144 células) · seed 7 · vida 550 ticks · piso de score −30.
Data da investigação: 2026-12-09. Somente leitura: nenhum código foi alterado, nenhum experimento foi re-executado, nenhuma memória foi modificada.

> **Nota de escopo / divergência de HEAD.** A tarefa indicava o HEAD `e9843de9` no branch `experiment/key-door-teleport-12x12-2026-12-09`. O worktree local `~/workspace/nlg-experimento-12x12` estava com HEAD `04fd932d` (merge da main). Verifiquei por `git diff e9843de9 HEAD -- src/`: o código de `src/` é **idêntico** entre os dois commits, exceto pela ausência em `04fd932d` do arquivo `src/neural_link_game/examples/key_door_teleport_12x12.py` (cenário do experimento, presente só em `e9843de9`). O script do runner e o cenário foram lidos via `git show e9843de9:...` para `/tmp`, sem checkout e sem modificação. Todas as citações de código abaixo valem para ambos os commits. A memória coletiva SQLite do experimento (`/tmp/nlg-12x12-memory`) **não existe mais** (tmpfs limpo); por isso algumas contas de validação de descobertas não puderam ser refeitas a partir do banco — ver §6.5.

## Classificação usada

Cada conclusão traz um rótulo: **CONFIRMADO** (código + dados concordam), **PROVÁVEL** (evidência forte, mas com uma inferência), **NÃO CONFIRMADO** (hipótese sem prova), **REFUTADO** (evidência contrária), **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** (faltam dados e não há como obtê-los sem novo experimento).

---

## 1. Objetivo

Explicar por que o mapa foi quase todo descoberto globalmente (127/144 células) mas nenhum indivíduo explorou parcela equivalente (máximo 30 células, 20,8%; média 11,8). Investigar: como o agente decide a direção; como usa os sensores; como interpreta paredes e obstáculos; se reconhece que está preso; se abandona trajetórias improdutivas; se aprende com colisões repetidas; se identifica regiões já exploradas; se usa o mapa individual e o conhecimento coletivo; qual a diferença entre descobrir uma célula e aproveitar a informação; e se a exploração está sendo penalizada indevidamente.

**Não foram introduzidos** atalhos para B, vetores de objetivo, coordenadas secretas ou pistas de navegação — apenas investigação.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `src/neural_link_game/domain/brain.py` | Rede feedforward (`NeuralNetwork`, `decide`/`forward`) |
| `src/neural_link_game/domain/sensors.py` | `SelfStateSensor`, `RaySensor`, `ProximitySensor`, `ContactSensor`, `GoalVectorSensor` (proibido), `_entity_category_code` |
| `src/neural_link_game/engine/episode.py` | `EpisodeRunner`: `observe`, `_compute_observation`, `step`, `decide`, `_record_spatial_visit`, `report_discovery`, penalidades |
| `src/neural_link_game/domain/scoring.py` | `ScorePolicy`, `ScoreTracker` |
| `src/neural_link_game/evolution/exploration.py` | `ExplorationPressureTracker` (pressão por ausência de descoberta) |
| `src/neural_link_game/evolution/lifecycle.py` | `IndividualLifePolicy` (piso de score −30) |
| `src/neural_link_game/engine/individual_map.py` | `IndividualSpatialMap` (mapa individual + 20 features) |
| `src/neural_link_game/engine/spatial_grid.py` | `MINI_GRID_SUBDIVISIONS = 10`, `world_to_cell` |
| `src/neural_link_game/domain/movement.py`, `domain/individual.py` | `DirectionalMovement.apply_action`, `ModularIndividual.create_circle`/`act` |
| `src/neural_link_game/engine/physics.py` | Resolução de colisão (velocidade) |
| `src/neural_link_game/evolution/population.py`, `evolution/coordinator.py` | Flags da população; ligação da memória coletiva; `memory_decision_policy = None` |
| `src/neural_link_game/memory/collective_memory.py` | `classify_and_record`, `_record_identity`, `pending_rewards` |
| `src/neural_link_game/engine/individual_planning.py` | `produced_information`, planejamento contextual (D8/D9) |
| `src/neural_link_game/evolution/selection.py`, `evolution/evaluation.py` | Seleção por score; `stable_score` |
| `scripts/run_key_door_teleport_12x12.py` (em `e9843de9`, lido via `git show`) | Definições das métricas: `stuck`, teleporte, `visited_cells_list` ordenada, descobertas |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` (em `e9843de9`) | Mapa, objetivos, regra da porta |
| `~/workspace/experimento-chave-teleporte-12x12/results.json`, `results-individuals.jsonl`, `map.json` | Dados do experimento (630 linhas) |

## 3. Fluxo real encontrado

### 3.1 Decisão: uma rede reativa, sem memória de trajetória

1. A cada tick, `EpisodeRunner.observe()` (`engine/episode.py:631`) monta a observação: sensores do agente + (neste experimento) **nada mais** — ver §3.4.
2. `EpisodeRunner.decide()` (`engine/episode.py:1488`) passa a observação à rede (`domain/brain.py:116`, `decide` → `forward`) e devolve a ação neural. Os dois caminhos de memória que poderiam substituir a ação neural estão **desligados** neste experimento: `memory_decision_policy = None` (`evolution/coordinator.py:411`) e não há repositório de memória episódica ligado (`episode_memory_repository` é `None` por padrão; `evolution/coordinator.py:81`), logo `episodic_replay_policy` nunca é configurado. **A ação é sempre a saída pura da rede.**
3. A rede é feedforward, sem recorrência e sem estado: `NeuralNetworkConfig` com camadas ocultas `(16, 12)` e saída 2 (`domain/brain.py:16-24`). A saída é um vetor direção `(x, y)` em `[-1, 1]²`, normalizado para versor em `DirectionalMovement.apply_action` (`domain/movement.py:29-40`) e aplicado com velocidade de **0,1 unidade de mundo por tick** — isto é, **1 mini-célula por tick** (`engine/episode.py:617-630`, `_configure_mini_grid_movement`; `MINI_GRID_SUBDIVISIONS = 10`, `engine/spatial_grid.py:7`).
4. O agente é um círculo de raio 0,5 (`domain/individual.py:36-56`, `create_circle`, defaults `visual_radius = collider_radius = 0.5`).

**Consequência estrutural:** o cérebro decide apenas com o instante presente. Não há entrada de "para onde eu já fui", "há quanto tempo estou aqui" ou "esta direção já falhou" — exceto o que vazar indiretamente pelos sensores (§3.2).

### 3.2 Sensores: o que o cérebro realmente vê (23 entradas)

Como a fase não define `agent_sensors` no metadata, vale `default_agent_sensors()` (`domain/sensors.py`, fim do arquivo): **23 entradas** = `self_state` (4) + `rays` (16) + `contact` (1) + `proximity` (2).

| Sensor | Entradas | O que entrega | Limite relevante |
|---|---|---|---|
| `SelfStateSensor` (`sensors.py:178`) | 4 | Velocidade normalizada (vx, vy) + `sin`/`cos` da rotação | A rotação **não muda com a ação** (movimento direcional não gira o corpo); `sin`/`cos` são praticamente constantes. Velocidade é zerada/refletida na colisão (`engine/physics.py:374-376, 451-454`) — ver §6.3 |
| `RaySensor` (`sensors.py:346`) | 16 | 8 raios, 360°, alcance 6,0: distância normalizada + categoria do 1º colisor | Categoria é um código grosseiro (`sensors.py:733`): parede **e porta = 1**, inimigo = 2, chave = 4, armadilha = 5, **teleporte e qualquer tipo desconhecido = 6** (default). O cérebro **não distingue parede de porta** pelos raios. B (`goal`) é explicitamente ignorado (`ignored_entity_types = ("goal",)`) |
| `ContactSensor` (`sensors.py:228`) | 1 | 1,0 se houve colisão ou morte no passo anterior, senão 0,0 | **Um único bit, só do tick anterior.** Não diz com o quê, de que lado, nem há quantos ticks. Não há contador nem histórico |
| `ProximitySensor` (`sensors.py:272`) | 2 | Distância normalizada + código do **alvo mais próximo** entre `("enemy", "key", "door", "trap")`, alcance 8,0 | Só **um** alvo por vez: se um inimigo está mais perto que a chave, a chave some da observação. Teleporte **não** está na lista. Além de 8,0, retorna `(1.0, 0.0)` — indistinguível de "não há alvo" |

`GoalVectorSensor` é proibido por desenho (`sensors.py`, `read` levanta `ValueError`): B não orienta a exploração — **CONFIRMADO**. Não há sensor de bordas do mundo (`WorldBoundarySensor` só existe se configurado; não foi), nem sensor de teleporte, nem sensor de "preso".

### 3.3 Como paredes e obstáculos são interpretados

- **Não há interpretação simbólica.** O cérebro recebe apenas distâncias+categorias dos raios e o bit de contato. "Parede à frente" é um padrão de 16 números que a rede precisa aprender a associar a "virar". Não existe desvio automático, contorno de obstáculo, nem planejamento de rota no caminho decisão→ação (o planejador contextual existe, mas está desligado — §3.4).
- **Colisão não ensina nada duradouro.** `ScoreTracker.consume` (`domain/scoring.py:100-139`) só **conta** colisões em `metrics.collisions`; não há delta de score por colisão. O único efeito de uma colisão no comportamento futuro é indireto: (a) a velocidade refletida/zerada aparece no `SelfStateSensor` no tick seguinte; (b) o bit de contato = 1 no tick seguinte; (c) a evolução (seleção) pode, ao longo de gerações, favorecer genomas que reagem a esses sinais. Dentro de uma vida, **não há aprendizado com colisões repetidas**: nenhum contador de colisões por direção, nenhum reforço, nenhuma memória episódica ativa. **CONFIRMADO.**
- **Preso não é reconhecido pelo agente.** Não existe nenhum sinal de "estou preso" na observação: nem deslocamento acumulado, nem tempo na mesma célula, nem contagem de visitas (o mapa individual tem `visits(cell)`, mas o sensor de mapa está desligado — §3.4). A detecção de "preso" existe **só no avaliador externo** (o runner, que define `stuck` como mesma célula 12×12 por ≥ 50 ticks consecutivos) e na penalidade de inatividade do `step` (§3.5), que **mata** o indivíduo em vez de informá-lo. **CONFIRMADO.**

### 3.4 O que estava DESLIGADO neste experimento (flags)

O runner (`scripts/run_key_door_teleport_12x12.py`) chama `PopulationFactory().create(...)` sem `spatial_chat_decision` e não ajusta nenhuma flag depois. Resultado — todos os defaults de `EpisodeRunner.__init__`:

| Recurso | Estado | Evidência |
|---|---|---|
| Sensor de mapa individual (20 entradas) | **DESLIGADO** | `episode.py:536` `individual_map_sensor_enabled = False`; só `examples/run_a_to_b_population.py` liga; o runner não liga |
| Decisão por chat espacial (+3 entradas, +1 saída) | **DESLIGADO** | `episode.py:534`; `population.py:170` default `spatial_chat_decision: bool = False` |
| Recebimento coletivo (`collective_receive_mode`) | `"off"` | `episode.py:505` |
| Planejamento contextual D8/D9 (inclui penalidade por repetição sem rumo) | **DESLIGADO** | `episode.py:552`; `_assess_planning` só roda `if self.contextual_planning_enabled` (`episode.py`, em `step`) |
| Regime de penalidade | `"legacy"` | `episode.py:513` (default); o runner não define `"contextual"` |
| Replay de memória episódica / decisão por memória coletiva | **INERTE** | `coordinator.py:411` (`memory_decision_policy = None`); sem repositório episódico, `episodic_replay_policy` não é configurado |

**Isto é decisivo para a Frente 3:** o mapa individual **existe e é alimentado** (`_record_spatial_visit`, `episode.py:1817-1874`, registra cada célula visitada; `_ensure_individual_map_seeded`, `episode.py:825`, semeia herança/chat), mas **o cérebro nunca o vê** neste experimento, porque o sensor de mapa estava desligado. O conhecimento coletivo também existe (a memória SQLite classifica descobertas e paga recompensas tardias), mas **nunca entra na decisão**: só entra no score, depois do fim da geração.

### 3.5 O que realmente move o score — e mata o episódio

`ScoreTracker` (`domain/scoring.py:39-58`): `new_discovery = +2`, `known_discovery = 0`, `death = −1`. **Não há** penalidade por passo, por colisão, por estagnação ou por repetição de célula no `ScoreTracker`: `apply_repeated_cell_penalty` levanta `RuntimeError` ("penalidade por repetição de célula está suspensa", `scoring.py:159-167`) e o campo `repeated_cell = −30` é legado suspenso (`scoring.py:50`, `to_dict` marca `"repeated_cell_status": "suspended"`).

As únicas fontes de score negativo estão em `EpisodeRunner.step` (`episode.py:1094-1151`):

1. **Inatividade −50:** 10 ticks consecutivos com deslocamento `< 1e-4` e sem interação relevante (`item.collected` / `door.opened` / `entity.activated` / `objective.completed`) → `apply_penalty(kind="inactivity.penalty", delta=-50)` (`episode.py:1104-1118`). Uma única aplicação já põe o score em ≤ −30 (partindo de 0, salvo descobertas acumuladas) e encerra a vida no mesmo tick ou no seguinte, via piso.
2. **Pressão de exploração −10:** `ExplorationPressureTracker.advance` (`evolution/exploration.py:78-109`): sem descoberta própria validada ("verde"), após carência inicial (100 ticks + 50), cada 50 ticks sem verde cobra −10. O relógio **não** é zerado por "exploração válida" no tick (`advance` retorna `()` quando `valid_exploration=True`, mas `steps_since_green` continua crescendo e `penalties_applied` não avança — a cobrança acumulada dispara de uma vez no primeiro tick sem exploração válida). O relógio só zera com `record_green` (descoberta validada, `exploration.py:60-77`), chamado em `report_discovery` quando uma descoberta espacial vira nova/validada (`episode.py:2731`).
3. **Morte −1** (`scoring.py`, `consume`, evento `entity.died`).

O piso: `IndividualLifePolicy(minimum_score=-30)` (`evolution/lifecycle.py:24,50-54`) — `life_score <= −30` encerra a vida com `reason = "score_floor"`. Sem essas três cobranças, o score **só subiria** (+2 por descoberta). Ou seja: **o episódio não termina por "não explorar"; termina porque o relógio de pressão e/ou a inatividade derrubam o score até −30.**

### 3.6 Descobrir ≠ aproveitar: a unidade de descoberta é a mini-célula

Ponto central, verificado no código e que muda a leitura de todos os números de "descoberta":

- `world_to_cell` converte posição para a **mini-grade** de 0,1 unidade (`engine/spatial_grid.py:10-15`, `MINI_GRID_SUBDIVISIONS = 10`). O mapa 12×12 tem **120×120 = 14.400 mini-células**.
- `step` (`episode.py:948-980`) reporta uma descoberta `spatial-cell:{x}:{y}` a **cada entrada numa mini-célula** (não por célula 12×12), com o contexto de decisão = fase+revisão+estado dos objetivos (`episode.py:1668-1677`).
- A descoberta só vale +2 quando é **inédita e validada por 2 indivíduos distintos** no mesmo contexto (`memory/collective_memory.py:381-399`, `classify_and_record`; `_record_identity`, `collective_memory.py:69-92`, trata células espaciais como fato global da fase). A recompensa chega **sempre depois** do fim da geração, via `pending_rewards` → `apply_pending_discovery_rewards` (`evolution/coordinator.py:212-260`).
- Verificação empírica isolada (script em `/tmp/probe_disc.py`, sem tocar no experimento): 3 indivíduos entrando repetidamente na mesma mini-célula geram **1 única** recompensa, para o primeiro autor, quando o segundo confirma; reentradas não pagam de novo.

**Consequências:**
- "1.071 descobertas" **não** são 1.071 células 12×12: são mini-células (e poucas semânticas: item/porta/objetivo). Um indivíduo pode acumular dezenas de descobertas varrendo mini-células novas **dentro de poucas células 12×12** — é exatamente o caso do maior descobridor (§5).
- Descobrir uma mini-célula **não alimenta nenhuma decisão futura do próprio indivíduo** nesta configuração: não entra na observação (sensor de mapa desligado), não vira alvo, não vira memória consultada na decisão. A informação da descoberta só existe como (a) +2 no score, (b) registro na memória coletiva, (c) `record_green` que adia a pressão. **Descobrir e aproveitar são circuitos separados; o segundo estava desligado.** **CONFIRMADO.**
- O mapa individual registra visitas (`record_visit`, `individual_map.py:128-133`) e o sensor, quando ligado, entregaria 20 features: posição própria (2), extensão do território conhecido em 8 direções e densidade em 8 setores — **quantizadas em 4 níveis** (`individual_map.py:40-46`, módulo 26: a forma exata do conjunto conhecido é destruída; sobrevive só a orientação grossa) — mais visitas à célula atual e fração conhecido/total (`individual_map.py:139-165`). Mesmo ligado, ele diria "há território conhecido naquela direção", nunca "vá para a célula (x,y) inexplorada" (não há direção-alvo nem lista de fronteiras). **PROVÁVEL** que, mesmo ligado, o ganho de exploração seria limitado — mas isso é hipótese, não fato deste experimento.

## 4. Evidências no código (arquivo:linha)

- Decisão puramente reativa, sem estado: `domain/brain.py:16-24` (config `(16,12)`, saída 2), `domain/brain.py:116-117` (`decide` → `forward`).
- Ação = versor de direção, 0,1 unidade/tick: `domain/movement.py:29-45`, `engine/episode.py:617-630`.
- Observação de 23 entradas, sem mapa/chat/planejamento: `domain/sensors.py` (`default_agent_sensors`, fim do arquivo); `engine/episode.py:505, 534, 536, 552` (flags desligadas); `engine/episode.py:669-710` (`_compute_observation` só anexa extras se as flags estiverem ligadas).
- Memória não decide: `evolution/coordinator.py:411` (`memory_decision_policy = None`); `engine/episode.py:1488-1640` (`decide` cai no `return neural_action` quando não há política de memória).
- Raios não distinguem parede de porta; teleporte = categoria 6: `domain/sensors.py:346-...` (`RaySensor`), `domain/sensors.py:733-746` (`_entity_category_code`: `wall`/`door` = 1, sem entrada para `teleporter` → default 6).
- Proximidade vê só o alvo mais próximo, sem teleporte: `domain/sensors.py:272-...` (`ProximitySensor`, `target_types = ("enemy", "key", "door", "trap")`).
- Contato é 1 bit do tick anterior: `domain/sensors.py:228-...` (`ContactSensor`).
- Colisão só conta, não pune nem ensina: `domain/scoring.py:100-139` (`consume`, `collision.resolved` → `metrics.collisions += 1`).
- Penalidade por célula repetida suspensa: `domain/scoring.py:159-167`, `domain/scoring.py:173-188` (`apply_penalty` recusa `delta == -30`).
- Inatividade −50 após 10 ticks parado: `engine/episode.py:1094-1118`.
- Pressão −10/50 ticks sem verde, após carência 150: `evolution/exploration.py:78-109`; `record_green` em `evolution/exploration.py:60-77`, chamado em `engine/episode.py:2731`.
- Piso −30 encerra a vida: `evolution/lifecycle.py:24, 50-54`.
- Descoberta = mini-célula, +2 só com 2 fontes, recompensa tardia: `engine/spatial_grid.py:7, 10-15`; `engine/episode.py:948-980`; `memory/collective_memory.py:69-92, 381-399, 765-795`; `evolution/coordinator.py:212-260`.
- Mapa individual alimentado mas não observado: `engine/episode.py:1817-1874` (`_record_spatial_visit`), `engine/episode.py:825-843` (semeadura), `engine/individual_map.py:139-165` (features quantizadas, `individual_map.py:40-46`).
- Porta abre por `has_item`, sem proximidade (explica o vencedor — §5.4): `engine/scenario_rules.py:37` (`has_item` → `InventoryCondition`); regra no cenário (`examples/key_door_teleport_12x12.py`, bloco da porta `block-0007`, `once: True`).

## 5. Evidências nos resultados (números reais dos JSONs)

Base: `results-individuals.jsonl` (630 linhas) e `results.json`. Todos os números abaixo foram recalculados a partir dos arquivos; divergências de arredondamento com o relatório final são de ±0,1.

### 5.1 Cobertura: global alta, individual baixa — e sem tendência de aprendizagem

| Métrica | Valor |
|---|---|
| Cobertura acumulada | 127/144 (88,19%) |
| Células nunca visitadas | 17: 10 paredes, porta (10,11), B (11,11) e 6 livres no canto NE (9,0), (9,1), (10,0), (10,1), (11,0), (11,1) |
| Cobertura do espaço livre | **127/132 = 96,2%** (as 12 células parede/porta/B são intransitáveis) |
| `visited_cells` por indivíduo: média / mediana / máximo / mínimo | **11,81 / 12 / 30 / 1** |
| Distribuição | ≤5: 151 inds; 6–10: 115; 11–20: 309; 21–40: 55; >40: **0** |
| Média por geração | 8,9 (g0) → 13,6 (g20), oscilando entre 7,8 e 15,5, sem subida sustentada; correlação geração × média de visitadas = **−0,195** |
| Melhor score por geração | 142 (g0) → valores negativos a partir de g8; correlação geração × melhor score = **−0,472** (piora) |

**CONFIRMADO:** não há sinal de aprendizagem de exploração ao longo das 21 gerações — a cobertura individual não cresce e o melhor score cai.

### 5.2 O score é dominado pelo relógio, não pelo comportamento

Decomposição exata do score final: `score = 2 × discoveries_new + residual`, onde o residual só assume os valores da cobrança:

| Residual | Indivíduos | Leitura |
|---|---|---|
| −30 | 411 | exatamente 3× −10 de pressão (ticks 150, 200, 250) |
| −50 | 77 | 1× −50 de inatividade |
| −60 | 50 | inatividade + 1× pressão |
| −70 | 26 | inatividade + 2× pressão |
| −1 | 45 | 1 morte (−1) sem outras cobranças |
| −11 / −21 / −20 | 21 | morte combinada com pressão/inatividade |

- `reason = score_floor`: **564/630 (89,5%)**; `final_tick` mediano **250** — exatamente o tick da 3ª cobrança de pressão; 326 dos 564 terminaram entre os ticks 250–299.
- `reason = objective_or_agent_failure`: 65 (todos por morte; ver Módulo 05).
- Colisões: total **99.713**; média 158,3; mediana 151,5; máximo 430. Correlação colisões × score = **−0,029** (nula — coerente com o código: colisão não pune).
- Correlação `visited_cells` × score = **−0,014** (nula): visitar mais células 12×12 **não** aumenta o score. O que paga é mini-célula nova validada, não célula 12×12.

### 5.3 Preso: metade da população, sem recuperação sistemática

- `stuck` (mesma célula 12×12 por ≥ 50 ticks consecutivos, definição do runner): **319/630 (50,6%)**.
- `stuck_recovered` (voltou a mudar de célula antes do fim): **125/319 (39,2%)**.
- `stuck_max_run_ticks`: média 72,4; mediana 51; máximo 252.
- Indivíduos presos vivem **mais** (final_tick médio 259,3 vs 183,7 dos não-presos) e terminam com score **menos negativo** (−27,96 vs −33,10): ficar parado numa célula, mas com micro-deslocamento ≥ 1e-4 por tick (empurrando a parede), evita a penalidade de inatividade (−50) enquanto as descobertas de mini-células vizinhas — ou a simples ausência de cobrança enquanto houver "exploração válida" no tick — adiam a pressão. Ou seja, **o sistema premia a agitação local e pune a parada total, mas nenhum dos dois tem relação com sair do lugar.** **PROVÁVEL** (a mecânica é confirmada no código; a atribuição causal aos números é inferência, embora consistente: presos têm final_tick maior justamente porque não sofrem o −50).

### 5.4 Descobertas: micro-novidade, não exploração do mapa

- `discoveries_new` total **1.071**, todas `late_validation` (100% tardias — nenhuma validada durante o próprio episódio).
- **505/630 indivíduos tiveram 0 descobertas novas** (mediana 0); 125 tiveram ≥ 1; só 33 tiveram ≥ 10; 2 tiveram ≥ 50.
- Correlação `visited_cells` (12×12) × `discoveries_new` = **0,166** (fraca); correlação `discoveries_new` × mini-células visitadas = **0,163** (fraca — porque a maioria das mini-células visitadas nunca é validada por um segundo indivíduo no mesmo contexto, e a validação depende da população, não do indivíduo).
- Maior descobridor: geração 0, `population-7-individual-010` — **106 descobertas, 12 células 12×12, 110 mini-células, score 142, final_tick 122, 71 colisões, `reason = score_floor`**. Ganhou 106×2 = 212 e perdeu 70 (−50 inatividade + 2× −10 pressão, pelos resíduos). **Ele é o melhor score do experimento inteiro sem sair de 12 células** — a prova empírica de que o sistema de recompensa paga micro-novidade de trajetória, não exploração do mapa. **CONFIRMADO.**
- O vencedor (`population-7-individual-001`, g0, score 38): 22 células, 29 descobertas, 60 colisões, chave no tick 105, **porta aberta no tick 106 mas `reached_door_tick` só 174**, fim no tick 185. A porta abre por regra `has_item` no momento da coleta, em qualquer lugar do mapa — não porque o agente chegou à porta. **CONFIRMADO** (código + dados).

### 5.5 Chave/porta: o funil é estreito e não é de exploração

- Chaves coletadas: **5/630**; portas abertas: **5/630** (as mesmas 5 — a porta abre automaticamente com a chave); B alcançado: **1/630**.
- Apenas 5 indivíduos em 630 visitaram a célula da chave (6,6) — 3 usuários de teleporte e 2 não-usuários. A chave não é um problema de "explorar pouco": é um problema de **não haver nenhum mecanismo que leve o agente ao centro do mapa** (nenhum sensor aponta para a chave além de 8 unidades; o `ProximitySensor` só a mostra se ela for o alvo mais próximo).

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

### CONFIRMADO — C1. O cérebro não recebe nenhuma informação sobre onde já esteve
Sensor de mapa individual desligado; chat desligado; planejamento desligado; memória coletiva e episódica inertes na decisão. A observação tem 23 entradas instantâneas. Um agente **não pode** distinguir "célula nova" de "célula revisitada pela 10ª vez", nem "estou preso há 100 ticks" de "acabei de chegar". A consequência direta é a cobertura individual estagnada (máx. 30 células) com cobertura global alta (a população, por deriva aleatória de 630 tentativas, cobre 96,2% do espaço livre).

### CONFIRMADO — C2. A recompensa paga micro-novidade, não exploração do mapa
A unidade de descoberta é a mini-célula (120×120). O maior score do experimento (142) veio de 106 mini-células dentro de 12 células 12×12. Seleção por score (`SelectionPolicy`, `ranking_mode = "score"`, `evolution/selection.py:98`) então **seleciona genomas que varrem mini-células novas em área pequena**, não genomas que cobrem o mapa. Isso explica simultaneamente: (a) a média de 11,8 células por indivíduo; (b) a ausência de tendência de aprendizagem (correlação negativa do melhor score com a geração); (c) por que 505 indivíduos tiveram 0 descobertas — a validação exige um segundo indivíduo na mesma mini-célula, o que é loteria em corredores pouco frequentados.

### CONFIRMADO — C3. O episódio é encerrado pelo relógio de pressão/inatividade, não por avaliação de exploração
564/630 mortes por `score_floor`; o resíduo −30 em 411 indivíduos é exatamente 3× −10 (ticks 150/200/250); a mediana de `final_tick` é 250. O agente tem ~150 ticks de carência e depois precisa produzir uma descoberta **validada** a cada 50 ticks — algo que depende de outro indivíduo passar pela mesma mini-célula — ou morre. A exploração **é** penalizada, mas não "indevidamente" no sentido de uma regra de passo: é penalizada por um relógio global de validação que o indivíduo não controla e não enxerga (não há nenhum sinal de "faltam N ticks para a cobrança" na observação). O −50 de inatividade pune parada total, mas **não** pune empurrar a parede no mesmo lugar (deslocamento ≥ 1e-4 por tick basta para zerar o contador) — por isso presos vivem mais que os não-presos.

### CONFIRMADO — C4. Colisões repetidas não geram aprendizado nem custo
99.713 colisões, correlação com score −0,029, sem delta de score e sem entrada de histórico na observação. O único vestígio é o bit de contato de 1 tick e a velocidade refletida. Um agente pode empurrar a mesma parede por 250 ticks (máximo de `stuck_max_run_ticks`) sem que nada no sistema registre "esta direção falhou".

### PROVÁVEL — H1. A deriva inicial é quase aleatória e o resto é inércia da rede
Com 8 raios de 360° e ação de direção contínua, os genomas da geração 0 se comportam como caminhantes com viés direcional fixo (cada rede tem uma direção preferida dada pelos pesos iniciais). Isso é consistente com: a concentração de primeiros teleportes nos ticks 80–100 (ver Módulo 05), a ausência de melhora entre gerações e o fato de o único vencedor estar na geração 0 (sorte, não aprendizagem — também registrado no relatório final do experimento). Não há registro de pesos/ativações nos JSONs para confirmar o viés por indivíduo, por isso **PROVÁVEL**, não confirmado.

### NÃO CONFIRMADO — H2. Ligar o sensor de mapa individual resolveria a exploração
O sensor existe e entregaria orientação grossa do território conhecido (20 features quantizadas em 4 níveis). Mas: (a) a quantização destrói a forma exata do conjunto conhecido; (b) não há representação de fronteira/alvo inexplorado; (c) a recompensa continuaria pagando mini-célula, então o incentivo econômico não mudaria. É plausível que ajude marginalmente, mas não há evidência neste experimento — e a hipótese contrária (o gargalo é a recompensa, não a observação) tem mais apoio nos dados (C2). Requer experimento dedicado.

### REFUTADO — R1. "A exploração está sendo penalizada por passo, colisão ou repetição de célula"
Não há penalidade por passo, por colisão ou por repetição de célula no `ScoreTracker` (`domain/scoring.py`). A penalidade de −30 por célula repetida está **suspensa** e levanta `RuntimeError` se invocada. As cobranças reais são inatividade (−50) e pressão por ausência de descoberta validada (−10/50 ticks). A frase "a exploração é penalizada" só é verdadeira no sentido de C3 (relógio de validação).

### NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS — N1. Contagem exata de registros validados por geração
A memória coletiva SQLite foi apagada com o tmpfs. Os JSONs registram apenas os eventos de score (1.071 descobertas, todas tardias). Não é possível recontar quantos registros distintos foram validados, nem qual fração das mini-células visitadas chegou a ser validada, sem re-executar o experimento — o que está fora do escopo desta investigação.

## 7. Impacto no experimento

1. **O experimento mediu deriva + relógio, não exploração.** Com o cérebro cego ao próprio histórico e a recompensa pagando mini-célula, a métrica "células 12×12 visitadas" ficou desacoplada do fitness. O resultado "127/144 global, 11,8 por indivíduo" é o esperado desse desenho, não uma surpresa.
2. **A seleção trabalhou contra a missão.** Sobrevivem os genomas com mais mini-células validadas — isto é, os que frequentam corredores populares — e não os que chegam perto da chave. O melhor score caiu ao longo das gerações (−0,472) porque, conforme as mini-células populares se esgotam (já validadas, não pagam de novo ao mesmo autor), sobra menos "verde" para colher.
3. **O piso de score encurtou a vida útil de exploração para ~250 ticks** (mediana), embora a vida fosse de 550: 89,5% dos indivíduos morreram pelo relógio antes de esgotar o tempo. O mapa foi coberto pela soma de 630 vidas curtas, não por vidas longas que aprendem.
4. **O único sucesso (geração 0) não é evidência de aprendizagem** — é um genoma aleatório cuja deriva passou pela chave, com a porta abrindo automaticamente na coleta.

## 8. Impacto potencial no projeto

1. **A arquitetura de recompensa de descoberta precisa de uma unidade alinhada ao objetivo de exploração.** Pagar por mini-célula (0,1 unidade) quando a pergunta experimental é sobre células 12×12 cria um ótimo local (varrer o quintal) que compete com o comportamento desejado (cobrir o mapa). Qualquer experimento futuro de exploração herdará este viés se a unidade não for revista.
2. **Observação sem história é um teto estrutural.** Enquanto o mapa individual, o chat e o planejamento estiverem desligados por padrão nos runners, nenhum experimento medirá "exploração com memória" — medirá deriva reativa. O fato de esses recursos existirem no motor e estarem desligados no runner é uma armadilha de configuração: o motor parece capaz e o experimento não usa a capacidade.
3. **O relógio de pressão acopla o indivíduo à população de forma opaca.** A cobrança depende de validação por terceiros, mas o indivíduo não vê o relógio nem a validação. Em mapas maiores ou populações menores, o mesmo mecanismo pode matar toda a população por "falta de verde" mesmo com exploração genuína — um risco de validade para experimentos futuros.
4. **A penalidade de inatividade tem um furo (deslocamento ≥ 1e-4).** Empurrar a parede conta como "atividade". Qualquer métrica de "preso" baseada em deslocamento, e não em mudança de célula, subestima o travamento — como mostram os 319 presos com vida média maior que os não-presos.
5. **Nada aqui vaza B nem cria atalho:** a investigação confirma que `GoalVectorSensor` está banido, que a observação não contém coordenadas de objetivo e que a porta abre por regra de inventário (não por proximidade). O problema é o oposto: falta informação legítima (histórico próprio), não excesso de informação secreta.

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

```bash
# 1. Confirmar que o código de src/ é idêntico entre e9843de9 e o HEAD do worktree
git -C ~/workspace/nlg-experimento-12x12 diff --stat e9843de9 HEAD -- src/

# 2. Ler o runner e o cenário do commit do experimento (sem checkout)
git -C ~/workspace/nlg-experimento-12x12 show e9843de9:scripts/run_key_door_teleport_12x12.py | sed -n '140,240p'
git -C ~/workspace/nlg-experimento-12x12 show e9843de9:src/neural_link_game/examples/key_door_teleport_12x12.py | sed -n '1,140p'

# 3. Recalcular as estatísticas deste módulo a partir dos JSONs (somente leitura)
python3 - <<'EOF'
import json, statistics, math, collections
rows = [json.loads(l) for l in open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
vc = [r['visited_cells'] for r in rows]
print('visited média/mediana/máx:', round(statistics.mean(vc),2), statistics.median(vc), max(vc))
print('stuck:', sum(r['stuck'] for r in rows), 'recuperados:', sum(r['stuck_recovered'] for r in rows))
print('resíduo score - 2*desc:', collections.Counter(r['score'] - 2*r['discoveries_new'] for r in rows).most_common())
print('score_floor:', sum(1 for r in rows if r['reason']=='score_floor'))
print('colisões total:', sum(r['collisions'] for r in rows))
EOF

# 4. Verificar o comportamento do classificador de descobertas (teste isolado, /tmp, sem tocar no experimento)
#    (script probe_disc.py usado nesta investigação; recriar com CollectiveMemory em diretório temporário)

# 5. Conferir as flags desligadas no EpisodeRunner
grep -n "individual_map_sensor_enabled = False\|spatial_chat_decision_enabled = False\|collective_receive_mode = \"off\"\|contextual_planning_enabled = False" \
  ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/episode.py
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Decidir a unidade de descoberta** (mini-célula vs célula 12×12 vs região) antes de qualquer novo experimento de exploração — e alinhar a recompensa, o `record_green` e a métrica de cobertura à mesma unidade.
2. **Experimento controlado com o sensor de mapa individual ligado** (e, separadamente, com chat/planejamento), para medir o efeito isolado de cada recurso na cobertura por indivíduo — hoje o efeito é desconhecido (H2).
3. **Dar ao agente um sinal de estagnação na observação** (ou, no mínimo, registrar nos resultados o `exploration_pressure` por indivíduo): hoje o relógio que mata o episódio é invisível para quem decide.
4. **Fechar o furo da inatividade**: definir "atividade" por mudança de mini-célula (ou célula 12×12), não por deslocamento ≥ 1e-4 — ou documentar explicitamente que empurrar a parede conta como atividade.
5. **Revisar o acoplamento validação→sobrevivência**: avaliar se a cobrança de pressão deve depender de descoberta *própria observável* (entrar em mini-célula nova para si) em vez de descoberta *validada por terceiros*, que o indivíduo não controla.
6. **Preservar a memória coletiva fora de tmpfs** nos próximos experimentos (ou exportar `discoveries`/`discovery_reward_claims` ao fim), para que a auditoria de descobertas seja refeita sem re-execução (N1).
7. **Não usar `visited_cells_list` como trajetória**: a lista é **ordenada alfabeticamente** (runner, `sorted(...)`) — não há ordem temporal de visita nos JSONs. Análises de "antes/depois" por indivíduo exigem a trajetória, que não foi persistida.
