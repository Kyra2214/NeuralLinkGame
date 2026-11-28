"""Testes da matriz de compatibilidade de transferência entre famílias."""
import unittest

from neural_link_game.curriculum.skills import (
    SkillDemonstration, SkillLedger, SkillTransferMatrixEvaluator,
)


class SkillTransferMatrixTests(unittest.TestCase):
    def test_transfer_matrix_records_positive_and_negative_compatibility(self):
        ledger = SkillLedger()
        ledger.record(SkillDemonstration(
            member_id="agent-1", skill_id="goal_navigation", phase_id="forest-1",
            phase_revision=1, generation=2, objective_ids=("goal",),
            completed_objective_ids=("goal",), episode_id="episode-1",
            body_id="circle_v1", action_schema="direction_xy_v1",
            sensor_schema=(("goal_vector", 3), ("rays", 8)),
        ))
        report = SkillTransferMatrixEvaluator().evaluate(
            ledger,
            phase_family_by_id={"forest-1": "forest"},
            target_profiles_by_family={
                "desert": {
                    "body_id": "circle_v1", "action_schema": "direction_xy_v1",
                    "sensor_schema": [{"name": "goal_vector", "size": 3}, {"name": "rays", "size": 8}],
                },
                "underwater": {
                    "body_id": "custom", "action_schema": "unknown",
                    "sensor_schema": [],
                },
            },
        )
        self.assertEqual(report.transferable_count, 1)
        self.assertEqual(report.blocked_count, 1)
        self.assertEqual(report.rates_by_family_pair["forest->desert"], 1.0)
        self.assertEqual(report.rates_by_family_pair["forest->underwater"], 0.0)


if __name__ == "__main__":
    unittest.main()
