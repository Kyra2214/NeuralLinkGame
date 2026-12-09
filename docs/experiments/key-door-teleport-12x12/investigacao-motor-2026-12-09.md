# INVESTIGAÇÃO DO MOTOR — NeuralLinkGame (main 04fd932d)

Data: 2026-12-09. Somente leitura: nenhum arquivo do repositório foi alterado, nenhum branch criado, nenhum push.
Método: código lido em `origin/main` = `04fd932d` (merge de `fix/musa-comparative-findings-2026-12-08`, módulos 01–38).
**Atenção:** o checkout local de `main` em `~/workspace/nlg-audit-compare` estava em `962c421b`
(pré-integração); toda a leitura abaixo foi feita no commit `04fd932d` via `git archive origin/main`
(extraído para `/tmp/nlg04`, fora do repo). Os caminhos `src/...` referem-se a esse commit.
Observação: já existe um branch local `experiment/key-door-teleport-12x12-2026-12-09` apontando
para `04fd932d` — não foi usado nem modificado nesta investigação.

---

## 1. Estrutura geral — como roda um episódio

### Quem cria mapa/mundo
- `EpisodeRunner.__init__` — `src/neural_link_game/engine/episode.py:330`. Recebe um
  `PhaseDocument` + `SimulationConfig` e carrega o mundo com `PhaseLoader().load(phase,
  spawn_individual=True, individual_id=...)` (`episode.py:358-362`).
- `PhaseLoader.load` — `src/neural_link_game/engine/phase_loader.py:62`. Converte cada
  `PhaseEntity` em `WorldEntity` com componentes, localiza o `start` e cria o indivíduo
  (`phase_loader.py:80-113`), devolve `start_entity_ids`/`goal_entity_ids`.
- `World` — `src/neural_link_game/engine/world.py` (tick, `begin_step()` `:388`,
  `finish_step()` `:391`, `step()` `:444`). O indivíduo é um `ModularIndividual`
  (`src/neural_link_game/domain/individual.py:40`, fábrica `create()` `:40-56`):
  `CircleVisual`, `CircleCollider(0.5)`, `SensorSuite`, `DirectionalMovement`,
  `PhysicsBody`, `Health()` (3.0), `Inventory()`, `CarrySlot()`.

### O laço do episódio — `EpisodeRunner.step(action)` (`episode.py:894`)
Ordem fixa por tick:
```python
self.world.begin_step()
self.agent.act(action, self.config.fixed_delta_seconds)
self.scenario.update(self.world, self.config.fixed_delta_seconds)   # regras, armadilhas, teleporte
self.physics.update(self.world, self.config.fixed_delta_seconds)    # integração + colisão
self.objectives.update(self.world, self.config.fixed_delta_seconds) # REACH/COLLECT/ACTIVATE...
self.world.finish_step()
```
- `observe()` (`episode.py:631`) devolve a tupla de floats dos sensores; `decide(observation)`
  (`episode.py:1488`) passa a observação ao cérebro (`NeuralNetwork.decide`).
- **Ação:** tupla de 2 floats `(x, y)` — `DirectionalMovement.apply_action`
  (`src/neural_link_game/domain/movement.py:32-44`): normaliza o vetor; `act()`
  (`domain/individual.py:194-214`) transforma em `velocity = direction * max_speed`.
  Há um segundo corpo, retangular com tração diferencial (`create_rectangle()`,
  `individual.py:60-88`, `action_size` 2 rodas). `action_size` é 2 no corpo padrão
  (`individual.py:94-96`).
- **Velocidade / mini-grade:** `EpisodeRunner._configure_mini_grid_movement` (`episode.py:617-629`)
  reescala `max_speed` para "uma mini-célula por tick", qualquer que seja o `fixed_delta_seconds`.
  `SimulationConfig` (`src/neural_link_game/core/config.py:10-28`): `seed=0`,
  `fixed_delta_seconds=1/60`, `max_steps_per_episode=10_000` (padrão), `max_duration_seconds=None`.

### Fim do episódio (`episode.py:1165-1233`)
- **Vitória:** `objectives.phase_state == "won"` → `status="success"`, `reason="objectives_completed"`.
- **Falha por objetivo/agente:** `phase_state == "failed"` → `status="failure"`,
  `reason="objective_or_agent_failure"`.
- **Morte por score:** `life_policy.termination_reason(...) == SCORE_FLOOR` → `status="failure"`,
  `reason="score_floor"`.
- **Timeout:** `max_duration_seconds` → `status="timeout"`, `reason="time_limit"`;
  `world.tick >= max_steps_per_episode` (ou `STEP_LIMIT`) → `status="timeout"`, `reason="step_limit"`.
- `IndividualLifePolicy` (`src/neural_link_game/evolution/lifecycle.py:19-54`):
  `max_steps=1_000`, `minimum_score=-30`; vitória tem prioridade sobre a morte no mesmo tick (`:47-49`).
- **HP:** `Health` (`src/neural_link_game/domain/interactions.py:117-151`): `maximum=3.0`,
  `current=3.0`, `apply_damage()` retorna `True` quando chega a 0. Dano vem de armadilhas
  (`scenario.py:477-510`, emite `entity.died` com `cause="trap"`), zonas de dano
  (`physics.py:601-607`, `cause="danger_zone"`) e teletransportador perigoso
  (`scenario.py:590-600`, `cause="dangerous_teleporter"`).

### Evolução (`src/neural_link_game/evolution/`)
- `EvolutionCoordinator` (`evolution/coordinator.py:73`): `run_generation(population, seed, ...)`
  (`:256-283`) = `begin_generation` → `PopulationRunner.run_batch` → `complete_generation`
  (avaliação + seleção + reprodução). `PopulationRunner`
  (`engine/population_runner.py:20`, `run_batch` `:141`) roda os membros até terminarem.
- `Population` / `PopulationMember` (`evolution/population.py:16,44`); `summary()` (`:84-117`)
  traz por membro `status`, `score` e `metrics`.
- Seleção — `SelectionPolicy` (`evolution/selection.py:11-16`): `survival_ratio=0.5`,
  `minimum_survivors=2`, `elite_count=1` (melhor genoma preservado intacto).
  `SelectionOperator.select` (`:57-88`).
- Reprodução — `PopulationBreeder.breed` (`evolution/breeding.py:34,54`): elites clonadas,
  demais filhos por mutação do pai; `breed_replacement` (`:198`) para reposição.
- Mutação — `MutationConfig` (`evolution/mutation.py:11-14`): `parameter_probability=0.05`,
  `gaussian_sigma=0.1`, `ensure_at_least_one=True`; `ParameterMutation` (`:42`); mutação
  topológica em `evolution/topology.py` (`EvolvableTopologyMutator`, usada no exemplo A→B com
  10% de chance por nascimento).
- Avaliação — `evolution/evaluation.py`; relatório por geração — `GenerationReport`
  (`evolution/reporting.py:16-86`): `best_score`, `worst_score`, `mean_score`,
  `completion_rate`, `survival_rate`, `diversity`, `eliminated_count`, `top_member_ids`.

### Camada de serviço (o "como rodar" oficial)
- `CoreService.handle(method, params)` (`src/neural_link_game/service/core_service.py:173`):
  `experiments.create`, `experiments.run_generation`, `experiments.live_step`,
  `experiments.history`, `experiments.learning` (`:147-154`).
- `LiveRun` / `TemporalLiveRun` (`service/live_run.py:83,546`): geração ao vivo passo a passo
  (`advance(steps)` `:288`, `snapshot()` `:397`).
- CLI do pacote (`src/neural_link_game/__main__.py`): `nlg init|examples|validate-phase|
  gallery|backup|bundle|update-check|migrate|...` — **não há comando CLI de "rodar N gerações"**;
  a execução de gerações é via `CoreService` (Python) ou via os scripts de exemplo (abaixo).

---

## 2. Mapas — definição, paredes, percepção

### Formatos existentes (dois, ambos em Python/dict — não há YAML)
1. **Documento de fase direto (`PhaseDocument`)** — `src/neural_link_game/domain/phase.py:70`:
   `phase_id`, `name`, `width_cells` (padrão 40), `height_cells`, `cell_width`/`cell_height`
   (1.0), `layers`, `entities: list[PhaseEntity]`, `objectives: ObjectiveGraph`, `metadata`.
   `world_width = width_cells * cell_width` (`phase.py:88-92`). `to_dict`/`from_dict`
   (`phase.py:140,218`) permitem persistir em JSON (`FilePhaseRepository`).
2. **Rascunho de grade (o formato "12×12")** — `build_grid_phase(params, existing)`
   (`src/neural_link_game/service/grid_phase.py:520-718`). `params` é um dict JSON-compatível:
   ```python
   {"name": "...", "cols": 12, "rows": 12,
    "start": {"col": 0, "row": 11}, "goal": {"col": 11, "row": 0},
    "blocks": [{"type": "wall", "col": 5, "row": 0, "w": 1, "h": 12}, ...]}
   ```
   Convenções (`grid_phase.py:1-11`): cada quadrado = 1×1 unidade do mundo; `col` cresce para a
   direita, `row` cresce para baixo (row 0 = linha de cima); mundo com Y para cima,
   `y = linhas - (row + altura/2)`. Validações: grade 1–1000 por lado (`MAX_GRID_SIDE`),
   máx. 5000 blocos, A≠B, blocos que bloqueiam não podem cobrir A ou B, blocos que bloqueiam
   não podem se sobrepor (SAT), e `path_exists()` (`grid_phase.py:478-505`) faz BFS 4-vizinhos
   para garantir caminho livre entre A e B. Devolve `(PhaseDocument, ha_caminho)`.
   Tipos de bloco e se bloqueiam — `BLOCK_TYPES` (`grid_phase.py:30-45`):
   `wall/obstacle/platform/door/crate/moving_obstacle/enemy?` — `wall: True`, `door: True`,
   `key: False`, `teleporter: False`, `enemy: False`, `trap/damage_zone/safe_zone: False`.

### Exemplo real de definição de mapa (existe no código)
`create_simple_route_phase()` — `src/neural_link_game/examples/reference_maps.py:9-62`
(20×12, A em (2,6), B em (18,6), paredes superior/inferior e dois obstáculos):
```python
PhaseEntity("top-wall", "wall", Transform2D(position=Vector2(10.0, 0.25)),
            properties={"shape": "rect", "width": 20.0, "height": 0.5, "color": "#697586"}),
PhaseEntity("obstacle-a", "obstacle", Transform2D(position=Vector2(8.0, 6.0)),
            properties={"shape": "rect", "width": 1.0, "height": 3.0, "color": "#8a6d4b"}),
return PhaseDocument(phase_id="reference-simple-route", name="Percurso de referência",
                     width_cells=20, height_cells=12, ...)
```

### Parede — o que faz
- `PhaseLoader` (`engine/phase_loader.py:181-186`): `wall`/`obstacle`/`platform`/`crate`
  ganham `RectangleCollider(width, height)` + `PhysicsBody(is_static=True)` (crate é exceção:
  `is_static=False`, `Carryable` + `Pushable`).
- **Bloqueia movimento:** sim, por resolução de impulso — `PhysicsSystem`
  (`engine/physics.py:283-297` `_resolve_circle_circle`, `_resolve_impulse`): empurra os
  corpos para fora da sobreposição e emite `collision.resolved`. **Parede não custa vida/HP**
  (nenhum dano associado a colisão; `ScorePolicy.death=-1` só se aplica a `entity.died`).
- **Percepção de parede:** `RaySensor` (`domain/sensors.py:346-420`): 8 raios, 360° (270° no
  `default_rectangle_sensors`), `max_distance=6.0`; cada raio devolve distância normalizada e
  categoria do primeiro colisor (`read()` `:408-418`; categorias em `:735`, `"wall": 1`).
  `ProximitySensor(("enemy","key","door","trap"), max_distance=8.0)` (`sensors.py:626,720`);
  `ContactSensor` para toque. Suite padrão — `default_agent_sensors()` /
  `default_rectangle_sensors()` (`sensors.py:620-630`): `SelfStateSensor`, `RaySensor`,
  `ContactSensor`, `ProximitySensor`, `BodyDimensionsSensor`. O `goal` (B) é ignorado pelos
  raios por padrão (`ignored_entity_types=("goal",)`, `sensors.py:352`).

---

## 3. Chave / porta — EXISTE (mecânica completa, mas sem o termo "key-door")

- **Catálogo:** `domain/elements.py:133-141` — `door` ("Porta", `width=0.25, height=1.0`,
  `is_open=False`, `key_id=""`) e `key` ("Chave", `radius=0.2`, `key_id` obrigatório,
  padrão `"main-key"`).
- **Estado:** `DoorState(is_open, required_key_id)` e `Collectible(item_id)` +
  `Inventory(item_ids)` — `domain/interactions.py:11-35, 153-167`.
- **Carregamento:** `phase_loader.py:213-222` (porta: `DoorState(is_open, key_id)`; **se fechada,
  ganha `RectangleCollider` + `PhysicsBody(is_static=True)` — ou seja, porta fechada é parede**)
  e `:249-256` (chave: `CircleVisual` + `CircleCollider` + `Collectible(key_id)`).
- **Pegar a chave:** por objetivo `COLLECT` — `engine/objectives.py:245-266`: ao tocar a chave,
  `collectible.collected=True`, `inventory.add(item_id)`, `target.enabled=False`, evento
  `item.collected` (`agent_id`, `item_id`, `key_id`). **Sem um `ObjectiveDefinition`
  `COLLECT` apontando para a chave, a coleta não acontece** (a coleta vive no avaliador de
  objetivos, não no contato físico).
- **Abrir a porta:** por regra de cenário, não por proximidade automática —
  `OpenDoorAction` (`engine/scenario.py:302-331`): só abre se `inventory.contains(required_key_id)`;
  emite `door.opened`. A regra é declarada na entidade porta (`"rules"`, via
  `ScenarioRuleFactory` — `engine/scenario_rules.py:20-46`: condição `has_item` /
  `proximity` / `event` + ações `open_door` / `pickup` / `neutralize` / ...).
  Depois de aberta, a física ignora a porta: `physics.py:118-126` exclui da lista de
  retângulos todo `DoorState.is_open`.
- **Validação:** `domain/phase_validation.py:242-256` (`reference.door_key`): porta com `key_id`
  exige uma chave correspondente na fase, senão erro. Teletransportador e inimigo têm
  validações de referência análogas (`:255-290`).
- **O termo literal `"key-door"` NÃO existe** em `src/` nem em `docs/` (grep exato retornou zero).
  A validação "key-door" do branch `fix/key-door-chat-stall-audit-2026-12-07-v2` **não está na
  main** (o que existe na main é a checagem de referência acima).
- **Exemplo real completo** — `create_compound_interaction_phase()`
  (`examples/reference_maps.py:167-260`): chave `red-key` em (4,2); porta `red-door` em (10,2)
  com `key_id="red-key"` e regra `{"condition": {"type": "has_item", "item_id": "red-key"},
  "actions": [{"type": "open_door", "door_entity_id": "red-door"}], "once": True}`;
  objetivos encadeados `collect-red-key (COLLECT)` → `open-red-door (ACTIVATE,
  prerequisites=("collect-red-key",))` → ... → `reach-exit (REACH)`.
  `ACTIVATE` é avaliado em `objectives.py:267-276` (`door.is_open` ⇒ completo).

---

## 4. Inimigos — EXISTE (movimento + perseguição/guarda, mas SEM dano por contato)

- **Catálogo:** `domain/elements.py:156-170` — `enemy`, `behavior ∈ {patrol, pursue, guard}`,
  `route`, `speed` (padrão 1.0), `detection_range` (5.0), `fov_degrees` (360.0),
  `guard_radius` (2.0), `objective="protect"`, `loop`.
- **Carregamento:** `phase_loader.py:258-301` — `CircleCollider` + `PhysicsBody` +
  `BehaviorComponent` com `PatrolBehavior` / `ProximityPursuitBehavior` / `GuardBehavior` +
  `ObjectiveComponent(ELIMINATE/protect)`.
- **Comportamentos** (`engine/scenario.py:40-218`):
  - `PatrolBehavior` (`:40-91`): segue `route`, inverte nas pontas (ou `loop`).
  - `ProximityPursuitBehavior` (`:94-156`): se o alvo (`target_entity_id`, em geral `"$agent"`)
    está dentro de `detection_range` e do campo de visão, persegue (`state=ALERT`); senão
    volta à patrulha de fallback ou para.
  - `GuardBehavior` (`:159-218`): protege `guard_target_id`; persegue o alvo se dentro do
    alcance, senão retorna para dentro de `guard_radius` do objeto protegido.
- **Dano: NÃO.** Não há nenhum caminho de dano associado a inimigo: a colisão círculo–círculo
  só resolve impulso (`physics.py:283-297`); as únicas causas de `entity.died` no motor são
  `trap` (`scenario.py:505-513`), `danger_zone` (`physics.py:601-607`) e
  `dangerous_teleporter` (`scenario.py:590-600`). O inimigo, portanto, **atrapalha/bloqueia e
  persegue, mas não mata nem tira HP por contato**.
- **O agente pode neutralizar o inimigo:** `NeutralizeEntityAction`
  (`scenario.py:380-402`): desativa o alvo (`enabled=False`, `state=DEFEATED`, evento
  `entity.defeated`). No exemplo de referência (`reference_maps.py:185-199`), uma regra de
  `proximity` (`target_entity_id="$agent"`, `radius=1.0`) no próprio guarda dispara
  `neutralize` — ou seja, no exemplo canônico quem "morre" no encontro é o inimigo.
  O objetivo correspondente é `ELIMINATE` (`reference_maps.py:209-216`).

---

## 5. Teleporte — EXISTE

- **Catálogo:** `domain/elements.py:142-148` — `teleporter`, `target_entity_id` (obrigatório),
  `dangerous=False`, `cooldown_steps=1`.
- **Carregamento:** `phase_loader.py:303-312` — `CircularZone(SAFE)` + `TeleporterLink`
  (`domain/interactions.py:37-67`): `target_entity_id`, `dangerous`, `cooldown_steps`,
  `last_trigger_tick`, `armed`.
- **Funcionamento:** `ScenarioSystem._process_teleporters` (`engine/scenario.py:522-600`):
  ao entrar no círculo do teletransportador (distância ≤ raio + raio do agente), se `armed` e
  fora do cooldown, o agente é reposicionado instantaneamente na posição do destino
  (`agent.transform = Transform2D(position=destination.transform.position, ...)`),
  velocidade e aceleração zeradas, evento `entity.teleported`. O destino também é desarmado
  (evita ping-pong); rearma quando ninguém está sobre nenhum teletransportador e o cooldown
  passou. **Se o destino for `dangerous=True`, emite `entity.died`
  (`cause="dangerous_teleporter"`) logo após o teleporte.**
- **Emparelhamento:** no rascunho de grade, por `pair_id` (exatamente 2 por par) ou por
  `target_entity_id` recíproco explícito (`grid_phase.py:595-625`); sem par, os restantes são
  emparelhados em ordem de declaração; `core_service.py:505-517` revalida (cada par = 2).
  Validação de fase: `phase_validation.py:255-266` (`reference.teleporter_target`).

---

## 6. Descobertas (`discovery.new`) — como funcionam

- **Emissão:** `EpisodeRunner.report_discovery(discovery_id, context_id, metadata)`
  (`engine/episode.py:2565-...`). Exige evidências `state` + `action` + `consequence`
  (senão `ValueError`). Tipos de `discovery_id` emitidos no `step()`:
  - `spatial-cell:{x}:{y}` ao entrar numa célula nova (`episode.py:965-990`) — **só a 1ª vez
    por célula para a população; a célula de B é excluída** (`current_cell not in
    self._secret_cells()`, `:970-976`); o ponto de nascimento não conta
    (`_record_spatial_visit(spawn_cell, spawn_cell)` no exemplo A→B).
  - `item-collected:{fase}:{revisão}:{item}` (`:993-1010`), `door.opened` / `entity.activated`
    / `entity.defeated` etc. (`:1016-1185`), `phase-solution:{fase}:{revisão}` na vitória
    (`:1175-1185`, sem a observação posterior — módulo 03).
- **Classificação — `CollectiveMemory.classify_and_record`**
  (`src/neural_link_game/memory/collective_memory.py:381-597`, SQLite):
  - `is_new` (primeira classificação) = `True` **somente na primeira inserção do registro**
    (`INSERT OR IGNORE ... rowcount == 1`, `:472-479`); repetições só incrementam
    `observation_count`.
  - **Validação independente:** o registro vira `status='validated'`, `confidence=1.0`
    quando há **≥ 2 `individual_id` distintos** com `independent_confirmation=1` no mesmo
    `context_id` (`:527-566`); repetições do mesmo indivíduo não contam (`:395-398`).
  - `is_validated(discovery_id, ...)` (`:599-623`) lê esse status.
- **Composição final no episódio** (`episode.py:2616-2647`):
  ```python
  is_new = bool(classified_as_new and independently_validated)
  ```
  ou seja: uma descoberta só é `discovery.new` (e pontua) quando é inédita **e** confirmada por
  uma segunda fonte independente; caso contrário vira `discovery.known`.
- **Recompensa:** `ScorePolicy.new_discovery = 2`, `known_discovery = 0`
  (`domain/scoring.py:47-48`). A validação cria um `discovery_reward_claims` de **+2 para o
  primeiro observador** (`collective_memory.py:575-596`); a aplicação é tardia via
  `pending_rewards()` (`:765-795`) / `apply_late_discovery_reward` (`scoring.py:139`).
  Eventos no bus: `discovery.new` / `discovery.known` (`scoring.py:17-18`).
- **Onde fica registrado:** `CollectiveMemory` (SQLite `collective.sqlite3`: tabelas
  `discoveries`, `discovery_evidence`, `validation_history`, `discovery_reward_claims`) +
  memória individual (`individual_memory.record_knowledge`, `episode.py:2656-2683`) +
  evento no bus (desde o módulo 21, a identidade espacial viaja como digest opaco
  `discovery-ref:<sha256[:16]>`, não como `spatial-cell:x:y` — `episode.py:2715-2745`).
- **Caveat conhecido (consta da memória do projeto, não re-verificado aqui):** o digest do
  live-view (`LiveRun._digest_events`, `service/live_run.py:185`) só digere `discovery.new`,
  e as linhas de descoberta do live-view estavam zeradas — causa provada pré-existente na base.

---

## 7. Como rodar um experimento

### Opção A — script de exemplo A→B (o mais próximo de "N gerações × M indivíduos")
`src/neural_link_game/examples/run_a_to_b_population.py` — **não usa gerações discretas**:
população contínua de 10 vidas ativas, renascimento por morte, herança do Alfa.
```bash
PYTHONPATH=src python -m neural_link_game.examples.run_a_to_b_population \
  --seed 7 --population-size 10 --max-population-steps 5000 --penalty-regime contextual
```
Parâmetros (`main()`, fim do arquivo): `--seed` (padrão 7), `--population-size` (padrão 10),
`--max-population-steps` (padrão 5.000 rodadas globais), `--penalty-regime
{legacy,contextual}` (padrão `contextual`), `--experiment-id` (padrão `a-to-b-2plusx`),
`--output` (padrão `artifacts/<exp>/result.json`), `--memory-dir`. Saída: `result.json` +
`individual-logs.jsonl` + SQLite de memórias em `artifacts/<exp>/memory/`.
Mapa usado: `create_single_goal_400_phase()` (`reference_maps.py:261-...`, A (0,200) → B
(300,200), 400 passos). **Limitação:** o mapa está fixo no código; para usar um mapa 12×12
com chave/porta/inimigos/teleporte é preciso trocar a fase em `_make_life`/`main` (o script
não aceita `--phase`).
Modelo de vida: `IndividualLifePolicy(max_steps=400, minimum_score=-30)`; morte por
`score_floor` herda o cérebro do Alfa da rodada (maior score) com mutação
(`ParameterMutation`, `parameter_probability=0.08`, `gaussian_sigma=σ=0.15` ou `0.30` se
estagnado ≥500 rodadas) + 10% de mutação topológica; 15–30% dos nascimentos usam o
`BehaviorArchive`; 25% de linhagem aleatória se estagnado. Relatórios tabulares a cada 100
rodadas com `discovered_cells_total`, `passed_cells_total`, `score`, `life_steps`,
`generation`, `curiosity_score` etc.

### Opção B — experimento de um indivíduo
```bash
PYTHONPATH=src python -m neural_link_game.examples.run_single_goal --seed 7 --max-steps 10000
# saída padrão: artifacts/single-goal-a-to-b.json
```
(`examples/run_single_goal.py:1-60`.)

### Opção C — API de serviço (gerações discretas de verdade)
```python
from neural_link_game.service.core_service import CoreService
service = CoreService(project_root)  # pasta do projeto (fases em phases/, etc.)
service.handle("experiments.create", {
    "experiment_id": "exp-12x12", "phase_id": "<id-da-fase>",
    "population_size": 10, "seed": 7,
    "max_steps_per_episode": 400,
    "life_policy": {"max_steps": 400, "minimum_score": -30}})
for _ in range(N_GERACOES):
    service.handle("experiments.run_generation", {"experiment_id": "exp-12x12"})
service.handle("experiments.history", {"experiment_id": "exp-12x12"})
service.handle("experiments.learning", {"experiment_id": "exp-12x12"})
```
(`core_service.py:585-636` para `create` — defaults: `population_size=10`, `seed=0`,
`max_steps_per_episode=10_000`; `run_generation` em `:621-636` chama
`EvolutionCoordinator.run_generation` e avança `population.generation`.)
Fase via grade: `service.handle("phases.create_from_grid", {...draft...})` usa
`build_grid_phase` (`core_service.py:307`) — verificar o nome exato do método no serviço
antes de usar (o chamador existe; o nome do comando não foi transcrito aqui).

### Opção D — benchmark pronto (menor esforço)
`run_learning_benchmark(seeds=(11,23,37), generations=6, population_size=8, max_steps=160)`
(`lab/evolution_benchmark.py:74-130`): cria fase, `CoreService`, roda N gerações por seed e
devolve comparação com baseline aleatório. CLI: `python -m neural_link_game.lab.evolution_benchmark`
(`main` em `:197`).

### O que "vida" significa
Três sentidos distintos, não confundir:
1. **Vida/HP:** `Health` 3.0 (`interactions.py:117-121`); dano só de armadilha/zona de dano/
   teleporte perigoso. Não há regeneração nem "vidas extras".
2. **Vida de um indivíduo (no exemplo A→B):** um episódio de no máximo **400 passos**
   (`max_steps=400`) ou até o score atingir **-30** (`minimum_score`), ou vitória.
   É o `IndividualLifePolicy` (`evolution/lifecycle.py:19-54`).
3. **Geração:** no `EvolutionCoordinator`, uma geração = todos os membros da população
   rodarem seu episódio até o fim + seleção + reprodução (`coordinator.py:256-283`).
   No exemplo A→B não há gerações discretas: há reposição contínua e `generation` é a
   profundidade da linhagem (filho = geração do pai + 1).

### Métricas por geração
- `GenerationReport` (`evolution/reporting.py:16-86`) por geração + `EvolutionHistory.trends()`
  (`:103-135`); `Population.summary()` (`evolution/population.py:84-117`) por membro.
- Cobertura de células: `EpisodeRunner.individual_map.visited_cell_set()`
  (`engine/individual_map.py`; usado no A→B para `individual_discoveries`) e
  `individual_passages` (células passadas, `floor(x), floor(y)`).
- Chegadas em B: `status == "success"` / `completion_rate` no relatório; `score_tracker.metrics`
  (`domain/scoring.py:57+`: `steps`, `distance_traveled`, `collisions`, `deaths`, `completed`).
- Descobertas: contagem via `CollectiveMemory` (tabela `discoveries`, status `candidate`/
  `validated`) ou via eventos `discovery.new` do episódio.

---

## 8. Testes

```bash
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -m pytest tests -q
```
- **2.807 testes coletados** (`pytest --collect-only`: `2807 tests collected in 9.90s`).
- **Execução completa medida agora: `2807 passed, 68 subtests passed in 254.03s (0:04:14)`**,
  exit 0, sem falhas. Rodado a partir de `/tmp/nlg04` (cópia de `origin/main`, sem tocar o repo).
- 214 arquivos em `tests/` (213 com `def test_`). `pyproject.toml`: `requires-python >=3.11`,
  `dependencies = []`, sem seção `[tool.pytest]` (config padrão); entry points
  `nlg` / `neural-link-game` / `neural-link-game-examples`.

---

## Tabela final — EXISTE / NÃO EXISTE (main 04fd932d)

| Item | Status | Evidência |
|---|---|---|
| Paredes (bloqueiam movimento) | **EXISTE** | `elements.py:103-106` (`wall`); `phase_loader.py:181-186` (`RectangleCollider` + `PhysicsBody` estático); `physics.py:283-297` (impulso); não custam vida |
| Chave (item colecionável) | **EXISTE** | `elements.py:138-141`; `phase_loader.py:249-256` (`Collectible`); coleta via objetivo `COLLECT`, `objectives.py:245-266` |
| Porta (bloqueia até abrir com chave) | **EXISTE** | `elements.py:133-137`; `phase_loader.py:213-222` (fechada = colisor); `scenario.py:302-331` (`OpenDoorAction` exige `key_id` no inventário); `physics.py:118-126` (aberta não colide) |
| Inimigos | **EXISTE** (patrol/pursue/guard) | `elements.py:156-170`; `phase_loader.py:258-301`; `scenario.py:40-218`; **sem dano por contato** — só empurram; morte do agente só por armadilha/zona/teleporte perigoso |
| Teleporte / portal | **EXISTE** | `elements.py:142-148`; `phase_loader.py:303-312`; `scenario.py:522-600`; pares por `pair_id`/`target_entity_id`; `dangerous=True` mata |
| Mapa configurável 12×12 | **EXISTE** | `build_grid_phase` (`service/grid_phase.py:520`), `cols=12, rows=12`, `start`/`goal` + `blocks`; e `PhaseDocument` direto (`domain/phase.py:70`) |
| Runner de gerações | **EXISTE** | `EvolutionCoordinator.run_generation` (`evolution/coordinator.py:256`); `CoreService` `experiments.create/run_generation` (`service/core_service.py:585-636`); exemplo contínuo `run_a_to_b_population.py` (sem gerações discretas) |
| Métricas por geração | **EXISTE** | `GenerationReport` (`evolution/reporting.py:16`), `EvolutionHistory`, `Population.summary()` (`evolution/population.py:84`), logs do A→B a cada 100 rodadas |
| Termo "key-door" no código/docs | **NÃO EXISTE** | grep exato por `key-door` em `src/` e `docs/` = zero ocorrências; a mecânica existe com os nomes `key`/`door`/`has_item`/`open_door` |
| CLI `nlg` para rodar gerações | **NÃO EXISTE** | `__main__.py` só tem `init/examples/validate-phase/gallery/backup/bundle/...`; gerações rodam via `CoreService` (Python) ou scripts em `examples/` |
| Dano/morte por contato com inimigo | **NÃO EXISTE** | nenhuma referência a dano de inimigo em `engine/`; `entity.died` só por `trap`/`danger_zone`/`dangerous_teleporter` |

## Exemplo mínimo de mapa 12×12 (rascunho de grade, formato aceito por `build_grid_phase`)

```python
from neural_link_game.service.grid_phase import build_grid_phase

draft = {
    "name": "Labirinto 12x12 chave-porta",
    "cols": 12, "rows": 12,
    "start": {"col": 0, "row": 11},   # A: canto inferior esquerdo
    "goal": {"col": 11, "row": 0},    # B: canto superior direito
    "blocks": [
        {"type": "wall", "col": 5, "row": 0, "w": 1, "h": 5},          # parede vertical
        {"type": "wall", "col": 6, "row": 5, "w": 1, "h": 1},          # (a porta ocupa o vão)
        {"type": "key", "col": 2, "row": 10, "w": 1, "h": 1,
         "properties": {"key_id": "main-key"}},
        {"type": "door", "col": 5, "row": 5, "w": 1, "h": 1,
         "properties": {"key_id": "main-key", "is_open": False,
            "rules": [{"condition": {"type": "has_item", "item_id": "main-key"},
                       "actions": [{"type": "open_door", "door_entity_id": "block-0004"}],
                       "once": True}]},
        {"type": "enemy", "col": 8, "row": 6, "w": 1, "h": 1,
         "properties": {"behavior": "patrol", "speed": 0.5,
                        "route": [{"x": 8.0, "y": 6.0}, {"x": 10.0, "y": 6.0}], "loop": True}},
        {"type": "teleporter", "col": 1, "row": 1, "w": 1, "h": 1,
         "properties": {"pair_id": "t1"}},
        {"type": "teleporter", "col": 10, "row": 10, "w": 1, "h": 1,
         "properties": {"pair_id": "t1"}},
    ],
}
phase, ha_caminho = build_grid_phase(draft, existing_phase_ids=[])
```

Ressalvas do exemplo: (a) o `door_entity_id` da regra é o id gerado `block-NNNN` (ordem dos
blocos, 1-based — conferir após a montagem, pois `build_grid_phase` numera os blocos na ordem
da lista); (b) a porta é um bloco que bloqueia (`BLOCK_TYPES["door"]=(..., True)`), então o
vão que ela ocupa precisa existir na parede — o `path_exists` valida o caminho **ignorando**
a porta? Não: `path_exists` considera **todos** os blocos que bloqueiam, incluindo a porta
fechada (`grid_phase.py:478-505`), então um mapa em que a porta é a única passagem A→B
**falha** na validação de alcançabilidade — é preciso deixar um caminho alternativo ou
validar a fase por outra via (ponto a confirmar antes do experimento); (c) a chave só é
coletada se houver um objetivo `COLLECT` para ela — `build_grid_phase` cria apenas o
objetivo `reach-point-b` (`grid_phase.py:690-697`), então para o experimento é preciso
acrescentar os objetivos `COLLECT`/`ACTIVATE` ao `PhaseDocument` resultante (como no exemplo
`reference-compound-interaction`, `reference_maps.py:205-232`).

## Lacunas / pontos a confirmar antes do experimento (não são bloqueios, são checagens)
1. `path_exists` × porta como única passagem (item b acima).
2. Nome exato do comando de serviço para criar fase a partir da grade (`core_service.py:307`
   chama `build_grid_phase`; o nome do método `phases.*` não foi transcrito).
3. O inimigo não causa dano: se o experimento precisa de "morte por inimigo", será preciso
   compor com `trap`/`damage_zone` ou implementar dano — não existe hoje.
4. A coleta da chave depende de objetivo `COLLECT` explícito; o `build_grid_phase` não o cria.
