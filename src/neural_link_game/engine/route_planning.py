"""Planejamento próprio de rota do agente sobre o SEU mapa conhecido.

Mudança de desenho (investigação 2026-12-10, §7 itens 4 e 5): o agente
precisa "ver a rota e decidir a própria rota" a partir do mapa que ele
mesmo conhece. Antes, o único mecanismo de planejamento
(``IndividualPlanner``) era modo + alvo a 3 células na direção da ação,
e o único BFS do código validava o cenário offline — nenhum dos dois
transformava o mapa conhecido em caminho.

FRONTEIRA (o que é permitido e o que é proibido):

- Quem calcula o caminho é O PRÓPRIO AGENTE, sobre o SEU mapa conhecido
  (células que ele visitou, herdou ou recebeu como conhecimento validado
  compartilhado) e as paredes que ELE inferiu. O avaliador/runner NUNCA
  injeta rota, waypoints, direção ou vetor.
- O que viaja até a decisão são PROPOSTAS: os waypoints da rota própria
  chegam ao cérebro como entradas neurais (direção do próximo waypoint
  + existência da rota), e o cérebro decide a cada passo se segue ou não.
  Nada aqui substitui a decisão neural nem executa movimento.
- O alvo da rota só pode ser um MARCO que o agente conhece de forma
  legítima: B validado (``final-point-found`` por duas fontes), chave,
  porta, inimigo, armadilha ou teleporte que ele experimentou ou que
  chegou como conhecimento validado compartilhado. ANTES da descoberta
  legítima e validada de B, não existe rota para B: nenhum marco de B
  existe no mapa, nenhuma coordenada, direção ou distância privilegiada
  vaza para o planejamento (o teste negativo cobre isso).
- O algoritmo é o BFS de 4 vizinhos — o MESMO algoritmo das validações
  offline de cenário (``path_exists``, ``_bfs_reachable``) — reutilizado
  aqui, nunca a resposta: a busca roda sobre o mapa DESTE indivíduo, com
  as paredes que ELE inferiu. A resposta de uma validação offline jamais
  entra aqui.

O mapa é OTIMISTA quanto ao desconhecido: célula desconhecida é tratada
como passável (o agente planeja através do que ainda não explorou e
replaneja quando aprende); só parede inferida bloqueia. A porta fechada
é parede até abrir — e a rota para B falha honestamente enquanto ela
estiver fechada (sem rota conhecida ainda). A célula-alvo é sempre
"aproximável": se o alvo é parede (porta fechada), a rota termina na
melhor célula vizinha alcançável.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

# Célula semântica 1×1 (coluna, linha) no quadro do motor (y up).
Cell = tuple[int, int]

# Identidade de marco: o QUE há naquela célula conhecida. A identidade só
# existe para conhecimento legítimo (experiência própria ou partilha
# validada) — nunca como dica privilegiada antes da descoberta.
LANDMARK_GOAL = "goal"
LANDMARK_KEY = "key"
LANDMARK_DOOR = "door"
LANDMARK_ENEMY = "enemy"
LANDMARK_TRAP = "trap"
LANDMARK_TELEPORT = "teleport"
LANDMARK_KINDS = (
    LANDMARK_GOAL,
    LANDMARK_KEY,
    LANDMARK_DOOR,
    LANDMARK_ENEMY,
    LANDMARK_TRAP,
    LANDMARK_TELEPORT,
)

# Peso da identidade no sensor direcional de marcos: positivo atrai
# (destino/ferramenta), negativo repele (perigo). A magnitude ordena a
# importância; o cérebro aprende o mapeamento, que é fixo e documentado.
LANDMARK_FEATURE_WEIGHTS: dict[str, float] = {
    LANDMARK_GOAL: 1.0,
    LANDMARK_KEY: 0.6,
    LANDMARK_DOOR: 0.3,
    LANDMARK_TELEPORT: 0.15,
    LANDMARK_TRAP: -0.6,
    LANDMARK_ENEMY: -1.0,
}

# Blocos de features da rota, sempre ao final da observação (convenção):
# 8 direcionais de marcos + 4 da rota proposta.
LANDMARK_FEATURE_COUNT = 8
ROUTE_PLAN_FEATURE_COUNT = 4
ROUTE_FEATURE_COUNT = LANDMARK_FEATURE_COUNT + ROUTE_PLAN_FEATURE_COUNT

# Ordem de tentativa dos alvos: o destino primeiro; a porta como passagem
# quando B é inalcançável (fechada); a chave quando ainda não foi coletada.
ROUTE_TARGET_PRIORITY = (LANDMARK_GOAL, LANDMARK_DOOR, LANDMARK_KEY)

_NEIGHBORS: tuple[Cell, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))


@dataclass(frozen=True, slots=True)
class Route:
    """Rota própria do agente: do início (exclusivo) até o alvo (ou seu vizinho alcançável).

    ``waypoints`` são células semânticas em ordem, sem a célula inicial.
    Uma rota com ``waypoints`` vazio significa "já estou no alvo".
    """

    target_kind: str
    target_cell: Cell
    waypoints: tuple[Cell, ...]

    def __len__(self) -> int:
        return len(self.waypoints)

    @property
    def next_waypoint(self) -> Cell | None:
        """Próximo waypoint, ou ``None`` se já estou no alvo."""
        return self.waypoints[0] if self.waypoints else None


def _reconstruct(came_from: dict[Cell, Cell | None], end: Cell) -> tuple[Cell, ...]:
    path: list[Cell] = []
    cell: Cell | None = end
    while cell is not None:
        path.append(cell)
        cell = came_from[cell]
    path.reverse()
    # O primeiro elemento é o início; waypoints excluem-no.
    return tuple(path[1:])


def find_route(
    *,
    start: Cell,
    target: Cell,
    target_kind: str,
    walls: frozenset[Cell] | set[Cell],
    cols: int,
    rows: int,
) -> Route | None:
    """BFS (4 vizinhos) do início até o alvo, sobre o mapa DO AGENTE.

    ``walls`` são as paredes inferidas por ESTE indivíduo (células
    semânticas); o desconhecido é passável. O alvo é aproximável mesmo
    sendo parede (porta fechada): nesse caso a rota termina no vizinho
    alcançável mais próximo do alvo. Devolve ``None`` sem rota conhecida
    e uma rota de ``waypoints`` vazios quando já se está no alvo.
    """
    if cols < 1 or rows < 1:
        raise ValueError("A grade precisa de ao menos 1 coluna e 1 linha.")
    if not (0 <= start[0] < cols and 0 <= start[1] < rows):
        raise ValueError(f"Início fora da grade: {start!r}.")
    if not (0 <= target[0] < cols and 0 <= target[1] < rows):
        raise ValueError(f"Alvo fora da grade: {target!r}.")
    if start == target:
        return Route(target_kind=target_kind, target_cell=target, waypoints=())
    blocked = set(walls)

    def passable(cell: Cell) -> bool:
        return (
            0 <= cell[0] < cols
            and 0 <= cell[1] < rows
            and cell not in blocked
        )

    # BFS a partir do início, só por células passáveis.
    came_from: dict[Cell, Cell | None] = {start: None}
    queue: deque[Cell] = deque([start])
    while queue:
        cell = queue.popleft()
        for dx, dy in _NEIGHBORS:
            nxt = (cell[0] + dx, cell[1] + dy)
            if nxt in came_from or not passable(nxt):
                continue
            came_from[nxt] = cell
            queue.append(nxt)
    if target in came_from:
        return Route(
            target_kind=target_kind,
            target_cell=target,
            waypoints=_reconstruct(came_from, target),
        )
    # Alvo inalcançável (parede ou cercado): aproxima pelo melhor vizinho
    # alcançável — o de menor distância de Manhattan até o alvo.
    neighbors = [
        (abs(cell[0] - target[0]) + abs(cell[1] - target[1]), cell)
        for cell in came_from
        if abs(cell[0] - target[0]) + abs(cell[1] - target[1]) == 1
    ]
    if not neighbors:
        return None
    neighbors.sort()
    return Route(
        target_kind=target_kind,
        target_cell=target,
        waypoints=_reconstruct(came_from, neighbors[0][1]),
    )


def plan_route(
    *,
    start: Cell,
    candidates: tuple[tuple[str, Cell], ...],
    walls: frozenset[Cell] | set[Cell],
    cols: int,
    rows: int,
) -> Route | None:
    """Primeira rota viável entre os candidatos, na ordem de prioridade dada.

    Cada candidato é ``(kind, célula)``. Um candidato na célula inicial
    devolve uma rota vazia (já estou no alvo). Devolve ``None`` se nenhum
    candidato tem rota conhecida. Não calcula nada fora do mapa do agente.
    """
    for kind, cell in candidates:
        route = find_route(
            start=start, target=cell, target_kind=kind,
            walls=walls, cols=cols, rows=rows,
        )
        if route is not None:
            return route
    return None


def waypoint_direction(
    *, current: Cell, waypoint: Cell
) -> tuple[float, float]:
    """Vetor unitário (mundo, y up) da célula atual até o centro do waypoint.

    (0, 0) quando o waypoint é a própria célula atual. É a direção da
    PROPOSTA — o cérebro decide se a segue; nada aqui move o agente.
    """
    dx = (waypoint[0] + 0.5) - (current[0] + 0.5)
    dy = (waypoint[1] + 0.5) - (current[1] + 0.5)
    norm = (dx * dx + dy * dy) ** 0.5
    if norm < 1e-9:
        return (0.0, 0.0)
    return (dx / norm, dy / norm)
