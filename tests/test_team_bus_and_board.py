"""Barramento de mensagens e quadro de objetivos compartilhados (limpeza, expiração, snapshot)."""

import unittest

from neural_link_game.cooperation.team import SharedObjectiveBoard, TeamCommunicationBus


def _contract(payload):
    """Contrato válido de teste (módulo 08: contrato é obrigatório)."""
    return {
        "id": "test.cooperative_payload", "version": 1, "width": len(payload),
        "semantics": "sinal de teste ordenado por dimensão",
        "dimensions": [f"test_signal_{index}" for index in range(len(payload))],
    }


class BusTests(unittest.TestCase):
    def test_read_filters_sender_recipient_channel_and_ttl(self) -> None:
        bus = TeamCommunicationBus(default_ttl_ticks=2)
        bus.publish(sender_id="a", tick=1, payload=[1.0], payload_contract=_contract([1.0]))
        # Módulo 22: valores fora de [-1, 1] são clipados na transmissão —
        # o marcador distinto aqui é 0.2, dentro da faixa do canal.
        bus.publish(sender_id="a", tick=1, payload=[0.2], recipient_id="c", channel="x", payload_contract=_contract([0.2]))
        self.assertEqual(bus.read(recipient_id="a", tick=1), ())          # não lê as próprias
        self.assertEqual(len(bus.read(recipient_id="b", tick=1)), 1)      # a mensagem para "c" não é de "b"
        self.assertEqual(len(bus.read(recipient_id="c", tick=1)), 2)
        self.assertEqual(len(bus.read(recipient_id="c", tick=1, channel="x")), 1)
        self.assertEqual(bus.read(recipient_id="c", tick=1, latest_only=True)[0].payload, (0.2,))
        self.assertEqual(bus.read(recipient_id="b", tick=4), ())          # expirou (expires=3)

    def test_prune_clear_and_metrics(self) -> None:
        bus = TeamCommunicationBus(default_ttl_ticks=1)
        for tick in (0, 5):
            bus.publish(sender_id="a", tick=tick, payload=[0.0], payload_contract=_contract([0.0]))
        self.assertEqual(bus.prune(3), 1)
        self.assertEqual(bus.metrics, {"queued_messages": 1, "dropped_capacity": 0, "last_sequence": 2})
        self.assertEqual(bus.clear(), 1)
        self.assertEqual(bus.metrics, {"queued_messages": 0, "dropped_capacity": 0, "last_sequence": 0})
        with self.assertRaises(ValueError):
            bus.prune(-1)

    def test_capacity_drops_oldest(self) -> None:
        bus = TeamCommunicationBus(capacity=2, default_ttl_ticks=10)
        # Módulo 22: os marcadores precisam estar dentro da faixa do canal
        # [-1, 1] — valores fora dela são clipados na transmissão e deixam
        # de ser distintos (2.0 e 3.0 virariam ambos 1.0).
        for value in (0.1, 0.2, 0.3):
            bus.publish(sender_id="a", tick=0, payload=[value], payload_contract=_contract([value]))
        self.assertEqual([m.payload for m in bus.read(recipient_id="b", tick=0)], [(0.2,), (0.3,)])
        self.assertEqual(bus.metrics["dropped_capacity"], 1)

    def test_snapshot_round_trip_and_rejections(self) -> None:
        bus = TeamCommunicationBus(capacity=8, default_ttl_ticks=3)
        bus.publish(sender_id="a", tick=1, payload=[0.5, 1.5], channel="c", payload_contract=_contract([0.5, 1.5]))
        restored = TeamCommunicationBus.from_snapshot(bus._snapshot_unfiltered())
        self.assertEqual(restored._snapshot_unfiltered(), bus._snapshot_unfiltered())
        again = restored.publish(sender_id="a", tick=2, payload=[1.0], payload_contract=_contract([1.0]))
        self.assertEqual(again.sequence, 2)
        bad = bus._snapshot_unfiltered(); bad["schema_version"] = 2
        with self.assertRaises(ValueError):
            TeamCommunicationBus.from_snapshot(bad)
        bad = bus._snapshot_unfiltered(); bad["capacity"] = 0
        with self.assertRaises(ValueError):
            TeamCommunicationBus.from_snapshot(bad)
        bad = bus._snapshot_unfiltered(); bad["messages"] = bad["messages"] * 2
        with self.assertRaises(ValueError):
            TeamCommunicationBus.from_snapshot(bad)

    def test_publish_validation(self) -> None:
        bus = TeamCommunicationBus()
        for kwargs in (
            {"sender_id": " ", "tick": 0, "payload": [1.0], "payload_contract": _contract([1.0])},
            {"sender_id": "a", "tick": -1, "payload": [1.0], "payload_contract": _contract([1.0])},
            {"sender_id": "a", "tick": 0, "payload": [float("nan")], "payload_contract": _contract([1.0])},
            {"sender_id": "a", "tick": 0, "payload": [1.0], "ttl_ticks": -1, "payload_contract": _contract([1.0])},
            {"sender_id": "a", "tick": 0, "payload": [1.0], "channel": "", "payload_contract": _contract([1.0])},
        ):
            with self.assertRaises(ValueError):
                bus.publish(**kwargs)


class BoardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.board = SharedObjectiveBoard(["o1", "o2"])

    def test_claims_block_others_until_lease_expires_or_release(self) -> None:
        self.assertTrue(self.board.claim("o1", "a", tick=1, lease_ticks=2))
        self.assertFalse(self.board.claim("o1", "b", tick=2))
        self.assertTrue(self.board.claim("o1", "a", tick=2))      # dono renova
        self.assertEqual(self.board.expire(10), 1)
        self.assertTrue(self.board.claim("o1", "b", tick=10))
        self.assertFalse(self.board.release("o1", "a"))
        self.assertTrue(self.board.release("o1", "b"))
        self.assertFalse(self.board.release("o1", "b"))

    def test_release_owner_and_complete_by_non_owner(self) -> None:
        self.board.claim("o1", "a", tick=1, lease_ticks=5)
        self.board.claim("o2", "a", tick=1, lease_ticks=5)
        self.assertFalse(self.board.complete("o1", "b", tick=2))
        self.assertEqual(self.board.release_owner("a"), 2)
        self.assertTrue(self.board.complete("o1", "b", tick=2))
        self.assertTrue(self.board.is_completed("o1"))
        self.assertFalse(self.board.claim("o1", "c", tick=3))
        self.assertEqual(self.board.pending, ("o2",))
        self.assertEqual(self.board.completed, frozenset({"o1"}))

    def test_tick_transaction_commits_only_at_end(self) -> None:
        self.board.begin_tick(4)
        self.assertTrue(self.board.complete("o1", "a", tick=4))
        self.assertFalse(self.board.complete("o1", "b", tick=4))
        self.assertFalse(self.board.is_completed("o1"))
        with self.assertRaises(RuntimeError):
            self.board.claim("o2", "a", tick=5)
        with self.assertRaises(RuntimeError):
            self.board.begin_tick(5)
        self.assertEqual(self.board.end_tick(4), ("o1",))
        self.assertTrue(self.board.is_completed("o1"))
        with self.assertRaises(RuntimeError):
            self.board.end_tick(4)

    def test_abort_tick_discards_pending(self) -> None:
        self.board.begin_tick(1)
        self.board.complete("o1", "a", tick=1)
        self.board.abort_tick(1)
        self.assertFalse(self.board.is_completed("o1"))
        self.assertTrue(self.board.complete("o1", "a", tick=2))

    def test_reset_and_snapshot_round_trip(self) -> None:
        self.board.claim("o2", "a", tick=1, lease_ticks=3)
        self.board.begin_tick(1)
        self.board.complete("o1", "a", tick=1)
        restored = SharedObjectiveBoard.from_snapshot(self.board.snapshot())
        self.assertEqual(restored.snapshot(), self.board.snapshot())
        self.assertEqual(restored.end_tick(1), ("o1",))
        self.board.reset()
        self.assertEqual(self.board.snapshot()["claims"], [])
        self.assertEqual(self.board.completed, frozenset())

    def test_invalid_snapshots_and_arguments(self) -> None:
        good = self.board.snapshot()
        cases = (
            {**good, "schema_version": 9},
            {**good, "completed": ["zzz"]},
            {**good, "claims": [{"objective_id": "zzz", "owner_id": "a", "expires_tick": 1}]},
            {**good, "completed": ["o1"], "claims": [{"objective_id": "o1", "owner_id": "a", "expires_tick": 1}]},
            {**good, "pending_completed": ["o1"], "active_tick": None},
            {**good, "active_tick": -1},
        )
        for data in cases:
            with self.assertRaises(ValueError):
                SharedObjectiveBoard.from_snapshot(data)
        for args in (([],), (["a", "a"],), ([" "],)):
            with self.assertRaises(ValueError):
                SharedObjectiveBoard(*args)
        with self.assertRaises(ValueError):
            self.board.claim("nope", "a", tick=0)
        with self.assertRaises(ValueError):
            self.board.claim("o1", "a", tick=0, lease_ticks=0)


if __name__ == "__main__":
    unittest.main()
