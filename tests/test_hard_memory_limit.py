"""Testes do limite rígido de memória. Reservados à validação final."""
import sys
import unittest
from unittest.mock import patch

from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.core.hard_memory_limit import (
    HardMemoryLimitHandle,
    HardMemoryLimitUnavailable,
    apply_hard_memory_limit,
    hard_memory_limit,
    hard_memory_limit_mechanism,
    release_hard_memory_limit,
)
from neural_link_game.engine.population_runner import PopulationRunner


class HardMemoryLimitValidationTests(unittest.TestCase):
    def test_budget_validates_hard_limit(self):
        self.assertEqual(
            ExecutionBudget(hard_memory_limit_bytes=2**31).hard_memory_limit_bytes, 2**31
        )
        for invalid in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                ExecutionBudget(hard_memory_limit_bytes=invalid)

    def test_rejects_invalid_limit(self):
        for invalid in (0, -5, True, "1"):
            with self.assertRaises(ValueError):
                apply_hard_memory_limit(invalid)

    def test_unsupported_platform_is_refused_explicitly(self):
        with patch("neural_link_game.core.hard_memory_limit.sys.platform", "darwin"):
            self.assertIsNone(hard_memory_limit_mechanism())
            with self.assertRaises(HardMemoryLimitUnavailable):
                apply_hard_memory_limit(2**30)

    def test_android_platform_uses_rlimit_when_resource_is_available(self):
        try:
            import resource  # noqa: F401
        except ImportError:
            self.skipTest("módulo resource indisponível")
        with patch("neural_link_game.core.hard_memory_limit.sys.platform", "android"):
            self.assertEqual(hard_memory_limit_mechanism(), "rlimit_as")

    def test_irreversible_handle_is_not_restored(self):
        handle = HardMemoryLimitHandle("job_object_process_memory", 2**30, False, None)
        self.assertFalse(release_hard_memory_limit(handle))


@unittest.skipUnless(sys.platform.startswith("linux"), "RLIMIT_AS requer Linux")
class LinuxRlimitTests(unittest.TestCase):
    def test_limit_is_applied_and_restored(self):
        import resource

        before = resource.getrlimit(resource.RLIMIT_AS)
        with _generous_limit(before) as handle:
            self.assertEqual(handle.mechanism, "rlimit_as")
            self.assertEqual(resource.getrlimit(resource.RLIMIT_AS)[0], handle.limit_bytes)
        self.assertEqual(resource.getrlimit(resource.RLIMIT_AS), before)

    def test_limit_below_current_virtual_memory_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_hard_memory_limit(1024 * 1024)


def _generous_limit(before):
    import resource

    hard = before[1]
    limit = 2**40 if hard == resource.RLIM_INFINITY else min(hard, 2**40)
    return hard_memory_limit(limit)


class RunnerHardLimitTests(unittest.TestCase):
    def _runner(self, step):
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
        runner.step_all = step
        return runner

    def test_memory_error_stops_generation_and_releases_limit(self):
        def failing_step(parallel=False):
            raise MemoryError

        handle = HardMemoryLimitHandle("rlimit_as", 2**30, True, (0, 0))
        with patch(
            "neural_link_game.engine.population_runner.apply_hard_memory_limit",
            return_value=handle,
        ) as apply, patch(
            "neural_link_game.engine.population_runner.release_hard_memory_limit"
        ) as release:
            summary = self._runner(failing_step).run_batch(
                budget=ExecutionBudget(hard_memory_limit_bytes=2**30)
            )
        apply.assert_called_once_with(2**30)
        release.assert_called_once_with(handle)
        self.assertTrue(summary["budget_exceeded"])
        self.assertEqual(summary["stop_reason"], "hard_memory_limit")
        self.assertEqual(summary["hard_memory_limit"]["limit_bytes"], 2**30)

    def test_memory_error_without_hard_limit_propagates(self):
        def failing_step(parallel=False):
            raise MemoryError

        with self.assertRaises(MemoryError):
            self._runner(failing_step).run_batch()


if __name__ == "__main__":
    unittest.main()
