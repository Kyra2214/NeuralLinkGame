"""Testes do diário de recuperação. Reservados para a validação final."""
import tempfile
import unittest
from pathlib import Path

from neural_link_game.persistence.run_recovery import RunRecoveryJournal


class RunRecoveryJournalTests(unittest.TestCase):
    def test_open_generation_keeps_resume_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = RunRecoveryJournal(directory, "experiment-1")
            journal.begin_generation(7, "generation-0007")
            self.assertEqual(journal.interrupted_checkpoint(), "generation-0007")
            self.assertEqual(journal.read()["status"], "running")

    def test_completed_generation_advances_resume_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = RunRecoveryJournal(directory)
            journal.begin_generation(3, "generation-0003", "generation-0004")
            journal.complete_generation(3, "generation-0004")
            self.assertIsNone(journal.interrupted_checkpoint())
            state = journal.read()
            self.assertEqual(state["status"], "ready")
            self.assertEqual(state["resume_checkpoint_id"], "generation-0004")
            self.assertIsNone(state["pending_next_checkpoint_id"])

    def test_reconciles_checkpoint_saved_before_unexpected_shutdown(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = RunRecoveryJournal(directory)
            journal.begin_generation(5, "generation-0005", "generation-0006")
            journal.reconcile_completed_checkpoint(6, "generation-0006")
            state = journal.read()
            self.assertEqual(state["status"], "ready")
            self.assertEqual(state["resume_checkpoint_id"], "generation-0006")
            self.assertIsNone(journal.interrupted_checkpoint())

    def test_failure_is_recorded_without_losing_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = RunRecoveryJournal(directory)
            journal.begin_generation(5, "generation-0005")
            journal.record_failure(5, RuntimeError("simulated interruption"))
            state = journal.read()
            self.assertEqual(state["status"], "interrupted")
            self.assertEqual(journal.interrupted_checkpoint(), "generation-0005")
            self.assertEqual(state["events"][-1]["error"], "simulated interruption")


if __name__ == "__main__":
    unittest.main()
