"""Mapa espacial individual e sensor de mapa (entrada neural derivada só do mapa do indivíduo).

O mapa contém apenas o que este indivíduo conhece: herança da linhagem, células
que ele próprio alcançou e descobertas do chat que ele aceitou. Nunca consulta o
mapa global da população. O cache é incremental: nenhuma consulta SQL por passo.
"""
from __future__ import annotations

from math import atan2, floor, pi
from typing import Iterable

Cell = tuple[int, int]

# Ordem fixa das 8 direções (E, NE, N, NO, O, SO, S, SE) em coordenadas (dx, dy).
DIRECTIONS: tuple[Cell, ...] = (
    (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1),
)
MAP_FEATURE_COUNT = 20
DEFAULT_EXTENT_LIMIT = 16
DEFAULT_DENSITY_RADIUS = 5

# Módulo 26 (E3): as 16 features de forma do mapa (8 extensões + 8
# densidades) chegam ao cérebro quantizadas em 4 níveis (0, 1/3, 2/3, 1).
# A forma exata do conjunto conhecido é o que permite a triangulação por
# eliminação num mapa pequeno (as 20 features brutas distinguem qual das
# 9 células falta num 3×3); quantizadas, as 9 configurações produzem o
# mesmo vetor. A orientação grossa sobrevive — "há território conhecido
# nessa direção" — mas não a forma exata. Posição própria, visitas à
# célula atual e fração conhecido/total não são forma do conjunto e ficam
# precisas (a fração, sozinha, não localiza B: diz quantas faltam, não
# qual falta).
FEATURE_QUANTIZATION_LEVELS = 4


def _quantize_feature(value: float, *, levels: int = FEATURE_QUANTIZATION_LEVELS) -> float:
    """Arredonda para baixo para um dos ``levels`` níveis em [0, 1]."""
    if levels <= 1:
        return 0.0
    return min(int(value * levels), levels - 1) / (levels - 1)

# Origem da primeira informação sobre uma célula (diagnóstico individual).
ORIGIN_MEMORY = "memory"  # herança e memória própria de vidas anteriores
ORIGIN_CHAT = "chat"  # oferta coletiva aceita pelo cérebro
ORIGIN_OWN = "own"  # visitada nesta vida
ORIGINS = (ORIGIN_MEMORY, ORIGIN_CHAT, ORIGIN_OWN)
VISIT_SATURATION = 10


class IndividualSpatialMap:
    """Conjunto de células conhecidas, com contagem de entradas próprias por célula."""

    def __init__(
        self,
        world_width: float,
        world_height: float,
        *,
        extent_limit: int = DEFAULT_EXTENT_LIMIT,
        density_radius: int = DEFAULT_DENSITY_RADIUS,
    ) -> None:
        if world_width <= 0 or world_height <= 0:
            raise ValueError("As dimensões do mundo devem ser positivas.")
        if extent_limit < 1 or density_radius < 1:
            raise ValueError("extent_limit e density_radius devem ser positivos.")
        self.world_width = float(world_width)
        self.world_height = float(world_height)
        self.extent_limit = int(extent_limit)
        self.density_radius = int(density_radius)
        self._known: set[Cell] = set()
        self._visits: dict[Cell, int] = {}
        self._origins: dict[Cell, str] = {}

    def __len__(self) -> int:
        return len(self._known)

    def knows(self, cell: Cell) -> bool:
        return cell in self._known

    def visits(self, cell: Cell) -> int:
        return self._visits.get(cell, 0)

    def add_known(self, cell: Cell, origin: str = ORIGIN_MEMORY) -> bool:
        """Registra célula conhecida por memória/herança ou chat aceito; não conta como visita.

        A origem é a da primeira vez que a célula passou a ser conhecida.
        """
        if origin not in ORIGINS:
            raise ValueError(f"origem inválida: {origin!r}.")
        if cell in self._known:
            return False
        self._known.add(cell)
        self._origins[cell] = origin
        return True

    def add_known_many(self, cells: Iterable[Cell], origin: str = ORIGIN_MEMORY) -> int:
        return sum(1 for cell in cells if self.add_known(cell, origin))

    def origin(self, cell: Cell) -> str | None:
        """Origem da primeira informação sobre a célula, ou ``None`` se desconhecida."""
        return self._origins.get(cell)

    def origin_counts(self) -> dict[str, int]:
        """Células conhecidas por origem (diagnóstico individual; não alimenta o cérebro)."""
        counts = {name: 0 for name in ORIGINS}
        for name in self._origins.values():
            counts[name] += 1
        return counts

    def visited_cells(self) -> int:
        return len(self._visits)

    def visited_cell_set(self) -> frozenset[Cell]:
        """Células que este indivíduo entrou nesta vida (origem OWN).

        É o conjunto de descobertas espaciais próprias, sem passar pelo
        identificador "spatial-cell:<x>:<y>": o lado do operador/
        avaliador lê as células visitadas aqui, em vez de extraí-las do
        discovery_id do evento de score (módulo 21 — o bus carrega a
        identidade espacial como referência opaca).
        """
        return frozenset(self._visits)

    def record_visit(self, cell: Cell) -> None:
        """Registra uma entrada própria na célula (a célula passa a ser conhecida)."""
        if cell not in self._known:
            self._known.add(cell)
            self._origins[cell] = ORIGIN_OWN
        self._visits[cell] = self._visits.get(cell, 0) + 1

    def clear(self) -> None:
        self._known.clear()
        self._visits.clear()
        self._origins.clear()

    # ------------------------------------------------------------------ sensor
    def features(self, x: float, y: float) -> tuple[float, ...]:
        """20 valores em [0, 1]: posição (2), extensão em 8 direções, densidade em 8 setores,
        visitas à célula atual e tamanho do mapa.

        As 16 features de forma (extensões e densidades) são quantizadas em
        4 níveis (módulo 26, E3): o cérebro recebe a orientação grossa do
        território conhecido, não a sua forma exata.
        """
        cell = (floor(x + 1e-9), floor(y + 1e-9))
        values: list[float] = [
            min(max(x / self.world_width, 0.0), 1.0),
            min(max(y / self.world_height, 0.0), 1.0),
        ]
        values.extend(
            _quantize_feature(value) for value in self._direction_extents(cell)
        )
        values.extend(
            _quantize_feature(value) for value in self._sector_densities(cell)
        )
        values.append(min(self.visits(cell), VISIT_SATURATION) / VISIT_SATURATION)
        total_cells = max(self.world_width * self.world_height, 1.0)
        values.append(min(len(self._known) / total_cells, 1.0))
        return tuple(values)

    def _direction_extents(self, cell: Cell) -> list[float]:
        """Quantas células conhecidas e contíguas existem a partir da atual, por direção."""
        limit = self.extent_limit
        extents: list[float] = []
        for dx, dy in DIRECTIONS:
            steps = 0
            cx, cy = cell
            while steps < limit:
                cx += dx
                cy += dy
                if (cx, cy) not in self._known:
                    break
                steps += 1
            extents.append(steps / limit)
        return extents

    def _sector_densities(self, cell: Cell) -> list[float]:
        """Fração de células conhecidas em cada um dos 8 setores angulares ao redor da atual."""
        radius = self.density_radius
        counts = [0] * 8
        capacity = [0] * 8
        sector_width = 2.0 * pi / 8.0
        cx, cy = cell
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if dx == 0 and dy == 0:
                    continue
                if dx * dx + dy * dy > radius * radius:
                    continue
                sector = int(((atan2(dy, dx) + sector_width / 2.0) % (2.0 * pi)) // sector_width) % 8
                capacity[sector] += 1
                if (cx + dx, cy + dy) in self._known:
                    counts[sector] += 1
        return [counts[i] / capacity[i] if capacity[i] else 0.0 for i in range(8)]
