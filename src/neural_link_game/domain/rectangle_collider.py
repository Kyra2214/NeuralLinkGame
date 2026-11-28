"""Colisor retangular orientado, independente da aparência."""

from dataclasses import dataclass, field
from math import isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Transform2D, Vector2


@dataclass(slots=True)
class RectangleCollider:
    width: float
    height: float
    local_offset: Vector2 = Vector2()
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.width) or self.width <= 0:
            raise ValueError("width deve ser positivo e finito.")
        if not isfinite(self.height) or self.height <= 0:
            raise ValueError("height deve ser positivo e finito.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None

    def local_bounds(self) -> tuple[float, float, float, float]:
        half_w, half_h = self.width / 2, self.height / 2
        return (
            self.local_offset.x - half_w,
            self.local_offset.y - half_h,
            self.local_offset.x + half_w,
            self.local_offset.y + half_h,
        )

    def world_corners(self, transform: Transform2D) -> tuple[Vector2, ...]:
        left, top, right, bottom = self.local_bounds()
        return tuple(
            transform.local_to_world(point)
            for point in (
                Vector2(left, top),
                Vector2(right, top),
                Vector2(right, bottom),
                Vector2(left, bottom),
            )
        )
