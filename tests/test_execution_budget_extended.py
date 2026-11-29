"""Testes dos limites adicionais de recursos. Reservados à validação final."""
import unittest
from unittest.mock import patch

from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.engine.population_runner import PopulationRunner


class ExecutionBudgetExtendedTests(unittest.TestCase):
    def test_population_and_world_entity_limits_are_validated(self):
        budget = ExecutionBudget(
            max_population_size=32,
            max_entities_per_world=500,
            max_workers=4,
        )
        self.assertEqual(budget.max_population_size, 32)
        self.assertEqual(budget.max_entities_per_world, 500)
        memory_budget = ExecutionBudget(max_memory_bytes=1024 * 1024 * 1024)
        self.assertEqual(memory_budget.max_memory_bytes, 1024 * 1024 * 1024)

    def test_rejects_zero_capacity_limits(self):
        with self.assertRaises(ValueError):
            ExecutionBudget(max_population_size=0)
        with self.assertRaises(ValueError):
            ExecutionBudget(max_entities_per_world=0)
        with self.assertRaises(ValueError):
            ExecutionBudget(max_memory_bytes=0)

    def test_memory_budget_stops_generation_at_tick_boundary(self):
        class FakePopulation:
            size = 1
            members = ()

            @property
            def active_members(self):
                return (object(),)

            def summary(self):
                return {}

        runner = PopulationRunner.__new__(PopulationRunner)
        runner.population = FakePopulation()
        runner._executor = None
        runner.step_all = lambda parallel=False: None

        with patch(
            "neural_link_game.engine.population_runner.process_resident_memory_bytes",
            side_effect=(100, 200),
        ):
            summary = runner.run_batch(
                budget=ExecutionBudget(max_memory_bytes=150)
            )

        self.assertTrue(summary["budget_exceeded"])
        self.assertEqual(summary["stop_reason"], "max_memory_bytes")
        self.assertEqual(summary["peak_observed_memory_bytes"], 200)


    def test_android_platform_reads_proc_statm(self):
        import sys as _sys
        from pathlib import Path as _Path
        from neural_link_game.core.memory_usage import process_resident_memory_bytes

        if not _Path("/proc/self/statm").exists():
            self.skipTest("/proc indisponível")
        with patch("neural_link_game.core.memory_usage.sys.platform", "android"):
            self.assertGreater(process_resident_memory_bytes(), 0)


if __name__ == "__main__":
    unittest.main()
