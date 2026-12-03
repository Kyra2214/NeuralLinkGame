from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from neural_link_game.memory import population_memory
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


class PopulationMemoryTests(unittest.TestCase):
    def test_transaction_closes_connection_when_begin_immediate_fails(self) -> None:
        class LockedConnection:
            row_factory = None

            def __init__(self):
                self.closed = False
                self.rolled_back = False

            def execute(self, statement):
                if statement == "BEGIN IMMEDIATE":
                    raise sqlite3.OperationalError("database is locked")

            def rollback(self):
                self.rolled_back = True

            def close(self):
                self.closed = True

        connection = LockedConnection()
        with patch.object(population_memory.sqlite3, "connect", return_value=connection):
            with self.assertRaisesRegex(sqlite3.OperationalError, "database is locked"):
                with population_memory._transaction(Path("unused.sqlite3")):
                    self.fail("O corpo da transação não deveria ser executado.")

        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)

    def test_dynamic_two_plus_x_and_slot_reuse_after_consolidation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = PopulationMemoryManager(temporary)
            first = manager.acquire("agent-a")
            second = manager.acquire("agent-b")

            self.assertEqual(manager.active_count, 2)
            self.assertEqual(manager.database_count, 4)
            self.assertNotEqual(first.database_path, second.database_path)

            first.record_knowledge(
                knowledge_key="area:84:classification",
                kind="area-discovery",
                payload={"area": 84, "classification": "green"},
                individual_id="agent-a",
                generation=0,
                episode_id="episode-a",
                tick=12,
                outcome="success",
                evidence={"observation": "entered-unknown-area"},
            )
            old_slot = first.slot_id
            result = manager.consolidate_and_release(
                individual_id="agent-a", generation=0, episode_id="episode-a"
            )

            self.assertEqual(result.knowledge_records, 1)
            self.assertEqual(result.evidence_records, 1)
            self.assertEqual(manager.active_count, 1)
            self.assertEqual(first.query_local_knowledge(), ())

            replacement = manager.acquire("agent-c")
            self.assertEqual(replacement.slot_id, old_slot)
            self.assertEqual(manager.database_count, 4)
            manager.consolidate_and_release(
                individual_id="agent-c", generation=0, episode_id="episode-c"
            )
            manager.consolidate_and_release(
                individual_id="agent-b", generation=0, episode_id="episode-b"
            )
            manager.close()

    def test_inheritance_copies_references_not_knowledge_records(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = PopulationMemoryManager(temporary)
            parent_memory = manager.acquire("parent")
            parent_memory.record_knowledge(
                knowledge_key="tool:key:opens:door",
                kind="interaction-result",
                payload={"tool": "key", "effect": "door-opened"},
                individual_id="parent",
                generation=2,
                episode_id="parent-life",
                tick=41,
                outcome="success",
                evidence={"attempt": 2, "result": "opened"},
            )
            manager.consolidate_and_release(
                individual_id="parent", generation=2, episode_id="parent-life"
            )

            child_memory = manager.acquire("child")
            inherited = manager.load_inheritance(
                parent_id="parent", child_id="child", child_memory=child_memory
            )

            self.assertEqual(len(inherited), 1)
            self.assertEqual(inherited[0].payload["effect"], "door-opened")
            self.assertEqual(child_memory.inherited_reference_ids(), (inherited[0].record_id,))
            with sqlite3.connect(child_memory.database_path) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM local_knowledge").fetchone()[0], 0)
            with sqlite3.connect(manager.heritage_path) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM knowledge_records").fetchone()[0], 1)
                self.assertEqual(
                    db.execute(
                        "SELECT COUNT(*) FROM individual_knowledge_refs WHERE individual_id='child'"
                    ).fetchone()[0],
                    1,
                )

            manager.consolidate_and_release(
                individual_id="child", generation=3, episode_id="child-life"
            )
            manager.close()

    def test_chat_cycle_discards_unreceived_messages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = PopulationMemoryManager(temporary)
            manager.acquire("agent-a")
            manager.acquire("agent-b")

            world_database_path = Path(temporary) / "world-knowledge.sqlite3"
            chat = WorldKnowledgeMemory(
                world_database_path,
                chat_database_path=manager.chat_path,
            )
            self.assertNotEqual(chat.database_path, manager.heritage_path)
            map_id = "test-map"
            chat.publish_message(
                map_id=map_id,
                sender_id="agent-a",
                generation=0,
                episode_id="episode-a",
                tick=100,
                message_type="experience-note",
                payload={"summary": "green area observed without coordinates"},
            )

            self.assertEqual(
                len(chat.read_messages(map_id=map_id, reader_id="agent-b")), 1
            )
            self.assertEqual(chat.clear_messages(map_id=map_id), 1)
            self.assertEqual(
                chat.read_messages(map_id=map_id, reader_id="agent-a"), ()
            )
            self.assertEqual(
                chat.read_messages(map_id=map_id, reader_id="agent-b"), ()
            )

            manager.consolidate_and_release(
                individual_id="agent-a", generation=0, episode_id="episode-a"
            )
            manager.consolidate_and_release(
                individual_id="agent-b", generation=0, episode_id="episode-b"
            )
            manager.close()


if __name__ == "__main__":
    unittest.main()
