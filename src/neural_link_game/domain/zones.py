"""Zonas circulares de objetivo, perigo e segurança."""

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite

from neural_link_game.contracts import EntityId


class ZoneKind(str, Enum):
    GOAL = "goal"
    DANGER = "danger"
    SAFE = "safe"


@dataclass(slots=True)
class CircularZone:
    radius: float
    kind: ZoneKind
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.radius) or self.radius <= 0:
            raise ValueError("O raio da zona deve ser positivo e finito.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
