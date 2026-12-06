"""Testes do feedback de progresso e da consulta entre vidas."""

from types import SimpleNamespace

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.exploration import ExplorationPressureTracker
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.decision import EpisodicReplayPolicy
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository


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


def test_new_life_cannot_query_episode_saved_by_another_individual(tmp_path):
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

    # A flag legado não reabre o acesso a episódios de outra vida.
    assert inherited == ()



def test_first_global_spatial_discovery_awards_two_points():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="cell-explorer")
    episode.discovery_classifier = lambda *args, **kwargs: True

    episode.step((1.0, 0.0))

    assert episode.score_tracker.score == 2
    assert any(
        event.kind == "discovery.new" for event in episode.score_tracker.events
    )


def test_new_semantic_global_discovery_resets_exploration_pressure():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="semantic-explorer")
    calls = []
    episode.exploration_pressure = SimpleNamespace(
        record_discovery=lambda **kwargs: calls.append(kwargs),
        record_green=lambda **kwargs: calls.append(kwargs),
    )

    episode.report_discovery(
        "item-collected:phase:1:key",
        is_new=True,
        context_id="semantic-context",
        metadata={
            "state": [0.0],
            "action": [1.0, 0.0],
            "consequence": {"event": "item.collected", "item_id": "key"},
        },
    )

    assert calls == [{"tick": 1}]


def test_known_semantic_discovery_does_not_reset_exploration_pressure():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="known-semantic")
    calls = []
    episode.exploration_pressure = SimpleNamespace(
        record_discovery=lambda **kwargs: calls.append(kwargs),
        record_green=lambda **kwargs: calls.append(kwargs),
    )

    episode.report_discovery(
        "item-collected:phase:1:key",
        is_new=False,
        context_id="semantic-context",
        metadata={
            "state": [0.0],
            "action": [1.0, 0.0],
            "consequence": {"event": "item.collected", "item_id": "key"},
        },
    )

    assert calls == []


def test_positive_score_does_not_extend_the_individual_life_past_1000_steps():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=3, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="long-lived-high-score",
    )
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)
    # Isola o limite de vida da pressão de exploração, testada separadamente.
    episode.exploration_pressure = ExplorationPressureTracker(initial_grace_steps=1_000)
    # Pontuação positiva não compra passos extras nem reinicia o ciclo de vida.
    episode.score_tracker.score = 978

    # Mantém uma tentativa de movimento perpendicular ao objetivo. Ao atingir
    # a borda, o comando continua ativo e não deve ser confundido com inatividade.
    for _ in range(999):
        assert episode.step((0.0, 1.0)) is True

    assert episode.world.tick == 999
    assert episode.score_tracker.score == 978
    assert episode.status == "running"

    assert episode.step((0.0, 1.0)) is False
    assert episode.world.tick == 1_000
    assert episode.score_tracker.score == 978
    assert episode.status == "timeout"
    assert episode.reason == "step_limit"


def test_live_collective_communication_shares_positive_evidence_without_actions(tmp_path):
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

    phase = create_single_goal_400_phase()
    memory = WorldKnowledgeMemory(tmp_path / "shared.sqlite3")
    sender = EpisodeRunner(phase, individual_id="sender")
    sender.world_knowledge_memory = memory
    sender.collective_communication_enabled = True
    sender.publish_collective_message(
        "transition-evidence",
        {
            "context_signature": "sensory-context-1",
            "reward": 2.0,
            "consequences": ["discovery.new"],
            "outcome": "positive",
            "evidence_scope": "observed_transition_without_action_or_coordinates",
        },
    )

    receiver = EpisodeRunner(phase, individual_id="receiver")
    receiver.world_knowledge_memory = memory
    receiver.collective_communication_enabled = True
    receiver._ingest_collective_messages()

    evidence = receiver._collective_context_evidence["sensory-context-1"]
    assert evidence["reward_sum"] == 2.0
    assert evidence["count"] == 1
    assert evidence["consequences"] == {"discovery.new": 1}
    assert receiver.collective_communication_stats["messages_received"] == 1
    assert receiver.collective_communication_stats["actions_reused"] == 0
    assert "action" not in evidence


def test_live_collective_communication_keeps_negative_evidence_without_recommending_it(tmp_path):
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

    phase = create_single_goal_400_phase()
    memory = WorldKnowledgeMemory(tmp_path / "shared.sqlite3")
    sender = EpisodeRunner(phase, individual_id="sender")
    sender.world_knowledge_memory = memory
    sender.collective_communication_enabled = True
    sender.publish_collective_message(
        "transition-evidence",
        {
            "context_signature": "sensory-context-2",
            "reward": -15.0,
            "consequences": ["collision.resolved"],
            "outcome": "negative",
            "evidence_scope": "observed_transition_without_action_or_coordinates",
        },
    )

    receiver = EpisodeRunner(phase, individual_id="receiver")
    receiver.world_knowledge_memory = memory
    receiver.collective_communication_enabled = True
    receiver._ingest_collective_messages()

    evidence = receiver._collective_context_evidence["sensory-context-2"]
    assert evidence["reward_sum"] == -15.0
    assert evidence["count"] == 1
    assert evidence["consequences"] == {"collision.resolved": 1}
    assert receiver.collective_communication_stats["messages_received"] == 1
    assert receiver.collective_communication_stats["actions_reused"] == 0
    assert "action" not in evidence


def test_known_spatial_cell_does_not_award_or_deduct_points():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="known-cell")
    episode.discovery_classifier = lambda *args, **kwargs: False

    episode.step((1.0, 0.0))

    assert episode.score_tracker.score == 0
    assert not any(event.kind == "discovery.new" for event in episode.score_tracker.events)


def test_third_entry_into_same_cell_costs_thirty_points():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="repeat-cell")

    # Alterna entre duas mini-células usando o movimento normal do indivíduo.
    # A mini-célula x=101 é visitada pela primeira, segunda e terceira vez.
    episode.agent.transform = Transform2D(position=Vector2(10.0, 200.0))
    for action in (
        (1.0, 0.0),
        (-1.0, 0.0),
        (1.0, 0.0),
        (-1.0, 0.0),
    ):
        episode.step(action)

    assert episode.score_tracker.score == 0

    episode.step((1.0, 0.0))

    penalties = [
        event for event in episode.score_tracker.events
        if event.kind == "cell.repeated"
    ]
    assert len(penalties) == 1
    assert penalties[0].delta == -30
    assert penalties[0].details["visit_count"] == 3
    assert penalties[0].details["cell"] == {"x": 101, "y": 2000}
    assert episode.score_tracker.score == -30



def test_repeated_cell_warning_is_shared_with_other_individuals(tmp_path):
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

    phase = create_single_goal_400_phase()
    memory = WorldKnowledgeMemory(tmp_path / "shared-warnings.sqlite3")
    sender = EpisodeRunner(phase, individual_id="repeat-sender")
    sender.world_knowledge_memory = memory
    sender.agent.transform = Transform2D(position=Vector2(10.0, 200.0))
    sender.step((1.0, 0.0))
    sender.step((-1.0, 0.0))
    sender.step((1.0, 0.0))
    sender.step((-1.0, 0.0))
    sender.step((1.0, 0.0))
    assert sender.score_tracker.score == -30

    receiver = EpisodeRunner(phase, individual_id="repeat-receiver")
    receiver.world_knowledge_memory = memory
    receiver._ingest_collective_messages()

    import hashlib

    cell_ref = hashlib.sha256(
        f"{sender.spatial_map_id}:101:2000".encode("utf-8")
    ).hexdigest()
    warnings = receiver._collective_cell_warnings[cell_ref]
    assert len(warnings) == 1
    assert warnings[0]["cell_ref"] == cell_ref
    assert len(cell_ref) == 64
    assert all(character in "0123456789abcdef" for character in cell_ref)
    assert "cell" not in warnings[0]
    assert warnings[0]["penalty"] == -30
    assert warnings[0]["visit_count"] == 3
    assert warnings[0]["no_discovery_observed_in_this_life"] is True
    assert warnings[0]["evidence_scope"] == "this_individual_life_and_this_cell"


def test_ten_consecutive_idle_steps_apply_fifty_point_inactivity_penalty():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=4, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="idle-agent",
    )
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)
    # O ponto A fica na borda x=0; a física corrige o círculo para dentro
    # do mapa no primeiro tick. Posiciona o agente em área livre para isolar
    # exatamente dez passos sem movimento, sem contar essa correção de borda.
    episode.agent.transform = Transform2D(position=Vector2(1.0, 200.0))
    body = episode.agent.get_component(PhysicsBody)
    body.velocity = Vector2(0.0, 0.0)
    body.acceleration = Vector2(0.0, 0.0)

    for _ in range(9):
        assert episode.step((0.0, 0.0)) is True

    assert episode.step((0.0, 0.0)) is False
    assert episode.score_tracker.score == -50
    assert episode.reason == "score_floor"
    assert any(event.kind == "inactivity.penalty" and event.delta == -50 for event in episode.score_tracker.events)
