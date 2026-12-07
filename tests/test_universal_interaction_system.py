"""Testes do contrato universal de tentativas de interação."""
import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.interaction_contract import (
    InteractionAttempt, InteractionResult, InteractionSurface, InteractionTool,
)
from neural_link_game.domain.interactions import Collectible, Inventory
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.interaction_system import InteractionSystem
from neural_link_game.engine.world import World


def entity(entity_id, entity_type="object"):
    return WorldEntity(entity_id, entity_type, Transform2D(position=Vector2()))


def test_interaction_dispatch_is_extensible_and_emits_one_generic_result():
    world = World()
    actor, target, tool = entity("agent", "individual"), entity("door"), entity("tool", "item")
    actor.add_component(Inventory({"tool-item"}))
    target.add_component(InteractionSurface({"unlock", "damage"}, reach=2.0))
    tool.add_component(Collectible("tool-item"))
    tool.add_component(InteractionTool({"unlock", "damage"}, power=3.0, reach=2.0))
    for item in (actor, target, tool):
        world.add_entity(item)

    system = InteractionSystem()
    system.register(
        "unlock",
        lambda current_world, attempt: InteractionResult(
            "success", consequence={"opened": True}, evidence={"method": "tool"}
        ),
    )
    attempt = InteractionAttempt("agent", "door", "unlock", "tool")
    result = system.attempt(world, attempt)

    assert result.status == "success"
    assert result.consequence == {"opened": True}
    events = [event for event in world.events.dispatch_pending() if event.name == "interaction.resolved"]
    assert len(events) == 1
    assert events[0].payload["action_id"] == "unlock"
    assert events[0].payload["tool_entity_id"] == "tool"


def test_interaction_without_matching_tool_fails_without_calling_handler():
    world = World()
    actor, target, tool = entity("agent", "individual"), entity("target"), entity("tool", "item")
    actor.add_component(Inventory())
    target.add_component(InteractionSurface({"damage"}))
    tool.add_component(InteractionTool({"unlock"}))
    for item in (actor, target, tool):
        world.add_entity(item)
    called = []
    system = InteractionSystem()
    system.register("damage", lambda w, a: called.append(a) or InteractionResult("success"))

    result = system.attempt(world, InteractionAttempt("agent", "target", "damage", "tool"))
    assert result.status == "failed"
    assert called == []


def test_interaction_unknown_capability_is_reported_not_executed():
    world = World()
    actor, target = entity("agent", "individual"), entity("target")
    target.add_component(InteractionSurface({"push"}))
    world.add_entity(actor)
    world.add_entity(target)
    system = InteractionSystem()
    result = system.attempt(world, InteractionAttempt("agent", "target", "unknown"))
    assert result.status == "unsupported"
    assert result.evidence["reason"] == "capability_unavailable"


def test_interaction_contract_rejects_invalid_values():
    with pytest.raises(ValueError):
        InteractionAttempt("", "target", "open")
    with pytest.raises(ValueError):
        InteractionAttempt("agent", "target", "")
    with pytest.raises(ValueError):
        InteractionTool({"damage"}, power=-1)
    with pytest.raises(ValueError):
        InteractionResult("maybe")


def test_interaction_attempt_respects_target_and_tool_reach():
    world = World()
    actor = entity("agent", "individual")
    target = WorldEntity("target", "object", Transform2D(position=Vector2(4.0, 0.0)))
    tool = entity("tool", "item")
    actor.add_component(Inventory({"tool"}))
    target.add_component(InteractionSurface({"damage"}, reach=5.0))
    tool.add_component(InteractionTool({"damage"}, reach=2.0))
    for item in (actor, target, tool):
        world.add_entity(item)
    system = InteractionSystem()
    called = []
    system.register("damage", lambda w, a: called.append(a) or InteractionResult("success"))
    result = system.attempt(world, InteractionAttempt("agent", "target", "damage", "tool"))
    assert result.status == "failed"
    assert result.evidence["reason"] == "out_of_reach"
    assert called == []
