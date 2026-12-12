"""Testes de compatibilidade da Fase 20. Reservados para a validação final."""
import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.individual_snapshot import IndividualSnapshot
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.physics import PhysicsSystem, WorldBounds
from neural_link_game.engine.world import World


class BodyProfileCompatibilityTests(unittest.TestCase):
    def test_rectangle_declares_sensor_and_action_contract(self):
        individual = ModularIndividual.create_rectangle("rectangle-agent")
        profile = individual.body_profile
        self.assertEqual(profile.body_id, "rectangle_differential_v1")
        self.assertEqual(profile.action_schema, "differential_drive_v1")
        self.assertEqual(profile.observation_size, individual.get_component(SensorSuite).input_size)
        self.assertEqual(profile.observation_size, 31)  # Onda 2, D5.4: retângulo 25 -> 31 (proximidade 2 -> 8)
        self.assertEqual(profile.action_size, 2)

    def test_brain_dimensions_are_derived_from_body_profile(self):
        individual = ModularIndividual.create_rectangle("rectangle-brain")
        suite = individual.get_component(SensorSuite)
        brain = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=suite.input_size,
                hidden_layers=(8,),
                output_size=individual.action_size,
            ),
            seed=17,
            interface=individual.observation_interface(),
        )
        individual.attach_brain(brain)
        self.assertEqual(individual.brain.input_size, 31)  # Onda 2, D5.4
        self.assertEqual(individual.brain.output_size, 2)

    def test_differential_action_uses_two_wheel_commands(self):
        individual = ModularIndividual.create_rectangle("rectangle-action")
        individual.act((0.25, 0.75), 0.1)
        movement = individual.get_component(DifferentialDriveMovement)
        self.assertAlmostEqual(movement.left_command, 0.25)
        self.assertAlmostEqual(movement.right_command, 0.75)
        self.assertGreater(individual.transform.rotation_radians, 0.0)

    def test_rectangle_snapshot_round_trip_preserves_shape(self):
        individual = ModularIndividual.create_rectangle(
            "rectangle-snapshot", width=1.2, height=0.6, wheel_base=0.85
        )
        individual.act((0.25, 0.75), 0.1)
        snapshot = IndividualSnapshot.capture(individual)
        restored = IndividualSnapshot.from_dict(snapshot.to_dict()).instantiate()
        self.assertEqual(restored.body_id, individual.body_id)
        self.assertEqual(restored.body_profile.observation_size, 31)  # Onda 2, D5.4
        restored_snapshot = IndividualSnapshot.capture(restored)
        self.assertAlmostEqual(restored_snapshot.visual_width, 1.2)
        self.assertAlmostEqual(restored_snapshot.wheel_base, 0.85)
        self.assertAlmostEqual(restored_snapshot.left_command, 0.25)
        self.assertAlmostEqual(restored_snapshot.right_command, 0.75)

    def test_snapshot_round_trip_preserves_ray_goal_exclusion(self):
        individual = ModularIndividual.create_circle("sensor-snapshot")
        snapshot = IndividualSnapshot.capture(individual)
        restored = IndividualSnapshot.from_dict(snapshot.to_dict()).instantiate()
        rays = [sensor for sensor in restored.get_component(SensorSuite).sensors
                 if sensor.descriptor.name == "rays"]
        self.assertEqual(len(rays), 1)
        self.assertIn("goal", rays[0].ignored_entity_types)

    def test_schema_one_circle_snapshot_remains_readable(self):
        individual = ModularIndividual.create_circle("legacy-circle")
        legacy = IndividualSnapshot.capture(individual).to_dict()
        legacy["schema_version"] = 1
        for key in (
            "type", "visual_width", "visual_height", "collider_width",
            "collider_height", "wheel_base", "left_command", "right_command",
        ):
            legacy["body"].pop(key, None)
        restored = IndividualSnapshot.from_dict(legacy).instantiate()
        self.assertEqual(restored.body_id, "circle_v1")
        # Onda 2 (D5.4): a interface padrão passa de 24 para 32 entradas.
        self.assertEqual(restored.body_profile.observation_size, 32)


    def test_skill_transfer_registry_checks_source_and_target_interfaces(self):
        from neural_link_game.curriculum.skills import SkillDemonstration, SkillTransferRegistry

        circle = ModularIndividual.create_circle("transfer-circle").body_profile.to_dict()
        rectangle = ModularIndividual.create_rectangle("transfer-rectangle").body_profile.to_dict()
        evidence = SkillDemonstration(
            member_id="member-1", skill_id="goal_navigation", phase_id="phase-a",
            phase_revision=1, generation=2, objective_ids=("goal",),
            completed_objective_ids=("goal",), episode_id="episode-1",
            body_id=circle["body_id"], action_schema=circle["action_schema"],
            sensor_schema=tuple((item["name"], item["size"]) for item in circle["sensor_schema"]),
        )
        assessment = SkillTransferRegistry.defaults().assess_demonstration(evidence, rectangle)
        self.assertTrue(assessment.transferable)
        self.assertEqual(assessment.source_body_id, "circle_v1")
        self.assertEqual(assessment.target_body_id, "rectangle_differential_v1")

    def test_rectangle_collides_with_static_rectangle(self):
        world = World()
        agent = ModularIndividual.create_rectangle(
            "moving-rectangle",
            transform=Transform2D(position=Vector2(1.0, 1.0)),
            width=1.0,
            height=1.0,
        )
        wall = WorldEntity(
            entity_id="static-wall",
            entity_type="wall",
            transform=Transform2D(position=Vector2(1.8, 1.0)),
        )
        wall.add_component(RectangleCollider(1.0, 2.0))
        wall.add_component(PhysicsBody(is_static=True))
        world.add_entity(agent)
        world.add_entity(wall)
        physics = PhysicsSystem(WorldBounds(0.0, 0.0, 10.0, 10.0))
        physics.update(world, 0.0)
        self.assertTrue(any(contact.cause == "rectangle_rectangle" for contact in physics.last_contacts))


if __name__ == "__main__":
    unittest.main()
