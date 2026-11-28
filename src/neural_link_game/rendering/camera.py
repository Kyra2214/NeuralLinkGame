"""Câmera 2D e conversões entre mundo e viewport."""

from dataclasses import dataclass
from math import isfinite

from neural_link_game.core.coordinates import Vector2


@dataclass(slots=True)
class Camera2D:
    viewport_width: int
    viewport_height: int
    position: Vector2 = Vector2()
    zoom: float = 1.0

    def __post_init__(self) -> None:
        if self.viewport_width <= 0 or self.viewport_height <= 0:
            raise ValueError("A viewport deve ter dimensões positivas.")
        if not isfinite(self.zoom) or self.zoom <= 0:
            raise ValueError("zoom deve ser positivo e finito.")

    def world_to_screen(self, point: Vector2) -> Vector2:
        center = Vector2(self.viewport_width / 2, self.viewport_height / 2)
        offset = (point - self.position).scaled(self.zoom)
        return center + offset

    def screen_to_world(self, point: Vector2) -> Vector2:
        center = Vector2(self.viewport_width / 2, self.viewport_height / 2)
        return self.position + (point - center).scaled(1.0 / self.zoom)

    def pan_screen(self, delta: Vector2) -> None:
        self.position = self.position - delta.scaled(1.0 / self.zoom)

    def zoom_at(self, screen_point: Vector2, factor: float, *, min_zoom: float = 0.1, max_zoom: float = 8.0) -> None:
        if not isfinite(factor) or factor <= 0:
            raise ValueError("factor deve ser positivo e finito.")
        anchor_world = self.screen_to_world(screen_point)
        next_zoom = min(max(self.zoom * factor, min_zoom), max_zoom)
        self.zoom = next_zoom
        center = Vector2(self.viewport_width / 2, self.viewport_height / 2)
        self.position = anchor_world - (screen_point - center).scaled(1.0 / self.zoom)
