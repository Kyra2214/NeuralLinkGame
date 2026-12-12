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


def world_to_grid_cell(x: float, y: float) -> tuple[int, int]:
    """Converte posição física do mundo para a célula semântica 1×1 que a contém.

    A célula semântica é a unidade de identidade das descobertas espaciais
    (Fase A, forense 12×12 módulos 01/07): a recompensa é por área do mundo,
    não por subdivisão da grade fina — uma mesma área não pode gerar
    recompensas artificiais por ser atravessada em minicélulas diferentes.
    A minicélula continua sendo a unidade de movimento e do mapa individual.
    """
    return (floor(float(x)), floor(float(y)))


def minicell_to_grid_cell(cell: tuple[int, int]) -> tuple[int, int]:
    """Converte uma minicélula (grade fina) para a célula semântica que a contém."""
    return (
        cell[0] // MINI_GRID_SUBDIVISIONS,
        cell[1] // MINI_GRID_SUBDIVISIONS,
    )


def cell_center_world(cell: tuple[int, int]) -> tuple[float, float]:
    """Retorna o centro físico de uma célula da mini-grade."""
    half = 0.5 / MINI_GRID_SUBDIVISIONS
    return (
        cell[0] / MINI_GRID_SUBDIVISIONS + half,
        cell[1] / MINI_GRID_SUBDIVISIONS + half,
    )


def semantic_cell_center_world(cell: tuple[int, int]) -> tuple[float, float]:
    """Retorna o centro físico de uma célula semântica 1×1.

    Não confundir com :func:`cell_center_world`: a célula semântica
    (6, 5) tem centro (6.5, 5.5) — tratá-la como minicélula daria
    (0.65, 0.55), ~10× deslocado. Usar sempre que a coordenada for
    semântica (ofertas de chat, descobertas espaciais).
    """
    return (cell[0] + 0.5, cell[1] + 0.5)
