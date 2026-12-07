"""Despacho universal de tentativas de interação."""
from math import hypot
from collections.abc import Callable

from neural_link_game.domain.interaction_contract import (
    InteractionAttempt, InteractionResult, InteractionSurface, InteractionTool,
)
from neural_link_game.domain.interactions import Collectible, Inventory


class InteractionSystem:
    """Resolve tentativas via handlers extensíveis, sem whitelist de objetos."""

    def __init__(self) -> None:
        self._handlers: dict[str, Callable] = {}

    def register(self, action_id: str, handler: Callable) -> None:
        if not isinstance(action_id, str) or not action_id.strip():
            raise ValueError("action_id não pode ser vazio.")
        if not callable(handler):
            raise TypeError("handler precisa ser chamável.")
        if action_id in self._handlers:
            raise ValueError(f"Handler já registrado para {action_id}.")
        self._handlers[action_id] = handler

    def attempt(self, world, attempt: InteractionAttempt) -> InteractionResult:
        try:
            actor = world.get_entity(attempt.actor_entity_id)
            target = world.get_entity(attempt.target_entity_id)
        except KeyError:
            result = InteractionResult("unsupported", evidence={"reason": "entity_missing"})
            self._emit(world, attempt, result)
            return result
        if not actor.enabled or not target.enabled:
            result = InteractionResult("unsupported", evidence={"reason": "entity_disabled"})
            self._emit(world, attempt, result)
            return result
        surface = target.components.try_get(InteractionSurface)
        handler = self._handlers.get(attempt.action_id)
        if surface is None or attempt.action_id not in surface.capabilities or handler is None:
            result = InteractionResult("unsupported", evidence={"reason": "capability_unavailable"})
            self._emit(world, attempt, result)
            return result
        if attempt.tool_entity_id is not None:
            try:
                tool_entity = world.get_entity(attempt.tool_entity_id)
            except KeyError:
                result = InteractionResult("failed", evidence={"reason": "tool_missing"})
                self._emit(world, attempt, result)
                return result
            tool = tool_entity.components.try_get(InteractionTool)
            inventory = actor.components.try_get(Inventory)
            collectible = tool_entity.components.try_get(Collectible)
            inventory_item_id = collectible.item_id if collectible is not None else tool_entity.entity_id
            if (
                not tool_entity.enabled or tool is None or inventory is None
                or not inventory.contains(inventory_item_id)
                or attempt.action_id not in tool.capabilities
            ):
                result = InteractionResult("failed", evidence={"reason": "tool_unavailable"})
                self._emit(world, attempt, result)
                return result
            reach = min(float(surface.reach), float(tool.reach))
        else:
            reach = float(surface.reach)
        offset = target.transform.position - actor.transform.position
        if hypot(offset.x, offset.y) > reach:
            result = InteractionResult("failed", evidence={"reason": "out_of_reach", "reach": reach})
            self._emit(world, attempt, result)
            return result
        result = handler(world, attempt)
        if not isinstance(result, InteractionResult):
            raise TypeError("Handler de interação deve retornar InteractionResult.")
        self._emit(world, attempt, result)
        return result

    @staticmethod
    def _emit(world, attempt: InteractionAttempt, result: InteractionResult) -> None:
        world.emit_event(
            "interaction.resolved",
            {
                "actor_entity_id": attempt.actor_entity_id,
                "target_entity_id": attempt.target_entity_id,
                "action_id": attempt.action_id,
                "tool_entity_id": attempt.tool_entity_id,
                "status": result.status,
                "consequence": dict(result.consequence),
                "evidence": dict(result.evidence),
            },
        )
