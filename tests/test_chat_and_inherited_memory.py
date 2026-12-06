"""ChatMemory (canal temporário por ciclo) e referências/snapshots herdados da memória individual."""

import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from neural_link_game.memory.population_memory import ChatMemory, IndividualMemory


class ChatMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.chat = ChatMemory(Path(self._tmp.name) / "chat.db")

    def _publish(self, cycle=1, sender="a", recipient=None, payload=None):
        return self.chat.publish(
            cycle_id=cycle, sender_id=sender, generation=0, episode_id="e1", tick=3,
            message_type="hint", payload=payload or {"x": 1}, recipient_id=recipient)

    def test_publish_assigns_increasing_ids_and_round_trips_payload(self) -> None:
        first, second = self._publish(payload={"k": [1, 2]}), self._publish()
        self.assertLess(first, second)
        message = self.chat.read_cycle(cycle_id=1, reader_id="b")[0]
        self.assertEqual(message["payload"], {"k": [1, 2]})
        self.assertEqual((message["sender_id"], message["tick"], message["message_type"]), ("a", 3, "hint"))

    def test_direct_messages_visible_only_to_recipient_and_cycles_are_isolated(self) -> None:
        self._publish(recipient="b", payload={"to": "b"})
        self._publish(payload={"to": "all"})
        self._publish(cycle=2, payload={"other": 1})
        self.assertEqual([m["payload"] for m in self.chat.read_cycle(cycle_id=1, reader_id="b")],
                         [{"to": "b"}, {"to": "all"}])
        self.assertEqual([m["payload"] for m in self.chat.read_cycle(cycle_id=1, reader_id="c")],
                         [{"to": "all"}])
        self.assertEqual(len(self.chat.read_cycle(cycle_id=2, reader_id="c")), 1)

    def test_clear_cycle_discards_unread_messages_only_for_that_cycle(self) -> None:
        self._publish(recipient="zzz")
        self._publish(cycle=2)
        self.assertEqual(self.chat.clear_cycle(1), 1)
        self.assertEqual(self.chat.clear_cycle(1), 0)
        self.assertEqual(len(self.chat.read_cycle(cycle_id=2, reader_id="x")), 1)

    def test_clear_cycle_validates_cycle_id_and_keeps_messages(self) -> None:
        self._publish()
        for bad in (-1, True, 1.0, "1", None):
            with self.subTest(cycle_id=bad), self.assertRaises(ValueError):
                self.chat.clear_cycle(bad)
        self.assertEqual(len(self.chat.read_cycle(cycle_id=1, reader_id="x")), 1)
        self.assertEqual(self.chat.clear_cycle(0), 0)

    def test_validation(self) -> None:
        for kwargs in ({"cycle": -1}, {"cycle": True}, {"sender": " "}, {"recipient": " "}):
            with self.assertRaises(ValueError):
                self._publish(**kwargs)
        base = dict(cycle_id=1, sender_id="a", generation=0, episode_id="e",
                    tick=0, message_type="m", payload={"x": 1})
        for override in ({"payload": {}}, {"payload": None}, {"generation": -1}, {"tick": -1}):
            with self.assertRaises(ValueError):
                self.chat.publish(**{**base, **override})
        with self.assertRaises(ValueError):
            self.chat.read_cycle(cycle_id=-1, reader_id="a")
        with self.assertRaises(ValueError):
            self.chat.read_cycle(cycle_id=1, reader_id=" ")

    def test_validation_covers_every_field_and_type(self) -> None:
        base = dict(cycle_id=1, sender_id="a", generation=0, episode_id="e",
                    tick=0, message_type="m", payload={"x": 1})
        invalid = (
            {"episode_id": " "}, {"episode_id": 5}, {"message_type": ""}, {"message_type": None},
            {"sender_id": None}, {"payload": [1]}, {"payload": "texto"},
            {"generation": True}, {"generation": 1.0}, {"tick": True}, {"tick": "1"},
            {"cycle_id": 1.0}, {"recipient_id": 7}, {"recipient_id": ""},
        )
        for override in invalid:
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.chat.publish(**{**base, **override})
        self.assertEqual(self.chat.read_cycle(cycle_id=1, reader_id="a"), ())

    def test_read_returns_every_stored_field(self) -> None:
        before = time.time()
        message_id = self.chat.publish(
            cycle_id=4, sender_id="alice", generation=5, episode_id="ep-9", tick=12,
            message_type="warn", payload={"a": {"b": [1, 2]}}, recipient_id="bob")
        after = time.time()
        (message,) = self.chat.read_cycle(cycle_id=4, reader_id="bob")
        created_at = message.pop("created_at")
        self.assertTrue(before <= created_at <= after)
        self.assertEqual(message, {
            "message_id": message_id, "cycle_id": 4, "sender_id": "alice", "generation": 5,
            "episode_id": "ep-9", "tick": 12, "message_type": "warn",
            "payload": {"a": {"b": [1, 2]}}, "recipient_id": "bob",
        })
        self._publish(cycle=6)  # broadcast: recipient_id fica None
        self.assertIsNone(self.chat.read_cycle(cycle_id=6, reader_id="x")[0]["recipient_id"])

    def test_unsupported_schema_version_is_rejected_on_reopen(self) -> None:
        with sqlite3.connect(self.chat.database_path) as db:
            db.execute("UPDATE chat_metadata SET value='999' WHERE key='schema_version'")
        with self.assertRaises(ValueError):
            ChatMemory(self.chat.database_path)

    def test_reopening_keeps_messages(self) -> None:
        self._publish(payload={"keep": True})
        reopened = ChatMemory(self.chat.database_path)
        self.assertEqual(reopened.read_cycle(cycle_id=1, reader_id="b")[0]["payload"], {"keep": True})


class InheritedMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.memory = IndividualMemory(Path(self._tmp.name) / "slot.db", slot_id="slot-1")

    def test_references_are_sorted_and_idempotent(self) -> None:
        for record in ("r2", "r1", "r2"):
            self.memory.add_inherited_reference(record, original_source_id="src")
        self.assertEqual(self.memory.inherited_reference_ids(), ("r1", "r2"))

    def test_duplicate_reference_keeps_the_first_original_source(self) -> None:
        self.memory.add_inherited_reference("r1", original_source_id="first")
        self.memory.add_inherited_reference("r1", original_source_id="second")
        with sqlite3.connect(self.memory.database_path) as db:
            rows = db.execute("SELECT record_id, original_source_id FROM inherited_refs").fetchall()
        self.assertEqual(rows, [("r1", "first")])

    def test_snapshot_exposes_all_fields_and_upsert_updates_kind(self) -> None:
        self.memory.add_inherited_snapshot(
            record_id="r1", knowledge_key="k", kind="fact", payload={"v": 1},
            original_source_id="p1", evidence=[{"e": 1}])
        self.assertEqual(self.memory.inherited_snapshot_records(), ({
            "record_id": "r1", "knowledge_key": "k", "kind": "fact", "payload": {"v": 1},
            "original_source_id": "p1", "evidence": [{"e": 1}],
        },))
        self.memory.add_inherited_snapshot(
            record_id="r1", knowledge_key="k2", kind="rule", payload={"v": 2},
            original_source_id="p3")
        (record,) = self.memory.inherited_snapshot_records()
        self.assertEqual((record["knowledge_key"], record["kind"]), ("k2", "rule"))

    def test_snapshot_upsert_replaces_by_record_id_and_orders_by_key(self) -> None:
        self.memory.add_inherited_snapshot(
            record_id="r1", knowledge_key="b-key", kind="fact", payload={"v": 1},
            original_source_id="p1", evidence=[{"e": 1}])
        self.memory.add_inherited_snapshot(
            record_id="r2", knowledge_key="a-key", kind="fact", payload={"v": 2},
            original_source_id="p1")
        self.memory.add_inherited_snapshot(
            record_id="r1", knowledge_key="b-key", kind="fact", payload={"v": 9},
            original_source_id="p2", evidence=[])
        records = self.memory.inherited_snapshot_records()
        self.assertEqual([r["knowledge_key"] for r in records], ["a-key", "b-key"])
        updated = records[1]
        self.assertEqual((updated["payload"], updated["original_source_id"], updated["evidence"]),
                         ({"v": 9}, "p2", []))
        self.assertEqual(records[0]["evidence"], [])


if __name__ == "__main__":
    unittest.main()
