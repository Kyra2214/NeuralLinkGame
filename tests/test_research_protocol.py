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


if __name__ == "__main__":
    unittest.main()
