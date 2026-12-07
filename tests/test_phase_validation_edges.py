"""Cobertura das regras semânticas, rotas e referências de fases."""

from neural_link_game.domain.elements import ElementCatalog
from neural_link_game.domain.objectives import (
    ObjectiveCondition, ObjectiveDefinition, ObjectiveGraph, ObjectiveKind,
)
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity
from neural_link_game.domain.phase_validation import PhaseValidator
from neural_link_game.examples.reference_maps import create_simple_route_phase


def _codes(issues):
    return {issue.code for issue in issues}


def test_validator_reports_structure_errors_and_non_blocking_warnings():
    phase = create_simple_route_phase()
    phase.schema_version = 2
    result = PhaseValidator().validate(phase)
    assert result.is_valid is False
    assert [issue.code for issue in result.errors] == ["phase.structure"]

    empty = PhaseDocument("empty", "Empty")
    warning_result = PhaseValidator().validate(empty)
    assert warning_result.is_valid is True
    assert _codes(warning_result.issues) == {"phase.no_start", "phase.no_goal"}


def test_validator_reports_unknown_element_type():
    phase = create_simple_route_phase()
    phase.entities.append(PhaseEntity("mystery", "not-in-catalog"))

    result = PhaseValidator().validate(phase)

    assert "element.unknown_type" in _codes(result.errors)


def test_property_validator_covers_type_minimum_choice_and_color_rules():
    validator = PhaseValidator()
    phase = create_simple_route_phase()
    catalog = ElementCatalog()

    trap = PhaseEntity("trap", "trap", properties={"radius": 0.005, "trigger": "contact"})
    trap.properties["trigger"] = 7
    issues = validator._validate_properties(trap, catalog.get("trap"), phase)
    assert "property.type" in _codes(issues)
    assert "property.minimum" in _codes(issues)

    trap.properties["trigger"] = "unknown"
    issues = validator._validate_properties(trap, catalog.get("trap"), phase)
    assert "property.choice" in _codes(issues)

    floor = PhaseEntity("floor", "floor", properties={"width": 1.0, "height": 1.0, "color": "red"})
    issues = validator._validate_properties(floor, catalog.get("floor"), phase)
    assert "property.color" in _codes(issues)


def test_route_validation_reports_short_duplicate_invalid_and_out_of_bounds_points():
    validator = PhaseValidator()
    phase = create_simple_route_phase()
    definition = ElementCatalog().get("moving_obstacle")

    short = PhaseEntity(
        "moving", "moving_obstacle",
        properties={"width": 2.0, "height": 1.0, "route": []},
    )
    assert "route.too_short" in _codes(
        validator._validate_properties(short, definition, phase)
    )

    invalid = PhaseEntity(
        "moving", "moving_obstacle",
        properties={
            "width": 2.0,
            "height": 1.0,
            "route": [{"x": True, "y": 1.0}, {"x": 0.0, "y": 1.0}],
        },
    )
    issues = validator._validate_properties(invalid, definition, phase)
    assert {"route.invalid_point", "route.points_not_distinct", "route.out_of_bounds"} <= _codes(issues)


def test_enemy_property_validation_covers_fov_and_patrol_route():
    validator = PhaseValidator()
    phase = create_simple_route_phase()
    enemy = PhaseEntity(
        "enemy", "enemy",
        properties={"behavior": "patrol", "route": [], "radius": 0.4},
    )
    enemy.properties["fov_degrees"] = float("inf")
    issues = validator._validate_properties(enemy, ElementCatalog().get("enemy"), phase)
    assert {"enemy.fov_range", "route.too_short"} <= _codes(issues)

    enemy.properties["behavior"] = "guard"
    enemy.properties["route"] = [{"x": 1.0, "y": 1.0}]
    issues = validator._validate_properties(enemy, ElementCatalog().get("enemy"), phase)
    assert "route.too_short" not in _codes(issues)


def test_reference_validation_covers_doors_teleporters_and_enemy_behaviors():
    validator = PhaseValidator()
    door = PhaseEntity("door", "door", properties={"key_id": "red"})
    teleporter = PhaseEntity("portal", "teleporter", properties={"target_entity_id": "missing"})
    pursuer = PhaseEntity(
        "pursuer", "enemy",
        properties={"behavior": "pursue", "target_entity_id": "missing"},
    )
    guard = PhaseEntity(
        "guard", "enemy",
        properties={
            "behavior": "guard",
            "target_entity_id": "$agent",
            "guard_target_id": "missing",
        },
    )
    by_id = {item.entity_id: item for item in (door, teleporter, pursuer, guard)}

    assert "reference.door_key_pair" in _codes(validator._validate_references(door, by_id))
    assert "reference.teleporter_target" in _codes(
        validator._validate_references(teleporter, by_id)
    )
    assert "reference.enemy_target" in _codes(validator._validate_references(pursuer, by_id))
    assert "reference.enemy_target" in _codes(validator._validate_references(guard, by_id))


def test_rule_validator_covers_invalid_conditions_and_action_contracts():
    validator = PhaseValidator()
    entity = PhaseEntity("source", "crate", properties={
        "rules": [
            "not-an-object",
            {},
            {
                "once": "yes",
                "condition": {"type": "proximity", "target_entity_id": "missing", "radius": True},
                "actions": [
                    None,
                    {"type": "set_state", "state": "unknown"},
                    {"type": "emit_event", "event_name": "", "payload": []},
                    {"type": "open_door", "is_open": "yes", "door_entity_id": "missing"},
                    {"type": "activate_entity", "enabled": "yes", "target_entity_id": "missing"},
                    {"type": "push", "target_entity_id": "missing", "impulse": -1},
                    {"type": "neutralize", "target_entity_id": "missing"},
                    {"type": "unknown"},
                ],
            },
            {
                "condition": {"type": "has_item", "item_id": ""},
                "actions": [{"type": "pickup"}, {"type": "drop_carried"}],
            },
            {
                "condition": {"type": "event", "source_entity_id": "missing", "event_name": ""},
                "actions": [{"type": "emit_event", "event_name": "done", "payload": {}}],
            },
            {
                "condition": {"type": "unsupported"},
                "actions": [{"type": "activate_entity", "target_entity_id": "source"}],
            },
        ]
    })
    issues = validator._validate_rules(entity, {"source": entity})
    codes = _codes(issues)

    assert {
        "rule.invalid", "rule.structure", "rule.once", "rule.target", "rule.radius",
        "rule.action_invalid", "rule.state", "rule.event_action", "rule.payload",
        "rule.door_state", "rule.door_reference", "rule.enabled", "rule.entity_reference",
        "rule.interaction_reference", "rule.push_impulse", "rule.action_type",
        "rule.inventory_item", "rule.event_source", "rule.event", "rule.condition_type",
    } <= codes


def test_rule_validator_rejects_non_list_rules():
    entity = PhaseEntity("source", "crate", properties={"rules": "invalid"})
    issues = PhaseValidator()._validate_rules(entity, {"source": entity})
    assert _codes(issues) == {"rules.invalid"}


def test_rule_validator_rejects_invalid_structure_before_actions():
    entity = PhaseEntity("source", "crate", properties={
        "rules": [{"condition": [], "actions": []}]
    })
    issues = PhaseValidator()._validate_rules(entity, {"source": entity})
    assert _codes(issues) == {"rule.structure"}



def test_objective_validator_covers_targets_conditions_durations_and_cycles():
    phase = create_simple_route_phase()
    phase.objectives = ObjectiveGraph(objectives=[
        ObjectiveDefinition(
            "reach",
            ObjectiveKind.REACH,
            target_entity_id="missing",
            duration_seconds=True,
            prerequisites=("collect",),
            preconditions=(
                ObjectiveCondition("unsupported", target_entity_id="missing"),
                ObjectiveCondition("elapsed_time", duration_seconds=True),
                ObjectiveCondition("event", event_name=""),
                ObjectiveCondition("proximity", radius=0),
            ),
        ),
        ObjectiveDefinition(
            "collect",
            ObjectiveKind.COLLECT,
            target_entity_id="start",
            prerequisites=("reach",),
        ),
        ObjectiveDefinition(
            "transport",
            ObjectiveKind.TRANSPORT,
            target_entity_id="missing-item",
            destination_entity_id="missing-destination",
        ),
        ObjectiveDefinition("survive", ObjectiveKind.SURVIVE, duration_seconds=0),
    ])

    result = PhaseValidator().validate(phase)

    assert {
        "objective.duration",
        "objective.target",
        "objective.collect_target",
        "objective.transport_item",
        "objective.transport_destination",
        "objective.survive_duration",
        "objective.condition_type",
        "objective.condition_target",
        "objective.condition_duration",
        "objective.condition_event",
        "objective.condition_radius",
        "objective.dependency_cycle",
    } <= _codes(result.errors)


def test_matches_type_rejects_boolean_numbers_and_unknown_types():
    matches = PhaseValidator._matches_type
    assert matches(1.5, "number")
    assert not matches(True, "number")
    assert matches(1, "integer")
    assert not matches(True, "integer")
    assert matches(False, "boolean")
    assert matches("text", "string")
    assert matches([], "array")
    assert matches({}, "object")
    assert not matches("text", "unknown")



def test_key_and_door_must_form_one_unique_bidirectional_pair():
    validator = PhaseValidator()
    door_without_id = PhaseEntity("door-empty", "door", properties={})
    key_without_door = PhaseEntity("key-orphan", "key", properties={"key_id": "orphan"})
    assert "reference.key_id_required" in _codes(
        validator._validate_references(door_without_id, {"door-empty": door_without_id})
    )
    assert "reference.key_door_pair" in _codes(
        validator._validate_references(key_without_door, {"key-orphan": key_without_door})
    )

    door = PhaseEntity("door-red", "door", properties={"key_id": "red"})
    key_a = PhaseEntity("key-red-a", "key", properties={"key_id": "red"})
    key_b = PhaseEntity("key-red-b", "key", properties={"key_id": "red"})
    by_id = {item.entity_id: item for item in (door, key_a, key_b)}
    assert "reference.door_key_pair" in _codes(validator._validate_references(door, by_id))
    assert "reference.key_door_pair" in _codes(validator._validate_references(key_a, by_id))
