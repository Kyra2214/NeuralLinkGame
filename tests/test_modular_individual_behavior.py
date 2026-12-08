"""ModularIndividual: perfil do corpo, conexão de cérebro, decisão e atuação."""

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.sensors import SensorSuite, default_agent_sensors
from neural_link_game.engine.world import World


class FakeBrain:
    def __init__(self, input_size, output_size, action=None):
        self.input_size = input_size
        self.output_size = output_size
        self.action = action or (1.0, 0.0)
        self.seen = []

    def decide(self, observation):
        self.seen.append(observation)
        return self.action


def _world_with(individual):
    world = World()
    world.add_entity(individual)
    return world


def test_body_id_action_schema_and_profile_per_body():
    circle = ModularIndividual.create_circle("c")
    assert (circle.body_id, circle.action_size, circle.action_schema) == ("circle_v1", 2, "direction_xy_v1")
    profile = circle.body_profile
    assert profile.body_id == "circle_v1"
    assert profile.sensor_schema == tuple(
        (d.name, d.output_size) for d in circle.get_component(SensorSuite).descriptors
    )
    assert (profile.visual_id, profile.collider_id) == ("circle_visual_v1", "circle_collider_v1")

    rect = ModularIndividual.create_rectangle("r")
    assert rect.body_id == "rectangle_differential_v1"
    assert rect.action_size == 2 and rect.action_schema != "direction_xy_v1"

    bare = ModularIndividual("b")
    assert bare.body_id == "custom" and bare.action_size == 2 and bare.action_schema == "direction_xy_v1"


def test_custom_body_profile_uses_custom_component_ids():
    bare = ModularIndividual("b")
    bare.add_component(SensorSuite(default_agent_sensors()))
    profile = bare.body_profile
    assert profile.body_id == "custom"
    assert (profile.visual_id, profile.collider_id) == ("custom_visual", "custom_collider")
    with pytest.raises(Exception):  # sem SensorSuite não há perfil
        ModularIndividual("sem-sensores").body_profile


def test_components_are_bound_and_default_set():
    individual = ModularIndividual.create_circle("c", max_speed=3.0, collider_radius=0.25)
    assert individual.get_component(DirectionalMovement).entity_id == "c"
    assert individual.get_component(DirectionalMovement).max_speed == 3.0
    assert individual.get_component(CircleCollider).radius == 0.25
    assert individual.components.try_get(RectangleCollider) is None
    assert individual.entity_type == "individual" and individual.brain is None


def test_attach_brain_validates_dimensions_and_detaches():
    individual = ModularIndividual.create_circle("c")
    inputs = individual.get_component(SensorSuite).input_size
    # FakeBrain não carrega interface: é legado explicitamente identificado
    # nestes testes de unidade, cujo assunto é a validação de dimensões.
    with pytest.raises(ValueError, match="entradas"):
        individual.attach_brain(FakeBrain(inputs + 1, 2), allow_legacy_interface=True)
    with pytest.raises(ValueError, match="saídas"):
        individual.attach_brain(FakeBrain(inputs, 3), allow_legacy_interface=True)
    assert individual.brain is None
    brain = FakeBrain(inputs + 2, 5)
    individual.attach_brain(
        brain, additional_input_size=2, additional_output_size=3,
        allow_legacy_interface=True,
    )
    assert individual.brain is brain
    individual.detach_brain()
    assert individual.brain is None


def test_decide_requires_brain_and_passes_observation():
    individual = ModularIndividual.create_circle("c")
    world = _world_with(individual)
    with pytest.raises(RuntimeError, match="cérebro"):
        individual.decide(world)
    with pytest.raises(RuntimeError, match="cérebro"):
        individual.think_and_act(world, 1 / 60)
    brain = FakeBrain(individual.get_component(SensorSuite).input_size, 2, action=(0.0, 1.0))
    individual.attach_brain(brain, allow_legacy_interface=True)
    observation = individual.observe(world)
    assert individual.decide(world) == (0.0, 1.0)
    assert brain.seen[-1] == observation
    assert len(observation) == brain.input_size


def test_act_with_physics_body_sets_velocity_without_moving_transform():
    individual = ModularIndividual.create_circle("c", max_speed=60.0, transform=Transform2D(position=Vector2(1.0, 1.0)))
    individual.act((0.0, 3.0), 1 / 60)
    body = individual.get_component(PhysicsBody)
    assert body.velocity == Vector2(0.0, 60.0)  # velocidade em u/s; o PhysicsSystem integra
    assert individual.transform.position == Vector2(1.0, 1.0)
    individual.apply_action((0.0, 0.0), 1 / 60)
    assert body.velocity == Vector2(0.0, 0.0)


def test_act_without_physics_body_advances_transform_directly():
    individual = ModularIndividual.create_circle("c", max_speed=60.0)
    individual.components.remove(PhysicsBody)
    individual.act((1.0, 0.0), 1 / 60)
    assert individual.transform.position.x == pytest.approx(1.0)
    with pytest.raises(ValueError):
        individual.act((1.0,), 1 / 60)


def test_act_requires_directional_movement_when_no_differential():
    bare = ModularIndividual("b")
    with pytest.raises(Exception):
        bare.act((1.0, 0.0), 1 / 60)


def test_rectangle_act_requires_physics_body_and_uses_it():
    rect = ModularIndividual.create_rectangle("r")
    rect.act((1.0, 1.0), 1 / 60)  # não deve levantar com PhysicsBody presente
    rect.components.remove(PhysicsBody)
    with pytest.raises(RuntimeError, match="PhysicsBody"):
        rect.act((1.0, 1.0), 1 / 60)


def test_think_and_act_returns_observation_and_action():
    individual = ModularIndividual.create_circle("c", max_speed=2.0)
    world = _world_with(individual)
    brain = FakeBrain(individual.get_component(SensorSuite).input_size, 2, action=(1.0, 0.0))
    individual.attach_brain(brain, allow_legacy_interface=True)
    observation, action = individual.think_and_act(world, 1 / 60)
    assert action == (1.0, 0.0) and len(observation) == brain.input_size
    assert individual.get_component(PhysicsBody).velocity == Vector2(2.0, 0.0)
