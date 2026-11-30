"""Indicadores de aprendizado entre gerações: cálculo sobre documentos de geração e pela fachada."""
import json

from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.lab.learning_analysis import (
    analyze_generations, goal_position, learning_trend, life_indicators,
)
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService

GOAL = (10.0, 0.0)


def _life(member_id, path, *, score=0, status="timeout", reason="step_limit", parents=(),
          diagnostics=None, communication=None):
    return {
        "member_id": member_id, "parent_ids": list(parents), "status": status, "reason": reason,
        "score": score, "metrics": {"steps": len(path)},
        "trajectory": [{"x": x, "y": y} for x, y in path],
        "new_discoveries": 1, "known_discoveries": 0,
        "diagnostics": diagnostics, "collective_communication": communication,
    }


def _generation(number, lives):
    return {"generation": number, "individuals": lives}


def test_cells_repeats_efficiency_and_progress_of_one_life():
    # entra em 4 células (0,0) (1,0) (0,0) (1,0): 2 distintas, 4 entradas, 2 repetidas
    life = life_indicators(
        _life("a", [(0.5, 0.5), (1.5, 0.5), (0.5, 0.5), (1.5, 0.5)]), GOAL
    )
    assert (life.distinct_cells, life.cell_entries, life.repeated_entries) == (2, 4, 2)
    assert life.repeat_rate == 0.5 and life.exploration_efficiency == 0.5
    assert life.progress is not None and 0.0 < life.progress < 0.2


def test_end_reasons_and_losses_come_from_the_stored_diagnostics():
    floor_life = life_indicators(_life(
        "b", [(0.5, 0.5)], status="failure", reason="score_floor",
        diagnostics={"penalties_by_kind": {"progress.wrong": {"count": 3, "total": -3},
                                           "exploration.pressure": {"count": 1, "total": -10}},
                     "known_cells_by_origin": {"memory": 4, "chat": 2, "own": 1}},
        communication={"messages_received": 5, "actions_reused": 0},
    ))
    assert floor_life.ended_by == "score_floor" and floor_life.loss_total == -13
    assert (floor_life.inherited_cells, floor_life.chat_cells, floor_life.messages_received) == (4, 2, 5)
    goal_life = life_indicators(_life("c", [(0.5, 0.5)], status="success", reason="objectives_completed"))
    assert goal_life.ended_by == "goal" and goal_life.loss_total is None


def test_generations_without_enough_history_are_inconclusive_not_improving():
    assert learning_trend([])["verdict"] == "insufficient_data"
    documents = [_generation(g, [_life("m", [(0.5, 0.5), (1.5, 0.5)])]) for g in range(2)]
    assert analyze_generations(documents, GOAL)["trend"]["verdict"] == "insufficient_data"


def test_improving_population_is_recognised_and_flat_one_is_not():
    def walk(length):
        return [(i + 0.5, 0.5) for i in range(length)]
    improving = [
        _generation(g, [_life(f"g{g}", walk(2 + 2 * g), score=2 * g, parents=(f"g{g-1}",) if g else ())])
        for g in range(6)
    ]
    result = analyze_generations(improving, GOAL)
    assert result["trend"]["verdict"] == "improving"
    assert result["trend"]["metrics"]["mean_distinct_cells"]["direction"] == "improved"
    flat = [_generation(g, [_life(f"g{g}", walk(4), score=1)]) for g in range(6)]
    assert analyze_generations(flat, GOAL)["trend"]["verdict"] == "inconclusive"


def test_offspring_are_compared_with_their_parents_and_dead_channels_are_reported():
    first = _generation(0, [_life("p", [(0.5, 0.5), (1.5, 0.5)], score=-5)])
    second = _generation(1, [_life("c", [(0.5, 0.5), (1.5, 0.5), (2.5, 0.5)], score=3, parents=("p",))])
    result = analyze_generations([first, second], GOAL)
    comparison = result["offspring_vs_parents"][0]
    assert comparison["children_compared"] == 1 and comparison["mean_score_delta"] == 8
    assert comparison["share_scoring_above_parents"] == 1.0
    assert result["knowledge_channels"]["active"] is False  # só pesos herdados, nada de memória/chat


def test_goal_position_is_read_from_the_reach_objective():
    goal = goal_position(create_simple_route_phase())
    assert goal is not None and len(goal) == 2


def test_service_exposes_learning_after_two_generations(tmp_path):
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    created = service.handle("experiments.create", {
        "experiment_id": "aprende", "phase_id": create_simple_route_phase().phase_id,
        "population_size": 3, "seed": 2, "max_steps_per_episode": 20,
    })
    assert created["ok"], created
    for _ in range(2):
        assert service.handle("experiments.run_generation", {"experiment_id": "aprende"})["ok"]
    reply = service.handle("experiments.learning", {"experiment_id": "aprende"})
    assert reply["ok"], reply
    json.dumps(reply)
    result = reply["result"]
    assert [item["generation"] for item in result["generations"]] == [0, 1]
    assert result["goal_known"] is True
    assert result["trend"]["verdict"] == "insufficient_data"
    assert isinstance(result["offspring_vs_parents"], list)
