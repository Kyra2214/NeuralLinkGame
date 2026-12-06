"""Cobertura de contratos e caminhos de borda do curriculum."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from neural_link_game.curriculum.assessment import RetentionTracker
from neural_link_game.curriculum.dataset import PhaseDatasetSplitter
from neural_link_game.curriculum.orchestrator import CurriculumTrainingOrchestrator
from neural_link_game.curriculum.skills import SkillDefinition, SkillLedger
from neural_link_game.examples.reference_maps import create_simple_route_phase


def _phase_with_source(phase_id, source_id):
    phase = deepcopy(create_simple_route_phase())
    phase.phase_id = phase_id
    phase.metadata["curriculum"] = {"source_phase_id": source_id}
    return phase


def test_dataset_split_keeps_all_variants_of_a_source_on_the_same_side():
    phases = (
        _phase_with_source("a-original", "source-a"),
        _phase_with_source("a-variant", "source-a"),
        _phase_with_source("b-original", "source-b"),
        _phase_with_source("c-original", "source-c"),
    )

    first = PhaseDatasetSplitter().split(phases, seed=31, evaluation_ratio=0.34)
    second = PhaseDatasetSplitter().split(phases, seed=31, evaluation_ratio=0.34)

    assert first.to_dict() == second.to_dict()
    assert set(first.training_source_ids).isdisjoint(first.evaluation_source_ids)
    assert set(first.training_source_ids) | set(first.evaluation_source_ids) == {
        "source-a", "source-b", "source-c"
    }
    for phase in first.training:
        assert PhaseDatasetSplitter.source_id(phase) in first.training_source_ids
    for phase in first.evaluation:
        assert PhaseDatasetSplitter.source_id(phase) in first.evaluation_source_ids
    assert {"a-original", "a-variant"} <= {
        phase.phase_id for phase in first.training + first.evaluation
    }


@pytest.mark.parametrize("seed", [True, 1.5, "1", None])
def test_dataset_split_rejects_invalid_seed(seed):
    phases = (_phase_with_source("a", "a"), _phase_with_source("b", "b"))
    with pytest.raises(ValueError, match="seed deve ser inteiro"):
        PhaseDatasetSplitter().split(phases, seed=seed)


@pytest.mark.parametrize("ratio", [True, 0, 1, -0.1, 1.1, float("nan"), float("inf"), "0.2"])
def test_dataset_split_rejects_invalid_evaluation_ratio(ratio):
    phases = (_phase_with_source("a", "a"), _phase_with_source("b", "b"))
    with pytest.raises(ValueError, match="evaluation_ratio"):
        PhaseDatasetSplitter().split(phases, seed=1, evaluation_ratio=ratio)


def test_dataset_split_rejects_empty_single_source_and_non_phase_inputs():
    splitter = PhaseDatasetSplitter()
    with pytest.raises(ValueError, match="ao menos uma fase"):
        splitter.split((), seed=1)
    with pytest.raises(ValueError, match="duas fases-fonte"):
        splitter.split((_phase_with_source("a", "source-a"),), seed=1)
    with pytest.raises(TypeError, match="somente PhaseDocument"):
        splitter.split((object(), _phase_with_source("b", "source-b")), seed=1)


def test_dataset_split_rejects_duplicate_phase_revision():
    phase = _phase_with_source("same", "source-a")
    duplicate = deepcopy(phase)
    with pytest.raises(ValueError, match="está duplicada"):
        PhaseDatasetSplitter().split(
            (phase, duplicate, _phase_with_source("other", "source-b")),
            seed=1,
        )


def _orchestrator(**kwargs):
    return CurriculumTrainingOrchestrator(
        SimpleNamespace(),
        lambda difficulty, generation, seed: create_simple_route_phase(),
        **kwargs,
    )


@pytest.mark.parametrize("threshold", [True, -0.1, 1.1, "0.5", float("nan")])
def test_orchestrator_rejects_invalid_generation_success_threshold(threshold):
    with pytest.raises(ValueError, match="generation_success_threshold"):
        _orchestrator(generation_success_threshold=threshold)


def test_orchestrator_rejects_non_callable_phase_provider():
    with pytest.raises(TypeError, match="chamável"):
        CurriculumTrainingOrchestrator(SimpleNamespace(), None)


def test_orchestrator_records_skill_evidence_for_each_member():
    phase = create_simple_route_phase()
    phase.metadata["curriculum"] = {
        "skills": [{"skill_id": "navigation", "objective_ids": ["goal"]}]
    }

    class BodyProfile:
        def to_dict(self):
            return {"body_id": "circle"}

    members = [
        SimpleNamespace(
            member_id=f"m{index}",
            generation=2,
            episode=SimpleNamespace(
                phase=phase,
                episode_id=f"e{index}",
                objectives=SimpleNamespace(statuses={"goal": "completed"}),
                agent=SimpleNamespace(body_profile=BodyProfile()),
            ),
        )
        for index in range(2)
    ]
    population = SimpleNamespace(members=members)
    orchestrator = _orchestrator()
    orchestrator._record_skill_evidence(population)

    assert {item.member_id for item in orchestrator.skill_ledger.demonstrations} == {"m0", "m1"}
    assert all(item.demonstrated for item in orchestrator.skill_ledger.demonstrations)


def test_orchestrator_skill_evidence_is_noop_without_members_or_definitions():
    orchestrator = _orchestrator()
    orchestrator._record_skill_evidence(SimpleNamespace(members=[]))
    phase = create_simple_route_phase()
    member = SimpleNamespace(
        member_id="m",
        generation=0,
        episode=SimpleNamespace(
            phase=phase,
            episode_id="e",
            objectives=SimpleNamespace(statuses={}),
            agent=SimpleNamespace(body_profile=SimpleNamespace(to_dict=lambda: {})),
        ),
    )
    orchestrator._record_skill_evidence(SimpleNamespace(members=[member]))
    assert orchestrator.skill_ledger.demonstrations == []


def test_orchestrator_rejects_non_list_skill_definitions():
    phase = create_simple_route_phase()
    phase.metadata["curriculum"] = {"skills": "navigation"}
    member = SimpleNamespace(
        member_id="m",
        generation=0,
        episode=SimpleNamespace(
            phase=phase,
            episode_id="e",
            objectives=SimpleNamespace(statuses={}),
            agent=SimpleNamespace(body_profile=SimpleNamespace(to_dict=lambda: {})),
        ),
    )
    with pytest.raises(ValueError, match="deve ser uma lista"):
        _orchestrator()._record_skill_evidence(SimpleNamespace(members=[member]))


def test_orchestrator_retention_evidence_records_only_matching_member():
    phase = create_simple_route_phase()
    phase.metadata["curriculum"] = {
        "skills": [{"skill_id": "navigation", "objective_ids": ["goal"]}],
        "retention_due": [
            {
                "member_id": "m1",
                "skill_id": "navigation",
                "source_phase_id": "source",
                "demonstrated_generation": 1,
                "due_generation": 4,
            },
            {
                "member_id": "other",
                "skill_id": "navigation",
                "source_phase_id": "source",
                "demonstrated_generation": 1,
                "due_generation": 4,
            },
        ],
    }
    member = SimpleNamespace(
        member_id="m1",
        generation=4,
        episode=SimpleNamespace(
            phase=phase,
            objectives=SimpleNamespace(statuses={"goal": "completed"}),
        ),
    )
    orchestrator = _orchestrator()
    orchestrator._record_retention_evidence(SimpleNamespace(members=[member]))

    assert len(orchestrator.retention_tracker.observations) == 1
    observation = orchestrator.retention_tracker.observations[0]
    assert observation.member_id == "m1"
    assert observation.retained is True


def test_orchestrator_retention_evidence_rejects_missing_objectives():
    phase = create_simple_route_phase()
    phase.metadata["curriculum"] = {
        "skills": [{"skill_id": "navigation", "objective_ids": ["missing"]}],
        "retention_due": [{
            "member_id": "m1",
            "skill_id": "navigation",
            "source_phase_id": "source",
            "demonstrated_generation": 1,
            "due_generation": 4,
        }],
    }
    member = SimpleNamespace(
        member_id="m1",
        generation=4,
        episode=SimpleNamespace(
            phase=phase,
            objectives=SimpleNamespace(statuses={}),
        ),
    )
    with pytest.raises(ValueError, match="Objetivos ausentes"):
        _orchestrator()._record_retention_evidence(SimpleNamespace(members=[member]))


def test_orchestrator_retention_evidence_is_noop_without_due_items():
    phase = create_simple_route_phase()
    member = SimpleNamespace(
        member_id="m",
        episode=SimpleNamespace(phase=phase, objectives=SimpleNamespace(statuses={})),
    )
    tracker = RetentionTracker()
    orchestrator = _orchestrator(retention_tracker=tracker)
    orchestrator._record_retention_evidence(SimpleNamespace(members=[member]))
    orchestrator._record_retention_evidence(SimpleNamespace(members=[]))
    assert tracker.observations == []



def test_orchestrator_run_stops_on_stagnation_and_writes_final_checkpoint():
    phase = create_simple_route_phase()
    episode = SimpleNamespace(
        phase=phase,
        status="success",
        objectives=SimpleNamespace(statuses={}),
    )
    member = SimpleNamespace(member_id="m", episode=episode, generation=0)
    initial = SimpleNamespace(members=[member], metadata={}, generation=0)
    next_population = SimpleNamespace(members=[member], metadata={}, generation=1)
    stagnation = SimpleNamespace(is_stagnant=True)
    cycle = SimpleNamespace(
        next_population=next_population,
        evaluation=SimpleNamespace(ranked=(SimpleNamespace(completed=True),)),
        stagnation=stagnation,
    )

    class Checkpoints:
        def __init__(self):
            self.saved = []

        def save(self, checkpoint_id, population, **kwargs):
            self.saved.append((checkpoint_id, population, kwargs))

    checkpoints = Checkpoints()
    calls = []
    coordinator = SimpleNamespace(
        checkpoints=checkpoints,
        genealogy=None,
        history=[],
        run_generation=lambda population, seed, parallel: cycle,
    )

    def phase_provider(difficulty, generation, seed):
        calls.append((difficulty, generation, seed))
        return phase

    orchestrator = CurriculumTrainingOrchestrator(coordinator, phase_provider)
    result = orchestrator.run(
        initial,
        generation_count=3,
        seed=19,
        stop_on_stagnation=True,
    )

    assert len(result.generations) == 1
    assert calls == []
    assert result.final_population is next_population
    assert [item[0] for item in checkpoints.saved] == [
        "curriculum-final-generation-0001"
    ]


def test_orchestrator_run_rejects_boolean_generation_count_and_seed():
    orchestrator = _orchestrator()
    population = SimpleNamespace(members=[], metadata={}, generation=0)
    with pytest.raises(ValueError, match="generation_count"):
        orchestrator.run(population, generation_count=True, seed=1)
    with pytest.raises(ValueError, match="seed"):
        orchestrator.run(population, generation_count=1, seed=True)


def test_orchestrator_run_rejects_malformed_serialized_cohort_outcomes():
    orchestrator = _orchestrator()
    population = SimpleNamespace(
        members=[],
        metadata={"curriculum_phase_outcomes": [{"success": "yes"}]},
        generation=0,
    )
    with pytest.raises(ValueError, match="coorte serializado"):
        orchestrator.run(population, generation_count=1, seed=1)
