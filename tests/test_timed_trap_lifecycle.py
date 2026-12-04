"""Regressões do ciclo de vida das armadilhas de cenário."""

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import Health, TrapState
from neural_link_game.domain.scenario_components import ScenarioStateComponent
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.engine.world import World


def _entity(entity_id, entity_type, x=0.0, y=0.0):
    return WorldEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        transform=Transform2D(position=Vector2(x, y)),
    )


def test_timed_trap_rearms_only_after_every_agent_leaves_and_resets_timer():
    world = World()
    agent = _entity("agent", "individual", 0.5, 0.0)
    health = agent.add_component(Health(maximum=5.0, current=5.0))
    agent.add_component(CircleCollider(0.2))
    trap = _entity("trap", "trap")
    state = trap.add_component(TrapState(
        damage=1.0,
        trigger_mode="timed",
        trigger_range=1.0,
        delay_seconds=0.2,
    ))
    trap.add_component(CircularZone(0.5, ZoneKind.DANGER))
    world.add_entity(agent)
    world.add_entity(trap)
    scenario = ScenarioSystem()

    scenario.update(world, 0.1)
    assert health.current == 5.0
    assert state.armed is True
    assert state.elapsed_seconds == 0.1

    scenario.update(world, 0.1)
    assert health.current == 4.0
    assert state.armed is False

    agent.transform = Transform2D(position=Vector2(4.0, 0.0))
    scenario.update(world, 0.1)
    assert state.armed is True
    assert state.elapsed_seconds == 0.0

    agent.transform = Transform2D(position=Vector2(0.5, 0.0))
    scenario.update(world, 0.1)
    assert health.current == 4.0
    assert state.armed is True
    assert state.elapsed_seconds == 0.1

    scenario.update(world, 0.1)
    assert health.current == 3.0
    assert state.armed is False


def test_timed_trap_does_not_rearm_while_any_agent_remains_inside():
    world = World()
    first = _entity("first", "individual", 0.5, 0.0)
    first.add_component(CircleCollider(0.2))
    first.add_component(Health(maximum=5.0, current=5.0))
    second = _entity("second", "individual", 0.6, 0.0)
    second.add_component(CircleCollider(0.2))
    second.add_component(Health(maximum=5.0, current=5.0))
    trap = _entity("trap", "trap")
    state = trap.add_component(TrapState(
        damage=1.0,
        trigger_mode="timed",
        trigger_range=1.0,
        delay_seconds=0.1,
    ))
    trap.add_component(CircularZone(0.5, ZoneKind.DANGER))
    for entity in (first, second, trap):
        world.add_entity(entity)
    scenario = ScenarioSystem()

    scenario.update(world, 0.1)
    assert state.armed is False
    first.transform = Transform2D(position=Vector2(4.0, 0.0))
    scenario.update(world, 0.1)
    assert state.armed is False
    second.transform = Transform2D(position=Vector2(4.0, 0.0))
    scenario.update(world, 0.1)
    assert state.armed is True
    assert state.elapsed_seconds == 0.0
