"""Geometria visual retangular independente do colisor."""

from dataclasses import dataclass, field
from math import isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Transform2D, Vector2


@dataclass(slots=True)
class RectangleVisual:
    width: float
    height: float
    color: str = "#697586"
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.width) or self.width <= 0:
            raise ValueError("A largura visual deve ser positiva e finita.")
        if not isfinite(self.height) or self.height <= 0:
            raise ValueError("A altura visual deve ser positiva e finita.")
        if not self.color:
            raise ValueError("A cor visual não pode ser vazia.")

    def world_corners(self, transform: Transform2D) -> tuple[Vector2, ...]:
        half_w, half_h = self.width / 2, self.height / 2
        return tuple(
            transform.local_to_world(point)
            for point in (
                Vector2(-half_w, -half_h),
                Vector2(half_w, -half_h),
                Vector2(half_w, half_h),
                Vector2(-half_w, half_h),
            )
        )

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
