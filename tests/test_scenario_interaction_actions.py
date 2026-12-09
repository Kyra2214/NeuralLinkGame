"""Regressões: ações de regra de interação e objetivos de duração."""
import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.interactions import Carryable, CarrySlot, Pushable
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind, ObjectiveStatus
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.scenario_components import ScenarioState, ScenarioStateComponent
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.objectives import ObjectiveSystem

# Módulo 23: o sistema de objetivos assina eventos MISSION_SECRET — os
# testes o constroem como avaliador.
AUTH = issue_evaluator_authorization()
from neural_link_game.engine.scenario import (
    DropCarriedAction, NeutralizeEntityAction, PickupEntityAction, PushEntityAction,
)
from neural_link_game.engine.scenario_rules import ScenarioRuleFactory
from neural_link_game.engine.world import World


def _entity(entity_id, entity_type, x=0.0, y=0.0):
    return WorldEntity(entity_id=entity_id, entity_type=entity_type,
                       transform=Transform2D(position=Vector2(x, y)))


class InteractionActionTests(unittest.TestCase):
    def _world(self):
        world = World()
        agent = _entity("agent", "individual")
        agent.add_component(CarrySlot())
        world.add_entity(agent)
        return world, agent

    def test_pickup_and_drop(self):
        world, agent = self._world()
        crate = _entity("crate", "crate", 0.5, 0.0)
        crate.add_component(Carryable())
        world.add_entity(crate)
        PickupEntityAction().execute(world, crate)
        self.assertEqual(agent.components.get(CarrySlot).carried_entity_id, "crate")
        DropCarriedAction().execute(world, crate)
        self.assertIsNone(agent.components.get(CarrySlot).carried_entity_id)

    def test_push_applies_velocity(self):
        world, _agent = self._world()
        crate = _entity("crate", "crate", 1.0, 0.0)
        crate.add_component(Pushable())
        body = crate.add_component(PhysicsBody())
        world.add_entity(crate)
        PushEntityAction("crate", impulse=1.0).execute(world, crate)
        self.assertGreater(body.velocity.x, 0.0)

    def test_neutralize_disables_target_and_marks_defeated(self):
        world, _agent = self._world()
        guard = _entity("guard", "enemy", 3.0, 0.0)
        state = guard.add_component(ScenarioStateComponent())
        world.add_entity(guard)
        NeutralizeEntityAction("guard").execute(world, guard)
        self.assertFalse(guard.enabled)
        self.assertEqual(state.state, ScenarioState.DEFEATED)

    def test_rule_factory_builds_all_four_actions(self):
        factory = ScenarioRuleFactory()
        rules = factory.build([{
            "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
            "actions": [
                {"type": "pickup"}, {"type": "drop_carried"},
                {"type": "push", "target_entity_id": "c", "impulse": 2.0},
                {"type": "neutralize", "target_entity_id": "g"},
            ],
        }])
        kinds = [type(action) for action in rules.rules[0].actions]
        self.assertEqual(kinds, [PickupEntityAction, DropCarriedAction, PushEntityAction, NeutralizeEntityAction])


class DurationObjectiveTests(unittest.TestCase):
    def test_survive_stays_active_until_duration_elapses(self):
        world = World()
        world.add_entity(_entity("agent", "individual"))
        graph = ObjectiveGraph(objectives=[
            ObjectiveDefinition("hold", ObjectiveKind.SURVIVE, duration_seconds=1.0)
        ])
        system = ObjectiveSystem(graph, "agent", authorization=AUTH)
        world.begin_step()
        system.update(world, 0.1)
        world.finish_step()
        self.assertEqual(system.statuses["hold"], ObjectiveStatus.ACTIVE)
        self.assertEqual(system.phase_state, "running")


if __name__ == "__main__":
    unittest.main()
