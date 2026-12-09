"""Pré/pós-condições de objetivos, falha da fase e inspeção (antes sem cobertura)."""

import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.interactions import Collectible, DoorState
from neural_link_game.domain.objectives import (
    ObjectiveCondition, ObjectiveDefinition, ObjectiveGraph, ObjectiveKind, ObjectiveStatus,
)
from neural_link_game.domain.scenario_components import ScenarioState, ScenarioStateComponent
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import (
    AccessClass, issue_evaluator_authorization,
)
from neural_link_game.engine.objectives import ObjectiveSystem

# Módulo 23: os testes exercem o ObjectiveSystem como avaliador — o
# sistema assina eventos MISSION_SECRET (vitória/falha de fase), então
# apresenta a capability do avaliador.
AUTH = issue_evaluator_authorization()
from neural_link_game.engine.world import World


def _entity(entity_id, entity_type="prop", x=0.0, y=0.0):
    return WorldEntity(entity_id=entity_id, entity_type=entity_type,
                       transform=Transform2D(position=Vector2(x, y)))


def _tick(world, system, dt=0.1, events=()):
    """Um passo: eventos emitidos ficam visíveis em recent_events para o update."""
    world.begin_step()
    for name, payload in events:
        world.emit_event(name, payload)
    world.finish_step()
    system.update(world, dt)


def _setup(objective, *extra_entities, goal_at=(0.0, 0.0)):
    world = World()
    world.add_entity(_entity("agent", "individual"))
    world.add_entity(_entity("goal", "goal", *goal_at))
    for entity in extra_entities:
        world.add_entity(entity)
    system = ObjectiveSystem(
        ObjectiveGraph(objectives=[objective]), "agent", authorization=AUTH
    )
    return world, system


def _reach(**kwargs):
    return ObjectiveDefinition("reach", ObjectiveKind.REACH, target_entity_id="goal", **kwargs)


class PreconditionTests(unittest.TestCase):
    def test_elapsed_time_precondition_delays_start(self) -> None:
        world, system = _setup(_reach(preconditions=(
            ObjectiveCondition("elapsed_time", duration_seconds=0.5),)))
        for _ in range(4):
            _tick(world, system)
        self.assertEqual(system.statuses["reach"], ObjectiveStatus.PENDING)
        for _ in range(3):
            _tick(world, system)
        self.assertEqual(system.statuses["reach"], ObjectiveStatus.COMPLETED)
        self.assertEqual(system.phase_state, "won")

    def test_any_mode_needs_only_one_precondition(self) -> None:
        conditions = (
            ObjectiveCondition("elapsed_time", duration_seconds=100.0),
            ObjectiveCondition("proximity", target_entity_id="goal", radius=1.0),
        )
        world, system = _setup(_reach(preconditions=conditions, precondition_mode="any"))
        _tick(world, system)
        self.assertEqual(system.statuses["reach"], ObjectiveStatus.COMPLETED)

    def test_all_mode_blocks_when_one_precondition_fails(self) -> None:
        conditions = (
            ObjectiveCondition("elapsed_time", duration_seconds=100.0),
            ObjectiveCondition("proximity", target_entity_id="goal", radius=1.0),
        )
        world, system = _setup(_reach(preconditions=conditions, precondition_mode="all"))
        _tick(world, system)
        self.assertEqual(system.statuses["reach"], ObjectiveStatus.PENDING)


class PostconditionTests(unittest.TestCase):
    def test_door_open_postcondition_holds_completion_until_open(self) -> None:
        door = _entity("door", "door", 5.0, 5.0)
        state = door.add_component(DoorState(is_open=False))
        world, system = _setup(_reach(postconditions=(
            ObjectiveCondition("door_open", target_entity_id="door"),)), door)
        _tick(world, system)
        self.assertNotEqual(system.statuses["reach"], ObjectiveStatus.COMPLETED)
        state.is_open = True
        _tick(world, system)
        self.assertEqual(system.statuses["reach"], ObjectiveStatus.COMPLETED)


class ConditionTypeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world, self.system = _setup(_reach())
        self.agent = self.world.get_entity("agent")

    def _match(self, condition) -> bool:
        return self.system._condition_match(self.world, self.agent, condition)

    def test_proximity_respects_radius(self) -> None:
        self.assertTrue(self._match(ObjectiveCondition("proximity", target_entity_id="goal", radius=0.1)))
        # Harness de operador (módulo 20): mover B exige autorização
        # declarada — o ponto de acesso padrão recusa a entidade de objetivo.
        self.world.get_entity_for("goal", frozenset(AccessClass)).transform = Transform2D(position=Vector2(3.0, 0.0))
        self.assertFalse(self._match(ObjectiveCondition("proximity", target_entity_id="goal", radius=1.0)))
        self.assertFalse(self._match(ObjectiveCondition("proximity", target_entity_id="missing", radius=9.0)))

    def test_event_condition_filters_by_name_and_entity(self) -> None:
        _tick(self.world, self.system, events=[("ping", {"entity_id": "goal"})])
        self.assertTrue(self._match(ObjectiveCondition("event", event_name="ping")))
        self.assertTrue(self._match(ObjectiveCondition("event", event_name="ping", target_entity_id="goal")))
        self.assertFalse(self._match(ObjectiveCondition("event", event_name="ping", target_entity_id="other")))
        self.assertFalse(self._match(ObjectiveCondition("event", event_name="pong")))

    def test_entity_state_and_entity_dead(self) -> None:
        enemy = _entity("enemy", "enemy")
        state = enemy.add_component(ScenarioStateComponent())
        self.world.add_entity(enemy)
        self.assertTrue(self._match(ObjectiveCondition("entity_state", target_entity_id="enemy", expected_state="active")))
        self.assertFalse(self._match(ObjectiveCondition("entity_dead", target_entity_id="enemy")))
        state.state = ScenarioState.DEFEATED
        self.assertTrue(self._match(ObjectiveCondition("entity_dead", target_entity_id="enemy")))
        self.assertFalse(self._match(ObjectiveCondition("entity_dead", target_entity_id="missing")))

    def test_item_collected(self) -> None:
        item = _entity("coin", "key")
        collectible = item.add_component(Collectible(item_id="coin"))
        self.world.add_entity(item)
        condition = ObjectiveCondition("item_collected", target_entity_id="coin")
        self.assertFalse(self._match(condition))
        collectible.collected = True
        self.assertTrue(self._match(condition))

    def test_collision_event_involving_agent(self) -> None:
        payload = {"entity_a": "agent", "entity_b": "wall"}
        _tick(self.world, self.system, events=[("collision.resolved", payload)])
        self.assertTrue(self._match(ObjectiveCondition("collision")))

    def test_unknown_condition_type_is_false(self) -> None:
        self.assertFalse(self._match(ObjectiveCondition("nonexistent")))


class PhaseFailureTests(unittest.TestCase):
    def test_agent_death_event_fails_phase(self) -> None:
        world, system = _setup(_reach(), goal_at=(9.0, 9.0))
        _tick(world, system, events=[("entity.died", {"entity_id": "agent"})])
        self.assertEqual(system.phase_state, "failed")
        world.begin_step()
        world.finish_step()
        causes = [e.payload["cause"] for e in world.recent_events if e.name == "phase.failed"]
        self.assertEqual(causes, ["agent_died"])
        failed_event = next(e for e in world.recent_events if e.name == "phase.failed")
        self.assertIs(failed_event.access_class, AccessClass.MISSION_SECRET)

    def test_missing_agent_fails_phase(self) -> None:
        world, system = _setup(_reach(), goal_at=(9.0, 9.0))
        world.remove_entity("agent")
        _tick(world, system)
        self.assertEqual(system.phase_state, "failed")

    def test_disabled_agent_fails_phase(self) -> None:
        world, system = _setup(_reach(), goal_at=(9.0, 9.0))
        world.get_entity("agent").enabled = False
        _tick(world, system)
        self.assertEqual(system.phase_state, "failed")

    def test_update_after_failure_is_a_no_op(self) -> None:
        world, system = _setup(_reach(), goal_at=(9.0, 9.0))
        world.get_entity("agent").enabled = False
        _tick(world, system)
        before = system.total_elapsed
        _tick(world, system)
        self.assertEqual(system.total_elapsed, before)

    def test_negative_delta_is_rejected(self) -> None:
        world, system = _setup(_reach())
        with self.assertRaises(ValueError):
            system.update(world, -0.1)


class InspectTests(unittest.TestCase):
    def test_inspect_reports_state_and_objectives(self) -> None:
        world, system = _setup(_reach(), goal_at=(9.0, 9.0))
        _tick(world, system, dt=0.25)
        report = system.inspect()
        self.assertEqual(report["phase_state"], "running")
        self.assertAlmostEqual(report["elapsed_seconds"], 0.25)
        self.assertEqual(set(report["objectives"]), {"reach"})
        self.assertIn(report["objectives"]["reach"]["status"], {"pending", "active"})


if __name__ == "__main__":
    unittest.main()
