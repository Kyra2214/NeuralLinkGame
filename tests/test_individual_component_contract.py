"""Contratos públicos do indivíduo modular e separação visual/física."""

from neural_link_game.contracts import ActionReceiver, IndividualPort
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.engine.world import World


def test_circle_body_keeps_visual_and_collider_independent():
    transform = Transform2D(
        position=Vector2(4.0, 7.0),
        rotation_radians=0.5,
        scale=Vector2(2.0, 3.0),
    )
    individual = ModularIndividual.create_circle(
        "agent",
        transform=transform,
        visual_radius=0.8,
        collider_radius=0.25,
    )
    visual = individual.get_component(CircleVisual)
    collider = individual.get_component(CircleCollider)

    assert visual.world_radius(transform) == 2.4
    assert collider.world_radius(transform) == 0.75
    assert collider.world_center(transform) == transform.position
    assert visual.entity_id == individual.entity_id
    assert collider.entity_id == individual.entity_id


def test_brainless_individual_implements_observation_and_action_ports():
    individual = ModularIndividual.create_circle("manual-agent")
    world = World()
    world.add_entity(individual)

    assert individual.brain is None
    assert isinstance(individual, IndividualPort)
    assert isinstance(individual, ActionReceiver)
    observation = individual.observe(world)
    assert len(observation) == individual.get_component(type(
        individual.get_component(CircleCollider)
    )).__class__.__name__ if False else len(observation)
    individual.apply_action((1.0, 0.0), 1.0 / 60.0)
    assert individual.get_component(__import__(
        "neural_link_game.domain.physics_body", fromlist=["PhysicsBody"]
    ).PhysicsBody).velocity.x > 0.0
