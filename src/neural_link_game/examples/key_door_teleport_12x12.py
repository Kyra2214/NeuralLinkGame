"""Cenário 12×12: chave, porta, inimigos e teleporte (experimento 2026-12-09).

Mapa construído sobre o ``build_grid_phase`` que já existe no motor — nada de
novo foi criado no núcleo para montar o mapa. O que este módulo acrescenta:

* o desenho do mapa 12×12 (``GRID_PARAMS``);
* a cadeia de objetivos COLLECT (chave) → ACTIVATE (porta) → REACH (B), que
  o ``build_grid_phase`` não cria (ele só cria ``reach-point-b``);
* a validação de alcançabilidade tratando a célula da porta como passável
  (o ``path_exists`` do motor trata a porta fechada como bloqueio, então ele
  devolve ``False`` aqui por desenho — ver ``validate()``).

Desenho (coluna 0 à esquerda, linha 0 no topo; A=(0,0), B=(11,11))::

    0  A . . # . . . . . . . .
    1  . . . # . . . # . . . .
    2  . . . . . . . # . . . .
    3  . . # # . . . . . . . .
    4  . . . . . . E . X T . .
    5  . . . . . . . . . . . .
    6  . . . . . . K . . . E .
    7  . . . . # . . . # # . .
    8  . . . T X . . . . . . .
    9  . . E . . . . . . . . .
    10 . . . . . . . . . . . #
    11 . . . . . . . . . . D B

Legenda: A partida · B chegada · # parede · D porta (abre só com a chave)
K chave (gold-key) · T teleporte (par tp-1: (9,4) <-> (3,8)) · E inimigo
· X armadilha (trap, tira HP).

O cômodo de B: as únicas células ortogonalmente vizinhas de B são a porta
(10,11) e a parede (11,10) — a única entrada para B é pela porta. Nenhum
destino de teleporte fica dentro do cômodo.
"""

from __future__ import annotations

from collections import deque
from typing import Any

from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
)
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.service.grid_phase import build_grid_phase, path_exists

PHASE_ID = "key-door-teleport-12x12"
PHASE_NAME = "Chave, porta e teleporte 12x12"
EXPERIMENT_ID = "key-door-teleport-12x12-2026-12-09"
SEED = 7
GENERATIONS = 35
POPULATION_SIZE = 30
MAX_STEPS_PER_EPISODE = 550  # "vida" do experimento: 550 ticks/steps por episódio
COLS = 12
ROWS = 12
TOTAL_CELLS = COLS * ROWS  # 144

START = (0, 0)
GOAL = (11, 11)
KEY_CELL = (6, 6)
DOOR_CELL = (10, 11)
ROOM_WALL_CELL = (11, 10)
KEY_ID = "gold-key"
TELEPORT_PAIR_ID = "tp-1"
TELEPORTER_A = (9, 4)
TELEPORTER_B = (3, 8)

# Células ortogonalmente adjacentes à porta: chegar a uma delas é "chegar à porta".
DOOR_APPROACH_CELLS = frozenset({(9, 11), (10, 10)})

ASCII_MAP = """\
A . . # . . . . . . . .
. . . # . . . # . . . .
. . . . . . . # . . . .
. . # # . . . . . . . .
. . . . . . E . X T . .
. . . . . . . . . . . .
. . . . . . K . . . E .
. . . . # . . . # # . .
. . . T X . . . . . . .
. . E . . . . . . . . .
. . . . . . . . . . . #
. . . . . . . . . . D B"""

# Blocos na ordem em que viram entidades block-NNNN (a ordem importa: a
# porta é o 7º bloco -> block-0007; a chave é o 8º -> block-0008).
BLOCKS: list[dict[str, Any]] = [
    # Paredes (corredores com folga; nenhuma fecha o mapa em duas partes).
    {"type": "wall", "col": 3, "row": 0, "w": 1, "h": 2},
    {"type": "wall", "col": 7, "row": 1, "w": 1, "h": 2},
    {"type": "wall", "col": 2, "row": 3, "w": 2, "h": 1},
    {"type": "wall", "col": 4, "row": 7, "w": 1, "h": 1},
    {"type": "wall", "col": 8, "row": 7, "w": 2, "h": 1},
    # Cômodo de B: parede acima de B; a porta (abaixo) é a única entrada.
    {"type": "wall", "col": 11, "row": 10, "w": 1, "h": 1},
    # Porta (block-0007): abre só com a chave; a regra vive na própria porta.
    {
        "type": "door", "col": 10, "row": 11, "w": 1, "h": 1,
        "properties": {
            "key_id": KEY_ID,
            "is_open": False,
            "rules": [{
                "condition": {"type": "has_item", "item_id": KEY_ID},
                "actions": [{"type": "open_door", "door_entity_id": "block-0007"}],
                "once": True,
            }],
        },
    },
    # Chave (block-0008).
    {"type": "key", "col": 6, "row": 6, "w": 1, "h": 1,
     "properties": {"key_id": KEY_ID}},
    # Teleporte (block-0009 <-> block-0010), fora do cômodo de B.
    {"type": "teleporter", "col": 9, "row": 4, "w": 1, "h": 1,
     "properties": {"pair_id": TELEPORT_PAIR_ID, "dangerous": False, "cooldown_steps": 1}},
    {"type": "teleporter", "col": 3, "row": 8, "w": 1, "h": 1,
     "properties": {"pair_id": TELEPORT_PAIR_ID, "dangerous": False, "cooldown_steps": 1}},
    # Inimigos (block-0011..0013). Coordenadas de rota em unidades do mundo:
    # x = col + 0.5; y = 12 - (row + 0.5) (row 0 é o topo).
    {"type": "enemy", "col": 6, "row": 4, "w": 1, "h": 1,
     "properties": {"behavior": "patrol", "speed": 1.0, "detection_range": 5.0,
                    "route": [{"x": 6.5, "y": 7.5}, {"x": 8.5, "y": 7.5}]}},
    {"type": "enemy", "col": 10, "row": 6, "w": 1, "h": 1,
     "properties": {"behavior": "pursue", "speed": 1.5, "detection_range": 5.0,
                    "target_entity_id": "$agent"}},
    {"type": "enemy", "col": 2, "row": 9, "w": 1, "h": 1,
     "properties": {"behavior": "patrol", "speed": 0.8, "detection_range": 5.0,
                    "route": [{"x": 2.5, "y": 2.5}, {"x": 2.5, "y": 4.5}]}},
    # Armadilhas (block-0014..0015): tiram HP por contato; não bloqueiam.
    {"type": "trap", "col": 8, "row": 4, "w": 1, "h": 1,
     "properties": {"damage": 1.0, "trigger": "contact"}},
    {"type": "trap", "col": 4, "row": 8, "w": 1, "h": 1,
     "properties": {"damage": 1.0, "trigger": "contact"}},
]

# Ids de entidade gerados pelo build_grid_phase (ordem da lista BLOCKS).
DOOR_ENTITY_ID = "block-0007"
KEY_ENTITY_ID = "block-0008"
TELEPORTER_ENTITY_IDS = ("block-0009", "block-0010")
ENEMY_ENTITY_IDS = ("block-0011", "block-0012", "block-0013")
TRAP_ENTITY_IDS = ("block-0014", "block-0015")

GRID_PARAMS: dict[str, Any] = {
    "name": PHASE_NAME,
    "phase_id": PHASE_ID,
    "cols": COLS,
    "rows": ROWS,
    "start": {"col": START[0], "row": START[1]},
    "goal": {"col": GOAL[0], "row": GOAL[1]},
    "blocks": BLOCKS,
}


def _blocking_cells(*, door_passable: bool) -> set[tuple[int, int]]:
    """Células bloqueadas para BFS 4-vizinhos (paredes + porta fechada)."""
    blocked: set[tuple[int, int]] = set()
    for block in BLOCKS:
        if block["type"] in {"wall", "obstacle", "platform", "crate"}:
            for dc in range(block["w"]):
                for dr in range(block["h"]):
                    blocked.add((block["col"] + dc, block["row"] + dr))
        elif block["type"] == "door" and not door_passable:
            blocked.add((block["col"], block["row"]))
    return blocked


def _bfs_reachable(target: tuple[int, int], *, door_passable: bool) -> bool:
    blocked = _blocking_cells(door_passable=door_passable)
    if START in blocked or target in blocked:
        return False
    seen = {START}
    queue = deque([START])
    while queue:
        col, row = queue.popleft()
        if (col, row) == target:
            return True
        for nxt in ((col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1)):
            if (
                0 <= nxt[0] < COLS
                and 0 <= nxt[1] < ROWS
                and nxt not in seen
                and nxt not in blocked
            ):
                seen.add(nxt)
                queue.append(nxt)
    return False


def validate() -> dict[str, Any]:
    """Validações explícitas do desenho (a do motor + a nossa, com a porta aberta).

    ``path_exists`` do motor devolve ``False`` aqui POR DESENHO: a porta
    fechada é a única passagem até B. A validação que importa é a segunda:
    com a porta tratada como passável (ela abre com a chave), A alcança a
    chave, a porta e B.
    """
    from neural_link_game.service.grid_phase import GridCell, _block

    blocks = [
        _block(item, index, COLS, ROWS, {"default"})
        for index, item in enumerate(BLOCKS)
    ]
    motor_path = path_exists(
        COLS, ROWS, GridCell(*START), GridCell(*GOAL), blocks
    )
    return {
        "motor_path_exists_door_closed": motor_path,  # esperado: False
        "reachable_key_door_open": _bfs_reachable(KEY_CELL, door_passable=True),
        "reachable_door_door_open": _bfs_reachable(DOOR_CELL, door_passable=True),
        "reachable_goal_door_open": _bfs_reachable(GOAL, door_passable=True),
        "reachable_key_door_closed": _bfs_reachable(KEY_CELL, door_passable=False),
        "reachable_goal_door_closed": _bfs_reachable(GOAL, door_passable=False),  # esperado: False
    }


def build_phase() -> tuple[PhaseDocument, dict[str, Any]]:
    """Monta a fase e devolve ``(fase, info)`` com os ids resolvidos.

    Acrescenta ao ``PhaseDocument`` do ``build_grid_phase`` os objetivos
    COLLECT (chave) e ACTIVATE (porta) encadeados antes do REACH (B), como
    no exemplo ``create_compound_interaction_phase``.
    """
    phase, motor_path = build_grid_phase(GRID_PARAMS, existing_phase_ids=[])
    entities = {entity.entity_id: entity for entity in phase.entities}
    door = entities[DOOR_ENTITY_ID]
    key = entities[KEY_ENTITY_ID]
    assert door.properties.get("key_id") == KEY_ID
    assert key.properties.get("key_id") == KEY_ID
    assert door.properties.get("is_open") is False
    assert key.entity_id == KEY_ENTITY_ID
    for teleporter_id in TELEPORTER_ENTITY_IDS:
        assert teleporter_id in entities, teleporter_id
    for enemy_id in ENEMY_ENTITY_IDS:
        assert enemy_id in entities, enemy_id
    phase.objectives = ObjectiveGraph(objectives=[
        ObjectiveDefinition(
            "collect-gold-key", ObjectiveKind.COLLECT,
            target_entity_id=KEY_ENTITY_ID,
            description="Coletar a chave dourada no meio do mapa.",
        ),
        ObjectiveDefinition(
            "open-gold-door", ObjectiveKind.ACTIVATE,
            target_entity_id=DOOR_ENTITY_ID,
            prerequisites=("collect-gold-key",),
            description="Abrir a porta do cômodo de B com a chave.",
        ),
        ObjectiveDefinition(
            "reach-point-b", ObjectiveKind.REACH,
            target_entity_id="goal",
            prerequisites=("open-gold-door",),
            description="Chegar ao ponto B dentro do cômodo.",
        ),
    ])
    validation = validate()
    info = {
        "phase_id": phase.phase_id,
        "door_entity_id": DOOR_ENTITY_ID,
        "key_entity_id": KEY_ENTITY_ID,
        "key_id": KEY_ID,
        "teleporter_entity_ids": list(TELEPORTER_ENTITY_IDS),
        "enemy_entity_ids": list(ENEMY_ENTITY_IDS),
        "trap_entity_ids": list(TRAP_ENTITY_IDS),
        "motor_path_exists_door_closed": motor_path,
        "validation": validation,
    }
    return phase, info


def world_to_grid_cell(x: float, y: float) -> tuple[int, int]:
    """Posição do mundo (x right, y up) -> célula (col, row) 12×12."""
    from math import floor

    col = min(COLS - 1, max(0, floor(x)))
    row = min(ROWS - 1, max(0, ROWS - 1 - floor(y)))
    return (col, row)
