from neural_link_game.domain.phase_validation import PhaseValidator
from neural_link_game.examples.reference_maps import (
    create_alternative_route_phase,
    create_compound_interaction_phase,
    create_exploration_return_phase,
    create_simple_route_phase,
)


def test_all_reference_phases_pass_semantic_validation():
    validator = PhaseValidator()
    phases = (
        create_simple_route_phase(),
        create_alternative_route_phase(),
        create_exploration_return_phase(),
        create_compound_interaction_phase(),
    )

    for phase in phases:
        result = validator.validate(phase)
        assert result.is_valid, (phase.phase_id, [issue.message for issue in result.errors])


def test_agent_relative_rule_target_is_valid():
    phase = create_compound_interaction_phase()
    result = PhaseValidator().validate(phase)
    assert not any(
        issue.code == "rule.target" and issue.entity_id == "guard"
        for issue in result.issues
    )
