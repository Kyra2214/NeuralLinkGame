from neural_link_game.evolution.planning import (
    ActionAssessment,
    ContextualPlanning,
    PlanIntent,
    TargetKnowledge,
)


def test_unknown_target_allows_crossing_known_red_cells_without_penalty():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="investigate an unannounced area",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))

    # D9: atravessar células conhecidas não é repetição comprovada.
    for tick in range(1, 11):
        result = planner.assess(ActionAssessment(
            tick=tick,
            consistent_with_plan=True,
        ))
        assert result.penalty_delta == 0
        assert result.purposeful
        assert result.reason == "exploring_unknown_target"


def test_unknown_target_loop_is_not_purposeful_and_is_penalized_after_ten():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="circle while claiming to explore unknown",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))

    for tick in range(1, 10):
        result = planner.assess(ActionAssessment(
            tick=tick,
            consistent_with_plan=True,
            repeated_known_unproductive_behavior=True,
        ))
        assert not result.purposeful
        assert result.penalty_delta == 0

    result = planner.assess(ActionAssessment(
        tick=10,
        consistent_with_plan=True,
        repeated_known_unproductive_behavior=True,
    ))
    assert result.penalty_delta == -1
    assert result.reason == "penalty_for_aimless_repetition"


def test_neutral_action_resets_the_streak_requiring_ten_consecutive_repetitions():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="go to an already known area",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    for tick in range(1, 10):
        planner.assess(ActionAssessment(
            tick=tick,
            repeated_known_unproductive_behavior=True,
        ))
    neutral = planner.assess(ActionAssessment(tick=10))
    assert neutral.reason == "insufficient_evidence_no_penalty"
    assert neutral.unproductive_streak == 0

    planner.declare_plan(PlanIntent(
        purpose="go to an already known area",
        declared_at_step=10,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    for tick in range(11, 20):
        result = planner.assess(ActionAssessment(
            tick=tick,
            repeated_known_unproductive_behavior=True,
        ))
        assert result.penalty_delta == 0
    result = planner.assess(ActionAssessment(
        tick=20,
        repeated_known_unproductive_behavior=True,
    ))
    assert result.penalty_delta == -1


def test_known_target_without_evidence_is_penalized_only_after_ten_aimless_turns():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="go to an already known area",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.KNOWN,
    ))

    for tick in range(1, 10):
        result = planner.assess(ActionAssessment(
            tick=tick,
            consistent_with_plan=True,
            repeated_known_unproductive_behavior=True,
        ))
        assert result.penalty_delta == 0

    result = planner.assess(ActionAssessment(
        tick=10,
        consistent_with_plan=True,
        repeated_known_unproductive_behavior=True,
    ))
    assert result.penalty_delta == -1
    assert result.reason == "penalty_for_aimless_repetition"


def test_known_destination_with_learned_evidence_is_not_penalized():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="reach a known location for a learned need",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.KNOWN,
        evidence_refs=("knowledge:need-17",),
    ))

    for tick in range(1, 11):
        result = planner.assess(ActionAssessment(
            tick=tick,
            consistent_with_plan=True,
            repeated_known_unproductive_behavior=True,
        ))
        assert result.penalty_delta == 0
        assert result.purposeful


def test_fleeing_observed_threat_is_purposeful_even_when_destination_is_known():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="leave immediate danger",
        declared_at_step=0,
        target_ref="area:A5",
        target_knowledge=TargetKnowledge.KNOWN,
    ))

    result = planner.assess(ActionAssessment(
        tick=1,
        consistent_with_plan=True,
        responded_to_observed_threat=True,
        repeated_known_unproductive_behavior=True,
    ))
    assert result.penalty_delta == 0
    assert result.reason == "responding_to_observed_threat"


def test_replanning_is_allowed_mid_window_and_does_not_itself_penalize():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="first plan",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.KNOWN,
    ))
    planner.assess(ActionAssessment(
        tick=1,
        repeated_known_unproductive_behavior=True,
    ))

    planner.declare_plan(PlanIntent(
        purpose="change direction to explore unknown",
        declared_at_step=1,
        target_ref="cell:7",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))
    result = planner.assess(ActionAssessment(
        tick=2,
        consistent_with_plan=True,
        repeated_known_unproductive_behavior=True,
    ))
    assert result.penalty_delta == 0
    assert result.purposeful


def test_no_discovery_alone_is_not_enough_to_apply_penalty():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="careful exploration",
        declared_at_step=0,
        target_ref="area:unknown",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))

    for tick in range(1, 11):
        result = planner.assess(ActionAssessment(tick=tick))
        assert result.penalty_delta == 0


def test_plan_requires_redeclaration_after_ten_turns():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="explore unknown",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))
    for tick in range(1, 11):
        planner.assess(ActionAssessment(tick=tick, consistent_with_plan=True))
    assert planner.needs_plan


def test_collective_announcement_can_turn_unknown_target_into_known_mid_plan():
    planner = ContextualPlanning()
    planner.declare_plan(PlanIntent(
        purpose="investigate a previously unknown area",
        declared_at_step=0,
        target_ref="cell:5",
        target_knowledge=TargetKnowledge.UNKNOWN,
    ))

    first = planner.assess(ActionAssessment(
        tick=1,
        consistent_with_plan=True,
    ))
    assert first.purposeful

    # O indivíduo recebeu a mensagem coletiva. A partir daqui o destino já
    # não é desconhecido para ele; sem outra justificativa, a repetição pode
    # ser avaliada como improdutiva.
    result = planner.assess(ActionAssessment(
        tick=2,
        consistent_with_plan=True,
        repeated_known_unproductive_behavior=True,
        current_target_knowledge=TargetKnowledge.KNOWN,
    ))
    assert not result.purposeful
    assert result.reason == "repeated_known_behavior_without_purpose"
    assert result.penalty_delta == 0
