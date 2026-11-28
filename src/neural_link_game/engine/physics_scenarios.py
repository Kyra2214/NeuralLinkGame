"""Cenários pequenos para a validação física final; não são executados durante a implementação."""

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.physics import PhysicsSystem, WorldBounds
from neural_link_game.engine.world import World


def circle_circle_scenario() -> tuple[World, PhysicsSystem]:
    world = World()
    first = ModularIndividual.create_circle("agent-a", transform=Transform2D(position=Vector2(-0.75, 0)))
    second = ModularIndividual.create_circle("agent-b", transform=Transform2D(position=Vector2(0.75, 0)))
    first.get_component(type(first.get_component(CircleCollider)))
    first.components.get(__import__("neural_link_game.domain.physics_body", fromlist=["PhysicsBody"]).PhysicsBody).velocity = Vector2(1, 0)
    second.components.get(__import__("neural_link_game.domain.physics_body", fromlist=["PhysicsBody"]).PhysicsBody).velocity = Vector2(-1, 0)
    world.add_entity(first)
    world.add_entity(second)
    return world, PhysicsSystem()


def circle_wall_scenario() -> tuple[World, PhysicsSystem]:
    world = World()
    ball = ModularIndividual.create_circle(
        "agent",
        transform=Transform2D(position=Vector2(-1, 0)),
    )
    ball.components.get(__import__("neural_link_game.domain.physics_body", fromlist=["PhysicsBody"]).PhysicsBody).velocity = Vector2(2, 0)
    wall = WorldEntity("wall", "wall", Transform2D(position=Vector2(0, 0)))
    wall.add_component(RectangleCollider(0.2, 4.0))
    world.add_entity(ball)
    world.add_entity(wall)
    return world, PhysicsSystem()


def world_bounds_scenario() -> tuple[World, PhysicsSystem]:
    world = World()
    ball = ModularIndividual.create_circle(
        "agent",
        transform=Transform2D(position=Vector2(4.6, 0)),
    )
    ball.components.get(__import__("neural_link_game.domain.physics_body", fromlist=["PhysicsBody"]).PhysicsBody).velocity = Vector2(1, 0)
    world.add_entity(ball)
    return world, PhysicsSystem(WorldBounds(-5, -5, 5, 5))


def danger_zone_scenario() -> tuple[World, PhysicsSystem]:
    world = World()
    ball = ModularIndividual.create_circle(
        "agent",
        transform=Transform2D(position=Vector2(0, 0)),
    )
    ball.components.get(__import__("neural_link_game.domain.physics_body", fromlist=["PhysicsBody"]).PhysicsBody).velocity = Vector2(1, 0)
    zone = WorldEntity("danger", "zone", Transform2D(position=Vector2(2, 0)))
    zone.add_component(CircularZone(0.5, ZoneKind.DANGER))
    world.add_entity(ball)
    world.add_entity(zone)
    return world, PhysicsSystem()
