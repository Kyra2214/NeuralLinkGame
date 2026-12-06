"""Layout dos sensores gravado no registro do episódio (F19-I/J)."""

import json
import unittest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_simple_route_phase


class SensorLayoutTests(unittest.TestCase):
    def _finished_runner(self) -> EpisodeRunner:
        runner = EpisodeRunner(
            create_simple_route_phase(),
            SimulationConfig(seed=3, fixed_delta_seconds=0.1, max_steps_per_episode=3),
        )
        while runner.status == "running":
            runner.step((0.0, 0.0))
        runner.result()
        return runner

    def test_layout_matches_observation_size_and_is_recorded(self) -> None:
        runner = self._finished_runner()
        layout = runner.sensor_layout()
        self.assertTrue(layout)
        self.assertEqual(sum(item["output_size"] for item in layout), len(runner.observe()))
        self.assertTrue(all(isinstance(item["name"], str) and item["name"] for item in layout))
        record = json.loads(runner.result().record_json)["payload"]
        self.assertEqual(record["metadata"]["sensor_layout"], layout)


if __name__ == "__main__":
    unittest.main()
