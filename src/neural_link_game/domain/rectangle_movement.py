"""Ação diferencial experimental para indivíduos com corpo retangular."""
from dataclasses import dataclass, field
from math import isfinite
from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.physics_body import PhysicsBody


@dataclass(slots=True)
class DifferentialDriveMovement:
    max_wheel_speed: float = 1.0
    wheel_base: float = 0.8
    left_command: float = 0.0
    right_command: float = 0.0
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.max_wheel_speed) or self.max_wheel_speed <= 0:
            raise ValueError("max_wheel_speed deve ser positivo e finito.")
        if not isfinite(self.wheel_base) or self.wheel_base <= 0:
            raise ValueError("wheel_base deve ser positivo e finito.")

    @property
    def action_size(self) -> int:
        return 2

    @property
    def action_schema(self) -> str:
        return "differential_drive_v1"

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
        self.left_command = 0.0
        self.right_command = 0.0

    def apply_action(self, action: tuple[float, ...]) -> None:
        if len(action) != self.action_size:
            raise ValueError("A direção diferencial exige duas saídas: esquerda e direita.")
        left, right = (float(value) for value in action)
        if not isfinite(left) or not isfinite(right):
            raise ValueError("A ação diferencial deve conter valores finitos.")
        self.left_command = max(-1.0, min(1.0, left))
        self.right_command = max(-1.0, min(1.0, right))

    def prepare_physics(self, transform: Transform2D, body: PhysicsBody, delta_seconds: float) -> Transform2D:
        if not isfinite(delta_seconds) or delta_seconds < 0:
            raise ValueError("delta_seconds deve ser finito e não negativo.")
        left = self.left_command * self.max_wheel_speed
        right = self.right_command * self.max_wheel_speed
        linear_speed = (left + right) / 2.0
        angular_speed = (right - left) / self.wheel_base
        rotation = transform.rotation_radians + angular_speed * delta_seconds
        body.velocity = Vector2(1.0, 0.0).rotated(rotation).scaled(linear_speed)
        return Transform2D(position=transform.position, rotation_radians=rotation, scale=transform.scale)
