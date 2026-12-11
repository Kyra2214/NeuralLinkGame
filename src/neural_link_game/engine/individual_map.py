"""Mapa espacial individual e sensor de mapa (entrada neural derivada só do mapa do indivíduo).

O mapa contém apenas o que este indivíduo conhece: herança da linhagem, células
que ele próprio alcançou e descobertas do chat que ele aceitou. Nunca consulta o
mapa global da população. O cache é incremental: nenhuma consulta SQL por passo.
"""
from __future__ import annotations

from math import atan2, floor, pi
from typing import Iterable

from neural_link_game.engine.route_planning import (
    LANDMARK_FEATURE_WEIGHTS,
    LANDMARK_KINDS,
)
from neural_link_game.engine.spatial_grid import (
    MINI_GRID_SUBDIVISIONS,
    minicell_to_grid_cell,
)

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
        # Mapa navegável (mudança de desenho 2026-12-10): paredes inferidas
        # pelo PRÓPRIO indivíduo (células semânticas) e marcos com
        # identidade (B/chave/porta/inimigo/armadilha/teleporte, por
        # célula semântica). Nada aqui vem do mapa global nem do avaliador:
        # paredes nascem de colisão própria; marcos, de experiência
        # própria ou de conhecimento validado compartilhado.
        self._walls: set[Cell] = set()
        self._landmarks: dict[Cell, str] = {}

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
        # Entrou na célula: ela não é parede. A inferência de parede é
        # provisória por desenho — a porta fechada, por exemplo, é parede
        # até abrir; ao atravessá-la, a marca some.
        self._walls.discard(minicell_to_grid_cell(cell))

    def clear(self) -> None:
        self._known.clear()
        self._visits.clear()
        self._origins.clear()
        self._walls.clear()
        self._landmarks.clear()

    # ------------------------------------------------------- paredes e marcos
    def add_wall(self, cell: Cell) -> bool:
        """Marca uma célula semântica como parede inferida. Devolve se era nova."""
        if cell in self._walls:
            return False
        self._walls.add(cell)
        return True

    def remove_wall(self, cell: Cell) -> bool:
        """Desmarca uma parede inferida. Devolve se existia."""
        if cell not in self._walls:
            return False
        self._walls.discard(cell)
        return True

    def is_wall(self, cell: Cell) -> bool:
        return cell in self._walls

    def walls(self) -> frozenset[Cell]:
        """Paredes inferidas por este indivíduo (células semânticas)."""
        return frozenset(self._walls)

    def add_landmark(self, cell: Cell, kind: str) -> bool:
        """Registra a identidade de um marco numa célula semântica conhecida.

        ``kind`` é um de ``LANDMARK_KINDS``. A PRIMEIRA identidade vence:
        um marco já registrado não muda de tipo (a célula da chave não
        vira "B" depois). Devolve se era novo.
        """
        if kind not in LANDMARK_KINDS:
            raise ValueError(f"tipo de marco inválido: {kind!r}.")
        if cell in self._landmarks:
            return False
        self._landmarks[cell] = kind
        return True

    def landmark_kind(self, cell: Cell) -> str | None:
        """Identidade do marco na célula semântica, ou ``None``."""
        return self._landmarks.get(cell)

    def landmark_cells(self, kind: str) -> frozenset[Cell]:
        """Células semânticas com um marco de um tipo (vazio se não houver)."""
        if kind not in LANDMARK_KINDS:
            raise ValueError(f"tipo de marco inválido: {kind!r}.")
        return frozenset(cell for cell, name in self._landmarks.items() if name == kind)

    def landmarks(self) -> dict[Cell, str]:
        """Cópia dos marcos (célula semântica → tipo)."""
        return dict(self._landmarks)

    def landmark_features(self, cell: Cell) -> tuple[float, ...]:
        """8 valores em [-1, 1]: o marco conhecido mais próximo por direção.

        Uma por direção (E, NE, N, NO, O, SO, S, SE), na mesma ordem de
        ``DIRECTIONS``. O valor é o peso da identidade
        (B +1,0; chave +0,6; porta +0,3; teleporte +0,15; armadilha -0,6;
        inimigo -1,0) atenuado pela distância — 0 sem marco nessa direção.
        Um marco SOB o agente não tem direção e não entra aqui (a rota
        própria já diz que se está no alvo). Sem nenhum marco, tudo é 0:
        o cérebro não recebe direção privilegiada de nada que ele não
        conheça de forma legítima.
        """
        sector_width = 2.0 * pi / 8.0
        cols = max(self.world_width / MINI_GRID_SUBDIVISIONS, 1.0)
        rows = max(self.world_height / MINI_GRID_SUBDIVISIONS, 1.0)
        max_dist = (cols * cols + rows * rows) ** 0.5
        best: list[tuple[float, float] | None] = [None] * 8
        for landmark_cell in sorted(self._landmarks):
            dx = landmark_cell[0] - cell[0]
            dy = landmark_cell[1] - cell[1]
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < 1e-9:
                continue
            sector = int(
                ((atan2(dy, dx) + sector_width / 2.0) % (2.0 * pi)) // sector_width
            ) % 8
            current = best[sector]
            if current is not None and current[0] <= dist:
                continue
            weight = LANDMARK_FEATURE_WEIGHTS[self._landmarks[landmark_cell]]
            best[sector] = (dist, weight * (1.0 - dist / max_dist))
        return tuple(item[1] if item is not None else 0.0 for item in best)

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
