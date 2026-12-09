"""Regressões da Fase 1 para impedir vazamentos semânticos da localização de B."""

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.individual_snapshot import IndividualSnapshot, _sensor_from_dict
from neural_link_game.domain.sensors import GoalVectorSensor, ProximitySensor, RaySensor, SensorSuite
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.world import World
from neural_link_game.examples.reference_maps import create_simple_route_phase


def _goal_zone_world():
    world = World()
    observer = WorldEntity("agent", "agent", Transform2D(position=Vector2(0.0, 0.0)))
    goal = WorldEntity("beacon", "beacon", Transform2D(position=Vector2(3.0, 0.0)))
    goal.add_component(CircularZone(1.0, ZoneKind.GOAL))
    world.add_entity(observer)
    world.add_entity(goal)
    return world


def _snapshot_data_with_goal_vector():
    individual = ModularIndividual.create_circle("agent")
    snapshot = IndividualSnapshot.capture(individual)
    data = snapshot.to_dict()
    data["sensors"] = [{"type": "goal_vector", "max_distance": 8.0}]
    return data


def test_goal_vector_requires_explicit_context_and_snapshot_is_fail_closed():
    with pytest.raises(ValueError, match="autorização"):
        _sensor_from_dict({"type": "goal_vector"})
    with pytest.raises(ValueError, match="autorização"):
        IndividualSnapshot.from_dict(_snapshot_data_with_goal_vector())


def test_goal_vector_cannot_be_restored_even_with_explicit_authorization():
    data = _snapshot_data_with_goal_vector()
    with pytest.raises(ValueError, match="proibido"):
        IndividualSnapshot.from_dict(data, allow_goal_guidance=True)
    with pytest.raises(ValueError, match="autorização"):
        IndividualSnapshot.from_dict(data)
    with pytest.raises(ValueError, match="proibido"):
        _sensor_from_dict({"type": "goal_vector"}, allow_goal_guidance=True)


def test_goal_vector_direct_read_and_target_query_are_fail_closed():
    sensor = GoalVectorSensor()
    world = _goal_zone_world()
    with pytest.raises(ValueError, match="proibido"):
        sensor.read(world, "agent")
    with pytest.raises(ValueError, match="proibido"):
        sensor.nearest_target(world, "agent")


@pytest.mark.parametrize("value", ["false", "true", 0, 1, None, [], {}])
def test_phase_metadata_authorization_must_be_real_boolean(value):
    phase = create_simple_route_phase()
    phase.metadata["allow_goal_guidance"] = value
    phase.metadata["agent_sensors"] = [{"type": "goal_vector"}]
    with pytest.raises(ValueError, match="booleano explícito"):
        PhaseLoader().load(phase, spawn_individual=True)


def test_phase_metadata_false_boolean_and_missing_authorization_are_safe():
    for metadata_value in (False, None):
        phase = create_simple_route_phase()
        phase.metadata["agent_sensors"] = [{"type": "rays"}]
        if metadata_value is not None:
            phase.metadata["allow_goal_guidance"] = metadata_value
        loaded = PhaseLoader().load(phase, spawn_individual=True)
        suite = loaded.world.get_entity(loaded.agent_entity_id).get_component(SensorSuite)
        assert not any(isinstance(sensor, GoalVectorSensor) for sensor in suite.sensors)


def test_phase_metadata_true_cannot_authorize_goal_guidance():
    phase = create_simple_route_phase()
    phase.metadata["allow_goal_guidance"] = True
    phase.metadata["agent_sensors"] = [{"type": "rays"}]
    with pytest.raises(ValueError, match="proibido"):
        PhaseLoader().load(phase, spawn_individual=True)


def test_goal_proximity_is_rejected_in_sensor_configuration_and_snapshot():
    from neural_link_game.domain.sensors import build_sensors_from_config

    with pytest.raises(ValueError, match="proibido"):
        build_sensors_from_config([{"type": "proximity", "target_types": ["goal"]}])
    with pytest.raises(ValueError, match="proibido"):
        _sensor_from_dict({"type": "proximity", "target_types": ["goal"]})


def test_legacy_sensor_snapshot_configuration_remains_supported_without_privilege():
    sensor = _sensor_from_dict({"type": "rays"})
    assert isinstance(sensor, RaySensor)
    assert sensor.ignored_entity_types == ("goal",)


def test_goal_zone_with_alternate_textual_entity_type_is_hidden_from_ray_and_proximity():
    world = _goal_zone_world()
    ray = RaySensor(ray_count=1, max_distance=10.0, field_of_view_degrees=0.0)
    proximity = ProximitySensor(("beacon",), max_distance=10.0)
    assert ray.read(world, "agent") == (1.0, 0.0)
    assert proximity.read(world, "agent") == (1.0, 0.0)
    assert proximity.nearest_target(world, "agent") is None


def test_non_goal_zone_remains_a_valid_ray_target():
    world = World()
    observer = WorldEntity("agent", "agent", Transform2D(position=Vector2(0.0, 0.0)))
    zone = WorldEntity("safe", "beacon", Transform2D(position=Vector2(3.0, 0.0)))
    zone.add_component(CircularZone(1.0, ZoneKind.SAFE))
    world.add_entity(observer)
    world.add_entity(zone)
    hit = RaySensor(ray_count=1, max_distance=10.0, field_of_view_degrees=0.0).trace(world, "agent")[0]
    assert hit.hit


def test_normal_a_to_b_path_has_no_goal_vector_sensor_or_goal_direction():
    loaded = PhaseLoader().load(create_simple_route_phase(), spawn_individual=True)
    suite = loaded.world.get_entity(loaded.agent_entity_id).get_component(SensorSuite)
    assert not any(isinstance(sensor, GoalVectorSensor) for sensor in suite.sensors)
    observation = suite.observe(loaded.world, loaded.agent_entity_id)
    assert len(observation) == suite.input_size
    assert all(isinstance(value, float) for value in observation)
