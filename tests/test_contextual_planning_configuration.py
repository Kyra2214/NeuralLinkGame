"""Contrato de configuração do planejamento contextual por episódio."""

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def test_contextual_planning_is_opt_in_and_disabled_by_default():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        individual_id="contextual-planning-default",
    )

    assert episode.contextual_planning_enabled is False
    assert episode.planning_summary is None
