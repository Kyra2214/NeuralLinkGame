"""Retenção, transferência e reintrodução de fases (caminhos antes sem cobertura)."""

import types
import unittest

from neural_link_game.curriculum.assessment import (
    PhaseReintroductionScheduler, RetentionDue, RetentionTracker, TransferObservation,
    TransferTracker,
)
from neural_link_game.curriculum.skills import SkillDefinition, SkillDemonstration, SkillLedger


def _demo(member="m1", skill="s1", phase="p1", generation=0, done=True):
    return SkillDemonstration(
        member_id=member, skill_id=skill, phase_id=phase, phase_revision=1,
        generation=generation, objective_ids=("o1",),
        completed_objective_ids=("o1",) if done else (), episode_id=f"e{generation}",
    )


class RetentionTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ledger = SkillLedger()
        self.ledger.record(_demo(generation=2))
        self.ledger.record(_demo(skill="s2", generation=3, done=False))  # não demonstrada
        self.tracker = RetentionTracker(interval_generations=5)

    def test_due_only_after_interval_and_only_demonstrated(self) -> None:
        self.assertEqual(self.tracker.due_from_ledger(self.ledger, 6), ())
        due = self.tracker.due_from_ledger(self.ledger, 7)
        self.assertEqual([(d.skill_id, d.due_generation) for d in due], [("s1", 7)])

    def test_record_then_no_longer_due_and_rate_updates(self) -> None:
        due = self.tracker.due_from_ledger(self.ledger, 7)[0]
        self.assertIsNone(self.tracker.retention_rate)
        observation = self.tracker.record(
            due, assessment_phase_id="p1", assessment_generation=7, retained=True)
        self.assertEqual(observation.interval_generations, 5)
        self.assertEqual(self.tracker.retention_rate, 1.0)
        self.assertEqual(self.tracker.due_from_ledger(self.ledger, 20), ())

    def test_record_rejects_early_duplicate_and_bad_types(self) -> None:
        due = self.tracker.due_from_ledger(self.ledger, 7)[0]
        with self.assertRaises(ValueError):
            self.tracker.record(due, assessment_phase_id="p1", assessment_generation=6, retained=True)
        with self.assertRaises(TypeError):
            self.tracker.record(due, assessment_phase_id="p1", assessment_generation=7, retained=1)
        with self.assertRaises(ValueError):
            self.tracker.record(due, assessment_phase_id="", assessment_generation=7, retained=True)
        self.tracker.record(due, assessment_phase_id="p1", assessment_generation=7, retained=False)
        with self.assertRaises(ValueError):
            self.tracker.record(due, assessment_phase_id="p1", assessment_generation=8, retained=True)
        self.assertEqual(self.tracker.retention_rate, 0.0)

    def test_round_trip_preserves_observations(self) -> None:
        due = self.tracker.due_from_ledger(self.ledger, 7)[0]
        self.tracker.record(due, assessment_phase_id="p9", assessment_generation=9, retained=True)
        restored = RetentionTracker.from_dict(self.tracker.to_dict())
        self.assertEqual(restored.to_dict(), self.tracker.to_dict())
        bad = self.tracker.to_dict()
        bad["observations"][0]["retained"] = "yes"
        with self.assertRaises(ValueError):
            RetentionTracker.from_dict(bad)

    def test_invalid_interval_and_due_validation(self) -> None:
        for bad in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                RetentionTracker(interval_generations=bad)
        with self.assertRaises(ValueError):
            RetentionDue("m", "s", "p", demonstrated_generation=5, due_generation=4)
        with self.assertRaises(ValueError):
            self.tracker.due_from_ledger(self.ledger, -1)


class TransferTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ledger = SkillLedger()
        self.ledger.record(_demo(member="parent", phase="src"))
        self.definition = SkillDefinition("s1", ("o1",))

    def _record(self, tracker, *, member="m1", statuses=None, sources=("parent",), generation=1):
        return tracker.record_from_ledger(
            self.ledger, member_id=member, definition=self.definition,
            source_phase_id="src", target_phase_id="dst", generation=generation,
            objective_statuses=statuses or {"o1": "completed"}, source_member_ids=sources)

    def test_transfer_requires_prior_demonstration_by_eligible_member(self) -> None:
        tracker = TransferTracker()
        self.assertTrue(self._record(tracker).transferred)
        not_eligible = self._record(tracker, member="m2", sources=(), generation=2)
        self.assertFalse(not_eligible.source_demonstrated)
        self.assertFalse(not_eligible.transferred)
        self.assertEqual(tracker.transfer_rate, 1.0)  # só observações elegíveis contam

    def test_failure_in_target_lowers_rate_and_enum_values_are_accepted(self) -> None:
        tracker = TransferTracker()
        self._record(tracker, member="a")
        status = types.SimpleNamespace(value="failed")
        self.assertFalse(self._record(tracker, member="b", statuses={"o1": status}).transferred)
        self.assertEqual(tracker.transfer_rate, 0.5)

    def test_validation_errors(self) -> None:
        tracker = TransferTracker()
        with self.assertRaises(ValueError):
            tracker.record_from_ledger(
                self.ledger, member_id="m", definition=self.definition, source_phase_id="src",
                target_phase_id="src", generation=1, objective_statuses={"o1": "completed"})
        with self.assertRaises(ValueError):
            self._record(tracker, statuses={"outro": "completed"})
        self._record(tracker)
        with self.assertRaises(ValueError):
            self._record(tracker)  # duplicada
        with self.assertRaises(TypeError):
            tracker.record("não é observação")
        with self.assertRaises(ValueError):
            TransferObservation("m", "s", "a", "b", 0, source_demonstrated=False, transferred=True)

    def test_empty_rate_and_round_trip(self) -> None:
        tracker = TransferTracker()
        self.assertIsNone(tracker.transfer_rate)
        self._record(tracker)
        restored = TransferTracker.from_dict(tracker.to_dict())
        self.assertEqual(restored.to_dict(), tracker.to_dict())


class ReintroductionSchedulerTests(unittest.TestCase):
    def _scheduler(self, maximum=1):
        archive = {name: types.SimpleNamespace(phase_id=name) for name in ("pa", "pb", "pc")}
        return PhaseReintroductionScheduler(archive, maximum_per_generation=maximum)

    @staticmethod
    def _due(phase, skill="s1"):
        return RetentionDue("m1", skill, phase, demonstrated_generation=0, due_generation=5)

    def test_respects_maximum_and_groups_skills_per_phase(self) -> None:
        scheduler = self._scheduler(maximum=2)
        due = (self._due("pa", "s1"), self._due("pa", "s2"), self._due("pb"), self._due("pc"))
        selected = scheduler.select_due(due, generation=5, seed=1)
        self.assertEqual(len(selected), 2)
        by_phase = {item.phase_id: item.skill_ids for item in selected}
        if "pa" in by_phase:
            self.assertEqual(by_phase["pa"], ("s1", "s2"))

    def test_same_seed_is_deterministic_and_phase_not_repeated_in_same_generation(self) -> None:
        due = (self._due("pa"), self._due("pb"), self._due("pc"))
        first = self._scheduler().select_due(due, generation=5, seed=7)
        again = self._scheduler().select_due(due, generation=5, seed=7)
        self.assertEqual(first, again)
        scheduler = self._scheduler()
        one = scheduler.select_due(due, generation=5, seed=7)[0].phase_id
        two = scheduler.select_due(due, generation=5, seed=7)[0].phase_id
        self.assertNotEqual(one, two)

    def test_unarchived_phase_is_ignored_and_future_due_rejected(self) -> None:
        scheduler = self._scheduler()
        self.assertEqual(scheduler.select_due((self._due("outra"),), generation=5, seed=1), ())
        with self.assertRaises(ValueError):
            scheduler.select_due((self._due("pa"),), generation=4, seed=1)
        with self.assertRaises(TypeError):
            scheduler.select_due(("x",), generation=5, seed=1)

    def test_state_round_trip_and_phase_lookup(self) -> None:
        scheduler = self._scheduler()
        selection = scheduler.select_due((self._due("pa"),), generation=5, seed=1)[0]
        self.assertEqual(scheduler.phase_for(selection).phase_id, "pa")
        state = scheduler.to_dict()
        self.assertEqual(state["last_selected"], {"pa": 5})
        fresh = self._scheduler()
        fresh.restore_state({"last_selected": {"pa": 5, "ghost": 3}})
        self.assertEqual(fresh.to_dict()["last_selected"], {"pa": 5})
        with self.assertRaises(ValueError):
            fresh.restore_state({"last_selected": {"pa": -1}})
        with self.assertRaises(KeyError):
            scheduler.phase_for(type(selection)("zzz", ("s",), 1))

    def test_constructor_validation(self) -> None:
        with self.assertRaises(ValueError):
            PhaseReintroductionScheduler({})
        with self.assertRaises(ValueError):
            PhaseReintroductionScheduler({"a": types.SimpleNamespace(phase_id="b")})
        with self.assertRaises(ValueError):
            PhaseReintroductionScheduler({"a": types.SimpleNamespace(phase_id="a")}, maximum_per_generation=0)


if __name__ == "__main__":
    unittest.main()
