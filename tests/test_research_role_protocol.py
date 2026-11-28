"""Testes de validação de papéis em protocolos de pesquisa."""
import unittest

from neural_link_game.lab.research import ResearchMatrixRunner, ResearchProtocol, ResearchVariant


class ResearchRoleProtocolTests(unittest.TestCase):
    def test_role_variant_requires_one_assignment_per_member(self):
        variant = ResearchVariant(
            "roles", "Papéis", role_vocabulary=("scout", "carrier"),
            role_assignments=("scout",),
        )
        with self.assertRaises(ValueError):
            ResearchProtocol(
                "role-protocol", (1,), 2, 1, (variant,), "roles",
            )

    def test_role_variant_accepts_fixed_assignment_schedule(self):
        variant = ResearchVariant(
            "roles", "Papéis", role_vocabulary=("scout", "carrier"),
            role_assignments=("scout", "carrier"),
        )
        protocol = ResearchProtocol(
            "role-protocol", (1,), 2, 1, (variant,), "roles",
        )
        self.assertEqual(protocol.variants[0].role_assignments, ("scout", "carrier"))

    def test_randomized_role_intervention_requires_matched_balanced_variants(self):
        baseline = ResearchVariant("baseline", "Sem papéis")
        treatment = ResearchVariant(
            "treatment", "Papéis randomizados",
            role_vocabulary=("scout", "carrier"),
            role_assignments=("scout", "scout", "carrier", "carrier"),
            role_assignment_randomized=True,
        )
        protocol = ResearchProtocol(
            "causal-roles", (11, 22), 4, 5,
            (baseline, treatment), "baseline",
        )

        design = protocol.validate_role_intervention("baseline", "treatment")

        self.assertTrue(design["other_variant_settings_equal"])
        self.assertFalse(design["causal_result_available"])
        self.assertEqual(design["paired_seeds"], [11, 22])

    def test_role_intervention_rejects_unbalanced_or_confounded_design(self):
        baseline = ResearchVariant("baseline", "Sem papéis")
        unbalanced = ResearchVariant(
            "unbalanced", "Papéis",
            role_vocabulary=("scout", "carrier"),
            role_assignments=("scout", "scout", "scout", "carrier"),
            role_assignment_randomized=True,
        )
        protocol = ResearchProtocol(
            "causal-roles", (11,), 4, 5,
            (baseline, unbalanced), "baseline",
        )
        with self.assertRaises(ValueError):
            protocol.validate_role_intervention("baseline", "unbalanced")

        confounded = ResearchVariant(
            "confounded", "Papéis com outra alteração",
            role_vocabulary=("scout", "carrier"),
            role_assignments=("scout", "scout", "carrier", "carrier"),
            role_assignment_randomized=True,
            cooperative_max_messages=8,
        )
        protocol = ResearchProtocol(
            "causal-roles-2", (11,), 4, 5,
            (baseline, confounded), "baseline",
        )
        with self.assertRaises(ValueError):
            protocol.validate_role_intervention("baseline", "confounded")

    def test_role_assignment_shuffle_is_seeded_and_balanced(self):
        assignments = ("scout", "scout", "carrier", "carrier")
        first = ResearchMatrixRunner._randomize_role_assignments(assignments, 123)
        second = ResearchMatrixRunner._randomize_role_assignments(assignments, 123)

        self.assertEqual(first, second)
        self.assertEqual(first.count("scout"), 2)
        self.assertEqual(first.count("carrier"), 2)


if __name__ == "__main__":
    unittest.main()
