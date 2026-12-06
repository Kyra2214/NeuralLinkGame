"""Cobertura de `EvolutionCoordinator.run_generations` e `fail_generation`.

`run_generations` encadeia `run_generation` (semente = base + índice) e pode parar na
estagnação. `fail_generation` registra a falha no diário de recuperação, se houver.
Os ciclos são simulados onde só a orquestração importa; um caminho real roda gerações
pequenas de ponta a ponta.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.evolution.selection import SelectionPolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.persistence.run_recovery import RunRecoveryJournal


def _real_population(seed=810, size=4, population_id="coordinator-run-generations"):
    return PopulationFactory().create(
        create_single_goal_400_phase(),
        population_size=size,
        seed=seed,
        population_id=population_id,
    )


def _real_coordinator(**kwargs):
    return EvolutionCoordinator(
        selection_policy=SelectionPolicy(survival_ratio=0.5, minimum_survivors=2, elite_count=1),
        life_policy=IndividualLifePolicy(max_steps=3, minimum_score=-100_000),
        **kwargs,
    )


def _fake_cycle(generation, stagnant=False):
    return SimpleNamespace(
        next_population=SimpleNamespace(generation=generation + 1),
        stagnation=SimpleNamespace(is_stagnant=stagnant),
    )


class _SpyRunGeneration:
    """Substitui `run_generation` registrando as chamadas e devolvendo ciclos simulados."""

    def __init__(self, stagnant_at=()):
        self.calls = []
        self.stagnant_at = set(stagnant_at)

    def __call__(self, population, *, seed, parallel=False, checkpoint_id=None):
        index = len(self.calls)
        self.calls.append({
            "population": population, "seed": seed,
            "parallel": parallel, "checkpoint_id": checkpoint_id,
        })
        return _fake_cycle(population.generation, stagnant=index in self.stagnant_at)


def _spy(monkeypatch, coordinator, stagnant_at=()):
    spy = _SpyRunGeneration(stagnant_at)
    monkeypatch.setattr(coordinator, "run_generation", spy)
    return spy


# --------------------------------------------------------------------------- fail_generation


def test_fail_generation_without_journal_does_nothing_and_does_not_raise():
    coordinator = EvolutionCoordinator()
    assert coordinator.recovery_journal is None
    assert coordinator.fail_generation(SimpleNamespace(generation=4), RuntimeError("x")) is None


def test_fail_generation_records_failure_in_the_journal(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "run-a")
    journal.begin_generation(4, "generation-0004", "generation-0005")
    coordinator = EvolutionCoordinator(recovery_journal=journal)

    coordinator.fail_generation(SimpleNamespace(generation=4), ValueError("falha simulada"))

    state = journal.read()
    assert state["status"] == "interrupted"
    assert state["active_generation"] == 4
    event = state["events"][-1]
    assert event["event"] == "generation_failed"
    assert event["generation"] == 4
    assert event["error_type"] == "ValueError"
    assert event["error"] == "falha simulada"
    # O ponto de retomada continua sendo o checkpoint da geração que falhou.
    assert journal.interrupted_checkpoint() == "generation-0004"


def test_fail_generation_uses_the_population_generation_not_the_journal_one(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "run-b")
    journal.begin_generation(2, "generation-0002")
    coordinator = EvolutionCoordinator(recovery_journal=journal)

    coordinator.fail_generation(SimpleNamespace(generation=9), RuntimeError("outra"))

    assert journal.read()["active_generation"] == 9


def test_fail_generation_appends_events_without_dropping_previous_ones(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "run-c")
    journal.begin_generation(1, "generation-0001")
    coordinator = EvolutionCoordinator(recovery_journal=journal)

    coordinator.fail_generation(SimpleNamespace(generation=1), RuntimeError("primeira"))
    coordinator.fail_generation(SimpleNamespace(generation=1), KeyError("segunda"))

    events = [event["event"] for event in journal.read()["events"]]
    assert events == ["generation_started", "generation_failed", "generation_failed"]
    assert journal.read()["events"][-1]["error_type"] == "KeyError"


def test_fail_generation_does_not_swallow_or_replace_the_error_object(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "run-d")
    journal.begin_generation(0, "generation-0000")
    coordinator = EvolutionCoordinator(recovery_journal=journal)
    error = RuntimeError("original")

    coordinator.fail_generation(SimpleNamespace(generation=0), error)

    assert str(error) == "original"


# --------------------------------------------------- falha dentro de run_generation / run_generations


class _FailingRunner:
    def __init__(self, summary=None, error=None):
        self.summary = summary
        self.error = error

    def run_batch(self, *, parallel, budget):
        if self.error is not None:
            raise self.error
        return self.summary


def test_run_generation_failure_is_journaled_and_reraised(tmp_path, monkeypatch):
    journal = RunRecoveryJournal(tmp_path, "run-e")
    journal.begin_generation(0, "generation-0000")
    coordinator = _real_coordinator(recovery_journal=journal)
    monkeypatch.setattr(
        coordinator, "create_runner",
        lambda population: _FailingRunner(error=RuntimeError("runner caiu")),
    )

    with pytest.raises(RuntimeError, match="runner caiu"):
        coordinator.run_generation(_real_population(), seed=1)

    event = journal.read()["events"][-1]
    assert event["event"] == "generation_failed"
    assert event["error"] == "runner caiu"
    assert journal.read()["status"] == "interrupted"


@pytest.mark.parametrize(
    "summary",
    [
        {"all_finished": False},
        {"all_finished": True, "budget_exceeded": True},
    ],
)
def test_incomplete_or_over_budget_generation_raises_timeout_and_is_journaled(
    tmp_path, monkeypatch, summary
):
    journal = RunRecoveryJournal(tmp_path, "run-f")
    journal.begin_generation(0, "generation-0000")
    coordinator = _real_coordinator(recovery_journal=journal)
    monkeypatch.setattr(
        coordinator, "create_runner", lambda population: _FailingRunner(summary=summary)
    )

    with pytest.raises(TimeoutError, match="Limite de execução"):
        coordinator.run_generation(_real_population(), seed=1)

    assert journal.read()["events"][-1]["error_type"] == "TimeoutError"


def test_run_generations_propagates_failure_and_returns_no_partial_result(tmp_path, monkeypatch):
    journal = RunRecoveryJournal(tmp_path, "run-g")
    journal.begin_generation(0, "generation-0000")
    coordinator = _real_coordinator(recovery_journal=journal)
    monkeypatch.setattr(
        coordinator, "create_runner",
        lambda population: _FailingRunner(error=OSError("disco cheio")),
    )

    with pytest.raises(OSError, match="disco cheio"):
        coordinator.run_generations(_real_population(), generation_count=3, seed=5)

    assert journal.read()["events"][-1]["error"] == "disco cheio"


# ------------------------------------------------------------------------------ run_generations


@pytest.mark.parametrize("bad", [0, -1, -10, True, False, 1.0, 2.5, "2", None])
def test_run_generations_rejects_invalid_generation_count(monkeypatch, bad):
    coordinator = EvolutionCoordinator()
    spy = _spy(monkeypatch, coordinator)

    with pytest.raises(ValueError, match="generation_count"):
        coordinator.run_generations(SimpleNamespace(generation=0), generation_count=bad, seed=1)

    assert spy.calls == []


def test_run_generations_single_generation_returns_its_next_population(monkeypatch):
    coordinator = EvolutionCoordinator()
    spy = _spy(monkeypatch, coordinator)
    start = SimpleNamespace(generation=0)

    population, results = coordinator.run_generations(start, generation_count=1, seed=7)

    assert len(results) == 1
    assert population is results[0].next_population
    assert population.generation == 1
    assert spy.calls[0]["population"] is start


def test_run_generations_chains_populations_and_increments_seed(monkeypatch):
    coordinator = EvolutionCoordinator()
    spy = _spy(monkeypatch, coordinator)
    start = SimpleNamespace(generation=0)

    population, results = coordinator.run_generations(start, generation_count=4, seed=100)

    assert [call["seed"] for call in spy.calls] == [100, 101, 102, 103]
    assert spy.calls[0]["population"] is start
    for previous, call in zip(results, spy.calls[1:]):
        assert call["population"] is previous.next_population
    assert population is results[-1].next_population
    assert population.generation == 4
    assert isinstance(results, tuple)


def test_run_generations_forwards_parallel_flag_and_never_a_checkpoint_id(monkeypatch):
    coordinator = EvolutionCoordinator()
    spy = _spy(monkeypatch, coordinator)

    coordinator.run_generations(SimpleNamespace(generation=0), generation_count=2, seed=1, parallel=True)
    assert [call["parallel"] for call in spy.calls] == [True, True]
    assert [call["checkpoint_id"] for call in spy.calls] == [None, None]

    spy.calls.clear()
    coordinator.run_generations(SimpleNamespace(generation=0), generation_count=2, seed=1)
    assert [call["parallel"] for call in spy.calls] == [False, False]


def test_run_generations_ignores_stagnation_by_default(monkeypatch):
    coordinator = EvolutionCoordinator()
    spy = _spy(monkeypatch, coordinator, stagnant_at={0, 1, 2})

    _, results = coordinator.run_generations(SimpleNamespace(generation=0), generation_count=3, seed=1)

    assert len(results) == 3
    assert len(spy.calls) == 3


def test_run_generations_stops_at_first_stagnant_cycle_inclusive(monkeypatch):
    coordinator = EvolutionCoordinator()
    spy = _spy(monkeypatch, coordinator, stagnant_at={1})

    population, results = coordinator.run_generations(
        SimpleNamespace(generation=0), generation_count=5, seed=10, stop_on_stagnation=True
    )

    assert len(results) == 2  # o ciclo estagnado é incluído e é o último
    assert [call["seed"] for call in spy.calls] == [10, 11]
    assert results[-1].stagnation.is_stagnant is True
    assert population is results[-1].next_population


def test_run_generations_stops_after_first_cycle_when_it_is_stagnant(monkeypatch):
    coordinator = EvolutionCoordinator()
    _spy(monkeypatch, coordinator, stagnant_at={0})

    _, results = coordinator.run_generations(
        SimpleNamespace(generation=0), generation_count=5, seed=1, stop_on_stagnation=True
    )

    assert len(results) == 1


def test_run_generations_runs_all_when_never_stagnant_even_with_stop_enabled(monkeypatch):
    coordinator = EvolutionCoordinator()
    _spy(monkeypatch, coordinator, stagnant_at=())

    _, results = coordinator.run_generations(
        SimpleNamespace(generation=0), generation_count=4, seed=1, stop_on_stagnation=True
    )

    assert len(results) == 4


def test_run_generations_stagnation_on_last_requested_cycle_changes_nothing(monkeypatch):
    coordinator = EvolutionCoordinator()
    _spy(monkeypatch, coordinator, stagnant_at={2})

    _, results = coordinator.run_generations(
        SimpleNamespace(generation=0), generation_count=3, seed=1, stop_on_stagnation=True
    )

    assert len(results) == 3


# ------------------------------------------------------------------------ caminho real (pequeno)


def test_run_generations_real_populations_advance_generation_by_generation():
    coordinator = _real_coordinator()
    start = _real_population()

    population, results = coordinator.run_generations(start, generation_count=3, seed=820)

    assert len(results) == 3
    assert population.generation == 3
    assert population is results[-1].next_population
    assert [cycle.next_population.generation for cycle in results] == [1, 2, 3]
    assert all(cycle.execution_summary["all_finished"] is True for cycle in results)
    assert [cycle.report.generation for cycle in results] == [0, 1, 2]
    assert results[0].completed_population_id == start.population_id


def test_run_generations_real_is_deterministic_for_same_seeds():
    def best_scores():
        coordinator = _real_coordinator()
        _, results = coordinator.run_generations(_real_population(), generation_count=3, seed=830)
        return [cycle.evaluation.best.score for cycle in results]

    assert best_scores() == best_scores()


def test_run_generations_real_stagnation_stop_requires_patience_to_be_reached():
    coordinator = _real_coordinator(stagnation_patience=1_000)

    _, results = coordinator.run_generations(
        _real_population(), generation_count=3, seed=840, stop_on_stagnation=True
    )

    assert len(results) == 3
    assert not any(cycle.stagnation.is_stagnant for cycle in results)
