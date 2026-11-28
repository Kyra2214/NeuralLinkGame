"""Testes dos limites de execução. Reservados para validação final."""
import tempfile
import unittest

from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.core.errors import ConfigurationError


class ExecutionBudgetTests(unittest.TestCase):
    def test_rejects_non_positive_or_non_finite_limits(self):
        for kwargs in (
            {"max_population_steps": 0},
            {"max_workers": 0},
            {"max_wall_seconds": 0},
            {"max_wall_seconds": float("inf")},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ExecutionBudget(**kwargs)

    def test_accepts_independent_resource_limits(self):
        budget = ExecutionBudget(
            max_population_steps=500,
            max_wall_seconds=30.0,
            max_workers=2,
        )
        self.assertEqual(budget.max_population_steps, 500)
        self.assertEqual(budget.max_workers, 2)
        self.assertEqual(budget.max_wall_seconds, 30.0)


if __name__ == "__main__":
    unittest.main()
