"""Testes do protocolo de pesquisa controlada. Reservados à validação final."""
import tempfile
import unittest
from pathlib import Path

from neural_link_game.lab.research import (
    ResearchProtocol, ResearchVariant, ResearchMatrixResult, ResearchRunRecord,
)


class ResearchProtocolTests(unittest.TestCase):
    def test_protocol_requires_a_valid_baseline(self):
        with self.assertRaises(ValueError):
            ResearchProtocol(
                "protocol-a", (1, 2), 4, 2,
                (ResearchVariant("baseline", "Baseline"),),
                "missing",
            )

    def test_result_preserves_negative_results_and_refuses_overwrite(self):
        result = ResearchMatrixResult(
            "protocol-a", "phase-a", 1, "baseline",
            (ResearchRunRecord(
                "baseline", 1, (), 0.0, 0.0, 0, (), True,
                ("tiny sample", "no success"),
            ),),
            {"baseline": {"runs": 1, "all_runs_negative": True}},
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "research.json"
            result.write_json(path)
            self.assertTrue(path.exists())
            with self.assertRaises(FileExistsError):
                result.write_json(path)


    def test_paired_statistics_reports_exact_sign_flip_and_bootstrap_interval(self):
        from neural_link_game.lab.research import ResearchMatrixRunner

        differences = [1.0] * 8
        first = ResearchMatrixRunner._paired_statistics(differences, seed=123)
        second = ResearchMatrixRunner._paired_statistics(differences, seed=123)

        self.assertEqual(first, second)
        self.assertEqual(first["n"], 8)
        self.assertEqual(first["confidence_interval_95"], [1.0, 1.0])
        self.assertAlmostEqual(first["p_value_two_sided"], 2 / 256)
        self.assertEqual(first["status"], "statistically_significant_at_0.05")


    def test_paired_statistics_marks_single_seed_as_insufficient(self):
        from neural_link_game.lab.research import ResearchMatrixRunner

        result = ResearchMatrixRunner._paired_statistics([0.5], seed=123)

        self.assertEqual(result["status"], "insufficient_samples")
        self.assertIsNone(result["p_value_two_sided"])
        self.assertIsNone(result["confidence_interval_95"])


if __name__ == "__main__":
    unittest.main()

        from neural_link_game.lab.research import ResearchMatrixRunner

        differences = [1.0] * 8
        first = ResearchMatrixRunner._paired_statistics(differences, seed=123)
        second = ResearchMatrixRunner._paired_statistics(differences, seed=123)

        self.assertEqual(first, second)
        self.assertEqual(first["n"], 8)
        self.assertEqual(first["confidence_interval_95"], [1.0, 1.0])
        self.assertAlmostEqual(first["p_value_two_sided"], 2 / 256)
        self.assertEqual(first["status"], "statistically_significant_at_0.05")


    def test_paired_statistics_marks_single_seed_as_insufficient(self):
        from neural_link_game.lab.research import ResearchMatrixRunner

        result = ResearchMatrixRunner._paired_statistics([0.5], seed=123)

        self.assertEqual(result["status"], "insufficient_samples")
        self.assertIsNone(result["p_value_two_sided"])
        self.assertIsNone(result["confidence_interval_95"])
