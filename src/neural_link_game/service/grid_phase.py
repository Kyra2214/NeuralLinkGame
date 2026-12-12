"""Montagem de fases a partir de uma grade de quadrados (usada pelo editor por toque).

A interface só envia o rascunho (tamanho da grade, ponto A, ponto B e blocos); a regra
(limites, colisão com A/B, conversão para entidades, alcançabilidade) vive aqui, no núcleo.

Convenções:
- cada quadrado da grade mede 1 × 1 unidade do mundo;
- ``col`` cresce para a direita e ``row`` cresce para baixo (``row`` 0 é a linha de cima);
- o mundo tem Y para cima, então ``y = linhas - (row + altura / 2)``.
"""

from __future__ import annotations

import re
import unicodedata
from math import ceil, cos, isfinite, radians, sin
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity, PhaseLayer

MAX_GRID_SIDE = 1000
MAX_BLOCKS = 5000

# tipo do bloco -> (cor de prévia, bloqueia a passagem)
BLOCK_TYPES: dict[str, tuple[str, bool]] = {
    "floor": ("#39434f", False),
    "path": ("#596675", False),
    "wall": ("#7d8794", True),
    "obstacle": ("#8a6d4b", True),
    "platform": ("#647d83", True),
    "trap": ("#bd594e", False),
    "damage_zone": ("#a94343", False),
    "safe_zone": ("#438b70", False),
    "key": ("#d4b84c", False),
    "door": ("#9a8050", True),
    "teleporter": ("#8b68bd", False),
    "crate": ("#9a7656", True),
    "moving_obstacle": ("#b18a4a", True),
    "enemy": ("#b84c54", False),
}


class GridPhaseError(ValueError):
    """Rascunho de grade inválido (mensagem em português, pronta para a interface)."""


@dataclass(frozen=True, slots=True)
class GridCell:
    col: int
    row: int


@dataclass(frozen=True, slots=True)
class GridBlock:
    block_type: str
    col: int
    row: int
    width: int
    height: int
    rotation_degrees: float = 0.0
    layer_id: str = "default"
    # Deslocamento contínuo do centro em unidades de célula; intervalo semiaberto [-0.5, 0.5).
    offset_x: float = 0.0
    offset_y: float = 0.0
    properties: dict[str, Any] = field(default_factory=dict)
    group_id: str | None = None

    @property
    def thickness(self) -> float:
        value = self.properties.get("thickness", 0.25)
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.25

    @property
    def physical_width(self) -> float:
        if self.block_type == "path":
            return float(max(self.width, self.height)) if self.width >= self.height else self.thickness
        return float(self.width)

    @property
    def physical_height(self) -> float:
        if self.block_type == "path":
            return self.thickness if self.width >= self.height else float(max(self.width, self.height))
        return float(self.height)

    @property
    def footprint_width(self) -> int:
        if self.block_type in {"trap", "damage_zone", "safe_zone", "key", "teleporter", "enemy"}:
            return self.width
        angle = radians(self.rotation_degrees)
        return max(1, ceil(abs(self.physical_width * cos(angle)) + abs(self.physical_height * sin(angle)) - 1e-9))

    @property
    def footprint_height(self) -> int:
        if self.block_type in {"trap", "damage_zone", "safe_zone", "key", "teleporter", "enemy"}:
            return self.height
        angle = radians(self.rotation_degrees)
        return max(1, ceil(abs(self.physical_width * sin(angle)) + abs(self.physical_height * cos(angle)) - 1e-9))

    @property
    def radius(self) -> float:
        override = self.properties.get("radius")
        if isinstance(override, (int, float)) and not isinstance(override, bool):
            return float(override)
        minimum = min(self.width, self.height) / 2.0
        if self.block_type == "key":
            return 0.2
        if self.block_type == "teleporter":
            return 0.4
        if self.block_type == "enemy":
            return 0.4
        return max(0.5 if self.block_type == "trap" else 0.75, minimum)

    def covers(self, cell: GridCell) -> bool:
        center_x = self.col + (self.width if self.block_type == "path" else self.footprint_width) / 2.0 + self.offset_x
        center_y = self.row + (self.height if self.block_type == "path" else self.footprint_height) / 2.0 + self.offset_y
        if self.block_type in {"trap", "damage_zone", "safe_zone", "key", "teleporter", "enemy"}:
            radius = self.radius
            nearest_x = min(max(center_x, float(cell.col)), cell.col + 1.0)
            nearest_y = min(max(center_y, float(cell.row)), cell.row + 1.0)
            dx, dy = center_x - nearest_x, center_y - nearest_y
            return dx * dx + dy * dy < radius * radius - 1e-9
        angle = radians(self.rotation_degrees)
        quarter_turn = self.rotation_degrees % 90.0
        if self.block_type != "path" and (quarter_turn < 1e-9 or 90.0 - quarter_turn < 1e-9) and abs(self.offset_x) < 1e-9 and abs(self.offset_y) < 1e-9:
            return (
                self.col <= cell.col < self.col + self.footprint_width
                and self.row <= cell.row < self.row + self.footprint_height
            )
        cosine, sine = cos(angle), sin(angle)
        center_width = self.width if self.block_type == "path" else self.footprint_width
        center_height = self.height if self.block_type == "path" else self.footprint_height
        dx = cell.col + 0.5 - (self.col + center_width / 2.0 + self.offset_x)
        dy = cell.row + 0.5 - (self.row + center_height / 2.0 + self.offset_y)
        half_width, half_height, cell_half = self.physical_width / 2.0, self.physical_height / 2.0, 0.5
        epsilon = 1e-9
        return (
            abs(dx) < cell_half + half_width * abs(cosine) + half_height * abs(sine) - epsilon
            and abs(dy) < cell_half + half_width * abs(sine) + half_height * abs(cosine) - epsilon
            and abs(dx * cosine + dy * sine)
            < half_width + cell_half * (abs(cosine) + abs(sine)) - epsilon
            and abs(-dx * sine + dy * cosine)
            < half_height + cell_half * (abs(sine) + abs(cosine)) - epsilon
        )


def _blocks_overlap(first: GridBlock, second: GridBlock) -> bool:
    """SAT entre dois retângulos orientados; não rasteriza grades potencialmente enormes."""
    if not BLOCK_TYPES[first.block_type][1] or not BLOCK_TYPES[second.block_type][1]:
        return False
    angle_a = radians(first.rotation_degrees)
    angle_b = radians(second.rotation_degrees)
    center_a = (
        first.col + first.footprint_width / 2.0 + first.offset_x,
        first.row + first.footprint_height / 2.0 + first.offset_y,
    )
    center_b = (
        second.col + second.footprint_width / 2.0 + second.offset_x,
        second.row + second.footprint_height / 2.0 + second.offset_y,
    )
    axes = (
        (cos(angle_a), sin(angle_a)),
        (-sin(angle_a), cos(angle_a)),
        (cos(angle_b), sin(angle_b)),
        (-sin(angle_b), cos(angle_b)),
    )
    half_a = (first.width / 2.0, first.height / 2.0)
    half_b = (second.width / 2.0, second.height / 2.0)
    extent_ax = half_a[0] * abs(cos(angle_a)) + half_a[1] * abs(sin(angle_a))
    extent_ay = half_a[0] * abs(sin(angle_a)) + half_a[1] * abs(cos(angle_a))
    extent_bx = half_b[0] * abs(cos(angle_b)) + half_b[1] * abs(sin(angle_b))
    extent_by = half_b[0] * abs(sin(angle_b)) + half_b[1] * abs(cos(angle_b))
    if (
        abs(center_b[0] - center_a[0]) >= extent_ax + extent_bx - 1e-9
        or abs(center_b[1] - center_a[1]) >= extent_ay + extent_by - 1e-9
    ):
        return False
    for axis in axes:
        distance = abs(
            (center_b[0] - center_a[0]) * axis[0]
            + (center_b[1] - center_a[1]) * axis[1]
        )
        radius_a = (
            half_a[0] * abs(cos(angle_a) * axis[0] + sin(angle_a) * axis[1])
            + half_a[1] * abs(-sin(angle_a) * axis[0] + cos(angle_a) * axis[1])
        )
        radius_b = (
            half_b[0] * abs(cos(angle_b) * axis[0] + sin(angle_b) * axis[1])
            + half_b[1] * abs(-sin(angle_b) * axis[0] + cos(angle_b) * axis[1])
        )
        if distance >= radius_a + radius_b - 1e-9:
            return False
    return True


def _int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise GridPhaseError(f"{label} deve ser um número inteiro.")
    return value


def _rotation(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise GridPhaseError(f"{label} deve ser um número finito.")
    if not 0 <= value < 360:
        raise GridPhaseError(f"{label} deve ficar entre 0 e menos de 360 graus.")
    return float(value)


def _cell(data: Any, label: str, cols: int, rows: int) -> GridCell:
    if not isinstance(data, dict):
        raise GridPhaseError(f"{label} é obrigatório.")
    cell = GridCell(_int(data.get("col"), f"{label}: coluna"), _int(data.get("row"), f"{label}: linha"))
    if not (0 <= cell.col < cols and 0 <= cell.row < rows):
        raise GridPhaseError(f"{label} está fora da grade {cols}×{rows}.")
    return cell


def _block(data: Any, index: int, cols: int, rows: int, known_layers: set[str]) -> GridBlock:
    label = f"Bloco {index + 1}"
    if not isinstance(data, dict):
        raise GridPhaseError(f"{label} inválido.")
    block_type = data.get("type")
    if block_type not in BLOCK_TYPES:
        raise GridPhaseError(f"{label}: tipo desconhecido {block_type!r}.")
    rotation = _rotation(data.get("rotation_degrees", 0), f"{label}: rotação")
    layer_id = data.get("layer_id", "default")
    if not isinstance(layer_id, str) or layer_id not in known_layers:
        raise GridPhaseError(f"{label}: camada inexistente ou inválida.")
    group_id = data.get("group_id")
    if group_id is not None and (
        not isinstance(group_id, str) or not group_id.strip() or len(group_id) > 64
    ):
        raise GridPhaseError(f"{label}: group_id deve ser nulo ou texto não vazio de até 64 caracteres.")
    offset_x = data.get("offset_x", 0.0)
    offset_y = data.get("offset_y", 0.0)
    for value, axis in ((offset_x, "X"), (offset_y, "Y")):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise GridPhaseError(f"{label}: deslocamento {axis} deve ser finito.")
        if not -0.5 <= value < 0.5:
            raise GridPhaseError(f"{label}: deslocamento {axis} deve ficar entre -0,5 e menos de 0,5 célula.")
    raw_properties = data.get("properties", {})
    if not isinstance(raw_properties, dict):
        raise GridPhaseError(f"{label}: properties deve ser um objeto.")
    properties = dict(raw_properties)
    allowed_properties = {
        "key": {"key_id"},
        "door": {"key_id", "is_open"},
        "teleporter": {"dangerous", "cooldown_steps", "pair_id", "target_entity_id"},
        "crate": {"auto_pickup", "maximum_impulse"},
        "moving_obstacle": {"speed", "route", "loop"},
        "trap": {"radius", "damage", "trigger", "trigger_range", "delay_seconds"},
        "damage_zone": {"radius", "damage", "trigger", "trigger_range", "delay_seconds"},
        "safe_zone": {"radius"},
        "enemy": {"radius", "behavior", "route", "target_entity_id", "guard_target_id", "speed", "detection_range", "fov_degrees", "guard_radius", "objective", "loop"},
        "path": {"thickness", "color"},
        "floor": {"color"},
    }.get(block_type, set()) | {"rules"}
    unknown = set(properties) - allowed_properties
    if unknown:
        raise GridPhaseError(f"{label}: propriedades não permitidas: {', '.join(sorted(unknown))}.")
    if "rules" in properties and not isinstance(properties["rules"], list):
        raise GridPhaseError(f"{label}: rules deve ser uma lista.")
    if block_type in {"key", "door"}:
        key_id = properties.get("key_id", "main-key" if block_type == "key" else "")
        if not isinstance(key_id, str) or (block_type == "key" and not key_id.strip()):
            raise GridPhaseError(f"{label}: key_id deve ser texto não vazio.")
        properties["key_id"] = key_id.strip()
    if block_type == "door":
        if not isinstance(properties.get("is_open", False), bool):
            raise GridPhaseError(f"{label}: is_open deve ser booleano.")
        properties.setdefault("is_open", False)
    if block_type == "teleporter":
        if not isinstance(properties.get("dangerous", False), bool):
            raise GridPhaseError(f"{label}: dangerous deve ser booleano.")
        cooldown = properties.get("cooldown_steps", 1)
        if isinstance(cooldown, bool) or not isinstance(cooldown, int) or cooldown < 0:
            raise GridPhaseError(f"{label}: cooldown_steps deve ser inteiro não negativo.")
        pair_id = properties.get("pair_id", "")
        target_entity_id = properties.get("target_entity_id", "")
        if not isinstance(pair_id, str) or (pair_id and not pair_id.strip()):
            raise GridPhaseError(f"{label}: pair_id deve ser texto não vazio quando informado.")
        if not isinstance(target_entity_id, str) or (target_entity_id and not target_entity_id.strip()):
            raise GridPhaseError(f"{label}: target_entity_id deve ser texto não vazio quando informado.")
        properties.update(dangerous=properties.get("dangerous", False), cooldown_steps=cooldown)
        if pair_id.strip():
            properties["pair_id"] = pair_id.strip()
        if target_entity_id.strip():
            properties["target_entity_id"] = target_entity_id.strip()
    if block_type == "crate":
        if not isinstance(properties.get("auto_pickup", False), bool):
            raise GridPhaseError(f"{label}: auto_pickup deve ser booleano.")
        impulse = properties.get("maximum_impulse", 5.0)
        if isinstance(impulse, bool) or not isinstance(impulse, (int, float)) or not isfinite(impulse) or impulse < 0:
            raise GridPhaseError(f"{label}: maximum_impulse deve ser número finito não negativo.")
        properties.update(auto_pickup=properties.get("auto_pickup", False), maximum_impulse=float(impulse))
    if block_type in {"floor", "path"} and "color" in properties:
        color = properties["color"]
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            raise GridPhaseError(f"{label}: color deve usar o formato hexadecimal #RRGGBB.")
        properties["color"] = color.lower()
    if block_type == "path":
        thickness = properties.get("thickness", 0.25)
        if isinstance(thickness, bool) or not isinstance(thickness, (int, float)) or not isfinite(thickness) or thickness <= 0:
            raise GridPhaseError(f"{label}: thickness deve ser positivo e finito.")
        properties["thickness"] = float(thickness)
    if block_type in {"trap", "damage_zone", "safe_zone"}:
        default_radius = 0.5 if block_type == "trap" else 0.75
        radius = properties.get("radius", max(default_radius, min(_int(data.get("w"), f"{label}: largura"), _int(data.get("h"), f"{label}: altura")) / 2.0))
        if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not isfinite(radius) or radius <= 0:
            raise GridPhaseError(f"{label}: radius deve ser positivo e finito.")
        properties["radius"] = float(radius)
        if block_type in {"trap", "damage_zone"}:
            damage = properties.get("damage", 1.0)
            trigger = properties.get("trigger", "contact")
            trigger_range = properties.get("trigger_range", 1.0)
            delay_seconds = properties.get("delay_seconds", 1.0)
            if isinstance(damage, bool) or not isinstance(damage, (int, float)) or not isfinite(damage) or damage < 0:
                raise GridPhaseError(f"{label}: damage deve ser finito e não negativo.")
            if not isinstance(trigger, str) or trigger not in {"contact", "proximity", "timed"}:
                raise GridPhaseError(f"{label}: trigger deve ser contact, proximity ou timed.")
            for key, value in (("trigger_range", trigger_range), ("delay_seconds", delay_seconds)):
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                    raise GridPhaseError(f"{label}: {key} deve ser finito e não negativo.")
            properties.update(
                damage=float(damage), trigger=trigger,
                trigger_range=float(trigger_range), delay_seconds=float(delay_seconds),
            )
    if block_type == "enemy":
        radius = properties.get("radius", 0.4)
        behavior = properties.get("behavior", "patrol")
        route = properties.get("route", [])
        speed = properties.get("speed", 1.0)
        detection_range = properties.get("detection_range", 5.0)
        fov_degrees = properties.get("fov_degrees", 360.0)
        guard_radius = properties.get("guard_radius", 2.0)
        objective = properties.get("objective", "protect")
        loop = properties.get("loop", False)
        if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not isfinite(radius) or radius <= 0:
            raise GridPhaseError(f"{label}: radius do inimigo deve ser positivo e finito.")
        if not isinstance(behavior, str) or behavior not in {"patrol", "pursue", "guard"}:
            raise GridPhaseError(f"{label}: comportamento deve ser patrol, pursue ou guard.")
        if not isinstance(route, list):
            raise GridPhaseError(f"{label}: route deve ser uma lista de pontos.")
        if behavior == "patrol" and len(route) < 2:
            raise GridPhaseError(f"{label}: patrulha precisa de pelo menos dois pontos.")
        normalized_route: list[dict[str, float]] = []
        for point_index, point in enumerate(route):
            if not isinstance(point, dict):
                raise GridPhaseError(f"{label}: ponto {point_index} da rota deve ser um objeto x/y.")
            x, y = point.get("x"), point.get("y")
            if (
                isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x)
                or isinstance(y, bool) or not isinstance(y, (int, float)) or not isfinite(y)
            ):
                raise GridPhaseError(f"{label}: ponto {point_index} da rota precisa de coordenadas x/y finitas.")
            normalized_route.append({"x": float(x), "y": float(y)})
        if behavior == "patrol" and len({(point["x"], point["y"]) for point in normalized_route}) < 2:
            raise GridPhaseError(f"{label}: patrulha precisa de dois pontos diferentes.")
        if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not isfinite(speed) or speed < 0:
            raise GridPhaseError(f"{label}: speed deve ser finita e não negativa.")
        for key, value in (("detection_range", detection_range), ("fov_degrees", fov_degrees), ("guard_radius", guard_radius)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                raise GridPhaseError(f"{label}: {key} deve ser finito e não negativo.")
        if fov_degrees > 360:
            raise GridPhaseError(f"{label}: fov_degrees não pode exceder 360.")
        if not isinstance(objective, str) or not objective.strip():
            raise GridPhaseError(f"{label}: objective deve ser um texto não vazio.")
        if not isinstance(loop, bool):
            raise GridPhaseError(f"{label}: loop deve ser booleano.")
        target_entity_id = properties.get("target_entity_id", "")
        guard_target_id = properties.get("guard_target_id", "")
        if behavior == "pursue" and (not isinstance(target_entity_id, str) or not target_entity_id.strip()):
            raise GridPhaseError(f"{label}: comportamento pursue exige target_entity_id.")
        if behavior == "guard" and (
            not isinstance(target_entity_id, str) or not target_entity_id.strip()
            or not isinstance(guard_target_id, str) or not guard_target_id.strip()
        ):
            raise GridPhaseError(f"{label}: comportamento guard exige target_entity_id e guard_target_id.")
        properties.update(
            radius=float(radius), behavior=behavior, route=normalized_route,
            speed=float(speed), detection_range=float(detection_range),
            fov_degrees=float(fov_degrees), guard_radius=float(guard_radius),
            objective=objective.strip(), loop=loop,
        )
        if behavior in {"pursue", "guard"}:
            properties["target_entity_id"] = target_entity_id.strip()
        if behavior == "guard":
            properties["guard_target_id"] = guard_target_id.strip()

    if block_type == "moving_obstacle":
        speed = properties.get("speed", 1.0)
        route = properties.get("route")
        loop = properties.get("loop", False)
        if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not isfinite(speed) or speed < 0:
            raise GridPhaseError(f"{label}: speed deve ser finita e não negativa.")
        if not isinstance(loop, bool):
            raise GridPhaseError(f"{label}: loop deve ser booleano.")
        if not isinstance(route, list) or len(route) < 2:
            raise GridPhaseError(f"{label}: a rota precisa de pelo menos dois pontos.")
        normalized_route: list[dict[str, float]] = []
        for point_index, point in enumerate(route):
            if not isinstance(point, dict):
                raise GridPhaseError(f"{label}: ponto {point_index} da rota deve ser um objeto x/y.")
            x, y = point.get("x"), point.get("y")
            if (
                isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x)
                or isinstance(y, bool) or not isinstance(y, (int, float)) or not isfinite(y)
            ):
                raise GridPhaseError(f"{label}: ponto {point_index} da rota precisa de coordenadas x/y finitas.")
            normalized_route.append({"x": float(x), "y": float(y)})
        if len({(point["x"], point["y"]) for point in normalized_route}) < 2:
            raise GridPhaseError(f"{label}: a rota precisa conter pelo menos dois pontos diferentes.")
        properties.update(speed=float(speed), route=normalized_route, loop=loop)
    block = GridBlock(
        block_type, _int(data.get("col"), f"{label}: coluna"), _int(data.get("row"), f"{label}: linha"),
        _int(data.get("w"), f"{label}: largura"), _int(data.get("h"), f"{label}: altura"),
        rotation, layer_id, float(offset_x), float(offset_y), properties, group_id,
    )
    if block.width < 1 or block.height < 1:
        raise GridPhaseError(f"{label}: largura e altura devem ser de ao menos 1 quadrado.")
    angle = radians(block.rotation_degrees)
    if block.block_type in {"trap", "damage_zone", "safe_zone", "key", "teleporter", "enemy"}:
        half_x = half_y = block.radius
    else:
        physical_width = block.physical_width
        physical_height = block.physical_height
        half_x = (physical_width * abs(cos(angle)) + physical_height * abs(sin(angle))) / 2.0
        half_y = (physical_width * abs(sin(angle)) + physical_height * abs(cos(angle))) / 2.0
    center_width = block.width if block.block_type == "path" else block.footprint_width
    center_height = block.height if block.block_type == "path" else block.footprint_height
    center_x = block.col + center_width / 2.0 + block.offset_x
    center_y = block.row + center_height / 2.0 + block.offset_y
    epsilon = 1e-9
    if (
        center_x - half_x < -epsilon or center_y - half_y < -epsilon
        or center_x + half_x > cols + epsilon or center_y + half_y > rows + epsilon
    ):
        raise GridPhaseError(f"{label} passa dos limites da grade {cols}×{rows}.")
    if block.block_type in {"moving_obstacle", "enemy"}:
        for point_index, point in enumerate(block.properties.get("route", [])):
            x, y = point["x"], point["y"]
            route_half_x = block.radius if block.block_type == "enemy" else half_x
            route_half_y = block.radius if block.block_type == "enemy" else half_y
            if (
                x < route_half_x - epsilon or y < route_half_y - epsilon
                or x > cols - route_half_x + epsilon or y > rows - route_half_y + epsilon
            ):
                raise GridPhaseError(
                    f"{label}: ponto {point_index} da rota ultrapassa os limites seguros da entidade."
                )
    return block


def slugify(name: str) -> str:
    """Identificador seguro para arquivo (``[A-Za-z0-9_-]``) a partir do nome."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60].strip("-") or "fase"


def unique_phase_id(name: str, existing: Iterable[str]) -> str:
    taken = set(existing)
    base = slugify(name)
    candidate, counter = base, 2
    while candidate in taken:
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


def path_exists(cols: int, rows: int, start: GridCell, goal: GridCell, blocks: Iterable[GridBlock]) -> bool:
    """Há caminho livre (4 vizinhos) entre A e B, considerando só blocos que bloqueiam?"""
    blocked = [bytearray(cols) for _ in range(rows)]
    for block in blocks:
        if not BLOCK_TYPES[block.block_type][1]:
            continue
        # A varredura expandida captura células vizinhas tocadas por offsets fracionários.
        for row in range(max(0, block.row - 1), min(rows, block.row + block.footprint_height + 1)):
            for col in range(max(0, block.col - 1), min(cols, block.col + block.footprint_width + 1)):
                if block.covers(GridCell(col, row)):
                    blocked[row][col] = 1
    if blocked[start.row][start.col] or blocked[goal.row][goal.col]:
        return False
    seen = [bytearray(cols) for _ in range(rows)]
    seen[start.row][start.col] = 1
    queue = deque([(start.col, start.row)])
    while queue:
        col, row = queue.popleft()
        if (col, row) == (goal.col, goal.row):
            return True
        for next_col, next_row in ((col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1)):
            if 0 <= next_col < cols and 0 <= next_row < rows and not seen[next_row][next_col] \
                    and not blocked[next_row][next_col]:
                seen[next_row][next_col] = 1
                queue.append((next_col, next_row))
    return False


def _rule_conditions(condition: Any) -> Iterator[dict[str, Any]]:
    """Condição e subcondições aninhadas (``all``), para validação."""
    if not isinstance(condition, dict):
        return
    yield condition
    if condition.get("type") == "all":
        for subcondition in condition.get("conditions") or []:
            yield from _rule_conditions(subcondition)


def _validate_key_door_links(blocks: list[GridBlock]) -> None:
    """Valida pares chave/porta (Fase E, forense módulo 04; D1/D2, 2026-12-11).

    Uma porta FECHADA com ``key_id`` precisa de exatamente uma chave com o
    mesmo id (par ambíguo ou inválido é erro de configuração, não mecânica
    de jogo); nenhum ``key_id`` pode se repetir entre chaves. Porta fechada
    sem ``key_id`` é erro: ela nasceria destrancada mas fechada e sem como
    abrir — parede permanente validada como fase OK. (Porta já aberta sem
    chave é passagem, não cadeado, e não entra nesta validação.) As regras
    da própria porta não podem citar outra chave nem mirar outra porta:
    ``has_item`` deve nomear o ``key_id`` da porta e ``open_door`` /
    ``unlock_door`` devem mirar a própria porta.
    """
    keys_by_id: dict[str, list[int]] = {}
    doors: list[tuple[int, GridBlock]] = []
    for index, block in enumerate(blocks, start=1):
        if block.block_type == "key":
            keys_by_id.setdefault(str(block.properties["key_id"]), []).append(index)
        elif block.block_type == "door":
            doors.append((index, block))
    for key_id, indices in keys_by_id.items():
        if len(indices) > 1:
            raise GridPhaseError(
                f"key_id {key_id!r} repetido entre chaves (blocos "
                + ", ".join(str(i) for i in indices)
                + "); cada chave precisa de um id único."
            )
    for index, block in doors:
        key_id = str(block.properties.get("key_id", ""))
        if not key_id:
            if block.properties.get("is_open", False):
                continue
            raise GridPhaseError(
                f"Porta block-{index:04d} sem key_id: uma porta fechada "
                "precisa declarar a chave que a abre."
            )
        if key_id not in keys_by_id:
            raise GridPhaseError(
                f"Porta block-{index:04d} exige a chave {key_id!r}, "
                "mas nenhuma chave com esse id existe na fase."
            )
        own_id = f"block-{index:04d}"
        for rule_index, rule in enumerate(block.properties.get("rules", [])):
            if not isinstance(rule, dict):
                continue
            for condition in _rule_conditions(rule.get("condition")):
                if (
                    condition.get("type") == "has_item"
                    and condition.get("item_id") != key_id
                ):
                    raise GridPhaseError(
                        f"Regra {rule_index} da porta block-{index:04d} "
                        f"cita a chave {condition.get('item_id')!r}, mas a "
                        f"porta exige {key_id!r}."
                    )
            actions = rule.get("actions")
            if not isinstance(actions, list):
                continue
            for action in actions:
                if (
                    isinstance(action, dict)
                    and action.get("type") in {"open_door", "unlock_door"}
                    and action.get("door_entity_id") != own_id
                ):
                    raise GridPhaseError(
                        f"Regra {rule_index} da porta block-{index:04d} "
                        f"mira a porta {action.get('door_entity_id')!r}."
                    )


def _key_door_pairs(blocks: list[GridBlock]) -> list[tuple[int, str, str, int, str]]:
    """Pares chave/porta validados: ``(índice da chave, id da entidade
    chave, key_id, índice da porta, id da entidade porta)``.

    Chama-se depois de ``_validate_key_door_links``: toda porta fechada
    com ``key_id`` tem exatamente uma chave correspondente. Portas já
    abertas sem chave não formam par.
    """
    keys_by_id: dict[str, tuple[int, str]] = {}
    for index, block in enumerate(blocks, start=1):
        if block.block_type == "key":
            keys_by_id[str(block.properties["key_id"])] = (index, f"block-{index:04d}")
    pairs: list[tuple[int, str, str, int, str]] = []
    for index, block in enumerate(blocks, start=1):
        if block.block_type != "door":
            continue
        key_id = str(block.properties.get("key_id", ""))
        if not key_id:
            continue
        key_index, key_entity_id = keys_by_id[key_id]
        pairs.append((key_index, key_entity_id, key_id, index, f"block-{index:04d}"))
    return pairs


def _door_key_rules(door_entity_id: str, key_id: str) -> list[dict[str, Any]]:
    """As duas regras da porta (Fase E, espelhando o 12×12): destrancar
    automático por posse da chave e abertura automática por proximidade
    (raio 1,5 cobre os 8 vizinhos da porta). O objetivo ACTIVATE conclui
    por ``is_open``. Mecanismos genéricos de cenário — nenhuma regra fixa
    por objeto no motor."""
    return [
        {
            "condition": {"type": "has_item", "item_id": key_id},
            "actions": [{"type": "unlock_door", "door_entity_id": door_entity_id}],
            "once": True,
        },
        {
            "condition": {
                "type": "all",
                "conditions": [
                    {"type": "has_item", "item_id": key_id},
                    {"type": "proximity", "target_entity_id": "$agent", "radius": 1.5},
                ],
            },
            "actions": [{"type": "open_door", "door_entity_id": door_entity_id, "proximity_radius": 1.5}],
            "once": True,
        },
    ]


def _complete_door_rules(blocks: list[GridBlock], pairs: list[tuple[int, str, str, int, str]]) -> None:
    """Completa as regras de cada porta do par (D1): sem regras, as duas
    regras padrão; com regras parciais do autor, só a que falta. As regras
    do autor são preservadas — e já foram validadas por
    ``_validate_key_door_links`` — então uma porta do editor nunca nasce
    sem como destrancar nem sem como abrir. A mutação fica no rascunho
    canônico (``metadata.grid_editor.blocks``), logo reabrir a fase no
    editor mostra as regras que vão rodar, sem duplicar no rebuild."""
    for _, _, key_id, door_index, door_entity_id in pairs:
        block = blocks[door_index - 1]
        rules = block.properties.get("rules") or []
        present = {
            action.get("type")
            for rule in rules
            if isinstance(rule, dict)
            for action in (rule.get("actions") or [])
            if isinstance(action, dict)
            and action.get("door_entity_id") == door_entity_id
        }
        standard = _door_key_rules(door_entity_id, key_id)
        completed = list(rules)
        if "unlock_door" not in present:
            completed.append(standard[0])
        if "open_door" not in present:
            completed.append(standard[1])
        if len(completed) != len(rules):
            block.properties["rules"] = completed


def _key_door_objectives(pairs: list[tuple[int, str, str, int, str]]) -> ObjectiveGraph:
    """Objetivos encadeados por par validado (D1): COLLECT da chave →
    ACTIVATE da porta → REACH de B. Sem par, só o REACH (legado)."""
    definitions: list[ObjectiveDefinition] = []
    activate_ids: list[str] = []
    for _, key_entity_id, key_id, _, door_entity_id in pairs:
        collect_id = f"collect-{key_id}"
        open_id = f"open-{door_entity_id}"
        definitions.append(ObjectiveDefinition(
            objective_id=collect_id, kind=ObjectiveKind.COLLECT,
            target_entity_id=key_entity_id,
            description=f"Coletar a chave {key_id}.",
        ))
        definitions.append(ObjectiveDefinition(
            objective_id=open_id, kind=ObjectiveKind.ACTIVATE,
            target_entity_id=door_entity_id,
            prerequisites=(collect_id,),
            description=f"Abrir a porta com a chave {key_id}.",
        ))
        activate_ids.append(open_id)
    definitions.append(ObjectiveDefinition(
        objective_id="reach-point-b", kind=ObjectiveKind.REACH, target_entity_id="goal",
        prerequisites=tuple(activate_ids),
        description="Saia do ponto A e chegue ao ponto B.",
    ))
    return ObjectiveGraph(objectives=definitions)


def validate_editor_key_door_pairs(phase: PhaseDocument) -> None:
    """Fronteira do editor por toque (D2): uma chave só existe como chave
    de porta — chave sem porta não pode ser salva pelo editor. Documentos
    montados à mão podem ter chave avulsa como coletável, desde que
    declarem o COLLECT explicitamente (o ``PhaseValidator`` exige isso);
    por isso a checagem vive aqui, no caminho do editor, e não no
    ``build_grid_phase`` (que também é o primitivo de construção dos
    testes e do exemplo 12×12)."""
    doors_by_key = {
        str(entity.properties.get("key_id", ""))
        for entity in phase.entities
        if entity.entity_type == "door"
        and str(entity.properties.get("key_id", ""))
    }
    for entity in phase.entities:
        if entity.entity_type != "key":
            continue
        key_id = str(entity.properties.get("key_id", "main-key"))
        if key_id not in doors_by_key:
            raise GridPhaseError(
                f"A chave {key_id!r} não abre nenhuma porta nesta fase: "
                "no editor, toda chave precisa de uma porta com o mesmo key_id."
            )


def build_grid_phase(params: dict[str, Any], existing_phase_ids: Iterable[str]) -> tuple[PhaseDocument, bool]:
    """Converte o rascunho da grade em ``PhaseDocument``. Devolve ``(fase, ha_caminho_entre_A_e_B)``.

    Para cada par chave/porta validado (D1), gera a cadeia de objetivos
    COLLECT → ACTIVATE → REACH e completa as duas regras da porta
    (destrancar por posse da chave, abrir por proximidade); sem par, só o
    REACH de B, como antes.
    """
    name = params.get("name")
    if not isinstance(name, str) or not name.strip():
        raise GridPhaseError("Dê um nome à fase.")
    cols = _int(params.get("cols"), "Colunas")
    rows = _int(params.get("rows"), "Linhas")
    if not (1 <= cols <= MAX_GRID_SIDE and 1 <= rows <= MAX_GRID_SIDE):
        raise GridPhaseError(f"A grade deve ter entre 1 e {MAX_GRID_SIDE} quadrados por lado.")
    start = _cell(params.get("start"), "Ponto A (partida)", cols, rows)
    goal = _cell(params.get("goal"), "Ponto B (chegada)", cols, rows)
    if start == goal:
        raise GridPhaseError("Os pontos A e B não podem ocupar o mesmo quadrado.")
    raw_layers = params.get("layers")
    if raw_layers is None:
        layers = [PhaseLayer("default", "Principal", order=0)]
    else:
        if not isinstance(raw_layers, list) or not raw_layers:
            raise GridPhaseError("layers deve ser uma lista não vazia.")
        layers = []
        for index, item in enumerate(raw_layers):
            if not isinstance(item, dict):
                raise GridPhaseError(f"Camada {index + 1} inválida.")
            layer_id, layer_name = item.get("layer_id"), item.get("name")
            order = item.get("order", index)
            visible, locked = item.get("visible", True), item.get("locked", False)
            if not isinstance(layer_id, str) or not layer_id.strip():
                raise GridPhaseError(f"Camada {index + 1}: layer_id inválido.")
            if not isinstance(layer_name, str) or not layer_name.strip():
                raise GridPhaseError(f"Camada {index + 1}: nome inválido.")
            if isinstance(order, bool) or not isinstance(order, int):
                raise GridPhaseError(f"Camada {index + 1}: order deve ser inteiro.")
            if not isinstance(visible, bool) or not isinstance(locked, bool):
                raise GridPhaseError(f"Camada {index + 1}: visible e locked devem ser booleanos.")
            layers.append(PhaseLayer(layer_id, layer_name, order, visible, locked))
        if len({layer.layer_id for layer in layers}) != len(layers):
            raise GridPhaseError("Existem IDs de camada duplicados.")
    known_layers = {layer.layer_id for layer in layers}
    if "default" not in known_layers:
        layers.append(PhaseLayer("default", "Principal", order=len(layers)))
        known_layers.add("default")

    active_layer_id = params.get("active_layer_id", "default")
    if not isinstance(active_layer_id, str) or active_layer_id not in known_layers:
        raise GridPhaseError("A camada ativa não existe nesta fase.")

    raw_blocks = params.get("blocks", [])
    if not isinstance(raw_blocks, list):
        raise GridPhaseError("blocks deve ser uma lista.")
    if len(raw_blocks) > MAX_BLOCKS:
        raise GridPhaseError(f"Máximo de {MAX_BLOCKS} blocos por fase.")
    blocks = [_block(item, index, cols, rows, known_layers) for index, item in enumerate(raw_blocks)]
    teleporter_entries = [(index + 1, block) for index, block in enumerate(blocks) if block.block_type == "teleporter"]
    teleporter_targets: dict[int, int] = {}
    teleporter_id_to_index = {f"block-{entity_index:04d}": entity_index for entity_index, _ in teleporter_entries}
    explicit_targets: dict[int, int] = {}
    for entity_index, block in teleporter_entries:
        target_id = block.properties.get("target_entity_id", "")
        if target_id:
            target_index = teleporter_id_to_index.get(target_id)
            if target_index is None or target_index == entity_index:
                raise GridPhaseError(f"Teletransportador block-{entity_index:04d} aponta para um destino inexistente ou para si mesmo.")
            explicit_targets[entity_index] = target_index
    for entity_index, target_index in explicit_targets.items():
        target_block = blocks[target_index - 1]
        if target_block.properties.get("target_entity_id") != f"block-{entity_index:04d}":
            raise GridPhaseError("Vínculos diretos de teletransportadores devem ser recíprocos.")
        teleporter_targets[entity_index] = target_index
    remaining = [(entity_index, block) for entity_index, block in teleporter_entries if entity_index not in explicit_targets]
    groups: dict[str, list[int]] = {}
    unpaired: list[int] = []
    for entity_index, block in remaining:
        pair_id = block.properties.get("pair_id", "")
        if pair_id:
            groups.setdefault(pair_id, []).append(entity_index)
        else:
            unpaired.append(entity_index)
    if groups and unpaired:
        raise GridPhaseError("todos os teletransportadores devem usar IDs de par ou nenhum deles; não misture grupos identificados e entradas sem par.")
    invalid = [pair_id for pair_id, indices in groups.items() if len(indices) != 2]
    if invalid:
        raise GridPhaseError("Cada ID de par deve identificar exatamente dois teletransportadores: " + ", ".join(sorted(invalid)) + ".")
    for indices in groups.values():
        teleporter_targets[indices[0]] = indices[1]
        teleporter_targets[indices[1]] = indices[0]
    if len(unpaired) % 2:
        raise GridPhaseError("Teletransportadores restantes devem ser colocados em pares; cada entrada precisa de um destino.")
    for offset in range(0, len(unpaired), 2):
        first, second = unpaired[offset], unpaired[offset + 1]
        teleporter_targets[first] = second
        teleporter_targets[second] = first
    for index, block in enumerate(blocks):
        if BLOCK_TYPES[block.block_type][1] and (block.covers(start) or block.covers(goal)):
            raise GridPhaseError(f"Bloco {index + 1} cobre o ponto A ou o ponto B.")
        if BLOCK_TYPES[block.block_type][1]:
            for other_index, other in enumerate(blocks[:index]):
                if _blocks_overlap(block, other):
                    raise GridPhaseError(f"Blocos {other_index + 1} e {index + 1} se sobrepõem.")
    _validate_key_door_links(blocks)
    # D1: para cada par validado, a cadeia COLLECT → ACTIVATE → REACH e as
    # duas regras da porta são geradas (ou completadas) aqui — a fase do
    # editor nasce vencível, sem montar nada à mão.
    pairs = _key_door_pairs(blocks)
    _complete_door_rules(blocks, pairs)

    requested_id = params.get("phase_id")
    phase_id = requested_id if isinstance(requested_id, str) and requested_id else unique_phase_id(
        name, existing_phase_ids
    )

    def center(col: float, row: float) -> Vector2:
        return Vector2(col, rows - row)

    entities = [
        PhaseEntity("start", "start", Transform2D(position=center(start.col + 0.5, start.row + 0.5)),
                    properties={"radius": 0.3, "color": "#4389c5"}),
        PhaseEntity("goal", "goal", Transform2D(position=center(goal.col + 0.5, goal.row + 0.5)),
                    properties={"radius": 0.45, "color": "#48a878"}),
    ]
    for index, block in enumerate(blocks, start=1):
        position = center(
            block.col + block.footprint_width / 2 + block.offset_x,
            block.row + block.footprint_height / 2 + block.offset_y,
        )
        color = block.properties.get("color", BLOCK_TYPES[block.block_type][0])
        if block.block_type in {"trap", "damage_zone"}:
            properties: dict[str, Any] = {
                "radius": block.radius,
                "damage": 1.0, "color": color,
                "trigger": "contact", "trigger_range": 1.0, "delay_seconds": 1.0,
                **block.properties,
            }
        elif block.block_type in {"safe_zone", "key", "teleporter"}:
            defaults = {"key_id": "main-key"} if block.block_type == "key" else (
                {"dangerous": False, "cooldown_steps": 1} if block.block_type == "teleporter" else {}
            )
            runtime_overrides = {key: value for key, value in block.properties.items() if key != "pair_id"}
            properties = {"radius": block.radius, "color": color, **defaults, **runtime_overrides}
        elif block.block_type == "door":
            properties = {
                "shape": "rect", "width": float(block.width), "height": float(block.height),
                "color": color, "is_open": False, **block.properties,
            }
        elif block.block_type == "crate":
            properties = {
                "shape": "rect", "width": float(block.width), "height": float(block.height),
                "color": color, "auto_pickup": False, "maximum_impulse": 5.0, **block.properties,
            }
        elif block.block_type == "moving_obstacle":
            properties = {
                "shape": "rect", "width": float(block.width), "height": float(block.height),
                "color": color, "speed": 1.0, "loop": False, **block.properties,
            }
        elif block.block_type == "enemy":
            properties = {
                "radius": block.radius, "color": color, "behavior": "patrol",
                "route": [], "speed": 1.0, "detection_range": 5.0,
                "fov_degrees": 360.0, "guard_radius": 2.0,
                "objective": "protect", "loop": False, **block.properties,
            }
        elif block.block_type == "path":
            properties = {
                "shape": "rect", "width": block.physical_width, "height": block.physical_height, "color": color,
            }
        else:
            properties = {
                "shape": "rect", "width": float(block.width), "height": float(block.height), "color": color,
            }
        if block.properties.get("rules"):
            properties["rules"] = block.properties["rules"]
        if block.block_type == "teleporter":
            properties["target_entity_id"] = block.properties.get("target_entity_id") or f"block-{teleporter_targets[index]:04d}"
        entities.append(PhaseEntity(
            f"block-{index:04d}", block.block_type,
            Transform2D(position=position, rotation_radians=radians(block.rotation_degrees)),
            layer_id=block.layer_id, properties=properties, group_id=block.group_id,
        ))

    objectives = _key_door_objectives(pairs)
    phase = PhaseDocument(
        phase_id=phase_id, name=name.strip(), width_cells=cols, height_cells=rows,
        cell_width=1.0, cell_height=1.0,
        layers=layers, entities=entities, objectives=objectives,
        metadata={
            "origin": "grid-editor",
            "grid": {"cols": cols, "rows": rows},
            # Mantém o rascunho canônico para permitir reabrir e editar sem reconstruir
            # offsets, dimensões de zonas de dano ou detalhes que não cabem em PhaseEntity.
            "grid_editor": {
                "name": name.strip(),
                "cols": cols,
                "active_layer_id": active_layer_id,
                "rows": rows,
                "start": {"col": start.col, "row": start.row},
                "goal": {"col": goal.col, "row": goal.row},
                "layers": [
                    {
                        "layer_id": layer.layer_id, "name": layer.name, "order": layer.order,
                        "visible": layer.visible, "locked": layer.locked,
                    }
                    for layer in layers
                ],
                "blocks": [
                    {
                        "type": block.block_type, "col": block.col, "row": block.row,
                        "w": block.width, "h": block.height,
                        "rotation_degrees": block.rotation_degrees, "layer_id": block.layer_id,
                        "offset_x": block.offset_x, "offset_y": block.offset_y,
                        **({"group_id": block.group_id} if block.group_id is not None else {}),
                        **({"properties": dict(block.properties)} if block.properties else {}),
                    }
                    for block in blocks
                ],
            },
        },
    )
    return phase, path_exists(cols, rows, start, goal, blocks)
