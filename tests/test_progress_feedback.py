"""Testes do feedback de progresso e da consulta entre vidas."""

from types import SimpleNamespace

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.decision import EpisodicReplayPolicy
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository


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
    # O próprio ponto inicial é o alvo do teste: qualquer deslocamento
    # aumenta a distância, e ficar parado também não produz progresso.
    episode.progress_feedback_target = episode.agent.transform.position
    episode.score_tracker.score = -29

    episode.step((0.0, 1.0))

    assert episode.status == "failure"
    assert episode.reason == "score_floor"
    assert episode.score_tracker.score == -30
    assert episode.score_tracker.events[-1].delta == -1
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


def test_new_life_can_query_episode_saved_by_another_individual(tmp_path):
    phase = create_single_goal_400_phase()
    repository = EpisodeMemoryRepository(tmp_path / "shared-episodes.sqlite3")
    previous_result = SimpleNamespace(
        status="failure",
        score=-30,
        final_tick=30,
        metrics={"steps": 30},
        experience={"total_reward": -30, "steps": []},
        record_json="{}",
        initial_state={},
        final_state={},
    )
    repository.save_episode(
        episode_id="previous-life-episode",
        individual_id="previous-life",
        generation=0,
        phase_id=phase.phase_id,
        phase_revision=phase.revision,
        result=previous_result,
    )

    replacement = EpisodeRunner(phase, individual_id="replacement-life")
    replacement.episode_memory_repository = repository
    replacement.shared_episodic_memory = True

    inherited = replacement.query_episodic_memory()

    assert len(inherited) == 1
    assert inherited[0]["individual_id"] == "previous-life"
    assert inherited[0]["outcome"] == "failure"



def test_spatial_discovery_reward_is_paid_only_once_across_individuals(tmp_path):
    from neural_link_game.memory.collective_memory import CollectiveMemory

    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(tmp_path / "collective.sqlite3")
    target = Vector2(300.0, 200.0)

    first = EpisodeRunner(phase, individual_id="first-discoverer")
    first.discovery_classifier = collective.classify_and_record
    first.progress_feedback_target = target
    first.step((1.0, 0.0))

    second = EpisodeRunner(phase, individual_id="second-discoverer")
    second.discovery_classifier = collective.classify_and_record
    second.progress_feedback_target = target
    second.step((1.0, 0.0))

    first_discovery_events = [
        event for event in first.score_tracker.events
        if event.kind == "discovery.new"
    ]
    second_discovery_events = [
        event for event in second.score_tracker.events
        if event.kind in {"discovery.new", "discovery.known"}
    ]

    # Ambos avançaram +1, mas somente o primeiro descobriu a célula globalmente.
    assert first.score_tracker.score == 3
    assert second.score_tracker.score == 1
    assert len(first_discovery_events) == 1
    assert first_discovery_events[0].delta == 2
    assert len(second_discovery_events) == 1
    assert second_discovery_events[0].kind == "discovery.known"
    assert second_discovery_events[0].delta == 0

    discoveries = collective.search(phase_id=phase.phase_id, limit=10)
    assert len(discoveries) == 1
    assert discoveries[0]["discovery_id"] == "spatial-cell:1:200"
    assert discoveries[0]["observation_count"] == 2


def test_positive_score_does_not_extend_the_individual_life_past_1000_steps():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=3, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="long-lived-high-score",
    )
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)
    # Pontuação positiva não compra passos extras nem reinicia o ciclo de vida.
    episode.score_tracker.score = 978

    for _ in range(999):
        assert episode.step((0.0, 0.0)) is True

    assert episode.world.tick == 999
    assert episode.score_tracker.score == 978
    assert episode.status == "running"

    assert episode.step((0.0, 0.0)) is False
    assert episode.world.tick == 1_000
    assert episode.score_tracker.score == 978
    assert episode.status == "timeout"
    assert episode.reason == "step_limit"


def test_live_collective_communication_changes_peer_action_from_shared_experience(tmp_path):
    phase = create_single_goal_400_phase()
    memory = __import__(
        "neural_link_game.memory.world_knowledge",
        fromlist=["WorldKnowledgeMemory"],
    ).WorldKnowledgeMemory(tmp_path / "shared.sqlite3")

    sender = EpisodeRunner(phase, individual_id="sender")
    sender.world_knowledge_memory = memory
    sender.collective_communication_enabled = True
    sender.progress_feedback_target = Vector2(300.0, 200.0)
    sender.step((1.0, 0.0))

    receiver = EpisodeRunner(phase, individual_id="receiver")
    receiver.world_knowledge_memory = memory
    receiver.collective_communication_enabled = True
    receiver._ingest_collective_messages()

    selected = receiver._select_communicated_action((0.0, 1.0))
    assert selected == (1.0, 0.0)
    assert receiver.collective_communication_stats["messages_received"] == 1


def test_live_collective_communication_does_not_recommend_negative_experience(tmp_path):
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

    phase = create_single_goal_400_phase()
    memory = WorldKnowledgeMemory(tmp_path / "shared.sqlite3")
    sender = EpisodeRunner(phase, individual_id="sender")
    sender.world_knowledge_memory = memory
    sender.collective_communication_enabled = True
    sender.progress_feedback_target = sender.agent.transform.position
    sender.step((0.0, 1.0))

    receiver = EpisodeRunner(phase, individual_id="receiver")
    receiver.world_knowledge_memory = memory
    receiver.collective_communication_enabled = True
    receiver._ingest_collective_messages()

    assert receiver._select_communicated_action((1.0, 0.0)) is None
    assert receiver.score_tracker.score == 0
