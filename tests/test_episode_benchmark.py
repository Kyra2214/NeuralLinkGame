from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.lab import episode_benchmarks as bench


class EpisodeBenchmarkTests(unittest.TestCase):
    def test_report_has_workload_result_and_stage_breakdown(self) -> None:
        report = bench.run_episode_benchmark(
            phase="simple", individuals=2, steps=15, repeats=1
        )
        self.assertEqual(report["workload"]["individuals"], 2)
        self.assertGreater(report["result"]["ms_per_agent_tick"], 0.0)
        stages = {row["etapa"]: row for row in report["breakdown"]["stages"]}
        for name in ("sensores", "rede_neural", "fisica", "outros_nao_instrumentados"):
            self.assertIn(name, stages)
        self.assertEqual(stages["rede_neural"]["chamadas_por_passo"], 1.0)
        total = sum(row["percentual"] for row in report["breakdown"]["stages"])
        self.assertAlmostEqual(total, 100.0, delta=0.5)
        self.assertTrue(report["breakdown"]["sensor_detail"])

    def test_instrumentation_is_restored(self) -> None:
        original_act = ModularIndividual.act
        original_update = PhysicsSystem.update
        bench.run_episode_benchmark(phase="simple", individuals=1, steps=5, repeats=1)
        self.assertIs(ModularIndividual.act, original_act)
        self.assertIs(PhysicsSystem.update, original_update)

    def test_restarts_finished_episodes_to_reach_requested_steps(self) -> None:
        report = bench.run_episode_benchmark(
            phase="simple", individuals=1, steps=60, repeats=1, episode_max_steps=20
        )
        self.assertGreaterEqual(report["result"]["episode_resets"], 2)
        self.assertGreater(report["result"]["episode_reset_ms_mean"], 0.0)
        self.assertGreater(report["result"]["ms_per_agent_tick"], 0.0)

    def test_cli_writes_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "sub" / "ep.json"
            code = bench.main([
                "--individuals", "1", "--steps", "10", "--repeats", "1",
                "--output", str(output),
            ])
            self.assertEqual(code, 0)
            data = json.loads(output.read_text(encoding="utf-8"))
            self.assertIn("breakdown", data)

    def test_rejects_invalid_arguments(self) -> None:
        with self.assertRaises(ValueError):
            bench.run_episode_benchmark(individuals=0)
        with self.assertRaises(ValueError):
            bench.run_episode_benchmark(phase="inexistente")
        with self.assertRaises(ValueError):
            bench._parse_hidden("0,3")


if __name__ == "__main__":
    unittest.main()
