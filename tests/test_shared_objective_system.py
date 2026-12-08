"""Testes da integração de objetivos compartilhados. Reservados à validação final."""
import unittest

from neural_link_game.cooperation import SharedObjectiveBoard
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind, ObjectiveStatus
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.objectives import ObjectiveSystem

# Módulo 23: os sistemas de objetivos assinam eventos MISSION_SECRET
# (objective.started / phase.won) — os testes os constroem como
# avaliador.
AUTH = issue_evaluator_authorization()
from neural_link_game.engine.world import World


class SharedObjectiveSystemTests(unittest.TestCase):
    @staticmethod
    def _world(member_id):
        world = World()
        world.add_entity(WorldEntity(entity_id=member_id, entity_type="individual"))
        return world

    def test_one_member_claims_and_completes_for_the_team(self):
        board = SharedObjectiveBoard(["hold-position"])
        graph = ObjectiveGraph(objectives=[
            ObjectiveDefinition(
                "hold-position", ObjectiveKind.SURVIVE, duration_seconds=0.1,
            )
        ])
        first_world = self._world("scout")
        second_world = self._world("carrier")
        first = ObjectiveSystem(
            graph, "scout", shared_objective_board=board, member_id="scout",
            authorization=AUTH,
        )
        second = ObjectiveSystem(
            graph, "carrier", shared_objective_board=board, member_id="carrier",
            authorization=AUTH,
        )
        first_world.begin_step()
        first.update(first_world, 0.1)
        first_world.finish_step()
        second_world.begin_step()
        second.update(second_world, 0.1)
        second_world.finish_step()
        self.assertEqual(first.phase_state, "won")
        self.assertEqual(second.phase_state, "won")
        self.assertEqual(board.completed, frozenset({"hold-position"}))

    def test_active_claim_prevents_two_members_working_same_objective(self):
        board = SharedObjectiveBoard(["hold-position"])
        graph = ObjectiveGraph(objectives=[
            ObjectiveDefinition(
                "hold-position", ObjectiveKind.SURVIVE, duration_seconds=10.0,
            )
        ])
        first_world = self._world("scout")
        second_world = self._world("carrier")
        first = ObjectiveSystem(graph, "scout", shared_objective_board=board, member_id="scout", authorization=AUTH)
        second = ObjectiveSystem(graph, "carrier", shared_objective_board=board, member_id="carrier", authorization=AUTH)
        first_world.begin_step()
        first.update(first_world, 0.1)
        first_world.finish_step()
        second_world.begin_step()
        second.update(second_world, 0.1)
        second_world.finish_step()
        self.assertEqual(first.statuses["hold-position"], ObjectiveStatus.ACTIVE)
        self.assertEqual(second.statuses["hold-position"], ObjectiveStatus.PENDING)


if __name__ == "__main__":
    unittest.main()
