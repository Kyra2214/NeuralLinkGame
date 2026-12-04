"""Regressões do limite de duração de episódios. Não executar durante a implementação."""

import json
import unittest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.errors import ConfigurationError
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_simple_route_phase


class EpisodeTimeLimitTests(unittest.TestCase):
    def test_episode_stops_at_configured_simulation_duration(self):
        runner = EpisodeRunner(
            create_simple_route_phase(),
            SimulationConfig(seed=3, fixed_delta_seconds=0.1,
                             max_steps_per_episode=100, max_duration_seconds=0.25),
        )
        while runner.status == "running":
            runner.step((0.0, 0.0))
        result = runner.result()
        self.assertEqual(result.status, "timeout")
        self.assertEqual(result.reason, "time_limit")
        self.assertEqual(result.final_tick, 3)
        record = json.loads(result.record_json)["payload"]
        timeout = next(event for event in record["events"] if event["name"] == "episode.timeout")
        self.assertEqual(timeout["payload"]["reason"], "time_limit")
        self.assertAlmostEqual(timeout["payload"]["elapsed_seconds"], 0.3)

    def test_step_limit_remains_distinct_when_time_limit_is_not_reached(self):
        runner = EpisodeRunner(
            create_simple_route_phase(),
            SimulationConfig(seed=3, fixed_delta_seconds=0.1,
                             max_steps_per_episode=2, max_duration_seconds=10.0),
        )
        while runner.status == "running":
            runner.step((0.0, 0.0))
        result = runner.result()
        self.assertEqual(result.status, "timeout")
        self.assertEqual(result.reason, "step_limit")
        self.assertEqual(result.final_tick, 2)

    def test_duration_limit_must_be_positive_finite_number(self):
        for value in (0, -1, float("inf"), float("nan"), True):
            with self.subTest(value=value):
                with self.assertRaises(ConfigurationError):
                    SimulationConfig(max_duration_seconds=value)


if __name__ == "__main__":
    unittest.main()
