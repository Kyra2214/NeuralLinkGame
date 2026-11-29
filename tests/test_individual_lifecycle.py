"""Testes da política de vida individual do experimento A-B."""

import pytest

from neural_link_game.evolution.lifecycle import (
    IndividualLifePolicy,
    LifeEndReason,
)


def test_default_life_limits_match_experiment_rules():
    policy = IndividualLifePolicy()
    assert policy.max_steps == 1_000
    assert policy.minimum_score == -30


@pytest.mark.parametrize(
    ("steps", "score", "expected"),
    [
        (999, 0, None),
        (1_000, 0, LifeEndReason.STEP_LIMIT),
        (1, -29, None),
        (1, -30, LifeEndReason.SCORE_FLOOR),
        (1, -31, LifeEndReason.SCORE_FLOOR),
        (1_000, -30, LifeEndReason.SCORE_FLOOR),
    ],
)
def test_life_ends_when_either_independent_limit_is_reached(steps, score, expected):
    assert IndividualLifePolicy().termination_reason(
        life_steps=steps,
        life_score=score,
    ) == expected


def test_goal_reached_wins_over_simultaneous_death_condition():
    assert IndividualLifePolicy().termination_reason(
        life_steps=1_000,
        life_score=-30,
        goal_reached=True,
    ) == LifeEndReason.GOAL_REACHED


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"life_steps": -1, "life_score": 0}, ValueError),
        ({"life_steps": True, "life_score": 0}, ValueError),
        ({"life_steps": 0, "life_score": False}, ValueError),
        ({"life_steps": 0, "life_score": 0, "goal_reached": 1}, TypeError),
    ],
)
def test_invalid_life_state_is_rejected(kwargs, error):
    with pytest.raises(error):
        IndividualLifePolicy().termination_reason(**kwargs)


def test_policy_rejects_invalid_limits():
    with pytest.raises(ValueError):
        IndividualLifePolicy(max_steps=0)
    with pytest.raises(ValueError):
        IndividualLifePolicy(minimum_score=True)
