"""Integração entre intenção declarada e avaliação contextual do episódio."""

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def test_declared_exploration_of_unknown_cell_is_purposeful_during_active_mission():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        individual_id="declared-exploration-integration",
    )
    episode.penalty_regime = "contextual"
    episode.contextual_planning_enabled = True

    # A intenção é declarada antes da ação, como a saída plan_mode do cérebro faz.
    episode._declare_plan("explore", (1.0, 0.0))
    assert episode.objectives.phase_state == "running"

    assert episode.step((1.0, 0.0)) is True

    planning = episode.planning_summary
    assert planning is not None
    assert planning["penalties"] == 0
    assert planning["assessments_by_reason"].get("exploring_unknown_target", 0) == 1
    assert not [event for event in episode.score_tracker.events if event.delta < 0]
