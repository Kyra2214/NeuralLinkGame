"""Testes da depuração visual de sensores (Fase 10). Reservados à validação final."""
import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.sensors import (
    ContactSensor,
    GoalVectorSensor,
    ProximitySensor,
    RaySensor,
    SensorSuite,
)
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.world import World
from neural_link_game.rendering.sensor_debug import (
    SensorDebugPainter,
    build_sensor_debug_frame,
    format_readout,
    sensor_debug_frames_for_world,
)


class _Camera:
    zoom = 10.0

    def world_to_screen(self, point):
        return Vector2(point.x * self.zoom, point.y * self.zoom)


class _Canvas:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        if name.startswith("create_"):
            return lambda *args, **kwargs: self.calls.append((name, args, kwargs))
        raise AttributeError(name)


def _world(goal_x: float = 10.0):
    world = World()
    agent = ModularIndividual.create_circle(
        "agent",
        sensors=(
            RaySensor(ray_count=1, max_distance=6.0, field_of_view_degrees=0.0),
            ContactSensor(),
            GoalVectorSensor(max_distance=8.0),
            ProximitySensor(("enemy",), max_distance=8.0),
        ),
    )
    world.add_entity(agent)
    wall = WorldEntity("wall-1", "wall", Transform2D(position=Vector2(3.0, 0.0)))
    wall.add_component(CircleCollider(0.5))
    world.add_entity(wall)
    goal = WorldEntity("goal-1", "goal", Transform2D(position=Vector2(goal_x, 0.0)))
    world.add_entity(goal)
    enemy = WorldEntity("enemy-1", "enemy", Transform2D(position=Vector2(0.0, 4.0)))
    world.add_entity(enemy)
    return world, agent


class SensorDebugFrameTests(unittest.TestCase):
    def test_ray_geometry_matches_delivered_observation(self):
        world, agent = _world()
        suite = agent.get_component(SensorSuite)
        frame = build_sensor_debug_frame(world, "agent", suite)
        self.assertEqual(frame.observation, suite.observe(world, "agent"))
        self.assertEqual(len(frame.rays), 1)
        ray = frame.rays[0]
        self.assertTrue(ray.hit)
        self.assertEqual(ray.category, 1)
        self.assertAlmostEqual(ray.distance, 2.5)
        self.assertAlmostEqual(ray.end.x, 2.5)
        self.assertAlmostEqual(frame.readings[0].values[0], 2.5 / 6.0)

    def test_links_flag_whether_target_was_delivered(self):
        world, agent = _world(goal_x=10.0)
        frame = build_sensor_debug_frame(world, "agent", agent.get_component(SensorSuite))
        by_sensor = {link.sensor: link for link in frame.links}
        self.assertFalse(by_sensor["goal_vector"].delivered)
        self.assertTrue(by_sensor["proximity_enemy"].delivered)
        self.assertEqual(by_sensor["proximity_enemy"].target_type, "enemy")

        world, agent = _world(goal_x=5.0)
        frame = build_sensor_debug_frame(world, "agent", agent.get_component(SensorSuite))
        self.assertTrue({link.sensor: link for link in frame.links}["goal_vector"].delivered)

    def test_ranges_are_reported_for_range_limited_sensors(self):
        world, agent = _world()
        frame = build_sensor_debug_frame(world, "agent", agent.get_component(SensorSuite))
        self.assertEqual(
            {item.sensor: item.radius for item in frame.ranges},
            {"goal_vector": 8.0, "proximity_enemy": 8.0},
        )

    def test_readout_lists_every_sensor_with_offsets(self):
        world, agent = _world()
        frame = build_sensor_debug_frame(world, "agent", agent.get_component(SensorSuite))
        lines = format_readout(frame)
        self.assertEqual(len(lines), 1 + len(frame.readings))
        self.assertIn("rays [0:1]", lines[1])
        self.assertIn("contact [2]", lines[2])

    def test_frames_cover_only_entities_with_sensors(self):
        world, _agent = _world()
        frames = sensor_debug_frames_for_world(world)
        self.assertEqual([frame.observer_id for frame in frames], ["agent"])

    def test_painter_draws_rays_links_and_ranges(self):
        world, agent = _world()
        frame = build_sensor_debug_frame(world, "agent", agent.get_component(SensorSuite))
        canvas = _Canvas()
        SensorDebugPainter(show_readout=True).paint(canvas, _Camera(), frame)
        names = [call[0] for call in canvas.calls]
        self.assertIn("create_line", names)
        self.assertIn("create_oval", names)
        self.assertIn("create_text", names)

    def test_painter_respects_visibility_flags(self):
        world, agent = _world()
        frame = build_sensor_debug_frame(world, "agent", agent.get_component(SensorSuite))
        canvas = _Canvas()
        SensorDebugPainter(show_ranges=False, show_links=False).paint(canvas, _Camera(), frame)
        # Apenas o raio (linha) e seu ponto de impacto (oval).
        self.assertEqual([call[0] for call in canvas.calls], ["create_line", "create_oval"])


if __name__ == "__main__":
    unittest.main()
