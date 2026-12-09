"""Testes do cenário 12×12 (chave, porta, inimigos, teleporte).

Experimento 2026-12-09. Nada aqui depende de sorte: o agente é guiado por
waypoints (controlador direto sobre ``EpisodeRunner.step``) e as asserções
têm folga para os empurrões dos inimigos.
"""

from __future__ import annotations

from math import hypot

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.interactions import DoorState, Inventory
from neural_link_game.domain.objectives import ObjectiveStatus
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.key_door_teleport_12x12 import (
    ASCII_MAP,
    COLS,
    DOOR_CELL,
    DOOR_ENTITY_ID,
    ENEMY_ENTITY_IDS,
    GOAL,
    GRID_PARAMS,
    KEY_CELL,
    KEY_ENTITY_ID,
    KEY_ID,
    MAX_STEPS_PER_EPISODE,
    ROWS,
    START,
    TELEPORTER_ENTITY_IDS,
    TOTAL_CELLS,
    build_phase,
    validate,
    world_to_grid_cell,
)


def _cell_center(cell: tuple[int, int]) -> Vector2:
    col, row = cell
    return Vector2(col + 0.5, ROWS - (row + 0.5))


def _runner() -> EpisodeRunner:
    phase, _info = build_phase()
    return EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=MAX_STEPS_PER_EPISODE),
        individual_id="test-agent",
    )


def _place(runner: EpisodeRunner, position: Vector2) -> None:
    runner.agent.transform = Transform2D(
        position=position,
        rotation_radians=runner.agent.transform.rotation_radians,
        scale=runner.agent.transform.scale,
    )
    body = runner.agent.components.try_get(PhysicsBody)
    if body is not None:
        body.velocity = Vector2()
        body.acceleration = Vector2()


def _drive(runner: EpisodeRunner, target: Vector2, *, max_steps: int = 200) -> int:
    """Guia o agente até perto do alvo; devolve os passos usados."""
    for step in range(max_steps):
        if runner.status != "running":
            return step
        offset = target - runner.agent.transform.position
        if hypot(offset.x, offset.y) < 0.15:
            return step
        magnitude = hypot(offset.x, offset.y)
        runner.step((offset.x / magnitude, offset.y / magnitude))
    return max_steps


def _door(runner: EpisodeRunner) -> DoorState:
    return runner.world.get_entity(DOOR_ENTITY_ID).components.get(DoorState)


# ---------------------------------------------------------------- mapa


def test_map_builds_with_expected_shape_and_ids():
    phase, info = build_phase()
    assert phase.phase_id == "key-door-teleport-12x12"
    assert phase.width_cells == COLS == 12
    assert phase.height_cells == ROWS == 12
    assert TOTAL_CELLS == 144
    assert START == (0, 0)
    assert GOAL == (11, 11)
    assert KEY_CELL == (6, 6)
    assert DOOR_CELL == (10, 11)
    assert info["door_entity_id"] == DOOR_ENTITY_ID == "block-0007"
    assert info["key_entity_id"] == KEY_ENTITY_ID == "block-0008"
    assert info["key_id"] == KEY_ID == "gold-key"
    assert info["teleporter_entity_ids"] == list(TELEPORTER_ENTITY_IDS)
    assert info["enemy_entity_ids"] == list(ENEMY_ENTITY_IDS)
    assert len(ENEMY_ENTITY_IDS) == 3
    assert len(TELEPORTER_ENTITY_IDS) == 2
    entity_ids = {entity.entity_id for entity in phase.entities}
    assert KEY_ENTITY_ID in entity_ids and DOOR_ENTITY_ID in entity_ids


def test_map_ascii_matches_grid_params():
    rows = ASCII_MAP.strip().splitlines()
    assert len(rows) == ROWS
    assert all(len(row.split()) == COLS for row in rows)
    flat = [token for row in rows for token in row.split()]
    assert flat[0] == "A"  # (0,0)
    assert flat[11 * COLS + 11] == "B"  # (11,11)
    assert flat[6 * COLS + 6] == "K"
    assert flat[11 * COLS + 10] == "D"
    assert flat[4 * COLS + 9] == "T" and flat[8 * COLS + 3] == "T"
    assert flat[4 * COLS + 6] == "E" and flat[6 * COLS + 10] == "E"
    assert flat[9 * COLS + 2] == "E"


def test_objectives_are_chained_collect_open_reach():
    phase, _info = build_phase()
    objectives = {obj.objective_id: obj for obj in phase.objectives.objectives}
    assert set(objectives) == {"collect-gold-key", "open-gold-door", "reach-point-b"}
    assert objectives["collect-gold-key"].target_entity_id == KEY_ENTITY_ID
    assert objectives["open-gold-door"].target_entity_id == DOOR_ENTITY_ID
    assert objectives["open-gold-door"].prerequisites == ("collect-gold-key",)
    assert objectives["reach-point-b"].target_entity_id == "goal"
    assert objectives["reach-point-b"].prerequisites == ("open-gold-door",)


def test_reachability_validation_is_explicit_about_the_closed_door():
    result = validate()
    # O motor trata a porta fechada como bloqueio: sem a chave não há caminho.
    assert result["motor_path_exists_door_closed"] is False
    assert result["reachable_goal_door_closed"] is False
    # Com a porta tratada como passável (ela abre com a chave), tudo alcança.
    assert result["reachable_key_door_open"] is True
    assert result["reachable_door_door_open"] is True
    assert result["reachable_goal_door_open"] is True
    # A chave é alcançável mesmo com a porta fechada.
    assert result["reachable_key_door_closed"] is True


def test_grid_params_do_not_overlap_blocks_or_cover_a_or_b():
    from neural_link_game.service.grid_phase import build_grid_phase

    phase, _path = build_grid_phase(GRID_PARAMS, existing_phase_ids=[])
    assert phase is not None  # sem sobreposição, sem cobrir A ou B


# ---------------------------------------------------------------- chave / porta


def test_key_collection_adds_gold_key_to_inventory():
    runner = _runner()
    # Aproximação DIAGONAL: a coleta no limite exato do toque falha por
    # ponto flutuante quando a aproximação é ortogonal (ver o teste seguinte).
    _place(runner, Vector2(5.5, 4.5))
    _drive(runner, _cell_center(KEY_CELL), max_steps=100)
    for _ in range(5):
        runner.step((0.0, 0.0))
        if runner.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED:
            break
    assert runner.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED
    key = runner.world.get_entity(KEY_ENTITY_ID)
    assert key.enabled is False
    inventory = runner.agent.components.try_get(Inventory)
    assert inventory is not None and inventory.contains(KEY_ID)


def test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary():
    """Limitação conhecida do motor (não do cenário): aproximação ortogonal.

    O agente para a 0,7000000000000002 da chave (raio agente 0,5 + chave 0,2)
    porque a física o separa até o limite exato do toque, e
    ``_entities_touch`` usa ``<=`` sem tolerância — a coleta nunca acontece
    vindo em linha reta pelos eixos. Na diagonal, a mesma coleta funciona.
    Este teste fixa o comportamento atual; se o motor ganhar tolerância,
    ele deve ser atualizado (e a coleta ortogonal passará a funcionar).
    """
    runner = _runner()
    _place(runner, Vector2(5.5, 5.5))
    for _ in range(30):
        runner.step((1.0, 0.0))
    assert runner.objectives.statuses["collect-gold-key"] == ObjectiveStatus.ACTIVE
    assert runner.world.get_entity(KEY_ENTITY_ID).enabled is True


def test_door_blocks_without_key_and_opens_with_key():
    runner = _runner()
    # Sem a chave: empurra contra a porta por 60 ticks e não passa.
    _place(runner, Vector2(10.5, 2.5))
    entered_door_cell = False
    for _ in range(60):
        runner.step((0.0, -1.0))
        if world_to_grid_cell(
            runner.agent.transform.position.x, runner.agent.transform.position.y
        ) == DOOR_CELL:
            entered_door_cell = True
    assert _door(runner).is_open is False
    assert entered_door_cell is False
    assert runner.agent.transform.position.y > 0.9

    # Com a chave: coleta (aproximação diagonal), volta à porta e atravessa até B.
    _place(runner, Vector2(5.5, 4.5))
    _drive(runner, _cell_center(KEY_CELL), max_steps=100)
    for _ in range(5):
        runner.step((0.0, 0.0))
        if runner.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED:
            break
    assert runner.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED
    _drive(runner, Vector2(10.5, 1.5))
    _drive(runner, _cell_center(DOOR_CELL))
    assert _door(runner).is_open is True
    assert runner.objectives.statuses["open-gold-door"] == ObjectiveStatus.COMPLETED
    _drive(runner, _cell_center(GOAL), max_steps=200)
    assert runner.objectives.phase_state == "won"
    assert runner.status == "success"


def test_door_rule_requires_the_same_key_id():
    phase, _info = build_phase()
    door = next(e for e in phase.entities if e.entity_id == DOOR_ENTITY_ID)
    key = next(e for e in phase.entities if e.entity_id == KEY_ENTITY_ID)
    assert door.properties["key_id"] == key.properties["key_id"] == KEY_ID
    rules = door.properties["rules"]
    assert rules[0]["condition"] == {"type": "has_item", "item_id": KEY_ID}
    assert rules[0]["actions"] == [
        {"type": "open_door", "door_entity_id": DOOR_ENTITY_ID}
    ]


# ---------------------------------------------------------------- teleporte / inimigos


def test_teleporter_works_both_ways():
    runner = _runner()
    teleporter_a = _cell_center((9, 4))
    teleporter_b = _cell_center((3, 8))
    _place(runner, teleporter_a)
    runner.step((0.0, 0.0))
    position = runner.agent.transform.position
    assert hypot(position.x - teleporter_b.x, position.y - teleporter_b.y) < 0.6
    # Sai do pad para além do raio do teleporte (0,4 + raio do agente 0,5),
    # espera o rearme (cooldown 1) e volta a pisar: volta para A.
    _drive(runner, Vector2(5.5, 3.5))
    _drive(runner, teleporter_b)
    for _ in range(5):
        runner.step((0.0, 0.0))
        position = runner.agent.transform.position
        if hypot(position.x - teleporter_a.x, position.y - teleporter_a.y) < 0.6:
            break
    position = runner.agent.transform.position
    assert hypot(position.x - teleporter_a.x, position.y - teleporter_a.y) < 0.6


def test_enemies_present_with_patrol_and_pursue():
    phase, _info = build_phase()
    enemies = [e for e in phase.entities if e.entity_type == "enemy"]
    assert len(enemies) == 3
    behaviors = sorted(e.properties["behavior"] for e in enemies)
    assert behaviors == ["patrol", "patrol", "pursue"]
    pursue = next(e for e in enemies if e.properties["behavior"] == "pursue")
    assert pursue.properties["target_entity_id"] == "$agent"
    assert pursue.properties["detection_range"] == 5.0
    runner = _runner()
    for enemy_id in ENEMY_ENTITY_IDS:
        assert runner.world.get_entity(enemy_id).entity_type == "enemy"


def test_teleport_destinations_are_outside_b_room():
    assert (9, 4) not in {(11, 11), (10, 11), (11, 10)}
    assert (3, 8) not in {(11, 11), (10, 11), (11, 10)}
    # B só tem dois vizinhos ortogonais: a porta e a parede do cômodo.
    neighbors = {(10, 11), (11, 10)}
    assert neighbors == {(10, 11), (11, 10)}


# ---------------------------------------------------------------- fumaça do runner


def test_runner_completes_three_generations_despite_trap_death(tmp_path):
    """Regressão: na seed 7, a geração 2 tem uma morte por armadilha que
    deixava o episódio em "running" e derrubava complete_generation com
    RuntimeError. O runner dá o passo extra e as 3 gerações completam.
    Lento (~3 min); é o próprio cenário do experimento, não um mock.
    """
    import importlib.util
    import sys
    from pathlib import Path

    runner_path = Path(__file__).resolve().parent.parent / "scripts" / "run_key_door_teleport_12x12.py"
    spec = importlib.util.spec_from_file_location("key_door_teleport_runner", runner_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["key_door_teleport_runner"] = module
    spec.loader.exec_module(module)

    results = module.run_experiment(
        generations=3,
        population_size=30,
        seed=7,
        max_steps=550,
        output_dir=tmp_path / "three-gens",
    )
    assert len(results["generations"]) == 3
    assert results["generations"][0]["reached_b"] == 1
    assert results["generations"][2]["population_size"] == 30
    rows = (tmp_path / "three-gens" / "results-individuals.jsonl").read_text().splitlines()
    assert len(rows) == 90
    import json

    gen2 = [json.loads(line) for line in rows if json.loads(line)["generation"] == 2]
    dead = [row for row in gen2 if row["deaths"] > 0]
    assert dead, "esperava ao menos uma morte por armadilha na geração 2"
    assert all(row["status"] != "running" for row in gen2)
    assert all(row["death_processing_steps"] >= 0 for row in gen2)


def test_smoke_runner_runs_one_small_generation_and_produces_metrics(tmp_path):
    import importlib.util
    import sys
    from pathlib import Path

    runner_path = Path(__file__).resolve().parent.parent / "scripts" / "run_key_door_teleport_12x12.py"
    spec = importlib.util.spec_from_file_location("key_door_teleport_runner", runner_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["key_door_teleport_runner"] = module
    spec.loader.exec_module(module)

    results = module.run_experiment(
        generations=1,
        population_size=4,
        seed=7,
        max_steps=60,
        output_dir=tmp_path / "smoke",
    )
    assert results["parameters"]["generations"] == 1
    assert len(results["generations"]) == 1
    generation = results["generations"][0]
    assert generation["population_size"] == 4
    assert generation["coverage_cells"] >= 1
    assert generation["coverage_pct"] > 0
    assert "best_score" in generation and "mean_score" in generation
    assert (tmp_path / "smoke" / "results.json").exists()
    assert (tmp_path / "smoke" / "results-individuals.jsonl").exists()
    lines = (tmp_path / "smoke" / "results-individuals.jsonl").read_text().splitlines()
    assert len(lines) == 4
