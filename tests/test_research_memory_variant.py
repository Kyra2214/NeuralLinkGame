"""Testes de variantes com memória de longo prazo. Não executados."""
import unittest

from neural_link_game.lab.research import ResearchVariant


class ResearchMemoryVariantTests(unittest.TestCase):
    def test_memory_replay_distance_must_be_finite_and_non_negative(self):
        with self.assertRaises(ValueError):
            ResearchVariant(
                "memory", "Memory", memory_replay_enabled=True,
                memory_replay_maximum_state_distance=-1,
            )
        with self.assertRaises(ValueError):
            ResearchVariant(
                "memory", "Memory", memory_replay_enabled=True,
                memory_replay_maximum_state_distance=float("inf"),
            )


if __name__ == "__main__":
    unittest.main()
