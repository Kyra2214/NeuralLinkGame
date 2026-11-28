"""Testes dos limites adicionais de recursos. Reservados à validação final."""
import unittest

from neural_link_game.core.execution_budget import ExecutionBudget


class ExecutionBudgetExtendedTests(unittest.TestCase):
    def test_population_and_world_entity_limits_are_validated(self):
        budget = ExecutionBudget(
            max_population_size=32,
            max_entities_per_world=500,
            max_workers=4,
        )
        self.assertEqual(budget.max_population_size, 32)
        self.assertEqual(budget.max_entities_per_world, 500)

    def test_rejects_zero_capacity_limits(self):
        with self.assertRaises(ValueError):
            ExecutionBudget(max_population_size=0)
        with self.assertRaises(ValueError):
            ExecutionBudget(max_entities_per_world=0)


if __name__ == "__main__":
    unittest.main()
