"""Colisores independentes da representação visual."""

from dataclasses import dataclass, field
from math import isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Transform2D, Vector2


@dataclass(slots=True)
class CircleCollider:
    radius: float
    local_offset: Vector2 = Vector2()
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.radius) or self.radius <= 0:
            raise ValueError("O raio do colisor deve ser positivo e finito.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None

    def world_center(self, transform: Transform2D) -> Vector2:
        return transform.local_to_world(self.local_offset)

    def world_radius(self, transform: Transform2D) -> float:
        return self.radius * max(abs(transform.scale.x), abs(transform.scale.y))
