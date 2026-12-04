"""Regressões de armadilhas em populações com múltiplos indivíduos."""

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import Health, TrapState
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.engine.world import World


def _agent(entity_id: str, x: float) -> WorldEntity:
    agent = WorldEntity(
        entity_id=entity_id,
        entity_type="individual",
        transform=Transform2D(position=Vector2(x, 0.0)),
    )
    agent.add_component(CircleCollider(0.2))
    agent.add_component(Health())
    return agent


def _trap(trigger_mode: str, *, delay_seconds: float = 1.0) -> WorldEntity:
    trap = WorldEntity(entity_id="trap", entity_type="trap")
    trap.add_component(CircularZone(0.5, ZoneKind.DANGER))
    trap.add_component(TrapState(
        damage=1.0,
        trigger_mode=trigger_mode,
        trigger_range=1.0,
        delay_seconds=delay_seconds,
    ))
    return trap


def test_contact_trap_does_not_rearm_while_another_agent_remains_inside():
    world = World()
    first = _agent("agent-a", 0.0)
    second = _agent("agent-b", 5.0)
    trap = _trap("contact")
    world.add_entity(first)
    world.add_entity(second)
    world.add_entity(trap)

    ScenarioSystem._process_traps(world, 1.0)
    assert first.components.get(Health).current == 2.0
    assert trap.components.get(TrapState).armed is False

    ScenarioSystem._process_traps(world, 1.0)
    assert first.components.get(Health).current == 2.0

    first.transform = Transform2D(position=Vector2(5.0, 0.0))
    ScenarioSystem._process_traps(world, 1.0)
    assert trap.components.get(TrapState).armed is True

    first.transform = Transform2D(position=Vector2(0.0, 0.0))
    ScenarioSystem._process_traps(world, 1.0)
    assert first.components.get(Health).current == 1.0


def test_timed_trap_counts_one_dwell_interval_for_multiple_agents():
    world = World()
    first = _agent("agent-a", 0.0)
    second = _agent("agent-b", 0.0)
    trap = _trap("timed", delay_seconds=1.0)
    world.add_entity(first)
    world.add_entity(second)
    world.add_entity(trap)

    ScenarioSystem._process_traps(world, 0.5)
    assert trap.components.get(TrapState).elapsed_seconds == 0.5
    assert first.components.get(Health).current == 3.0
    assert second.components.get(Health).current == 3.0

    ScenarioSystem._process_traps(world, 0.5)
    assert first.components.get(Health).current + second.components.get(Health).current == 5.0
    assert trap.components.get(TrapState).elapsed_seconds == 0.0
    assert trap.components.get(TrapState).armed is False
