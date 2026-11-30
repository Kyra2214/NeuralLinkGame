"""Conversões entre coordenadas físicas e a grade fina de exploração."""
from __future__ import annotations

from math import floor

# Cada célula do mapa atual contém 10 x 10 unidades de exploração menores.
MINI_GRID_SUBDIVISIONS = 10


def world_to_cell(x: float, y: float) -> tuple[int, int]:
    """Converte posição física do mundo para coordenadas inteiras da mini-grade."""
    return (
        floor(float(x) * MINI_GRID_SUBDIVISIONS + 1e-9),
        floor(float(y) * MINI_GRID_SUBDIVISIONS + 1e-9),
    )


def cell_center_world(cell: tuple[int, int]) -> tuple[float, float]:
    """Retorna o centro físico de uma célula da mini-grade."""
    half = 0.5 / MINI_GRID_SUBDIVISIONS
    return (
        cell[0] / MINI_GRID_SUBDIVISIONS + half,
        cell[1] / MINI_GRID_SUBDIVISIONS + half,
    )
