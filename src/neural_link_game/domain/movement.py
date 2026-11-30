"""Ações de movimento iniciais independentes do cérebro."""

from dataclasses import dataclass, field
from math import hypot, isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Transform2D, Vector2


@dataclass(slots=True)
class DirectionalMovement:
    # Velocidade em unidades do mundo por segundo. Com 60 u/s e tick de 1/60 s,
    # o indivíduo percorre exatamente uma célula (1 unidade) por tick.
    max_speed: float = 1.0
    direction: Vector2 = Vector2()
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.max_speed) or self.max_speed < 0:
            raise ValueError("max_speed deve ser finito e não negativo.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
        self.direction = Vector2()

    def apply_action(self, action: tuple[float, ...]) -> None:
        if len(action) != 2:
            raise ValueError("A ação direcional inicial exige exatamente dois valores.")
        x, y = action
        if not isfinite(x) or not isfinite(y):
            raise ValueError("A ação deve conter valores finitos.")
        magnitude = hypot(x, y)
        if magnitude > 1e-12:
            x, y = x / magnitude, y / magnitude
        else:
            x, y = 0.0, 0.0
        self.direction = Vector2(x, y)

    def advance(self, transform: Transform2D, delta_seconds: float) -> Transform2D:
        if not isfinite(delta_seconds) or delta_seconds < 0:
            raise ValueError("delta_seconds deve ser finito e não negativo.")
        displacement = self.direction.scaled(self.max_speed * delta_seconds)
        return Transform2D(
            position=transform.position + displacement,
            rotation_radians=transform.rotation_radians,
            scale=transform.scale,
        )
