"""Representação visual do corpo, separada da colisão."""

from dataclasses import dataclass, field
from math import isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Transform2D


@dataclass(slots=True)
class CircleVisual:
    radius: float
    color: str = "#3978c5"
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.radius) or self.radius <= 0:
            raise ValueError("O raio visual deve ser positivo e finito.")
        if not self.color:
            raise ValueError("A cor visual não pode ser vazia.")

    def world_radius(self, transform: Transform2D) -> float:
        return self.radius * max(abs(transform.scale.x), abs(transform.scale.y))

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
