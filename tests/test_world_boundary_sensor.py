"""Testes do sensor opcional de limites do mundo."""

import unittest

from neural_link_game.domain.sensors import SensorSuite, WorldBoundarySensor, build_sensors_from_config
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.examples.reference_maps import create_simple_route_phase


class WorldBoundarySensorTests(unittest.TestCase):
    def test_phase_loader_injects_actual_phase_bounds(self):
        phase = create_simple_route_phase()
        phase.metadata["agent_sensors"] = [{"type": "world_bounds", "max_distance": 10.0}]
        loaded = PhaseLoader().load(phase, spawn_individual=True)
        agent = loaded.world.get_entity(loaded.agent_entity_id)
        suite = agent.get_component(SensorSuite)
        values = suite.observe(loaded.world, agent.entity_id)
        self.assertEqual(suite.input_size, 4)
        self.assertEqual(values, (0.2, 0.6, 1.0, 0.6))

    def test_sensor_requires_world_bounds_when_built_from_config(self):
        with self.assertRaises(ValueError):
            build_sensors_from_config([{"type": "world_bounds"}])
        with self.assertRaises(ValueError):
            build_sensors_from_config([{"type": "world_bounds", "max_distance": True}], world_bounds=(0, 0, 10, 10))

    def test_default_circle_sensor_contract_has_no_goal_vector(self):
        loaded = PhaseLoader().load(create_simple_route_phase(), spawn_individual=True)
        agent = loaded.world.get_entity(loaded.agent_entity_id)
        self.assertEqual(agent.get_component(SensorSuite).input_size, 32)  # Onda 2, D5.4

    def test_goal_guidance_is_rejected_even_with_explicit_authorization(self):
        with self.assertRaises(ValueError):
            build_sensors_from_config([{"type": "goal_vector"}])
        with self.assertRaisesRegex(ValueError, "proibido"):
            build_sensors_from_config(
                [{"type": "goal_vector"}], allow_goal_guidance=True
            )

    def test_configured_rays_ignore_goal_by_default(self):
        sensors = build_sensors_from_config([{"type": "rays"}])
        self.assertIn("goal", sensors[0].ignored_entity_types)

    def test_direct_sensor_rejects_invalid_bounds(self):
        with self.assertRaises(ValueError):
            WorldBoundarySensor((0.0, 0.0, 0.0, 10.0))


if __name__ == "__main__":
    unittest.main()
