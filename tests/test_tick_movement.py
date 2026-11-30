"""Regressões do movimento direcional por célula/tick e colisões."""

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.world import World


def test_directional_action_moves_one_cell_per_tick_at_any_angle():
    world = World()
    # O mapa usa unidades de célula; 60 unidades/s em um tick de 1/60 s
    # representa exatamente um quadrado percorrido.
    individual = ModularIndividual.create_circle("one-cell", max_speed=60.0)
    world.add_entity(individual)
    individual.act((3.0, 4.0), 1.0 / 60.0)
    PhysicsSystem().update(world, 1.0 / 60.0)
    assert abs(individual.transform.position.x - 0.6) < 1e-9
    assert abs(individual.transform.position.y - 0.8) < 1e-9


def test_zero_direction_keeps_individual_stationary():
    world = World()
    individual = ModularIndividual.create_circle("stationary", max_speed=60.0)
    world.add_entity(individual)
    individual.act((0.0, 0.0), 1.0 / 60.0)
    PhysicsSystem().update(world, 1.0 / 60.0)
    assert individual.transform.position == Vector2()


def test_one_cell_tick_does_not_tunnel_through_wall():
    world = World()
    individual = ModularIndividual.create_circle(
        "blocked", transform=Transform2D(position=Vector2(0.5, 1.5)),
        collider_radius=0.25, max_speed=60.0,
    )
    wall = WorldEntity(
        entity_id="wall", entity_type="wall",
        transform=Transform2D(position=Vector2(1.5, 1.5)),
    )
    wall.add_component(RectangleCollider(1.0, 3.0))
    wall.add_component(PhysicsBody(is_static=True))
    world.add_entity(individual)
    world.add_entity(wall)
    individual.act((1.0, 0.0), 1.0 / 60.0)
    PhysicsSystem().update(world, 1.0 / 60.0)
    assert individual.transform.position.x <= 0.7500001
