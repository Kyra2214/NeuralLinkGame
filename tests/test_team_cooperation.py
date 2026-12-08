"""Testes de comunicação e cooperação. Reservados à validação final."""
import unittest

from neural_link_game.cooperation.team import (
    CooperativeTeam, SharedObjectiveBoard, TeamCommunicationBus, TeamRole,
)


def _contract(payload):
    """Contrato válido de teste (módulo 08: contrato é obrigatório)."""
    return {
        "id": "test.cooperative_payload", "version": 1, "width": len(payload),
        "semantics": "sinal de teste ordenado por dimensão",
        "dimensions": [f"test_signal_{index}" for index in range(len(payload))],
    }


class TeamCommunicationTests(unittest.TestCase):
    def test_messages_are_ordered_scoped_and_expire(self):
        bus = TeamCommunicationBus(capacity=3, default_ttl_ticks=1)
        bus.publish(sender_id="scout", recipient_id="carrier", tick=4, payload=(1, 0), payload_contract=_contract((1, 0)))
        bus.publish(sender_id="guard", tick=4, payload=(0, 1), payload_contract=_contract((0, 1)))
        received = bus.read(recipient_id="carrier", tick=4)
        self.assertEqual([item.sender_id for item in received], ["scout", "guard"])
        self.assertEqual(bus.read(recipient_id="carrier", tick=6), ())

    def test_capacity_is_bounded_and_metrics_report_drops(self):
        bus = TeamCommunicationBus(capacity=1)
        bus.publish(sender_id="a", tick=0, payload=(1,), payload_contract=_contract((1,)))
        bus.publish(sender_id="b", tick=0, payload=(2,), payload_contract=_contract((2,)))
        self.assertEqual(bus.metrics["queued_messages"], 1)
        self.assertEqual(bus.metrics["dropped_capacity"], 1)

    def test_bus_snapshot_round_trip_preserves_sequence(self):
        bus = TeamCommunicationBus()
        bus.publish(sender_id="scout", tick=3, payload=(0.25, -0.5), payload_contract=_contract((0.25, -0.5)))
        restored = TeamCommunicationBus.from_snapshot(bus._snapshot_unfiltered())
        self.assertEqual(restored.read(recipient_id="carrier", tick=3)[0].payload, (0.25, -0.5))

    def test_shared_board_uses_leases_and_prevents_conflicting_claims(self):
        board = SharedObjectiveBoard(["key", "exit"])
        self.assertTrue(board.claim("key", "scout", tick=1, lease_ticks=2))
        self.assertFalse(board.claim("key", "carrier", tick=2))
        self.assertTrue(board.claim("key", "carrier", tick=4))
        self.assertTrue(board.complete("key", "carrier", tick=4))
        self.assertEqual(board.pending, ("exit",))

    def test_team_requires_one_role_per_member(self):
        team = CooperativeTeam(
            "team-1", ("a", "b"),
            {"a": TeamRole("scout", ("explore",)), "b": TeamRole("carrier", ("carry",))},
            SharedObjectiveBoard(["exit"]), TeamCommunicationBus(),
        )
        self.assertEqual(team.role_for("a").role_id, "scout")


if __name__ == "__main__":
    unittest.main()
