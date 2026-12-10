"""Componentes de interação, comportamentos/condições de cenário, sensores auxiliares e cenários físicos."""

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import (
    Carryable, CarrySlot, Collectible, DoorState, Health, Inventory, PatrolPath, Pushable,
    TeleporterLink, TrapState,
)
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.domain.scenario_components import (
    BehaviorComponent, ObjectiveComponent, RuleSetComponent, ScenarioState, ScenarioStateComponent,
)
from neural_link_game.domain.sensors import (
    BodyDimensionsSensor, ContactSensor, GoalVectorSensor, ProximitySensor, RayHit, RaySensor,
    SelfStateSensor, TeleportedSensor, build_sensors_from_config, default_agent_sensor_config,
    default_agent_sensors,
)
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import (
    AccessClass, issue_evaluator_authorization,
)
from neural_link_game.engine.physics import PhysicsSystem

# Módulo 23: o harness verifica a física como avaliador — lê payloads
# (inclusive "collision.resolved", cujo conteúdo é MISSION_SECRET por
# causa do vetor "normal" na consequence) e a física assina eventos
# MISSION_SECRET de zona de objetivo.
AUTH = issue_evaluator_authorization()
from neural_link_game.engine.physics_scenarios import (
    circle_circle_scenario, circle_wall_scenario, danger_zone_scenario, world_bounds_scenario,
)
from neural_link_game.engine.scenario import (
    ActivateEntityAction, EmitScenarioEventAction, EventCondition, GuardBehavior, InventoryCondition,
    OpenDoorAction, PatrolBehavior, ProximityCondition, ProximityPursuitBehavior,
    SetScenarioStateAction,
)
from neural_link_game.engine.world import World


def _entity(entity_id, entity_type="thing", x=0.0, y=0.0):
    return WorldEntity(entity_id, entity_type, Transform2D(position=Vector2(x, y)))


# ----------------------------------------------- ciclo de vida dos componentes
COMPONENT_FACTORIES = [
    lambda: Collectible("item"), DoorState, lambda: TeleporterLink("destino"),
    lambda: PatrolPath((Vector2(0, 0), Vector2(1, 0))), TrapState, Health, Inventory, CarrySlot,
    Carryable, Pushable, ScenarioStateComponent, lambda: BehaviorComponent(PatrolBehavior(())),
    RuleSetComponent, ObjectiveComponent,
]


@pytest.mark.parametrize("factory", COMPONENT_FACTORIES)
def test_component_binds_and_unbinds_entity_id(factory):
    entity = _entity("e1")
    component = factory()
    assert component.entity_id is None
    entity.add_component(component)
    assert component.entity_id == "e1"
    entity.remove_component(type(component))
    assert component.entity_id is None


# ------------------------------------------------------------- validações
def test_teleporter_link_validation():
    with pytest.raises(ValueError):
        TeleporterLink("")
    with pytest.raises(TypeError):
        TeleporterLink("t", dangerous=1)
    for bad in (-1, True, 1.0):
        with pytest.raises(ValueError):
            TeleporterLink("t", cooldown_steps=bad)
    assert TeleporterLink("t", cooldown_steps=0).armed is True


def test_patrol_path_validation():
    with pytest.raises(ValueError):
        PatrolPath((Vector2(0, 0),))
    for speed in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            PatrolPath((Vector2(0, 0), Vector2(1, 0)), speed=speed)
    with pytest.raises(TypeError):
        PatrolPath((Vector2(0, 0), Vector2(1, 0)), loop=1)


@pytest.mark.parametrize("override", [
    {"damage": -1}, {"trigger_range": float("nan")}, {"delay_seconds": True},
    {"elapsed_seconds": "1"}, {"trigger_mode": "magico"},
])
def test_trap_state_rejects_invalid_values(override):
    with pytest.raises(ValueError):
        TrapState(**override)


def test_trap_state_armed_must_be_bool_and_modes_are_accepted():
    with pytest.raises(TypeError):
        TrapState(armed=1)
    for mode in ("contact", "proximity", "timed"):
        assert TrapState(trigger_mode=mode).trigger_mode == mode


def test_health_validation_damage_and_restore():
    for kwargs in ({"maximum": 0}, {"maximum": True}, {"maximum": float("inf")},
                   {"maximum": 3, "current": 4}, {"maximum": 3, "current": -1}, {"current": float("nan")}):
        with pytest.raises(ValueError):
            Health(**kwargs)
    health = Health(3.0, 3.0)
    assert health.apply_damage(1.0) is False and health.current == 2.0
    assert health.apply_damage(5.0) is True and health.current == 0.0
    for bad in (-1, True, float("nan"), "1"):
        with pytest.raises(ValueError):
            health.apply_damage(bad)
    health.restore()
    assert health.current == 3.0


def test_inventory_add_contains_and_validation():
    inventory = Inventory()
    inventory.add("key")
    inventory.add("key")
    assert inventory.contains("key") and not inventory.contains("axe")
    assert inventory.item_ids == {"key"}
    for bad in ("", " ", None, 3):
        with pytest.raises(ValueError):
            inventory.add(bad)


def test_carryable_and_pushable_validation():
    with pytest.raises(TypeError):
        Carryable(auto_pickup=1)
    for bad in (-1, True, float("nan"), "x"):
        with pytest.raises(ValueError):
            Pushable(maximum_impulse=bad)
    assert Pushable(0).maximum_impulse == 0


# ----------------------------------------------------------- comportamentos
def _body(entity):
    return entity.components.try_get(PhysicsBody)


def test_pursuit_without_target_uses_fallback_patrol_and_marks_active():
    world = World()
    guard = _entity("guard", "enemy")
    state = guard.add_component(ScenarioStateComponent(ScenarioState.ALERT))
    patrol = PatrolBehavior((Vector2(0, 0), Vector2(5, 0)), speed=1.0, target_index=1)
    guard.add_component(BehaviorComponent(ProximityPursuitBehavior("ausente", fallback=patrol)))
    world.add_entity(guard)
    guard.components.get(BehaviorComponent).behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.ACTIVE
    assert _body(guard).velocity.x == pytest.approx(1.0)


def test_pursuit_without_target_or_fallback_stops_and_goes_inactive():
    world = World()
    guard = _entity("guard", "enemy")
    state = guard.add_component(ScenarioStateComponent())
    body = guard.add_component(PhysicsBody())
    body.velocity = Vector2(3, 3)
    world.add_entity(guard)
    ProximityPursuitBehavior("ausente").update(world, guard, 0.1)
    assert state.state == ScenarioState.INACTIVE
    assert (body.velocity.x, body.velocity.y) == (0.0, 0.0)


def test_pursuit_chases_target_in_range_and_ignores_target_out_of_range_or_view():
    world = World()
    guard = _entity("guard", "enemy")
    state = guard.add_component(ScenarioStateComponent())
    world.add_entity(guard)
    target = _entity("alvo", "individual", 2.0, 0.0)
    world.add_entity(target)

    behavior = ProximityPursuitBehavior("alvo", detection_range=3.0, speed=2.0)
    behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.ALERT
    assert _body(guard).velocity.x == pytest.approx(2.0)

    target.transform = Transform2D(position=Vector2(10.0, 0.0))  # fora do alcance
    behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.INACTIVE and _body(guard).velocity.x == 0.0

    target.transform = Transform2D(position=Vector2(-2.0, 0.0))  # atrás, campo de visão de 90°
    narrow = ProximityPursuitBehavior("alvo", detection_range=3.0, field_of_view_degrees=90.0)
    narrow.update(world, guard, 0.1)
    assert state.state == ScenarioState.INACTIVE
    ProximityPursuitBehavior("alvo", detection_range=3.0).update(world, guard, 0.1)  # 360°
    assert state.state == ScenarioState.ALERT

    target.enabled = False  # alvo desativado equivale a ausente
    behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.INACTIVE


def test_guard_chases_returns_home_and_stops_when_protected_is_missing():
    world = World()
    vip = _entity("vip", "npc", 0.0, 0.0)
    guard = _entity("guard", "enemy", 3.0, 0.0)
    state = guard.add_component(ScenarioStateComponent())
    world.add_entity(vip)
    world.add_entity(guard)
    intruder = _entity("intruso", "individual", 10.0, 0.0)
    world.add_entity(intruder)
    behavior = GuardBehavior("vip", "intruso", guard_radius=1.0, detection_range=4.0, speed=1.0)

    behavior.update(world, guard, 0.1)  # intruso longe, guarda fora do raio: volta
    assert state.state == ScenarioState.ACTIVE and _body(guard).velocity.x < 0

    intruder.transform = Transform2D(position=Vector2(5.0, 0.0))  # dentro da detecção
    behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.ALERT and _body(guard).velocity.x > 0

    intruder.enabled = False
    guard.transform = Transform2D(position=Vector2(0.5, 0.0))  # dentro do raio: fica parado
    behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.INACTIVE and _body(guard).velocity.x == 0.0

    world.remove_entity("vip")
    _body(guard).velocity = Vector2(9, 9)
    behavior.update(world, guard, 0.1)
    assert state.state == ScenarioState.INACTIVE and _body(guard).velocity.x == 0.0


# ----------------------------------------------------- condições e ações
def test_event_condition_matches_name_and_optional_source():
    world = World()
    world.emit_event("porta.aberta", {"entity_id": "d1"})
    world.finish_step()
    entity = _entity("x")
    assert EventCondition("porta.aberta").evaluate(world, entity) is True
    assert EventCondition("porta.aberta", "d1").evaluate(world, entity) is True
    assert EventCondition("porta.aberta", "d2").evaluate(world, entity) is False
    assert EventCondition("outro").evaluate(world, entity) is False


def test_proximity_condition_with_agent_alias_and_missing_targets():
    world = World()
    box = _entity("box", "crate", 0.0, 0.0)
    world.add_entity(box)
    assert ProximityCondition("$agent", 5.0).evaluate(world, box) is False  # sem indivíduo
    assert ProximityCondition("nada", 5.0).evaluate(world, box) is False
    world.add_entity(_entity("agent", "individual", 3.0, 4.0))
    assert ProximityCondition("$agent", 5.0).evaluate(world, box) is True
    assert ProximityCondition("agent", 4.9).evaluate(world, box) is False


def test_inventory_condition_looks_at_the_acting_agent():
    world = World()
    box = _entity("box", "crate")
    world.add_entity(box)
    condition = InventoryCondition("key")
    assert condition.evaluate(world, box) is False  # sem indivíduo
    agent = _entity("agent", "individual")
    world.add_entity(agent)
    assert condition.evaluate(world, box) is False  # sem inventário
    agent.add_component(Inventory()).add("key")
    assert condition.evaluate(world, box) is True
    assert InventoryCondition("outra").evaluate(world, box) is False


def test_set_scenario_state_action():
    entity = _entity("e")
    state = entity.add_component(ScenarioStateComponent())
    SetScenarioStateAction(ScenarioState.COMPLETED).execute(World(), entity)
    assert state.state == ScenarioState.COMPLETED
    SetScenarioStateAction(ScenarioState.ALERT).execute(World(), _entity("sem-estado"))  # não falha


def test_emit_scenario_event_action_adds_entity_id_without_overriding_or_mutating():
    world = World()
    payload = {"k": 1}
    EmitScenarioEventAction("custom", payload).execute(world, _entity("src"))
    EmitScenarioEventAction("custom", {"entity_id": "fixo"}).execute(world, _entity("src"))
    world.finish_step()
    events = [e for e in world.recent_events if e.name == "custom"]
    assert [e.payload.get("entity_id") for e in events] == ["src", "fixo"]
    assert payload == {"k": 1}


def test_open_door_requires_key_and_emits_once():
    world = World()
    door = _entity("door", "door")
    door.add_component(DoorState(required_key_id="key-1"))
    world.add_entity(door)
    agent = _entity("agent", "individual")
    inventory = agent.add_component(Inventory())
    world.add_entity(agent)
    action = OpenDoorAction("door")
    action.execute(world, agent)
    assert door.components.get(DoorState).is_open is False  # sem a chave
    inventory.add("key-1")
    action.execute(world, agent)
    action.execute(world, agent)
    assert door.components.get(DoorState).is_open is True
    world.finish_step()
    assert [e.name for e in world.recent_events].count("door.opened") == 1
    OpenDoorAction("inexistente").execute(world, agent)  # não falha
    OpenDoorAction("door", is_open=False).execute(world, agent)
    assert door.components.get(DoorState).is_open is False


def test_activate_entity_action_emits_only_on_change():
    world = World()
    target = _entity("t")
    target.enabled = False
    world.add_entity(target)
    actor = _entity("a")
    ActivateEntityAction("t").execute(world, actor)
    ActivateEntityAction("t").execute(world, actor)
    assert target.enabled is True
    ActivateEntityAction("t", enabled=False).execute(world, actor)
    assert target.enabled is False
    ActivateEntityAction("ausente").execute(world, actor)  # não falha
    world.finish_step()
    assert [e.name for e in world.recent_events].count("entity.activated") == 1


# ---------------------------------------------------------------- sensores
def test_default_sensor_config_builds_the_default_sensors():
    built = build_sensors_from_config(default_agent_sensor_config())
    assert [type(s) for s in built] == [type(s) for s in default_agent_sensors()]
    assert [s.descriptor.output_size for s in built] == [s.descriptor.output_size for s in default_agent_sensors()]
    assert [type(s) for s in build_sensors_from_config(None)] == [
        SelfStateSensor, RaySensor, ContactSensor, TeleportedSensor, ProximitySensor]


def test_body_dimensions_sensor_reads_visual_then_collider_then_zero():
    sensor = BodyDimensionsSensor(maximum_dimension=4.0)
    world = World()
    visual = _entity("v")
    visual.add_component(RectangleVisual(2.0, 8.0))
    visual.add_component(RectangleCollider(1.0, 1.0))
    collider = _entity("c")
    collider.add_component(RectangleCollider(1.0, 2.0))
    bare = _entity("b")
    for e in (visual, collider, bare):
        world.add_entity(e)
    assert sensor.read(world, "v") == (0.5, 1.0)  # visual vence; altura satura em 1
    assert sensor.read(world, "c") == (0.25, 0.5)
    assert sensor.read(world, "b") == (0.0, 0.0)
    for bad in (0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            BodyDimensionsSensor(maximum_dimension=bad)


def test_ray_hit_flag_and_isolated_cast():
    free = RayHit(0, Vector2(), Vector2(1, 0), 1.0, 1.0, 0)
    blocked = RayHit(0, Vector2(), Vector2(0.5, 0), 0.5, 1.0, 1)
    assert free.hit is False and blocked.hit is True

    world = World()
    observer = _entity("obs", "individual", 0.0, 0.0)
    wall = _entity("wall", "wall", 3.0, 0.0)
    wall.add_component(RectangleCollider(1.0, 4.0))
    world.add_entity(observer)
    world.add_entity(wall)
    sensor = RaySensor(ray_count=1, max_distance=6.0)
    distance, category = sensor._cast(world, "obs", Vector2(0, 0), Vector2(1, 0))
    assert distance == pytest.approx(2.5) and category == 1
    distance, category = sensor._cast(world, "obs", Vector2(0, 0), Vector2(-1, 0))
    assert distance == pytest.approx(6.0) and category == 0


# ------------------------------------------------------- cenários físicos
def _events(world, physics, steps, name):
    found = []
    for _ in range(steps):
        world.begin_step()
        physics.update(world, 1 / 30)
        world.finish_step()
        # Leitor autorizado (módulo 17): o harness verifica a física
        # lendo o payload dos eventos — inclusive ``collision.resolved``,
        # cujo conteúdo é MISSION_SECRET por causa do vetor ``"normal"``.
        # A autorização completa é declarada aqui, no ponto de leitura,
        # em vez de o teste depender da visão pública redigida.
        found.extend(
            e
            for e in world.recent_events_for(
                frozenset(AccessClass), authorization=AUTH
            )
            if e.name == name
        )
    return found


def test_circle_circle_scenario_collides_and_separates():
    world, physics = circle_circle_scenario()
    (event,) = _events(world, physics, 60, "collision.resolved")
    assert {event.payload["entity_a"], event.payload["entity_b"]} == {"agent-a", "agent-b"}
    assert event.payload["cause"] == "circle_circle"
    a, b = world.get_entity("agent-a"), world.get_entity("agent-b")
    assert a.transform.position.x < b.transform.position.x


def test_circle_wall_scenario_stops_at_the_wall():
    world, physics = circle_wall_scenario()
    (event,) = _events(world, physics, 60, "collision.resolved")
    assert event.payload["cause"] == "circle_rectangle"
    assert world.get_entity("agent").transform.position.x < 0.0


def test_world_bounds_scenario_clamps_inside_bounds():
    world, physics = world_bounds_scenario()
    events = _events(world, physics, 5, "collision.resolved")
    assert events and events[0].payload["cause"] == "world_bounds"
    assert world.get_entity("agent").transform.position.x <= 5.0


def test_danger_zone_scenario_kills_the_agent_once():
    world, physics = danger_zone_scenario()
    deaths = _events(world, physics, 120, "entity.died")
    assert len(deaths) == 1
    assert deaths[0].payload["cause"] == "danger_zone"
    assert deaths[0].payload["zone_id"] == "danger"
    assert deaths[0].access_class is AccessClass.RESTRICTED


def test_goal_zone_events_are_classified_as_mission_secret():
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0, 0))
    )
    goal = WorldEntity("goal", "zone", Transform2D(position=Vector2(0, 0)))
    goal.add_component(CircularZone(0.5, ZoneKind.GOAL))
    world.add_entity(agent)
    world.add_entity(goal)

    world.begin_step()
    PhysicsSystem(authorization=AUTH).update(world, 0.1)
    events = world.finish_step()
    by_name = {event.name: event for event in events}

    assert by_name["zone.enter"].access_class is AccessClass.MISSION_SECRET
    assert by_name["goal.reached"].access_class is AccessClass.MISSION_SECRET
    assert by_name["entity.created"].access_class is AccessClass.RESTRICTED
    assert by_name["world.step"].access_class is AccessClass.DEBUG
