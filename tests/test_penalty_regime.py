"""Testes dos regimes: ambos preservam pressão por descoberta global."""
import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


class _PressureProbe:
    """Conta chamadas de advance sem aplicar penalidades."""

    def __init__(self):
        self.calls = 0

    def advance(self, *, tick):
        self.calls += 1
        return []

    def record_green(self, **kwargs):
        pass

    last_green_tick = None

    def to_dict(self):
        return {}


def _contextual(individual_id):
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id=individual_id)
    episode.penalty_regime = "contextual"
    return episode


def test_default_regime_is_legacy_and_invalid_values_are_rejected():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="regime-default")
    assert episode.penalty_regime == "legacy"
    with pytest.raises(ValueError):
        episode.penalty_regime = "other"


def test_reentry_without_contextual_proof_has_no_repeated_cell_penalty_or_warning(tmp_path):
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

    memory = WorldKnowledgeMemory(tmp_path / "contextual-warnings.sqlite3")
    episode = _contextual("contextual-repeat")
    episode.world_knowledge_memory = memory
    for action in ((1.0, 0.0), (-1.0, 0.0)) * 3:
        episode.step(action)
    episode.step((1.0, 0.0))

    assert not [e for e in episode.score_tracker.events if e.kind == "cell.repeated"]
    assert episode.score_tracker.score == 0
    receiver = EpisodeRunner(create_single_goal_400_phase(), individual_id="contextual-receiver")
    receiver.world_knowledge_memory = memory
    receiver._ingest_collective_messages()
    assert receiver._collective_cell_warnings == {}


@pytest.mark.parametrize("regime", ["legacy", "contextual"])
def test_both_regimes_apply_inactivity_penalty_after_ten_idle_steps(regime):
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=4, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="contextual-idle",
    )
    episode.penalty_regime = regime
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)
    episode.agent.transform = Transform2D(position=Vector2(1.0, 200.0))
    body = episode.agent.get_component(PhysicsBody)
    body.velocity = Vector2(0.0, 0.0)
    body.acceleration = Vector2(0.0, 0.0)

    for _ in range(9):
        assert episode.step((0.0, 0.0)) is True
    assert episode.step((0.0, 0.0)) is False

    penalties = [e for e in episode.score_tracker.events if e.kind == "inactivity.penalty"]
    assert len(penalties) == 1
    assert penalties[0].delta == -50
    assert episode.score_tracker.score == -50


def test_contextually_relevant_stationary_action_resets_inactivity_counter():
    episode = _contextual("relevant-wait")
    for _ in range(9):
        episode.step((0.0, 0.0))
    episode.step((0.0, 0.0), action_relevant=True)
    for _ in range(9):
        episode.step((0.0, 0.0))

    assert not [e for e in episode.score_tracker.events if e.kind == "inactivity.penalty"]
    episode.step((0.0, 0.0))
    penalties = [e for e in episode.score_tracker.events if e.kind == "inactivity.penalty"]
    assert len(penalties) == 1 and penalties[0].delta == -50


@pytest.mark.parametrize("regime", ["legacy", "contextual"])
def test_third_cell_entry_is_not_penalized_without_contextual_proof(regime):
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id=f"third-entry-{regime}")
    episode.penalty_regime = regime
    for action in ((1.0, 0.0), (-1.0, 0.0)) * 3:
        episode.step(action)
    episode.step((1.0, 0.0))

    assert not [e for e in episode.score_tracker.events if e.kind == "cell.repeated"]


def test_contextually_confirmed_third_entry_and_d9_are_applied():
    episode = _contextual("confirmed-repeat")
    episode.contextual_planning_enabled = True

    for action in ((1.0, 0.0), (-1.0, 0.0)) * 6:
        episode.step(action, confirmed_unproductive_repetition=True)

    repeated = [e for e in episode.score_tracker.events if e.kind == "cell.repeated"]
    d9 = [e for e in episode.score_tracker.events if e.kind == "aimless_repetition"]
    assert len(repeated) == 1
    assert repeated[0].delta == -30
    assert len(d9) >= 1
    assert all(event.delta == -1 for event in d9)


def test_exploration_pressure_runs_in_both_regimes():
    legacy = EpisodeRunner(create_single_goal_400_phase(), individual_id="pressure-legacy")
    legacy.exploration_pressure = _PressureProbe()
    contextual = _contextual("pressure-contextual")
    contextual.exploration_pressure = _PressureProbe()

    for _ in range(3):
        legacy.step((1.0, 0.0))
        contextual.step((1.0, 0.0))

    assert legacy.exploration_pressure.calls == 3
    assert contextual.exploration_pressure.calls == 3


def test_regime_survives_reset():
    episode = _contextual("regime-reset")
    episode.step((1.0, 0.0))
    episode.reset()
    assert episode.penalty_regime == "contextual"
