"""Testes do feedback de progresso e da consulta entre vidas."""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.decision import EpisodicReplayPolicy


def test_episode_rewards_reducing_distance_and_records_feedback():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=1, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="progress-positive",
    )
    episode.life_policy = IndividualLifePolicy()
    episode.progress_feedback_target = Vector2(300.0, 200.0)

    episode.step((1.0, 0.0))

    assert episode.score_tracker.score == 1
    feedback = episode.score_tracker.events[-1]
    assert feedback.kind == "progress.feedback"
    assert feedback.delta == 1
    assert feedback.details["distance_after"] < feedback.details["distance_before"]


def test_episode_dies_at_score_floor_after_non_progress_step():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=2, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="progress-negative",
    )
    episode.life_policy = IndividualLifePolicy()
    episode.progress_feedback_target = Vector2(300.0, 200.0)
    episode.score_tracker.score = -29

    episode.step((0.0, 0.0))

    assert episode.status == "failure"
    assert episode.reason == "score_floor"
    assert episode.score_tracker.score == -30
    assert episode.result().experience["steps"][-1]["done"] is True


def test_episodic_replay_can_consult_progress_from_failed_lives():
    policy = EpisodicReplayPolicy(
        maximum_state_distance=0.0,
        successful_episodes_only=False,
    )
    observation = (0.25, 0.5)
    episodes = ({
        "episode_id": "expired-life",
        "outcome": "failure",
        "experience": {
            "steps": [{
                "tick": 4,
                "observation": list(observation),
                "action": [1.0, 0.0],
                "reward": 1.0,
                "context_id": "same-phase-state",
            }]
        },
    },)

    selected = policy.select_action(
        observation,
        (0.0, 0.0),
        episodes,
        context_id="same-phase-state",
    )

    assert selected is not None
    assert selected.action == (1.0, 0.0)


def test_episodic_replay_keeps_success_only_as_default():
    policy = EpisodicReplayPolicy()
    assert policy.successful_episodes_only is True
