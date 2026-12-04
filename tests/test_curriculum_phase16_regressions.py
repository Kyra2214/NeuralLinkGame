"""Regressões do curriculum: retenção por indivíduo e metadados preservados."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from neural_link_game.curriculum.assessment import (
    ReintroductionSelection,
    RetentionDue,
    RetentionTracker,
    TransferTracker,
)
from neural_link_game.curriculum.dataset import PhaseDatasetSplitter
from neural_link_game.curriculum.orchestrator import CurriculumTrainingOrchestrator
from neural_link_game.curriculum.skills import SkillDefinition, SkillLedger
from neural_link_game.curriculum.variants import PhaseVariationGenerator
from neural_link_game.examples.reference_maps import create_simple_route_phase


def _ledger_for_two_members():
    ledger = SkillLedger()
    definition = SkillDefinition("navigate-door", ("door-opened",))
    for member_id in ("member-a", "member-b"):
        ledger.record_episode(
            member_id=member_id,
            phase_id="phase-source",
            phase_revision=1,
            generation=2,
            episode_id=f"life-{member_id}",
            definitions=(definition,),
            objective_statuses={"door-opened": "completed"},
        )
    return ledger


def test_retention_due_is_tracked_independently_per_member():
    ledger = _ledger_for_two_members()
    tracker = RetentionTracker(interval_generations=3)

    due = tracker.due_from_ledger(ledger, generation=5)
    assert {item.member_id for item in due} == {"member-a", "member-b"}

    tracker.record(
        due[0],
        assessment_phase_id="phase-retention",
        assessment_generation=5,
        retained=True,
    )
    remaining = tracker.due_from_ledger(ledger, generation=5)
    assert [item.member_id for item in remaining] == [
        item.member_id for item in due if item.member_id != due[0].member_id
    ]

def test_descendant_retention_assessment_completes_parent_due_item():
    ledger = _ledger_for_two_members()
    tracker = RetentionTracker(interval_generations=3)
    due = tracker.due_from_ledger(ledger, generation=5)
    parent_due = due[0]

    tracker.record(
        RetentionDue(
            member_id="child-a",
            skill_id=parent_due.skill_id,
            source_phase_id=parent_due.source_phase_id,
            demonstrated_generation=parent_due.demonstrated_generation,
            due_generation=parent_due.due_generation,
            source_member_id=parent_due.member_id,
        ),
        assessment_phase_id="phase-retention",
        assessment_generation=5,
        retained=True,
    )

    remaining = tracker.due_from_ledger(ledger, generation=5)
    assert all(item.member_id != parent_due.member_id for item in remaining)


def test_retention_metadata_does_not_cross_assign_skills_between_members():
    due = (
        RetentionDue("member-a", "skill-a", "phase-a", 1, 6),
        RetentionDue("member-b", "skill-b", "phase-a", 2, 7),
        RetentionDue("member-c", "skill-c", "phase-b", 3, 8),
    )
    selection = ReintroductionSelection("phase-a", ("skill-a", "skill-b"), 7)
    population = SimpleNamespace(members=(
        SimpleNamespace(member_id="child-a", parent_ids=("member-a",)),
        SimpleNamespace(member_id="child-b", parent_ids=("member-b",)),
        SimpleNamespace(member_id="child-c", parent_ids=("member-c",)),
    ))

    metadata = CurriculumTrainingOrchestrator._retention_due_metadata(
        due, selection, population
    )

    assert {(item["member_id"], item["skill_id"]) for item in metadata} == {
        ("child-a", "skill-a"),
        ("child-b", "skill-b"),
    }
    assert {item["source_member_id"] for item in metadata} == {"member-a", "member-b"}
    assert {item["due_generation"] for item in metadata} == {6, 7}

def test_retention_metadata_follows_older_ancestors_not_only_direct_parents():
    due = (RetentionDue("old-demonstrator", "skill-a", "phase-a", 1, 6),)
    selection = ReintroductionSelection("phase-a", ("skill-a",), 7)
    population = SimpleNamespace(members=(
        SimpleNamespace(member_id="current-child", parent_ids=("recent-parent",)),
    ))
    genealogy = SimpleNamespace(ancestors=lambda member_id: (
        SimpleNamespace(member_id="old-demonstrator"),
        SimpleNamespace(member_id="recent-parent"),
    ))

    metadata = CurriculumTrainingOrchestrator._retention_due_metadata(
        due, selection, population, genealogy
    )

    assert metadata == [{
        "member_id": "current-child",
        "source_member_id": "old-demonstrator",
        "skill_id": "skill-a",
        "source_phase_id": "phase-a",
        "demonstrated_generation": 1,
        "due_generation": 6,
    }]


def test_phase_variation_preserves_existing_curriculum_metadata():
    phase = create_simple_route_phase()
    phase.metadata["curriculum"] = {
        "cohort": "evaluation",
        "skills": [{"skill_id": "open-door", "objective_ids": ["door-opened"]}],
        "transfer_from_phase_id": "phase-source",
    }

    variant = PhaseVariationGenerator().generate(
        phase, seed=42, variation_index=1, difficulty=0.5
    ).variant

    curriculum = variant.metadata["curriculum"]
    assert curriculum["cohort"] == "evaluation"
    assert curriculum["skills"] == phase.metadata["curriculum"]["skills"]
    assert curriculum["transfer_from_phase_id"] == "phase-source"
    assert curriculum["source_phase_id"] == phase.phase_id


def test_dataset_split_rejects_same_phase_identity_pointing_to_two_sources():
    first = create_simple_route_phase()
    first.phase_id = "duplicate-phase"
    first.metadata["curriculum"] = {"source_phase_id": "source-a"}
    second = deepcopy(first)
    second.metadata["curriculum"]["source_phase_id"] = "source-b"
    other = deepcopy(first)
    other.phase_id = "other-phase"
    other.metadata["curriculum"]["source_phase_id"] = "source-c"

    with pytest.raises(ValueError, match="fontes diferentes"):
        PhaseDatasetSplitter().split((first, second, other), seed=9)

def test_final_curriculum_metadata_is_written_to_a_checkpoint():
    phase = create_simple_route_phase()
    episode = SimpleNamespace(
        phase=phase,
        status="success",
        objectives=SimpleNamespace(statuses={}),
    )
    member = SimpleNamespace(member_id="member-a", episode=episode, generation=0)
    initial = SimpleNamespace(members=[member], metadata={}, generation=0)
    final_population = SimpleNamespace(members=[member], metadata={}, generation=1)

    class Checkpoints:
        def __init__(self):
            self.calls = []

        def save(self, checkpoint_id, population, **kwargs):
            self.calls.append((checkpoint_id, population, kwargs))

    checkpoints = Checkpoints()
    stagnation = SimpleNamespace(is_stagnant=False)
    cycle = SimpleNamespace(
        next_population=final_population,
        evaluation=SimpleNamespace(ranked=(SimpleNamespace(completed=True),)),
        stagnation=stagnation,
    )
    coordinator = SimpleNamespace(
        checkpoints=checkpoints,
        genealogy=object(),
        history=[],
        run_generation=lambda population, seed, parallel: cycle,
    )
    orchestrator = CurriculumTrainingOrchestrator(
        coordinator,
        phase_provider=lambda difficulty, generation, seed: phase,
    )

    result = orchestrator.run(initial, generation_count=1, seed=11)

    assert result.final_population is final_population
    assert len(checkpoints.calls) == 1
    checkpoint_id, saved_population, metadata = checkpoints.calls[0]
    assert checkpoint_id == "curriculum-final-generation-0001"
    assert saved_population.metadata["curriculum_scheduler"]["current"] == 0.0
    assert "curriculum_skill_ledger" in saved_population.metadata
    assert metadata["stagnation"] is stagnation


def test_curriculum_restore_rejects_non_boolean_retention_and_transfer_flags():
    with pytest.raises(ValueError, match="retained serializado"):
        RetentionTracker.from_dict({
            "interval_generations": 3,
            "observations": [{"retained": "false"}],
        })
    with pytest.raises(ValueError, match="booleanos"):
        TransferTracker.from_dict({
            "observations": [{
                "source_demonstrated": "false",
                "transferred": False,
            }],
        })
