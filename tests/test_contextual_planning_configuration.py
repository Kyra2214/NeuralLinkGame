"""Contrato de configuração do planejamento contextual por episódio."""

import pytest

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import _life_configuration_metadata


def _episode(*, penalty_regime: str, contextual_planning: bool) -> EpisodeRunner:
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        individual_id=f"matrix-{penalty_regime}-{contextual_planning}",
    )
    episode.penalty_regime = penalty_regime
    episode.contextual_planning_enabled = contextual_planning
    return episode


def test_contextual_planning_is_opt_in_and_disabled_by_default():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        individual_id="contextual-planning-default",
    )

    assert episode.contextual_planning_enabled is False
    assert episode.penalty_regime == "legacy"
    assert episode.planning_summary is None


@pytest.mark.parametrize(
    ("penalty_regime", "contextual_planning", "expected_penalties"),
    [
        ("legacy", False, {"inactivity.penalty": -50}),
        ("legacy", True, {"inactivity.penalty": -50, "aimless_repetition": -1}),
        ("contextual", False, {"inactivity.penalty": -50}),
        ("contextual", True, {"inactivity.penalty": -50, "aimless_repetition": -1}),
    ],
)
def test_penalty_and_planning_controls_are_independent(
    penalty_regime, contextual_planning, expected_penalties
):
    episode = _episode(
        penalty_regime=penalty_regime,
        contextual_planning=contextual_planning,
    )

    # Inatividade segue as regras oficiais em ambos os regimes; D8/D9 avalia
    # separadamente a repetição contextual quando habilitado.
    for _ in range(10):
        episode.step((0.0, 0.0))

    actual = {}
    for event in episode.score_tracker.events:
        if event.delta < 0:
            actual[event.kind] = actual.get(event.kind, 0) + event.delta

    assert actual == expected_penalties
    assert (episode.planning_summary is not None) is contextual_planning


def test_contextual_regime_does_not_disable_contextual_planning():
    episode = _episode(penalty_regime="contextual", contextual_planning=True)

    for _ in range(10):
        episode.step((0.0, 0.0))

    assert episode.penalty_regime == "contextual"
    assert episode.planning_summary["penalties"] == 1
    assert episode.score_tracker.score == -51


def test_each_life_record_exposes_effective_penalty_and_planning_modes():
    episode = _episode(penalty_regime="contextual", contextual_planning=True)

    assert _life_configuration_metadata(episode) == {
        "penalty_regime": "contextual",
        "contextual_planning_enabled": True,
        "collective_publish_decision_enabled": False,
    }
