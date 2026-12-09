"""Testes da auditoria lógica do conhecimento. Reservados à validação final."""
import tempfile
import unittest
from pathlib import Path

from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.integrity import CollectiveMemoryIntegrityAuditor


class CollectiveMemoryIntegrityTests(unittest.TestCase):
    def test_auditor_accepts_empty_initialized_database(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "knowledge.sqlite"
            CollectiveMemory(database, allow_unscoped=True)
            report = CollectiveMemoryIntegrityAuditor(database).audit()
            self.assertTrue(report.is_valid)
            self.assertEqual(report.discoveries_checked, 0)

    def test_auditor_checks_discovery_and_evidence_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "knowledge.sqlite"
            memory = CollectiveMemory(database, allow_unscoped=True)
            memory.classify_and_record(
                "navigation-route",
                phase_id="phase-a",
                phase_revision=1,
                individual_id="agent-1",
                generation=1,
                episode_id="episode-1",
                tick=4,
                context_id="map-a",
                metadata={
                    "state": {"x": 1},
                    "action": [1, 0],
                    "consequence": {"distance": -1},
                },
                validated=True,
            )
            report = CollectiveMemoryIntegrityAuditor(database).audit()
            self.assertTrue(report.is_valid, report.issues)
            self.assertEqual(report.discoveries_checked, 1)
            self.assertEqual(report.evidence_checked, 1)


if __name__ == "__main__":
    unittest.main()
