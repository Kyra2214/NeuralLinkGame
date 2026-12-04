"""Regressões dos comportamentos avançados de inimigos."""

import math

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.scenario_components import ScenarioState, ScenarioStateComponent
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.scenario import (
    GuardBehavior,
    PatrolBehavior,
    ProximityPursuitBehavior,
)
from neural_link_game.engine.world import World


def _entity(entity_id, entity_type, position=Vector2()):
    return WorldEntity(
        entity_id=entity_id,
        entity_type=entity_type,
        transform=Transform2D(position=position),
    )


def test_patrol_updates_facing_direction_for_field_of_view():
    world = World()
    enemy = _entity("enemy", "enemy")
    enemy.add_component(PhysicsBody())
    behavior = PatrolBehavior((Vector2(0.0, 0.0), Vector2(0.0, 10.0)), speed=1.0)

    behavior.update(world, enemy, 0.1)

    assert enemy.transform.rotation_radians == pytest.approx(math.pi / 2)


def test_pursuit_rotates_toward_visible_target():
    world = World()
    enemy = _entity("enemy", "enemy")
    enemy.add_component(PhysicsBody())
    target = _entity("agent", "individual", Vector2(0.0, 3.0))
    world.add_entity(enemy)
    world.add_entity(target)

    ProximityPursuitBehavior(
        target_entity_id="agent",
        detection_range=5.0,
        speed=1.0,
        field_of_view_degrees=360.0,
    ).update(world, enemy, 0.1)

    assert enemy.transform.rotation_radians == pytest.approx(math.pi / 2)


def test_guard_stops_if_protected_entity_disappears():
    world = World()
    guard = _entity("guard", "enemy")
    guard.add_component(PhysicsBody(velocity=Vector2(2.0, 0.0)))
    state = guard.add_component(ScenarioStateComponent(state=ScenarioState.ACTIVE))

    GuardBehavior("missing-protected", "agent").update(world, guard, 0.1)

    assert guard.components.get(PhysicsBody).velocity == Vector2()
    assert state.state == ScenarioState.INACTIVE


def test_guard_ignores_disabled_target_and_returns_to_anchor():
    world = World()
    protected = _entity("protected", "crate")
    target = _entity("agent", "individual", Vector2(1.0, 0.0))
    target.enabled = False
    guard = _entity("guard", "enemy", Vector2(5.0, 0.0))
    guard.add_component(PhysicsBody())
    state = guard.add_component(ScenarioStateComponent())
    world.add_entity(protected)
    world.add_entity(target)

    GuardBehavior(
        protected_entity_id="protected",
        target_entity_id="agent",
        guard_radius=1.0,
        detection_range=5.0,
        speed=1.0,
    ).update(world, guard, 0.1)

    assert state.state == ScenarioState.ACTIVE
    assert guard.components.get(PhysicsBody).velocity.x < 0
