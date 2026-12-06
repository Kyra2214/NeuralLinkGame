"""Integração do orquestrador ao trocar fases entre gerações."""

from types import SimpleNamespace

from neural_link_game.curriculum.orchestrator import CurriculumTrainingOrchestrator
from neural_link_game.curriculum.progression import DifficultyScheduler
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase


def test_run_rebinds_phase_between_generations_and_preserves_population_brains():
    initial_phase = create_simple_route_phase()
    initial_phase.metadata["curriculum"] = {"cohort": "novel"}
    population = PopulationFactory().create(
        initial_phase,
        population_size=2,
        seed=7,
    )
    original = {
        member.member_id: (member.brain.to_dict(), member.brain_id)
        for member in population.members
    }

    next_phase = create_simple_route_phase()
    next_phase.phase_id = "phase-next"
    next_phase.metadata["curriculum"] = {"cohort": "training"}
    provider_calls = []

    def phase_provider(difficulty, generation, seed):
        provider_calls.append((difficulty, generation, seed))
        return next_phase

    class Checkpoints:
        def __init__(self):
            self.calls = []

        def save(self, checkpoint_id, saved_population, **kwargs):
            self.calls.append((checkpoint_id, saved_population, kwargs))

    checkpoints = Checkpoints()
    coordinator_calls = []

    def run_generation(current_population, *, seed, parallel):
        coordinator_calls.append((current_population.generation, seed, parallel))
        current_population.generation += 1
        return SimpleNamespace(
            next_population=current_population,
            evaluation=SimpleNamespace(
                ranked=(SimpleNamespace(completed=True),),
            ),
            stagnation=SimpleNamespace(is_stagnant=False),
        )

    coordinator = SimpleNamespace(
        checkpoints=checkpoints,
        genealogy=None,
        history=[],
        run_generation=run_generation,
    )
    scheduler = DifficultyScheduler(window_size=1, adjustment=0.2)
    orchestrator = CurriculumTrainingOrchestrator(
        coordinator,
        phase_provider,
        scheduler=scheduler,
    )

    result = orchestrator.run(
        population,
        generation_count=2,
        seed=10,
        parallel=True,
    )

    assert coordinator_calls == [(0, 10, True), (1, 11, True)]
    assert provider_calls == [(0.2, 1, 11)]
    assert result.final_population is population
    assert population.generation == 2
    assert [item["phase_id"] for item in result.phase_history] == [
        initial_phase.phase_id, "phase-next"
    ]
    assert [item["role"] for item in result.phase_history] == ["novel", "training"]
    assert len(result.difficulty_changes) == 2
    assert len(result.generations) == 2

    for member in population.members:
        brain_state, brain_id = original[member.member_id]
        assert member.episode.phase.phase_id == "phase-next"
        assert member.brain.to_dict() == brain_state
        assert member.brain_id == brain_id
        assert member.episode.brain_id == brain_id
        assert member.episode_recorded is False

    assert [item[0] for item in checkpoints.calls] == [
        "curriculum-generation-0001",
        "curriculum-final-generation-0002",
    ]
    assert checkpoints.calls[0][1].members[0].episode.phase.phase_id == "phase-next"
    assert population.metadata["phase_id"] == "phase-next"
    assert population.metadata["phase_revision"] == next_phase.revision
    assert population.metadata["curriculum_difficulty"] == 0.2
