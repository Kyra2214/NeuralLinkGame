"""Regressões para contatos simultâneos com os limites do mundo."""

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.physics import PhysicsSystem, WorldBounds
from neural_link_game.engine.world import World


def test_circle_is_corrected_on_both_axes_at_world_corner():
    circle = ModularIndividual.create_circle(
        "agent",
        transform=Transform2D(position=Vector2(4.8, 4.8)),
        collider_radius=0.5,
    )
    world = World()
    world.add_entity(circle)
    physics = PhysicsSystem(WorldBounds(-5.0, -5.0, 5.0, 5.0))

    physics.update(world, 0.0)

    assert circle.transform.position == Vector2(4.5, 4.5)
    assert sum(contact.cause == "world_bounds" for contact in physics.last_contacts) == 2


def test_rectangle_is_corrected_on_both_axes_at_world_corner():
    rectangle = WorldEntity(
        "crate", "crate", Transform2D(position=Vector2(4.8, 4.8))
    )
    rectangle.add_component(RectangleCollider(1.0, 1.0))
    rectangle.add_component(PhysicsBody())
    world = World()
    world.add_entity(rectangle)
    physics = PhysicsSystem(WorldBounds(-5.0, -5.0, 5.0, 5.0))

    physics.update(world, 0.0)

    assert rectangle.transform.position == Vector2(4.5, 4.5)
    assert sum(
        contact.cause == "world_bounds_rectangle"
        for contact in physics.last_contacts
    ) == 2
