"""Testes de contrato geométrico do RaySensor antes de otimizações."""

import math
import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.sensors import RaySensor


class RaySensorGeometryContractTests(unittest.TestCase):
    def setUp(self):
        self.sensor = RaySensor(ray_count=1, max_distance=10.0, field_of_view_degrees=0.0)
        self.origin = Vector2(0.0, 0.0)
        self.forward = Vector2(1.0, 0.0)

    def test_circle_hit_returns_near_intersection(self):
        distance = self.sensor._ray_circle(
            self.origin, self.forward, Vector2(3.0, 0.0), 0.5
        )
        self.assertAlmostEqual(distance, 2.5)

    def test_circle_tangent_is_a_hit(self):
        distance = self.sensor._ray_circle(
            self.origin, self.forward, Vector2(3.0, 0.5), 0.5
        )
        self.assertAlmostEqual(distance, 3.0)

    def test_circle_miss_returns_none(self):
        self.assertIsNone(
            self.sensor._ray_circle(
                self.origin, self.forward, Vector2(3.0, 1.0), 0.5
            )
        )

    def test_circle_origin_inside_returns_exit_intersection(self):
        distance = self.sensor._ray_circle(
            self.origin, self.forward, Vector2(0.5, 0.0), 1.0
        )
        # A origem está dentro do círculo: a interseção positiva é a saída,
        # em x = centro + raio = 1.5.
        self.assertAlmostEqual(distance, 1.5)

    def test_circle_behind_ray_returns_none(self):
        self.assertIsNone(
            self.sensor._ray_circle(
                self.origin, self.forward, Vector2(-3.0, 0.0), 0.5
            )
        )


    def test_prepared_circle_intersection_matches_direct_geometry(self):
        cases = (
            (Vector2(3.0, 0.0), 0.5),
            (Vector2(3.0, 0.5), 0.5),
            (Vector2(3.0, 1.0), 0.5),
            (Vector2(0.5, 0.0), 1.0),
            (Vector2(-3.0, 0.0), 0.5),
        )
        for center, radius in cases:
            with self.subTest(center=center, radius=radius):
                offset = self.origin - center
                constant = offset.x * offset.x + offset.y * offset.y - radius * radius
                prepared = self.sensor._ray_circle_prepared(
                    self.forward, offset, radius, constant
                )
                direct = self.sensor._ray_circle(
                    self.origin, self.forward, center, radius
                )
                if direct is None:
                    self.assertIsNone(prepared)
                else:
                    self.assertAlmostEqual(prepared, direct)

    def test_axis_aligned_rectangle_returns_near_face(self):
        collider = RectangleCollider(width=1.0, height=2.0)
        distance = self.sensor._ray_rectangle(
            self.origin,
            self.forward,
            Transform2D(position=Vector2(3.0, 0.0)),
            collider.local_bounds(),
        )
        self.assertAlmostEqual(distance, 2.5)

    def test_rotated_rectangle_preserves_world_intersection(self):
        collider = RectangleCollider(width=2.0, height=1.0)
        distance = self.sensor._ray_rectangle(
            self.origin,
            self.forward,
            Transform2D(
                position=Vector2(3.0, 0.0),
                rotation_radians=math.pi / 2,
            ),
            collider.local_bounds(),
        )
        self.assertAlmostEqual(distance, 2.5)

    def test_scaled_rectangle_preserves_world_intersection(self):
        collider = RectangleCollider(width=1.0, height=2.0)
        distance = self.sensor._ray_rectangle(
            self.origin,
            self.forward,
            Transform2D(
                position=Vector2(3.0, 0.0),
                scale=Vector2(2.0, 1.0),
            ),
            collider.local_bounds(),
        )
        self.assertAlmostEqual(distance, 2.0)

    def test_rectangle_origin_inside_reports_zero_distance(self):
        collider = RectangleCollider(width=2.0, height=2.0)
        distance = self.sensor._ray_rectangle(
            self.origin,
            self.forward,
            Transform2D(),
            collider.local_bounds(),
        )
        self.assertAlmostEqual(distance, 0.0)

    def test_rectangle_parallel_miss_returns_none(self):
        collider = RectangleCollider(width=1.0, height=1.0)
        distance = self.sensor._ray_rectangle(
            self.origin,
            Vector2(0.0, 1.0),
            Transform2D(position=Vector2(3.0, 0.0)),
            collider.local_bounds(),
        )
        self.assertIsNone(distance)


if __name__ == "__main__":
    unittest.main()
