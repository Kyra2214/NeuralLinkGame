"""Renderização de depuração do mundo em um Canvas Tkinter."""

from typing import Any

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.engine.world import World
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.rendering.grid import Grid2D
from neural_link_game.rendering.sensor_debug import (
    SensorDebugPainter,
    sensor_debug_frames_for_world,
)


class TkWorldRenderer:
    """Desenha grade e marcadores de entidades; não define sua geometria física."""

    def __init__(
        self,
        canvas: Any,
        camera: Camera2D,
        grid: Grid2D | None = None,
    ) -> None:
        self.canvas = canvas
        self.camera = camera
        self.grid = grid or Grid2D()
        self.show_sensors = False
        self.sensor_painter = SensorDebugPainter()

    def toggle_sensors(self) -> bool:
        """Alterna a depuração de sensores e retorna o novo estado."""
        self.show_sensors = not self.show_sensors
        return self.show_sensors

    def render(self, world: World) -> None:
        self.canvas.delete("all")
        width = max(1, int(self.canvas.winfo_width()))
        height = max(1, int(self.canvas.winfo_height()))
        self.camera.viewport_width = width
        self.camera.viewport_height = height
        self._draw_grid(width, height)

        for entity in world.entities:
            if not entity.enabled:
                continue
            point = self.camera.world_to_screen(entity.transform.position)
            rectangle_visual = entity.components.try_get(RectangleVisual)
            visual = entity.components.try_get(CircleVisual)
            if rectangle_visual is not None:
                corners = rectangle_visual.world_corners(entity.transform)
                points = []
                for corner in corners:
                    screen_corner = self.camera.world_to_screen(corner)
                    points.extend((screen_corner.x, screen_corner.y))
                self.canvas.create_polygon(
                    *points,
                    outline="#f2f2f2",
                    fill=rectangle_visual.color,
                    width=1,
                )
            else:
                radius = visual.world_radius(entity.transform) * self.camera.zoom if visual else 5
                fill = visual.color if visual else "#3978c5"
                self.canvas.create_oval(
                    point.x - radius,
                    point.y - radius,
                    point.x + radius,
                    point.y + radius,
                    outline="#f2f2f2",
                    fill=fill,
                    width=1,
                )
            rectangle_collider = entity.components.try_get(RectangleCollider)
            if rectangle_collider is not None:
                corners = rectangle_collider.world_corners(entity.transform)
                points = []
                for corner in corners:
                    screen_corner = self.camera.world_to_screen(corner)
                    points.extend((screen_corner.x, screen_corner.y))
                self.canvas.create_polygon(
                    *points,
                    outline="#f0b44c",
                    fill="",
                    dash=(3, 3),
                    width=1,
                )
            collider = entity.components.try_get(CircleCollider)
            if collider is not None:
                collider_center = self.camera.world_to_screen(
                    collider.world_center(entity.transform)
                )
                collider_radius = collider.world_radius(entity.transform) * self.camera.zoom
                self.canvas.create_oval(
                    collider_center.x - collider_radius,
                    collider_center.y - collider_radius,
                    collider_center.x + collider_radius,
                    collider_center.y + collider_radius,
                    outline="#f0b44c",
                    dash=(3, 3),
                    fill="",
                    width=1,
                )
            self.canvas.create_text(
                point.x + 9,
                point.y - 9,
                text=entity.entity_type,
                anchor="sw",
                fill="#f2f2f2",
            )
        if self.show_sensors:
            for frame in sensor_debug_frames_for_world(world):
                self.sensor_painter.paint(self.canvas, self.camera, frame)

    def _draw_grid(self, width: int, height: int) -> None:
        top_left = self.camera.screen_to_world(Vector2(0, 0))
        bottom_right = self.camera.screen_to_world(Vector2(width, height))
        first = self.grid.world_to_cell(top_left)
        last = self.grid.world_to_cell(bottom_right)
        x_count = min(300, abs(last[0] - first[0]) + 2)
        y_count = min(300, abs(last[1] - first[1]) + 2)

        for index in range(x_count):
            cell_x = min(first[0], last[0]) + index
            world_x = self.grid.origin.x + cell_x * self.grid.cell_size.x
            screen_x = self.camera.world_to_screen(Vector2(world_x, 0)).x
            self.canvas.create_line(screen_x, 0, screen_x, height, fill="#30343b")

        for index in range(y_count):
            cell_y = min(first[1], last[1]) + index
            world_y = self.grid.origin.y + cell_y * self.grid.cell_size.y
            screen_y = self.camera.world_to_screen(Vector2(0, world_y)).y
            self.canvas.create_line(0, screen_y, width, screen_y, fill="#30343b")
