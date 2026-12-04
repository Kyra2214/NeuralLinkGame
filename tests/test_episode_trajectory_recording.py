"""Regressões da persistência da trajetória no registro JSON do episódio."""

import json
import unittest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_simple_route_phase


class EpisodeTrajectoryRecordingTests(unittest.TestCase):
    def test_record_contains_initial_and_per_tick_positions(self):
        runner = EpisodeRunner(
            create_simple_route_phase(),
            SimulationConfig(seed=5, fixed_delta_seconds=0.1,
                             max_steps_per_episode=10, max_duration_seconds=0.01),
        )
        runner.step((0.0, 0.0))
        record = json.loads(runner.result().record_json)["payload"]
        trajectory = record["trajectory"]
        self.assertEqual([point["tick"] for point in trajectory], [0, 1])
        self.assertEqual([point["individual_id"] for point in trajectory],
                         ["manual-agent", "manual-agent"])
        self.assertEqual(trajectory[0]["x"], 2.0)
        self.assertEqual(trajectory[0]["y"], 6.0)
        self.assertEqual(len(trajectory), 2)


if __name__ == "__main__":
    unittest.main()
