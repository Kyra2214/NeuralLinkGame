"""Tipos matemáticos básicos do mundo 2D."""

from dataclasses import dataclass
from math import cos, sin, isfinite

from neural_link_game.core.errors import ConfigurationError


@dataclass(frozen=True, slots=True)
class Vector2:
    """Vetor 2D em unidades do mundo, independente da resolução da tela."""

    x: float = 0.0
    y: float = 0.0

    def __post_init__(self) -> None:
        if not isfinite(self.x) or not isfinite(self.y):
            raise ConfigurationError("As coordenadas devem ser números finitos.")

    def __add__(self, other: "Vector2") -> "Vector2":
        return Vector2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: "Vector2") -> "Vector2":
        return Vector2(self.x - other.x, self.y - other.y)

    def scaled(self, factor: float) -> "Vector2":
        if not isfinite(factor):
            raise ConfigurationError("O fator de escala deve ser finito.")
        return Vector2(self.x * factor, self.y * factor)

    def rotated(self, radians: float) -> "Vector2":
        if not isfinite(radians):
            raise ConfigurationError("O ângulo deve ser finito.")
        c, s = cos(radians), sin(radians)
        return Vector2(self.x * c - self.y * s, self.x * s + self.y * c)


@dataclass(frozen=True, slots=True)
class Transform2D:
    """Transformação de uma entidade; a origem local é sempre (0, 0)."""

    position: Vector2 = Vector2()
    rotation_radians: float = 0.0
    scale: Vector2 = Vector2(1.0, 1.0)

    def __post_init__(self) -> None:
        if not isfinite(self.rotation_radians):
            raise ConfigurationError("A rotação deve ser finita.")
        if self.scale.x == 0 or self.scale.y == 0:
            raise ConfigurationError("A escala não pode ser zero.")

    def local_to_world(self, point: Vector2) -> Vector2:
        scaled = Vector2(point.x * self.scale.x, point.y * self.scale.y)
        return self.position + scaled.rotated(self.rotation_radians)

    def world_to_local(self, point: Vector2) -> Vector2:
        unrotated = (point - self.position).rotated(-self.rotation_radians)
        return Vector2(unrotated.x / self.scale.x, unrotated.y / self.scale.y)
