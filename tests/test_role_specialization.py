"""Testes de métricas por papel. Reservados à validação final."""
import unittest
from types import SimpleNamespace

from neural_link_game.cooperation.roles import RoleSpecializationEvaluator


class RoleSpecializationTests(unittest.TestCase):
    def test_reports_metrics_per_declared_role(self):
        def member(role, score, completed):
            return SimpleNamespace(
                role_id=role,
                brain=SimpleNamespace(config=SimpleNamespace(hidden_layers=(8,))),
                episode=SimpleNamespace(
                    status="success" if completed else "failure",
                    score_tracker=SimpleNamespace(
                        score=score,
                        metrics=SimpleNamespace(
                            completed=completed, steps=10, deaths=0 if completed else 1,
                        ),
                    ),
                ),
            )
        population = SimpleNamespace(
            population_id="team-pop", generation=2,
            members=[
                member("scout", 12, True), member("scout", 8, False),
                member("carrier", 20, True),
            ],
        )
        report = RoleSpecializationEvaluator().evaluate(population)
        self.assertEqual([item.role_id for item in report.roles], ["carrier", "scout"])
        self.assertAlmostEqual(report.score_gap, 10.0)
        self.assertIn("não demonstram especialização causal", report.interpretation)


if __name__ == "__main__":
    unittest.main()
