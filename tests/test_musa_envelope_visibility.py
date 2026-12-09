"""Módulo 24 — visibilidade por envelope em leitura coletiva (D1, C5, C7).

read_all_messages sem reader_id e TeamCommunicationBus.snapshot() sem
destinatário expunham mensagens INDIVIDUAL alheias, linhas legadas
MISSION_SECRET e envelopes (quem recebe o quê, quando e de quem). A
correção aplica a decisão única de entrega do módulo 09
(is_deliverable, via _envelope_visible_to_reader) à leitura coletiva e
o filtro de endereçamento de read() ao snapshot cooperativo.
"""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from neural_link_game.cooperation.team import TeamCommunicationBus
from neural_link_game.engine.events import AccessClass
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _contract(payload):
    return {
        "id": "test.cooperative_payload", "version": 1, "width": len(payload),
        "semantics": "sinal de teste ordenado por dimensão",
        "dimensions": [f"test_signal_{index}" for index in range(len(payload))],
    }


def _tmp_path():
    return Path(tempfile.mkdtemp())


class ChatCollectiveReadTests(unittest.TestCase):
    def _chat(self):
        chat = WorldKnowledgeMemory(_tmp_path() / "chat.sqlite3")
        chat.publish_message(
            map_id="map", sender_id="alice", generation=1,
            episode_id="ep-a", tick=1, message_type="note",
            payload={"note": "MARKER-IND-7Q3Z", "value": 42},
            recipient_id="alice", access_class=AccessClass.INDIVIDUAL,
        )
        chat.publish_message(
            map_id="map", sender_id="bob", generation=1,
            episode_id="ep-b", tick=2, message_type="note",
            payload={"note": "MARKER-IND-BOB", "value": 7},
            recipient_id="bob", access_class=AccessClass.INDIVIDUAL,
        )
        chat.publish_message(
            map_id="map", sender_id="alice", generation=1,
            episode_id="ep-a", tick=3, message_type="warning",
            payload={"note": "MARKER-PUB", "value": 1},
            access_class=AccessClass.PUBLIC,
        )
        # Linha legada inserida direto no SQLite, como na auditoria.
        conn = sqlite3.connect(chat.chat_database_path)
        conn.execute(
            "INSERT INTO collective_messages "
            "(map_id, sender_id, generation, episode_id, tick, message_type,"
            " payload_json, recipient_id, created_at, access_class) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("map", "legacy", 1, "ep-legacy", 4, "note",
             json.dumps({"code": "MARKER-SECRET-9911", "goal_distance": 307}),
             "alice", 0.0, "mission_secret"),
        )
        conn.execute(
            "INSERT INTO collective_messages "
            "(map_id, sender_id, generation, episode_id, tick, message_type,"
            " payload_json, recipient_id, created_at, access_class) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("map", "legacy", 1, "ep-legacy", 5, "note",
             json.dumps({"code": "MARKER-BOGUS-5511"}),
             "alice", 0.0, "bogus"),
        )
        conn.commit()
        conn.close()
        return chat

    def test_third_party_sees_only_public_broadcast(self) -> None:
        chat = self._chat()
        rows = chat.read_all_messages(map_id="map", reader_id="carol")
        dump = json.dumps(rows, default=str)
        self.assertNotIn("MARKER-IND-7Q3Z", dump)
        self.assertNotIn("MARKER-IND-BOB", dump)
        self.assertNotIn("MARKER-SECRET-9911", dump)
        self.assertNotIn("MARKER-BOGUS-5511", dump)
        self.assertNotIn("307", dump)
        # Nem o envelope das dirigidas: nenhum destinatário alheio vaza.
        self.assertEqual(
            {row["recipient_id"] for row in rows}, {None},
        )
        self.assertEqual(len(rows), 1)
        self.assertIn("MARKER-PUB", dump)

    def test_owner_sees_own_individual_not_others_nor_legacy(self) -> None:
        chat = self._chat()
        rows = chat.read_all_messages(map_id="map", reader_id="alice")
        dump = json.dumps(rows, default=str)
        self.assertIn("MARKER-IND-7Q3Z", dump)
        self.assertIn("MARKER-PUB", dump)
        self.assertNotIn("MARKER-IND-BOB", dump)
        self.assertNotIn("MARKER-SECRET-9911", dump)
        self.assertNotIn("MARKER-BOGUS-5511", dump)
        self.assertNotIn("307", dump)

    def test_operator_sees_only_public_broadcast(self) -> None:
        chat = self._chat()
        rows = chat.read_all_messages(map_id="map", reader_id="operator")
        dump = json.dumps(rows, default=str)
        self.assertEqual(len(rows), 1)
        self.assertIn("MARKER-PUB", dump)
        self.assertNotIn("MARKER-IND-7Q3Z", dump)
        self.assertNotIn("MARKER-SECRET-9911", dump)

    def test_read_all_messages_requires_reader_id(self) -> None:
        chat = self._chat()
        with self.assertRaises(TypeError):
            chat.read_all_messages(map_id="map")
        with self.assertRaises(ValueError):
            chat.read_all_messages(map_id="map", reader_id="")
        with self.assertRaises(ValueError):
            chat.read_all_messages(map_id="map", reader_id="   ")

    def test_unfiltered_variant_is_archiver_only_and_keeps_rows(self) -> None:
        # A variante interna existe para o arquivador (antes de apagar):
        # devolve as linhas dirigidas, com o envelope — mas o payload
        # continua sanitizado por conteúdo (goal_distance some).
        chat = self._chat()
        rows = chat._read_all_messages_unfiltered(map_id="map")
        dump = json.dumps(rows, default=str)
        self.assertEqual(len(rows), 5)
        self.assertIn("MARKER-IND-7Q3Z", dump)
        self.assertIn("MARKER-IND-BOB", dump)
        self.assertIn("MARKER-SECRET-9911", dump)
        self.assertNotIn("307", dump)
        self.assertEqual(
            {row["recipient_id"] for row in rows}, {"alice", "bob", None},
        )


class CooperativeSnapshotTests(unittest.TestCase):
    def _bus(self):
        bus = TeamCommunicationBus()
        bus.publish(
            sender_id="scout", tick=1, payload=(0.5, -0.5),
            payload_contract=_contract((0.5, -0.5)), recipient_id="carrier",
        )
        bus.publish(
            sender_id="scout", tick=1, payload=(0.25, 0.75),
            payload_contract=_contract((0.25, 0.75)), recipient_id="scout",
        )
        bus.publish(
            sender_id="carrier", tick=1, payload=(0.1, 0.2),
            payload_contract=_contract((0.1, 0.2)),
        )
        return bus

    def test_snapshot_without_recipient_is_metadata_only(self) -> None:
        bus = self._bus()
        snap = bus.snapshot()
        self.assertEqual(snap["messages"], [])
        self.assertEqual(snap["queued_messages"], 3)
        self.assertEqual(snap["sequence"], 3)
        self.assertNotIn("0.5", json.dumps(snap))

    def test_snapshot_by_unrelated_recipient_sees_only_broadcast(self) -> None:
        bus = self._bus()
        snap = bus.snapshot(recipient_id="carol")
        # Carol não é destinatária de nenhuma dirigida — mas o broadcast
        # (sem destinatário) é visível a todos, como em read().
        payloads = [tuple(m["payload"]) for m in snap["messages"]]
        self.assertEqual(payloads, [(0.1, 0.2)])
        self.assertEqual(snap["queued_messages"], 3)

    def test_snapshot_by_recipient_shows_only_its_messages(self) -> None:
        bus = self._bus()
        snap = bus.snapshot(recipient_id="carrier")
        payloads = [tuple(m["payload"]) for m in snap["messages"]]
        # Só a dirigida a ela: o broadcast é dela própria (read() também
        # nunca devolve as mensagens que o leitor enviou).
        self.assertEqual(payloads, [(0.5, -0.5)])
        # A mensagem que scout enviou a si próprio não é de mais ninguém.
        snap_scout = bus.snapshot(recipient_id="scout")
        payloads_scout = [tuple(m["payload"]) for m in snap_scout["messages"]]
        self.assertEqual(payloads_scout, [(0.1, 0.2)])

    def test_snapshot_rejects_empty_recipient_id(self) -> None:
        bus = self._bus()
        with self.assertRaises(ValueError):
            bus.snapshot(recipient_id="")
        with self.assertRaises(ValueError):
            bus.snapshot(recipient_id="   ")

    def test_unfiltered_snapshot_round_trip_preserves_all(self) -> None:
        bus = self._bus()
        restored = TeamCommunicationBus.from_snapshot(bus._snapshot_unfiltered())
        self.assertEqual(
            restored._snapshot_unfiltered(), bus._snapshot_unfiltered()
        )
        self.assertEqual(restored.metrics, bus.metrics)


if __name__ == "__main__":
    unittest.main()
