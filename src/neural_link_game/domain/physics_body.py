"""Estado físico independente do corpo visual e do colisor."""

from dataclasses import dataclass, field
from math import isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Vector2


@dataclass(slots=True)
class PhysicsBody:
    mass: float = 1.0
    velocity: Vector2 = Vector2()
    acceleration: Vector2 = Vector2()
    restitution: float = 0.0
    friction: float = 0.5
    is_static: bool = False
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.mass) or self.mass <= 0:
            raise ValueError("mass deve ser positivo e finito.")
        if not isfinite(self.restitution) or not 0 <= self.restitution <= 1:
            raise ValueError("restitution deve estar entre 0 e 1.")
        if not isfinite(self.friction) or self.friction < 0:
            raise ValueError("friction deve ser finito e não negativo.")

    @property
    def inverse_mass(self) -> float:
        return 0.0 if self.is_static else 1.0 / self.mass

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
