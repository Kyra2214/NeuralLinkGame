"""Testes de validação de papéis em protocolos de pesquisa."""
import unittest

from neural_link_game.lab.research import ResearchProtocol, ResearchVariant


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


if __name__ == "__main__":
    unittest.main()
