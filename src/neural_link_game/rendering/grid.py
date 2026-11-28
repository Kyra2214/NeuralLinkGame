"""Grade lógica independente da grade desenhada na tela."""

from dataclasses import dataclass
from math import floor

from neural_link_game.core.coordinates import Vector2


@dataclass(frozen=True, slots=True)
class Grid2D:
    cell_size: Vector2 = Vector2(1.0, 1.0)
    origin: Vector2 = Vector2()

    def __post_init__(self) -> None:
        if self.cell_size.x <= 0 or self.cell_size.y <= 0:
            raise ValueError("O tamanho das células deve ser positivo.")

    def world_to_cell(self, point: Vector2) -> tuple[int, int]:
        return (
            floor((point.x - self.origin.x) / self.cell_size.x),
            floor((point.y - self.origin.y) / self.cell_size.y),
        )

    def cell_origin(self, cell: tuple[int, int]) -> Vector2:
        return Vector2(
            self.origin.x + cell[0] * self.cell_size.x,
            self.origin.y + cell[1] * self.cell_size.y,
        )

    def cell_center(self, cell: tuple[int, int]) -> Vector2:
        origin = self.cell_origin(cell)
        return Vector2(
            origin.x + self.cell_size.x / 2,
            origin.y + self.cell_size.y / 2,
        )

    def snap(self, point: Vector2) -> Vector2:
        cell = self.world_to_cell(point)
        return self.cell_origin(cell)
