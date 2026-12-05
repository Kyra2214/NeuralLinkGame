"""Regressões geométricas do contato círculo-retângulo."""

from math import pi

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.world import World


def test_circle_rectangle_contact_uses_world_distance_with_rotation_and_nonuniform_scale():
    rectangle_transform = Transform2D(
        position=Vector2(3.0, -2.0),
        rotation_radians=pi / 4,
        scale=Vector2(2.0, 1.0),
    )
    # O centro fica 0,2 unidade local além da face direita.
    # Como a escala X é 2, a separação física é 0,4 unidade do mundo.
    circle_transform = Transform2D(
        position=rectangle_transform.local_to_world(Vector2(1.2, 0.0)),
    )
    circle = ModularIndividual.create_circle(
        "agent",
        transform=circle_transform,
        collider_radius=0.5,
    )
    rectangle = WorldEntity("wall", "wall", rectangle_transform)
    rectangle.add_component(RectangleCollider(2.0, 1.0))
    world = World()
    world.add_entity(circle)
    world.add_entity(rectangle)

    physics = PhysicsSystem()
    physics.update(world, 0.0)

    contact = next(
        item for item in physics.last_contacts
        if item.cause == "circle_rectangle"
    )
    assert abs(contact.penetration - 0.1) < 1e-9
    # A correção posicional leva o círculo até o contato, sem atravessar a parede.
    center = circle.get_component(__import__(
        "neural_link_game.domain.collider", fromlist=["CircleCollider"]
    ).CircleCollider).world_center(circle.transform)
    local_after = rectangle.transform.world_to_local(center)
    assert abs(local_after.x - 1.25) < 1e-8
