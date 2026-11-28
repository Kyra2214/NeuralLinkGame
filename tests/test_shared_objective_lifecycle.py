"""Testes de integração de objetivos compartilhados. Reservados à validação final."""
import unittest

from neural_link_game.cooperation import SharedObjectiveBoard


class SharedObjectiveBoardLifecycleTests(unittest.TestCase):
    def test_releases_all_claims_and_resets_at_generation_boundary(self):
        board = SharedObjectiveBoard(["key", "exit"])
        board.claim("key", "scout", tick=2, lease_ticks=5)
        board.claim("exit", "carrier", tick=2, lease_ticks=5)
        self.assertEqual(board.release_owner("scout"), 1)
        self.assertTrue(board.claim("key", "carrier", tick=3))
        board.complete("key", "carrier", tick=3)
        board.reset()
        self.assertEqual(board.pending, ("key", "exit"))
        self.assertEqual(board.completed, frozenset())


if __name__ == "__main__":
    unittest.main()
