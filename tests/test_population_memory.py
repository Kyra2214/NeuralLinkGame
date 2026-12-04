from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from neural_link_game.memory.population_memory import LazyEvidence, PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


class PopulationMemoryTests(unittest.TestCase):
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

    def test_inherited_evidence_is_loaded_only_when_requested_and_paginated(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = PopulationMemoryManager(temporary)
            parent = manager.acquire("parent")
            for tick in range(1, 8):
                parent.record_knowledge(
                    knowledge_key="semantic-relation:shared",
                    kind="semantic-relation",
                    payload={"evidence_count": tick},
                    individual_id="parent",
                    generation=1,
                    episode_id="parent-life",
                    tick=tick,
                    outcome="success",
                    evidence={"observation": tick},
                )
            manager.consolidate_and_release(
                individual_id="parent", generation=1, episode_id="parent-life"
            )

            child = manager.acquire("child")
            inherited = manager.load_inheritance(
                parent_id="parent", child_id="child", child_memory=child
            )
            self.assertEqual(len(inherited), 1)
            self.assertIsInstance(inherited[0].evidence, LazyEvidence)

            first_page = manager.query_inherited_evidence(
                inherited[0].record_id, limit=3, offset=0
            )
            second_page = manager.query_inherited_evidence(
                inherited[0].record_id, limit=3, offset=3
            )
            final_page = manager.query_inherited_evidence(
                inherited[0].record_id, limit=3, offset=6
            )
            all_evidence = first_page + second_page + final_page

            self.assertEqual(len(first_page), 3)
            self.assertEqual(len(second_page), 3)
            self.assertEqual(len(final_page), 1)
            self.assertEqual(
                [item["tick"] for item in all_evidence],
                list(range(1, 8)),
            )
            self.assertEqual(
                len({item["evidence_hash"] for item in all_evidence}), 7
            )
            with sqlite3.connect(manager.heritage_path) as db:
                self.assertEqual(
                    db.execute(
                        "SELECT COUNT(*) FROM knowledge_evidence WHERE record_id=?",
                        (inherited[0].record_id,),
                    ).fetchone()[0],
                    7,
                )
            with self.assertRaises(ValueError):
                manager.query_inherited_evidence(inherited[0].record_id, limit=0)
            with self.assertRaises(ValueError):
                manager.query_inherited_evidence(inherited[0].record_id, offset=-1)
            manager.consolidate_and_release(
                individual_id="child", generation=2, episode_id="child-life"
            )
            manager.close()

    def test_streaming_consolidation_preserves_all_kind_aggregates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = PopulationMemoryManager(temporary)
            parent = manager.acquire("parent")
            cases = {
                "semantic-context:ctx": (
                    "semantic-context",
                    [
                        {"reward": 1.0}, {"reward": -0.5}, {"reward": 0.0},
                    ],
                ),
                "learned-skill:skill": (
                    "learned-skill",
                    [
                        {"evidence_count": 2, "success_count": 2, "failure_count": 0,
                         "reward_sum": 1.5, "contributors_json": '["b","a"]'},
                        {"evidence_count": 1, "success_count": 1, "failure_count": 0,
                         "reward_sum": 0.5, "contributors_json": '["c","a"]'},
                    ],
                ),
                "semantic-relation:relation": (
                    "semantic-relation",
                    [
                        {"outcome": "success", "confidence": 0.5},
                        {"outcome": "failure", "confidence": 0.25},
                        {"outcome": "partial", "confidence": 0.75},
                    ],
                ),
                "transition-evidence:transition": (
                    "transition-evidence",
                    [
                        {"reward": 1.0, "consequences": ["opened", "moved"]},
                        {"reward": -0.25, "consequences": ["opened"]},
                    ],
                ),
            }
            for key, (kind, evidence_items) in cases.items():
                for tick, evidence in enumerate(evidence_items, start=1):
                    parent.record_knowledge(
                        knowledge_key=key,
                        kind=kind,
                        payload={"initial": True},
                        individual_id="parent",
                        generation=1,
                        episode_id="parent-life",
                        tick=tick,
                        outcome="observed",
                        evidence=evidence,
                    )

            manager.consolidate_and_release(
                individual_id="parent", generation=1, episode_id="parent-life"
            )
            child = manager.acquire("child")
            inherited = manager.load_inheritance(
                parent_id="parent", child_id="child", child_memory=child
            )
            payloads = {item.kind: item.payload for item in inherited}

            self.assertEqual(payloads["semantic-context"]["evidence_count"], 3)
            self.assertEqual(payloads["semantic-context"]["reward_sum"], 0.5)
            self.assertEqual(payloads["semantic-context"]["positive_count"], 1)
            self.assertEqual(payloads["semantic-context"]["negative_count"], 1)
            self.assertGreater(payloads["semantic-context"]["last_seen"], 0)

            skill = payloads["learned-skill"]
            self.assertEqual(skill["evidence_count"], 3)
            self.assertEqual(skill["success_count"], 3)
            self.assertEqual(skill["failure_count"], 0)
            self.assertEqual(skill["reward_sum"], 2.0)
            self.assertEqual(skill["contributors_json"], '["a","b","c"]')
            self.assertEqual(skill["status"], "validated")

            relation = payloads["semantic-relation"]
            self.assertEqual(relation["evidence_count"], 3)
            self.assertEqual(relation["success_count"], 1)
            self.assertEqual(relation["failure_count"], 1)
            self.assertEqual(relation["partial_count"], 1)
            self.assertEqual(relation["confidence_sum"], 1.5)

            transition = payloads["transition-evidence"]
            self.assertEqual(transition["count"], 2)
            self.assertEqual(transition["reward_sum"], 0.75)
            self.assertEqual(transition["consequences"], {"opened": 2, "moved": 1})

            manager.consolidate_and_release(
                individual_id="child", generation=2, episode_id="child-life"
            )
            manager.close()

    def test_chat_cycle_discards_unreceived_messages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = PopulationMemoryManager(temporary)
            manager.acquire("agent-a")
            manager.acquire("agent-b")

            chat = WorldKnowledgeMemory(
                manager.heritage_path,
                chat_database_path=manager.chat_path,
            )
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
