"""Criação de regras configuráveis a partir de propriedades JSON."""

from typing import Any

from neural_link_game.domain.scenario_components import RuleSetComponent, ScenarioRule, ScenarioState
from neural_link_game.engine.scenario import (
    ActivateEntityAction,
    EmitScenarioEventAction,
    EventCondition,
    InventoryCondition,
    OpenDoorAction,
    PickupEntityAction,
    DropCarriedAction,
    PushEntityAction,
    NeutralizeEntityAction,
    ProximityCondition,
    SetScenarioStateAction,
)


class ScenarioRuleFactory:
    def build(self, definitions: list[dict[str, Any]]) -> RuleSetComponent:
        rules: list[ScenarioRule] = []
        for definition in definitions:
            condition_data = definition["condition"]
            condition_type = condition_data["type"]
            if condition_type == "proximity":
                condition = ProximityCondition(
                    target_entity_id=condition_data["target_entity_id"],
                    radius=float(condition_data["radius"]),
                )
            elif condition_type == "event":
                condition = EventCondition(
                    event_name=condition_data["event_name"],
                    source_entity_id=condition_data.get("source_entity_id"),
                )
            elif condition_type == "has_item":
                condition = InventoryCondition(item_id=condition_data["item_id"])
            else:
                raise ValueError(f"Condição desconhecida: {condition_type}")

            actions = tuple(self._build_action(item) for item in definition["actions"])
            rules.append(
                ScenarioRule(
                    condition=condition,
                    actions=actions,
                    once=bool(definition.get("once", True)),
                )
            )
        return RuleSetComponent(rules)

    @staticmethod
    def _build_action(data: dict[str, Any]):
        action_type = data["type"]
        if action_type == "set_state":
            return SetScenarioStateAction(ScenarioState(data["state"]))
        if action_type == "emit_event":
            return EmitScenarioEventAction(
                event_name=data["event_name"],
                payload=dict(data.get("payload", {})),
            )
        if action_type == "open_door":
            return OpenDoorAction(
                door_entity_id=data["door_entity_id"],
                is_open=bool(data.get("is_open", True)),
            )
        if action_type == "activate_entity":
            return ActivateEntityAction(
                target_entity_id=data["target_entity_id"],
                enabled=bool(data.get("enabled", True)),
            )
        if action_type == "pickup":
            return PickupEntityAction()
        if action_type == "drop_carried":
            return DropCarriedAction()
        if action_type == "push":
            return PushEntityAction(
                target_entity_id=data["target_entity_id"],
                impulse=float(data.get("impulse", 1.0)),
            )
        if action_type == "neutralize":
            return NeutralizeEntityAction(target_entity_id=data["target_entity_id"])
        raise ValueError(f"Ação desconhecida: {action_type}")
