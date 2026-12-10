"""Testes do regime de penalidades (D10): legacy preserva, contextual desliga."""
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
        return [-10] if tick == 3 else []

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


def test_legacy_regime_keeps_third_entry_penalty_suspended():
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="legacy-repeat")
    for action in ((1.0, 0.0), (-1.0, 0.0)) * 4:
        episode.step(action)

    assert episode.score_tracker.score == 0
    assert not [event for event in episode.score_tracker.events if event.kind == "cell.repeated"]
    assert episode._collective_cell_warnings == {}


def test_contextual_regime_has_no_repeated_cell_penalty_or_warning(tmp_path):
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


def test_contextual_regime_applies_inactivity_penalty():
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=4, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id="contextual-idle",
    )
    episode.penalty_regime = "contextual"
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)
    episode.agent.transform = Transform2D(position=Vector2(1.0, 200.0))
    # Fase C: o teleporte não é movimento — a janela de progresso (10 ticks)
    # recomeça na posição nova, senão o salto do nascimento conta como
    # progresso e atrasa o -50 em 10 ticks.
    episode._recent_positions.clear()
    episode._recent_positions.append(Vector2(1.0, 200.0))
    body = episode.agent.get_component(PhysicsBody)
    body.velocity = Vector2(0.0, 0.0)
    body.acceleration = Vector2(0.0, 0.0)

    for _ in range(9):
        assert episode.step((0.0, 0.0)) is True

    assert episode.step((0.0, 0.0)) is False
    inactivity_events = [e for e in episode.score_tracker.events if e.kind == "inactivity.penalty"]
    assert len(inactivity_events) == 1 and inactivity_events[0].delta == -50
    assert episode.score_tracker.score == -50


@pytest.mark.parametrize("penalty_regime", ["legacy", "contextual"])
def test_stationary_nonzero_command_does_not_prevent_inactivity_penalty(monkeypatch, penalty_regime):
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        SimulationConfig(seed=4, fixed_delta_seconds=1 / 60, max_steps_per_episode=1_000),
        individual_id=f"blocked-command-{penalty_regime}",
    )
    episode.penalty_regime = penalty_regime
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)
    episode.agent.transform = Transform2D(position=Vector2(1.0, 200.0))
    # Fase C: o teleporte não é movimento — a janela de progresso (10 ticks)
    # recomeça na posição nova (ver test_contextual_regime_applies_...).
    episode._recent_positions.clear()
    episode._recent_positions.append(Vector2(1.0, 200.0))
    body = episode.agent.get_component(PhysicsBody)
    body.velocity = Vector2(0.0, 0.0)
    body.acceleration = Vector2(0.0, 0.0)
    monkeypatch.setattr(type(episode.agent), "act", lambda _self, _action, _delta: None)

    for _ in range(9):
        assert episode.step((1.0, 0.0)) is True
    assert episode.step((1.0, 0.0)) is False
    assert episode._stationary_steps == 10
    assert [event.delta for event in episode.score_tracker.events if event.kind == "inactivity.penalty"] == [-50]


def test_relevant_interaction_resets_inactivity_counter(monkeypatch):
    episode = EpisodeRunner(create_single_goal_400_phase(), individual_id="interaction-idle")
    episode.agent.transform = Transform2D(position=Vector2(1.0, 200.0))
    # Fase C: o teleporte não é movimento — a janela de progresso (10 ticks)
    # recomeça na posição nova (ver test_contextual_regime_applies_...).
    episode._recent_positions.clear()
    episode._recent_positions.append(Vector2(1.0, 200.0))
    body = episode.agent.get_component(PhysicsBody)
    body.velocity = Vector2(0.0, 0.0)
    body.acceleration = Vector2(0.0, 0.0)

    def emit_interaction(world, _delta):
        world.emit_event("item.collected", {"agent_id": episode.agent_id, "item_id": "key"})

    monkeypatch.setattr(episode.scenario, "update", emit_interaction)
    for _ in range(12):
        assert episode.step((0.0, 0.0)) is True

    assert episode._stationary_steps == 0
    assert not [event for event in episode.score_tracker.events if event.kind == "inactivity.penalty"]


def test_exploration_pressure_runs_in_both_penalty_regimes():
    legacy = EpisodeRunner(create_single_goal_400_phase(), individual_id="pressure-legacy")
    legacy.exploration_pressure = _PressureProbe()
    contextual = _contextual("pressure-contextual")
    contextual.exploration_pressure = _PressureProbe()

    for _ in range(3):
        legacy.step((1.0, 0.0))
        contextual.step((1.0, 0.0))

    assert legacy.exploration_pressure.calls == 3
    assert contextual.exploration_pressure.calls == 3
    assert legacy.score_tracker.score == -10
    assert contextual.score_tracker.score == -10
    assert [event.delta for event in contextual.score_tracker.events if event.kind == "exploration.pressure"] == [-10]


def test_regime_survives_reset():
    episode = _contextual("regime-reset")
    episode.step((1.0, 0.0))
    episode.reset()
    assert episode.penalty_regime == "contextual"
