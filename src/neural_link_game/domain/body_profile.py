"""Descrição estável da interface sensório-motora de cada corpo."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BodyProfile:
    body_id: str
    visual_id: str
    collider_id: str
    action_schema: str
    action_size: int
    sensor_schema: tuple[tuple[str, int], ...]

    def __post_init__(self) -> None:
        if not all((self.body_id, self.visual_id, self.collider_id, self.action_schema)):
            raise ValueError("Identificadores do perfil corporal não podem ser vazios.")
        if self.action_size < 1:
            raise ValueError("action_size deve ser positivo.")
        if not self.sensor_schema or any(not name or size < 1 for name, size in self.sensor_schema):
            raise ValueError("O perfil precisa declarar sensores com dimensões positivas.")

    @property
    def observation_size(self) -> int:
        return sum(size for _, size in self.sensor_schema)

    def to_dict(self) -> dict:
        return {
            "body_id": self.body_id,
            "visual_id": self.visual_id,
            "collider_id": self.collider_id,
            "action_schema": self.action_schema,
            "action_size": self.action_size,
            "sensor_schema": [{"name": name, "size": size} for name, size in self.sensor_schema],
        }
