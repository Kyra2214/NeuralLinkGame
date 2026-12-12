"""Fase E — Mundo e interações (missão pós-forense 12×12).

Causas raiz investigadas nesta fase (ver
``docs/forense-12x12/fase-E-mundo-interacoes.md``):

- B oculto até a descoberta, mas sem partilha: o registro
  ``final-point-found`` era contextual e não viajava — a população
  nunca aprendia onde B está, mesmo após a descoberta legítima.
- Vitória por raio (REACH a 0,95 do centro, sem pisar em (11,11))
  colidia com a métrica de cobertura e com REGRAS §3.3 ("concluir é
  entrar efetivamente em B").
- Porta aberta à distância (regra ``has_item`` pura), sem distinguir
  destrancar de abrir; e o ``door-opened`` nunca era registrado como
  descoberta porque a regra vive na porta e o evento marcava a própria
  porta como ator.
- Teleporte sem representação: categoria "outro", sem sensor, sem
  descoberta da ligação; pads a 1,0 da armadilha (limite exato).
- ``enemy-found`` (+2) e ``item-used`` (+3) sem produtor na tabela
  oficial; métricas sem separar coletou/abriu/chegou/atravessou.
"""
from __future__ import annotations

import json
from math import hypot

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.interactions import DoorState, Inventory, TeleporterLink
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.domain.sensors import (
    ContactSensor,
    ProximitySensor,
    RaySensor,
    SensorSuite,
    TeleportedSensor,
    build_sensors_from_config,
    default_agent_sensor_config,
    default_agent_sensors,
)
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.scenario import (
    AllCondition,
    InventoryCondition,
    OpenDoorAction,
    ProximityCondition,
    ScenarioSystem,
    UnlockDoorAction,
)
from neural_link_game.engine.scenario_rules import ScenarioRuleFactory
from neural_link_game.engine.world import World
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.service.grid_phase import GridPhaseError, build_grid_phase

AUTH = issue_evaluator_authorization()
COLS = ROWS = 8
KEY_ID = "gold-key"


# ------------------------------------------------------------ helpers


def _build_phase(blocks, *, goal=(7, 7), with_key_objective=True,
                 reach_mode="radius", key_entity_id="block-0001"):
    params = {
        "name": "fase-e",
        "phase_id": "fase-e",
        "cols": COLS,
        "rows": ROWS,
        "start": {"col": 0, "row": 0},
        "goal": {"col": goal[0], "row": goal[1]},
        "blocks": blocks,
    }
    phase, _ = build_grid_phase(params, existing_phase_ids=[])
    objectives = []
    if with_key_objective:
        objectives.append(ObjectiveDefinition(
            "collect-gold-key", ObjectiveKind.COLLECT,
            target_entity_id=key_entity_id, description="Coletar a chave.",
        ))
    # D1/D2 (2026-12-11): porta sem ACTIVATE é rejeitada pelo validador —
    # a cadeia de vitória inclui a abertura, como o editor gera. O REACH
    # mantém os pré-requisitos de antes; só a existência do ACTIVATE muda.
    for index, block in enumerate(blocks, start=1):
        if isinstance(block, dict) and block.get("type") == "door":
            objectives.append(ObjectiveDefinition(
                f"open-block-{index:04d}", ObjectiveKind.ACTIVATE,
                target_entity_id=f"block-{index:04d}",
                prerequisites=("collect-gold-key",) if with_key_objective else (),
                description="Abrir a porta com a chave.",
            ))
    objectives.append(ObjectiveDefinition(
        "reach-point-b", ObjectiveKind.REACH, target_entity_id="goal",
        prerequisites=("collect-gold-key",) if with_key_objective else (),
        reach_mode=reach_mode,
        description="Chegar a B.",
    ))
    phase.objectives = ObjectiveGraph(objectives=objectives)
    return phase


def _open_phase(*, reach_mode="radius"):
    return _build_phase([], with_key_objective=False, reach_mode=reach_mode)


def _runner(phase, individual_id="test-agent"):
    return EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id=individual_id,
    )


def _place(runner, position):
    runner.agent.transform = Transform2D(
        position=position,
        rotation_radians=runner.agent.transform.rotation_radians,
        scale=runner.agent.transform.scale,
    )
    body = runner.agent.components.try_get(PhysicsBody)
    if body is not None:
        body.velocity = Vector2()
        body.acceleration = Vector2()
    from collections import deque
    runner._recent_positions = deque([position], maxlen=11)


def _drive(runner, target, max_steps=200):
    """Guia o agente até perto do alvo; devolve os passos usados."""
    for step in range(max_steps):
        if runner.status != "running":
            return step
        offset = target - runner.agent.transform.position
        if hypot(offset.x, offset.y) < 0.15:
            return step
        magnitude = hypot(offset.x, offset.y)
        runner.step((offset.x / magnitude, offset.y / magnitude))
    return max_steps


def _wire_collective(runner, collective):
    runner.discovery_classifier = collective.classify_and_record
    runner.discovery_validation_checker = collective.is_validated
    runner.collective_memory = collective


def _wire_learning(runner, repo):
    runner.learning_memory = repo
    runner.semantic_memory_base_size = sum(
        sensor.descriptor.output_size
        for sensor in runner.agent.get_component(SensorSuite).sensors
    )


def _entity(entity_id, entity_type="thing", x=0.0, y=0.0):
    return WorldEntity(entity_id, entity_type, Transform2D(position=Vector2(x, y)))


def _door_rules():
    return ScenarioRuleFactory().build([
        {
            "condition": {"type": "has_item", "item_id": KEY_ID},
            "actions": [{"type": "unlock_door", "door_entity_id": "door-1"}],
            "once": True,
        },
        {
            "condition": {
                "type": "all",
                "conditions": [
                    {"type": "has_item", "item_id": KEY_ID},
                    {"type": "proximity", "target_entity_id": "$agent", "radius": 1.5},
                ],
            },
            "actions": [{"type": "open_door", "door_entity_id": "door-1", "proximity_radius": 1.5}],
            "once": True,
        },
    ])


def _door_world(*, agent_position=(2.0, 2.0), with_key=True):
    world = World()
    door = _entity("door-1", "door", 10.0, 2.0)
    door.add_component(DoorState(required_key_id=KEY_ID))
    door.add_component(RectangleCollider(0.3, 2.0))
    door.add_component(PhysicsBody(is_static=True))
    door.add_component(_door_rules())
    world.add_entity(door)
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(*agent_position))
    )
    if with_key:
        agent.components.try_get(Inventory).add(KEY_ID)
    world.add_entity(agent)
    return world, door, agent


# ------------------------------------------------- 1. REACH por célula (P2-3)


def test_reach_cell_mode_requires_entering_target_cell():
    """Decisão P2-3: com reach_mode="cell", a 0,93 do centro de B (fora
    da célula) NÃO conclui; dentro da célula, conclui."""
    runner = _runner(_open_phase(reach_mode="cell"))
    goal = Vector2(7.5, 0.5)  # centro de B no mundo (col 7, row 7)
    _place(runner, Vector2(7.5 - 0.93, 0.5))
    runner.step((0.0, 0.0))
    assert runner.objectives.phase_state == "running"
    assert runner.objectives.statuses["reach-point-b"].value != "completed"
    _place(runner, Vector2(7.2, 0.5))
    runner.step((0.0, 0.0))
    assert runner.objectives.phase_state == "won"


def test_reach_radius_mode_keeps_legacy_behavior():
    """Controle: com reach_mode="radius" (padrão), a 0,93 do centro de B
    conclui — a semântica legada é preservada para quem a declara."""
    runner = _runner(_open_phase(reach_mode="radius"))
    _place(runner, Vector2(7.5 - 0.93, 0.5))
    runner.step((0.0, 0.0))
    assert runner.objectives.phase_state == "won"


def test_reach_mode_validation_and_round_trip():
    graph = ObjectiveGraph(objectives=[
        ObjectiveDefinition("r", ObjectiveKind.REACH, reach_mode="cell"),
    ])
    graph.validate_structure()
    restored = ObjectiveGraph.from_dict(graph.to_dict())
    assert restored.objectives[0].reach_mode == "cell"
    with pytest.raises(ValueError):
        ObjectiveGraph(objectives=[
            ObjectiveDefinition("r", ObjectiveKind.REACH, reach_mode="near"),
        ]).validate_structure()


def test_reach_cell_victory_implies_b_found_in_same_tick(tmp_path):
    """Com o modo "cell", entrar na célula de B com os pré-requisitos
    cumpridos registra B_FOUND e B_ENTERED no mesmo tick — dois eventos
    separados, sem a colisão vitória × cobertura do modo raio."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    runner = _runner(_open_phase(reach_mode="cell"))
    _wire_collective(runner, collective)
    _place(runner, Vector2(7.2, 0.5))
    runner.step((0.0, 0.0))
    assert runner.objectives.phase_state == "won"
    diagnostics = runner.individual_diagnostics()
    assert diagnostics["mission_funnel"]["goal_found_tick"] == runner.world.tick
    assert diagnostics["mission_funnel"]["goal_entered_tick"] == runner.world.tick
    assert collective.is_validated(
        "final-point-found:fase-e:1", phase_id="fase-e",
        phase_revision=1, context_id="spatial-global",
    ) is False  # uma só fonte: ainda não validado


# ------------------------------------------------- 2. estados chave/porta


def test_door_state_derives_unlocked():
    assert DoorState(required_key_id="k").is_unlocked is False
    assert DoorState(is_open=False).is_unlocked is True  # sem chave
    assert DoorState(is_open=True, required_key_id="k").is_unlocked is True
    # Valor explícito (p.ex. restaurado) é respeitado.
    assert DoorState(required_key_id="k", is_unlocked=True).is_unlocked is True
    assert DoorState(is_open=False, is_unlocked=False).is_unlocked is False


def test_unlock_door_action_only_unlocks_with_key():
    world = World()
    door = _entity("door", "door")
    door.add_component(DoorState(required_key_id="key-1"))
    world.add_entity(door)
    agent = _entity("agent", "individual")
    inventory = agent.add_component(Inventory())
    world.add_entity(agent)
    UnlockDoorAction("door").execute(world, agent)
    assert door.components.get(DoorState).is_unlocked is False  # sem a chave
    assert door.components.get(DoorState).is_open is False
    inventory.add("key-1")
    UnlockDoorAction("door").execute(world, agent)
    UnlockDoorAction("door").execute(world, agent)  # idempotente
    assert door.components.get(DoorState).is_unlocked is True
    assert door.components.get(DoorState).is_open is False  # destrancar ≠ abrir
    world.finish_step()
    assert [e.name for e in world.recent_events].count("door.unlocked") == 1


def test_open_door_action_unlocks_then_opens_and_names_agent_as_actor():
    world = World()
    door = _entity("door", "door")
    door.add_component(DoorState(required_key_id="key-1"))
    world.add_entity(door)
    agent = _entity("agent", "individual")
    inventory = agent.add_component(Inventory())
    world.add_entity(agent)
    OpenDoorAction("door").execute(world, agent)
    assert door.components.get(DoorState).is_open is False
    inventory.add("key-1")
    OpenDoorAction("door").execute(world, agent)
    assert door.components.get(DoorState).is_unlocked is True
    assert door.components.get(DoorState).is_open is True
    world.finish_step()
    unlocked = [e for e in world.recent_events if e.name == "door.unlocked"]
    opened = [e for e in world.recent_events if e.name == "door.opened"]
    assert len(unlocked) == 1 and len(opened) == 1
    assert unlocked[0].payload["actor_entity_id"] == "agent"
    assert opened[0].payload["actor_entity_id"] == "agent"


def test_open_door_action_refuses_far_agent_with_proximity_radius():
    """Abrir exige proximidade quando o raio é configurado: longe, a
    porta destranca (posse da chave) mas continua fechada."""
    world = World()
    door = _entity("door", "door", 10.0, 2.0)
    door.add_component(DoorState(required_key_id="key-1"))
    world.add_entity(door)
    agent = _entity("agent", "individual", 2.0, 2.0)
    agent.add_component(Inventory()).add("key-1")
    world.add_entity(agent)
    OpenDoorAction("door", proximity_radius=1.5).execute(world, agent)
    assert door.components.get(DoorState).is_unlocked is True
    assert door.components.get(DoorState).is_open is False
    agent.transform = Transform2D(position=Vector2(9.5, 2.0))
    OpenDoorAction("door", proximity_radius=1.5).execute(world, agent)
    assert door.components.get(DoorState).is_open is True


def test_open_door_action_legacy_long_range_preserved():
    """Sem proximity_radius, o comportamento legado de longo alcance é
    preservado (cenários que o usam devem declará-lo explicitamente)."""
    world = World()
    door = _entity("door", "door", 10.0, 2.0)
    door.add_component(DoorState(required_key_id="key-1"))
    world.add_entity(door)
    agent = _entity("agent", "individual", 2.0, 2.0)
    agent.add_component(Inventory()).add("key-1")
    world.add_entity(agent)
    OpenDoorAction("door").execute(world, agent)
    assert door.components.get(DoorState).is_open is True


def test_door_rules_unlock_far_and_open_near_with_agent_as_actor():
    """Causa raiz do door-opened nunca registrado: a regra vive na porta,
    então o evento anterior marcava a própria porta como ator e o
    produtor do episódio descartava a abertura. Agora o ator é o agente."""
    world, door, agent = _door_world(agent_position=(2.0, 2.0), with_key=True)
    ScenarioSystem().update(world, 0.1)
    world.finish_step()
    assert door.components.get(DoorState).is_unlocked is True
    assert door.components.get(DoorState).is_open is False  # longe: só destranca
    unlocked = [e for e in world.recent_events if e.name == "door.unlocked"]
    assert len(unlocked) == 1
    assert unlocked[0].payload["actor_entity_id"] == "agent"
    agent.transform = Transform2D(position=Vector2(9.5, 2.0))
    ScenarioSystem().update(world, 0.1)
    world.finish_step()
    assert door.components.get(DoorState).is_open is True
    opened = [e for e in world.recent_events if e.name == "door.opened"]
    assert len(opened) == 1
    assert opened[0].payload["actor_entity_id"] == "agent"


def test_door_rules_do_not_open_without_key():
    world, door, agent = _door_world(agent_position=(9.5, 2.0), with_key=False)
    ScenarioSystem().update(world, 0.1)
    world.finish_step()
    assert door.components.get(DoorState).is_unlocked is False
    assert door.components.get(DoorState).is_open is False
    assert [e.name for e in world.recent_events if e.name in {"door.unlocked", "door.opened"}] == []


def test_all_condition_requires_every_subcondition():
    world, door, agent = _door_world(agent_position=(2.0, 2.0), with_key=True)
    condition = AllCondition(conditions=(
        InventoryCondition(KEY_ID),
        ProximityCondition("$agent", 1.5),
    ))
    # Tem a chave, mas está longe da porta.
    assert condition.evaluate(world, door) is False
    agent.transform = Transform2D(position=Vector2(9.5, 2.0))
    assert condition.evaluate(world, door) is True


def test_scenario_rules_factory_builds_unlock_and_all():
    rules = _door_rules()
    assert len(rules.rules) == 2
    assert type(rules.rules[0].actions[0]).__name__ == "UnlockDoorAction"
    assert type(rules.rules[1].condition).__name__ == "AllCondition"
    assert type(rules.rules[1].actions[0]).__name__ == "OpenDoorAction"
    assert rules.rules[1].actions[0].proximity_radius == 1.5


# ------------------------------------------------- 3. validação chave/porta


def test_key_door_validation_rejects_duplicate_key_ids():
    with pytest.raises(GridPhaseError):
        build_grid_phase({
            "name": "x", "phase_id": "x", "cols": 8, "rows": 8,
            "start": {"col": 0, "row": 0}, "goal": {"col": 7, "row": 7},
            "blocks": [
                {"type": "key", "col": 1, "row": 1, "w": 1, "h": 1,
                 "properties": {"key_id": "k"}},
                {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
                 "properties": {"key_id": "k"}},
            ],
        }, existing_phase_ids=[])


def test_key_door_validation_rejects_door_without_matching_key():
    with pytest.raises(GridPhaseError):
        build_grid_phase({
            "name": "x", "phase_id": "x", "cols": 8, "rows": 8,
            "start": {"col": 0, "row": 0}, "goal": {"col": 7, "row": 7},
            "blocks": [
                {"type": "door", "col": 3, "row": 3, "w": 1, "h": 1,
                 "properties": {"key_id": "missing-key"}},
            ],
        }, existing_phase_ids=[])


def test_key_door_validation_rejects_rule_citing_wrong_key():
    with pytest.raises(GridPhaseError):
        build_grid_phase({
            "name": "x", "phase_id": "x", "cols": 8, "rows": 8,
            "start": {"col": 0, "row": 0}, "goal": {"col": 7, "row": 7},
            "blocks": [
                {"type": "key", "col": 1, "row": 1, "w": 1, "h": 1,
                 "properties": {"key_id": "k1"}},
                {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
                 "properties": {"key_id": "k2"}},
                {"type": "door", "col": 3, "row": 3, "w": 1, "h": 1,
                 "properties": {
                     "key_id": "k1",
                     "rules": [{
                         "condition": {"type": "has_item", "item_id": "k2"},
                         "actions": [{"type": "open_door", "door_entity_id": "block-0003"}],
                         "once": True,
                     }],
                 }},
            ],
        }, existing_phase_ids=[])


def test_key_door_validation_rejects_rule_targeting_another_door():
    with pytest.raises(GridPhaseError):
        build_grid_phase({
            "name": "x", "phase_id": "x", "cols": 8, "rows": 8,
            "start": {"col": 0, "row": 0}, "goal": {"col": 7, "row": 7},
            "blocks": [
                {"type": "key", "col": 1, "row": 1, "w": 1, "h": 1,
                 "properties": {"key_id": "k1"}},
                {"type": "door", "col": 3, "row": 3, "w": 1, "h": 1,
                 "properties": {
                     "key_id": "k1",
                     "rules": [{
                         "condition": {"type": "has_item", "item_id": "k1"},
                         "actions": [{"type": "open_door", "door_entity_id": "block-9999"}],
                         "once": True,
                     }],
                 }},
            ],
        }, existing_phase_ids=[])


def test_key_door_validation_accepts_valid_pair():
    phase, _ = build_grid_phase({
        "name": "x", "phase_id": "x", "cols": 8, "rows": 8,
        "start": {"col": 0, "row": 0}, "goal": {"col": 7, "row": 7},
        "blocks": [
            {"type": "key", "col": 1, "row": 1, "w": 1, "h": 1,
             "properties": {"key_id": "k1"}},
            {"type": "door", "col": 3, "row": 3, "w": 1, "h": 1,
             "properties": {
                 "key_id": "k1",
                 "rules": [{
                     "condition": {"type": "has_item", "item_id": "k1"},
                     "actions": [{"type": "unlock_door", "door_entity_id": "block-0002"}],
                     "once": True,
                 }],
             }},
        ],
    }, existing_phase_ids=[])
    assert phase.phase_id == "x"


# ------------------------------------------------- 4. representação do teleporte


def test_teleporter_has_own_ray_category():
    """O teleporte tem categoria própria (7): antes caía em "outro" (6)
    e era indistinguível de qualquer entidade sem categoria."""
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0.0, 0.0))
    )
    world.add_entity(agent)
    pad = _entity("tp-1", "teleporter", 3.0, 0.0)
    pad.add_component(CircularZone(0.4, ZoneKind.SAFE))
    pad.add_component(TeleporterLink("tp-2"))
    world.add_entity(pad)
    distance, category = RaySensor(ray_count=1, max_distance=6.0).read(world, "agent")
    assert distance == pytest.approx(2.6 / 6.0)
    assert category == pytest.approx(7 / 8.0)


def test_other_entity_category_uses_new_scale():
    """Mudança de codificação documentada: "outro" passa de 6/6 = 1,0
    para 6/7; a armadilha, de 5/6 para 5/7. Onda 2 (D5.5): a escala
    passa de 7 para 8 (porta = 8) — "outro" 6/8, armadilha 5/8."""
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0.0, 0.0))
    )
    world.add_entity(agent)
    crate = _entity("crate-1", "crate", 3.0, 0.0)
    crate.add_component(CircleCollider(0.5))
    world.add_entity(crate)
    _, category = RaySensor(ray_count=1, max_distance=6.0).read(world, "agent")
    assert category == pytest.approx(6 / 8.0)
    trap_world = World()
    trap_world.add_entity(ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0.0, 0.0))
    ))
    trap = _entity("trap-1", "trap", 3.0, 0.0)
    trap.add_component(CircularZone(0.5, ZoneKind.DANGER))
    trap_world.add_entity(trap)
    distance, category = RaySensor(ray_count=1, max_distance=6.0).read(trap_world, "agent")
    assert distance == pytest.approx(2.5 / 6.0)
    assert category == pytest.approx(5 / 8.0)


def test_proximity_includes_teleporter_by_default():
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0.0, 0.0))
    )
    world.add_entity(agent)
    pad = _entity("tp-1", "teleporter", 3.0, 0.0)
    pad.add_component(CircularZone(0.4, ZoneKind.SAFE))
    pad.add_component(TeleporterLink("tp-2"))
    world.add_entity(pad)
    sensor = ProximitySensor(("enemy", "key", "door", "trap", "teleporter"), max_distance=8.0)
    assert sensor.nearest_target(world, "agent").entity_id == "tp-1"
    # Onda 2 (D5.4): um canal por tipo — só o teleporte está presente.
    values = sensor.read(world, "agent")
    assert values == pytest.approx((
        1.0, 0.0,  # enemy ausente
        1.0, 0.0,  # key ausente
        1.0, 0.0,  # door ausente
        1.0, 0.0,  # trap ausente
        3.0 / 8.0, 1.0,  # teleporter presente a 3
    ))


def test_teleported_sensor_bit_and_no_conflation_with_contact():
    """O bit de teleporte é próprio: após o teleporte, TeleportedSensor
    = 1 e ContactSensor = 0 — teleporte não é contato nem morte."""
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(3.0, 3.0))
    )
    world.add_entity(agent)
    for pad_id, target_id, position in (
        ("tp-a", "tp-b", (3.0, 3.0)),
        ("tp-b", "tp-a", (9.0, 7.0)),
    ):
        pad = _entity(pad_id, "teleporter", *position)
        pad.add_component(CircularZone(0.4, ZoneKind.SAFE))
        pad.add_component(TeleporterLink(target_id))
        world.add_entity(pad)
    ScenarioSystem().update(world, 0.1)
    world.finish_step()
    assert agent.transform.position == Vector2(9.0, 7.0)
    assert TeleportedSensor().read(world, "agent") == (1.0,)
    assert ContactSensor().read(world, "agent") == (0.0,)


def test_default_sensor_suite_has_32_inputs_and_round_trips():
    """A interface de observação passa de 24 para 32 entradas (o
    ProximitySensor por tipo, D5.4, +8); o tamanho do cérebro é derivado
    da suíte, e o snapshot serializa o novo sensor."""
    sensors = default_agent_sensors()
    assert [type(s).__name__ for s in sensors] == [
        "SelfStateSensor", "RaySensor", "ContactSensor", "TeleportedSensor",
        "ProximitySensor",
    ]
    assert sum(s.descriptor.output_size for s in sensors) == 32
    assert [type(s) for s in build_sensors_from_config(default_agent_sensor_config())] == [
        type(s) for s in sensors
    ]
    from neural_link_game.domain.individual_snapshot import IndividualSnapshot
    individual = ModularIndividual.create_circle("snapshot-agent")
    snapshot = IndividualSnapshot.capture(individual)
    restored = IndividualSnapshot.from_dict(snapshot.to_dict()).instantiate()
    restored_types = [
        type(s).__name__
        for s in restored.get_component(SensorSuite).sensors
    ]
    assert "TeleportedSensor" in restored_types


def test_learning_vocabulary_teleport_positive_trap_negative(tmp_path):
    """O teleporte é consequência positiva da ação que o produziu; a
    armadilha, negativa — e uma falha isolada de armadilha não cria
    linha (só corrige habilidade existente)."""
    repo = LearningMemoryRepository(tmp_path / "learning.sqlite3")
    observation = (0.1,) * 32  # observação-base sintética (Onda 2, D5.4: 32 entradas)
    assert repo.record_outcome(
        observation=observation, action=(0.5, 0.0), reward=0.0,
        individual_id="a", consequences=("entity.teleported",),
    ) is False
    assert repo.stats()["candidate"] == 1
    assert repo.record_outcome(
        observation=observation, action=(0.0, 0.5), reward=0.0,
        individual_id="a", consequences=("trap.triggered",),
    ) is False
    assert repo.stats() == {"validated": 0, "candidate": 1, "refuted": 0}


# ------------------------------------------------- 5. partilha de B


def test_validated_final_point_needs_two_sources_and_no_authorization_leaks(tmp_path):
    """Política D-E1: sem duas fontes, None; com duas, só a célula —
    e sem a capability do avaliador, a leitura bruta é recusada."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-e")
    metadata = {
        "state": [0.0] * 5,
        "action": [0.5, 0.0],
        # A consequência NÃO carrega a célula (Fase B preservada): ela
        # viaja como parâmetro dedicado até a coluna spatial_cell_json.
        "consequence": {"event": "final-point-found", "tick": 5},
    }
    discovery_id = "final-point-found:fase-e:1"
    assert collective.validated_final_point(
        phase_id="fase-e", phase_revision=1, authorization=AUTH
    ) is None
    with pytest.raises(ValueError):
        collective.validated_final_point(phase_id="fase-e", phase_revision=1)
    collective.classify_and_record(
        discovery_id, phase_id="fase-e", phase_revision=1,
        individual_id="agent-1", generation=0, episode_id="ep-1", tick=5,
        context_id="contexto-a", metadata=metadata, spatial_cell=(7, 0),
    )
    assert collective.validated_final_point(
        phase_id="fase-e", phase_revision=1, authorization=AUTH
    ) is None  # uma só fonte
    collective.classify_and_record(
        discovery_id, phase_id="fase-e", phase_revision=1,
        individual_id="agent-2", generation=0, episode_id="ep-2", tick=9,
        context_id="contexto-b", metadata=metadata, spatial_cell=(7, 0),
    )
    # Identidade global: dois contextos diferentes validam o MESMO registro.
    assert collective.is_validated(
        discovery_id, phase_id="fase-e", phase_revision=1, context_id="contexto-a",
    ) is True
    assert collective.is_validated(
        discovery_id, phase_id="fase-e", phase_revision=1, context_id="contexto-b",
    ) is True
    assert collective.validated_final_point(
        phase_id="fase-e", phase_revision=1, authorization=AUTH
    ) == (7, 0)
    # A visão do agente (query_for_agent) nunca carrega a célula:
    # a sanitização remove coordenadas.
    seen = collective.query_for_agent(
        phase_id="fase-e", phase_revision=1, context_id="contexto-a",
    )
    assert len(seen) == 1
    assert "cell" not in str(seen[0]["payload"])
    # Nem o acervo bruto do avaliador (search) carrega a célula: o
    # único leitor é validated_final_point.
    found = collective.search(phase_id="fase-e", phase_revision=1, authorization=AUTH)
    assert len(found) == 1
    assert "cell" not in json.dumps(found[0])
    assert found[0]["payload"]["consequence"] == {
        "event": "final-point-found", "tick": 5,
    }


def test_final_point_cell_is_seeded_in_population_map_not_by_visit(tmp_path):
    """Dois descobridores validam B; o terceiro já nasce conhecendo a
    célula (origem "memory") — e o descobridor não a ganha por visita:
    a minicélula central de B nunca é registrada como visita."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-e")
    phase = _open_phase(reach_mode="cell")
    first = _runner(phase, "agent-1")
    _wire_collective(first, collective)
    _drive(first, Vector2(7.5, 0.5))
    assert first.individual_diagnostics()["mission_funnel"]["goal_found_tick"] is not None
    assert first.individual_map.visits((75, 5)) == 0  # portão do módulo 04
    second = _runner(phase, "agent-2")
    _wire_collective(second, collective)
    _drive(second, Vector2(7.5, 0.5))
    assert collective.validated_final_point(
        phase_id="fase-e", phase_revision=1, authorization=AUTH
    ) == (7, 0)
    third = _runner(phase, "agent-3")
    _wire_collective(third, collective)
    third.observe()
    assert third.individual_map.knows((75, 5)) is True
    assert third.individual_map.origin((75, 5)) == "memory"
    assert third.individual_map.visits((75, 5)) == 0  # conhecido, não visitado


# ------------------------------------------------- 6. produtores e métricas


def test_enemy_found_discovery_and_score(tmp_path):
    """Um inimigo a <= 8,0 é descoberto (+2, uma única vez global): o
    primeiro observador só recebe o valor quando a segunda fonte valida
    o registro (o coordenador aplica o claim pendente)."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-e")
    phase = _build_phase([
        {"type": "enemy", "col": 4, "row": 4, "w": 1, "h": 1,
         "properties": {"behavior": "patrol", "speed": 0.5,
                        "route": [{"x": 4.5, "y": 3.5}, {"x": 5.5, "y": 3.5}]}},
    ], with_key_objective=False)
    first = _runner(phase, "agent-1")
    _wire_collective(first, collective)
    _place(first, Vector2(4.5, 4.5))
    first.step((0.0, 0.0))
    kinds = [e.details.get("discovery_kind") for e in first.score_tracker.events]
    assert "enemy-found" in kinds
    assert collective.pending_rewards() == ()  # uma só fonte: sem claim
    second = _runner(phase, "agent-2")
    _wire_collective(second, collective)
    _place(second, Vector2(4.5, 4.5))
    second.step((0.0, 0.0))
    rewards = collective.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-1"  # o primeiro observador
    assert rewards[0]["amount"] == 2
    # O coordenador aplica o claim pendente ao placar do descobridor.
    assert first.score_tracker.apply_late_discovery_reward(
        record_id=rewards[0]["record_id"], tick=rewards[0]["tick"],
        delta=rewards[0]["amount"],
    ) is True
    assert first.score_tracker.score == 2


def test_item_used_and_door_opened_discoveries_via_rule_path(tmp_path):
    """Coletar a chave destranca (item-used +3) e abrir perto da porta
    registra door-opened — agora com o ator correto, o produtor vê."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-e")
    phase = _build_phase([
        {"type": "door", "col": 5, "row": 5, "w": 1, "h": 1,
         "properties": {
             "key_id": KEY_ID, "is_open": False,
             "rules": [
                 {"condition": {"type": "has_item", "item_id": KEY_ID},
                  "actions": [{"type": "unlock_door", "door_entity_id": "block-0001"}],
                  "once": True},
                 {"condition": {
                     "type": "all",
                     "conditions": [
                         {"type": "has_item", "item_id": KEY_ID},
                         {"type": "proximity", "target_entity_id": "$agent", "radius": 1.5},
                     ]},
                  "actions": [{"type": "open_door", "door_entity_id": "block-0001",
                               "proximity_radius": 1.5}],
                  "once": True},
             ],
         }},
        {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
    ], key_entity_id="block-0002")
    runner = _runner(phase, "agent-1")
    _wire_collective(runner, collective)
    _drive(runner, Vector2(2.5, 5.5))  # chave (col 2, row 2) -> mundo (2.5, 5.5)
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["key_collected_tick"] is not None
    assert funnel["door_unlocked_tick"] is not None
    assert funnel["door_opened_tick"] is None  # longe da porta: só destranca
    assert runner.score_tracker.metrics.items_collected == 1
    assert runner.score_tracker.metrics.doors_unlocked == 1
    assert runner.score_tracker.metrics.doors_opened == 0
    kinds = [e.details.get("discovery_kind") for e in runner.score_tracker.events]
    assert "item-used" in kinds
    _drive(runner, Vector2(5.5, 2.5))  # porta (col 5, row 5) -> mundo (5.5, 2.5)
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["door_opened_tick"] is not None
    assert funnel["door_approached_tick"] is not None
    assert runner.score_tracker.metrics.doors_opened == 1
    assert "door-opened" in [
        e.details.get("discovery_kind") for e in runner.score_tracker.events
    ]


def test_teleporter_link_discovery_has_no_claim_but_is_knowledge(tmp_path):
    """A ligação é conhecimento validado, sem valor na tabela: nenhum
    claim, nenhum ponto — e as duas direções são o mesmo registro."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-e")
    phase = _build_phase([
        {"type": "teleporter", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"pair_id": "tp-1", "dangerous": False, "cooldown_steps": 1}},
        {"type": "teleporter", "col": 6, "row": 6, "w": 1, "h": 1,
         "properties": {"pair_id": "tp-1", "dangerous": False, "cooldown_steps": 1}},
    ], with_key_objective=False)
    runner = _runner(phase, "agent-1")
    _wire_collective(runner, collective)
    _place(runner, Vector2(2.5, 5.5))
    runner.step((0.0, 0.0))
    assert runner.agent.transform.position == Vector2(6.5, 1.5)
    assert runner.score_tracker.metrics.teleports_used == 1
    diagnostics = runner.individual_diagnostics()
    assert diagnostics["teleport_metrics"]["uses"] == 1
    assert diagnostics["teleport_metrics"]["uses_to_unknown_region"] == 1
    # A descoberta foi registrada como conhecimento (sem claim).
    records = collective.search(authorization=AUTH)
    link_records = [r for r in records if r["discovery_id"].startswith("teleporter-link:")]
    assert len(link_records) == 1
    assert collective.pending_rewards() == ()


def test_collective_publish_discards_sliding_collision(tmp_path):
    """Pendência da Fase C: na publicação coletiva, a colisão só conta
    quando impediu o movimento — deslizar ao longo da parede não é
    publicado como falha."""
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
    from neural_link_game.domain.sensors import SensorSuite

    phase = _open_phase()
    runner = _runner(phase, "agent-1")
    runner.world_knowledge_memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    runner.collective_publish_enabled = True
    # Empurra o agente contra a borda inferior, deslizando para o lado:
    # colide em todo tick E desloca — a consequência publicada não pode
    # trazer "collision.resolved".
    _place(runner, Vector2(0.6, 0.4))
    for _ in range(5):
        runner.step((1.0, -1.0))
    published = runner.read_collective_messages(limit=50)
    sliding = [
        m for m in published
        if "collision.resolved" in m.get("payload", {}).get("consequences", [])
    ]
    assert sliding == []


# ------------------------------------------------- 7. integração 12×12


def test_full_mission_flow_on_corrected_12x12(tmp_path):
    """Fluxo completo no cenário corrigido: chave → destranca → aproxima
    → abre → atravessa → entra em B e conclui, com o funil e as métricas
    separadas registrados."""
    from neural_link_game.examples.key_door_teleport_12x12 import build_phase

    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-e")
    phase, _info = build_phase()
    runner = EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=1500),
        individual_id="agent-1",
    )
    _wire_collective(runner, collective)
    waypoints = [
        Vector2(2.5, 11.5), Vector2(2.5, 9.5), Vector2(6.5, 9.5),
        Vector2(6.5, 5.5),  # chave
        Vector2(6.5, 4.5), Vector2(6.5, 0.5), Vector2(9.5, 0.5),  # porta
        Vector2(11.5, 0.5),  # B
    ]
    for waypoint in waypoints:
        _drive(runner, waypoint, max_steps=400)
        if runner.status != "running":
            break
    assert runner.objectives.phase_state == "won"
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["key_collected_tick"] is not None
    assert funnel["door_unlocked_tick"] is not None
    assert funnel["door_opened_tick"] is not None
    assert funnel["door_approached_tick"] is not None
    assert funnel["door_crossed_tick"] is not None
    assert funnel["goal_found_tick"] is not None
    assert funnel["goal_entered_tick"] is not None
    assert funnel["key_collected_tick"] <= funnel["door_unlocked_tick"]
    assert funnel["door_unlocked_tick"] <= funnel["door_opened_tick"]
    assert funnel["door_opened_tick"] <= funnel["door_crossed_tick"]
    assert funnel["door_crossed_tick"] <= funnel["goal_found_tick"]
    assert funnel["goal_found_tick"] == funnel["goal_entered_tick"]
    metrics = runner.score_tracker.metrics
    assert metrics.items_collected == 1
    assert metrics.doors_unlocked == 1
    assert metrics.doors_opened == 1
    assert metrics.completed is True
    # A vitória implica cobertura de (11,11): o centro do agente entrou
    # na célula de B (mundo (11, 0)).
    assert runner.agent.transform.position.x >= 11.0
    assert runner.agent.transform.position.y < 1.0
    # A porta destrancou no tick seguinte à coleta (regra has_item),
    # mas só abriu perto — os ticks são distintos.
    assert funnel["door_unlocked_tick"] == funnel["key_collected_tick"] + 1
    assert funnel["door_opened_tick"] > funnel["door_unlocked_tick"]
