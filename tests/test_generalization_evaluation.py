"""Agregação de generalização preserva repetições e seeds por fase."""

from types import SimpleNamespace

import pytest

from neural_link_game.evolution.evaluation import PopulationEvaluator


def _run(phase_id: str, status: str, score: int):
    return SimpleNamespace(phase_id=phase_id, status=status, score=score)


def test_generalization_aggregates_all_repeated_runs_per_phase():
    reports = PopulationEvaluator().evaluate_generalization({
        "agent-1": (
            _run("phase-a", "success", 12),
            _run("phase-a", "timeout", 2),
            _run("phase-b", "success", 8),
        )
    })

    report = reports[0]
    assert report.phase_count == 2
    assert report.run_count == 3
    assert report.completed_phases == 1
    assert report.success_rate == pytest.approx(2 / 3)
    assert report.mean_score == pytest.approx(22 / 3)
    assert report.scores_by_phase == {"phase-a": 7.0, "phase-b": 8.0}
    assert report.runs_by_phase == {"phase-a": 2, "phase-b": 1}
    assert report.successes_by_phase == {"phase-a": 1, "phase-b": 1}


def test_generalization_ignores_members_without_runs():
    assert PopulationEvaluator().evaluate_generalization({"agent-1": ()}) == ()


def test_generalization_rejects_missing_phase_identity():
    with pytest.raises(ValueError, match="phase_id"):
        PopulationEvaluator().evaluate_generalization({
            "agent-1": (_run("", "success", 1),)
        })
