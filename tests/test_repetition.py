import pytest

from neural_link_game.evolution.planning import (
    ContextualPlanning,
    PlanIntent,
    TargetKnowledge,
)
from neural_link_game.evolution.repetition import (
    REPETITION_WINDOW,
    RepetitionKind,
    RepetitionTracker,
    build_action_assessment,
)


def _walk(tracker, cell, **kwargs):
    kwargs.setdefault("movement_command", True)
    kwargs.setdefault("novel_for_individual", False)
    return tracker.observe(cell, **kwargs)


def test_novel_cell_for_the_individual_is_never_repetitive():
    tracker = RepetitionTracker((0, 0))
    verdict = _walk(tracker, (1, 0), novel_for_individual=True)
    assert verdict.kind == RepetitionKind.NOVEL_CELL
    assert not verdict.repeated_known_unproductive_behavior
    assert verdict.novel


def test_novel_cell_requires_moving():
    tracker = RepetitionTracker((0, 0))
    with pytest.raises(ValueError):
        _walk(tracker, (0, 0), novel_for_individual=True)


def test_stationary_without_command_is_neutral_for_d9():
    tracker = RepetitionTracker((0, 0))
    verdict = _walk(tracker, (0, 0), movement_command=False)
    assert verdict.kind == RepetitionKind.STATIONARY
    assert not verdict.repeated_known_unproductive_behavior
    assert verdict.neutral


def test_command_without_cell_change_is_obstructed_and_neutral():
    tracker = RepetitionTracker((0, 0))
    verdict = _walk(tracker, (0, 0), movement_command=True)
    assert verdict.kind == RepetitionKind.OBSTRUCTED
    assert not verdict.repeated_known_unproductive_behavior
    assert verdict.neutral


def test_reentry_within_last_ten_steps_is_neutral_without_contextual_proof():
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)
    verdict = _walk(tracker, (0, 0))
    assert verdict.kind == RepetitionKind.REENTRY
    assert verdict.neutral
    assert not verdict.repeated_known_unproductive_behavior


def test_reentry_becomes_repetitive_only_with_explicit_contextual_proof():
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)
    verdict = _walk(tracker, (0, 0), confirmed_unproductive_repetition=True)
    assert verdict.kind == RepetitionKind.CONFIRMED_UNPRODUCTIVE
    assert verdict.repeated_known_unproductive_behavior


def test_return_to_known_cell_outside_the_window_is_neutral():
    tracker = RepetitionTracker((0, 0))
    for i in range(1, REPETITION_WINDOW + 1):
        _walk(tracker, (i, 0), novel_for_individual=True)
    # (0, 0) saiu da janela de 10 passos: conhecida, mas sem prova de laço.
    verdict = _walk(tracker, (0, 0))
    assert verdict.kind == RepetitionKind.NEUTRAL
    assert verdict.neutral
    assert not verdict.repeated_known_unproductive_behavior


def test_stationary_steps_consume_window_slots():
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)
    for _ in range(REPETITION_WINDOW):
        _walk(tracker, (1, 0), movement_command=False)
    verdict = _walk(tracker, (0, 0))
    assert verdict.kind == RepetitionKind.NEUTRAL


def test_new_information_and_known_plan_coherence_are_not_repetitive():
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)
    informative = _walk(tracker, (0, 0), produced_new_information=True)
    assert informative.kind == RepetitionKind.NEW_INFORMATION
    assert not informative.repeated_known_unproductive_behavior
    coherent = _walk(tracker, (1, 0), coherent_with_known_plan=True)
    assert coherent.kind == RepetitionKind.COHERENT_WITH_PLAN
    assert not coherent.repeated_known_unproductive_behavior


def test_only_confirmed_repetition_invalidates_plan_consistency():
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)
    loop = _walk(tracker, (0, 0), confirmed_unproductive_repetition=True)
    assessment = build_action_assessment(tick=1, verdict=loop, plan_consistent=True)
    assert not assessment.consistent_with_plan
    assert assessment.repeated_known_unproductive_behavior

    novel = _walk(tracker, (0, 1), novel_for_individual=True)
    assessment = build_action_assessment(tick=2, verdict=novel, plan_consistent=True)
    assert assessment.consistent_with_plan
    assert assessment.entered_unknown_area


def test_tracker_and_planner_penalize_only_ten_consecutive_loop_steps():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="claim to explore unknown while circling",
        declared_at_step=0,
        target_ref="cell:9",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)  # passo inédito, fora do plano

    cells = [(0, 0), (1, 0)] * 5
    penalties = []
    for tick, cell in enumerate(cells, start=1):
        verdict = _walk(tracker, cell, confirmed_unproductive_repetition=True)
        result = planner.assess(build_action_assessment(
            tick=tick, verdict=verdict, plan_consistent=True,
        ))
        penalties.append(result.penalty_delta)

    assert penalties[:-1] == [0] * 9
    assert penalties[-1] == -1


def test_obstructed_step_in_the_middle_prevents_the_penalty():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="known area without evidence",
        declared_at_step=0,
        target_ref="cell:9",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    tracker = RepetitionTracker((0, 0))
    _walk(tracker, (1, 0), novel_for_individual=True)

    results = []
    for tick in range(1, 11):
        if tick == 5:
            verdict = _walk(tracker, tracker.current_cell, movement_command=True)
        else:
            target = (0, 0) if tracker.current_cell == (1, 0) else (1, 0)
            verdict = _walk(tracker, target)
        results.append(planner.assess(build_action_assessment(
            tick=tick, verdict=verdict, plan_consistent=True,
        )))
    assert all(r.penalty_delta == 0 for r in results)


def test_invalid_arguments_are_rejected():
    with pytest.raises(TypeError):
        RepetitionTracker([0, 0])
    with pytest.raises(ValueError):
        RepetitionTracker((0, 0), window=0)
    tracker = RepetitionTracker((0, 0))
    with pytest.raises(TypeError):
        tracker.observe((1, 0), movement_command=1, novel_for_individual=False)



def test_replanning_alone_does_not_count_as_purpose_or_clear_d9_streak():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="first intention",
        declared_at_step=0,
        target_ref="cell:9",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    for tick in range(1, 6):
        result = planner.assess(ActionAssessment(
            tick=tick,
            repeated_known_unproductive_behavior=True,
        ))
        assert not result.purposeful
        assert result.unproductive_streak == tick
        assert result.penalty_delta == 0

    planner.declare_plan(PlanIntent(
        purpose="new intention",
        declared_at_step=5,
        target_ref="cell:8",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    changed_plan = planner.assess(ActionAssessment(tick=6))
    assert not changed_plan.purposeful
    assert changed_plan.reason == "replanned_without_action_evidence"
    assert changed_plan.unproductive_streak == 5
    assert changed_plan.penalty_delta == 0

    for tick in range(7, 12):
        result = planner.assess(ActionAssessment(
            tick=tick,
            repeated_known_unproductive_behavior=True,
        ))
    assert result.unproductive_streak == 0
    assert result.penalty_delta == -1
    assert planner.total_penalties == 1


def test_replanning_with_real_exploration_evidence_clears_d9_streak():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="first intention",
        declared_at_step=0,
        target_ref="cell:9",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    for tick in range(1, 4):
        planner.assess(ActionAssessment(
            tick=tick,
            repeated_known_unproductive_behavior=True,
        ))
    planner.declare_plan(PlanIntent(
        purpose="explore",
        declared_at_step=3,
    ))
    result = planner.assess(ActionAssessment(
        tick=4,
        consistent_with_plan=True,
    ))
    assert result.purposeful
    assert result.reason == "exploring_within_declared_plan"
    assert result.unproductive_streak == 0
    assert result.penalty_delta == 0
