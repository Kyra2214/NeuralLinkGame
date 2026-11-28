"""Testes de sincronização de objetivos por fronteira de tick."""
import unittest

from neural_link_game.cooperation import SharedObjectiveBoard


class SharedObjectiveTickTests(unittest.TestCase):
    def test_completion_becomes_visible_only_after_end_tick(self):
        board = SharedObjectiveBoard(["key"])
        board.claim("key", "scout", tick=4, lease_ticks=2)
        board.begin_tick(5)
        self.assertTrue(board.complete("key", "scout", tick=5))
        self.assertFalse(board.is_completed("key"))
        self.assertFalse(board.claim("key", "carrier", tick=5))
        self.assertEqual(board.end_tick(5), ("key",))
        self.assertTrue(board.is_completed("key"))

    def test_abort_discards_pending_completion(self):
        board = SharedObjectiveBoard(["key"])
        board.claim("key", "scout", tick=4)
        board.begin_tick(5)
        board.complete("key", "scout", tick=5)
        board.abort_tick(5)
        self.assertFalse(board.is_completed("key"))


if __name__ == "__main__":
    unittest.main()
