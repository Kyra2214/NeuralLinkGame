from __future__ import annotations

import json
import sqlite3

from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory


def test_same_collective_message_received_by_two_individuals_is_one_evidence(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    message = {
        "message_id": 41,
        "sender_id": "origin-agent",
        "generation": 0,
        "episode_id": "origin-episode",
        "tick": 17,
        "message_type": "interaction-result",
        "payload": {
            "tool": "key",
            "target_material": "door",
            "result": "success",
            "effect": "opened",
        },
    }

    for receiver_id in ("receiver-a", "receiver-b"):
        memory = manager.acquire(receiver_id)
        semantic = SemanticKnowledgeMemory(
            memory.database_path,
            table_name="interpreted_semantic_evidence",
        )
        semantic.interpret(message)
        manager.consolidate_and_release(
            individual_id=receiver_id,
            generation=1,
            episode_id=f"{receiver_id}-episode",
        )

    with sqlite3.connect(manager.heritage_path) as db:
        row = db.execute(
            """
            SELECT r.payload_json, COUNT(e.evidence_hash)
            FROM knowledge_records AS r
            JOIN knowledge_evidence AS e ON e.record_id = r.record_id
            WHERE r.kind = 'semantic-relation'
            GROUP BY r.record_id
            """
        ).fetchone()

    assert row is not None
    payload = json.loads(row[0])
    assert row[1] == 1
    assert payload["evidence_count"] == 1
    manager.close()

def test_structured_identity_keeps_colon_delimited_origins_independent(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    messages = (
        {
            "message_id": 41,
            "sender_id": "origin:agent",
            "generation": 0,
            "episode_id": "origin-episode",
            "tick": 17,
            "message_type": "interaction-result",
            "payload": {
                "tool": "key",
                "target_material": "door",
                "result": "success",
                "effect": "opened",
            },
        },
        {
            "message_id": 41,
            "sender_id": "origin",
            "generation": 0,
            "episode_id": "agent:origin-episode",
            "tick": 17,
            "message_type": "interaction-result",
            "payload": {
                "tool": "key",
                "target_material": "door",
                "result": "success",
                "effect": "opened",
            },
        },
    )

    for index, message in enumerate(messages):
        receiver_id = f"receiver-{index}"
        memory = manager.acquire(receiver_id)
        semantic = SemanticKnowledgeMemory(
            memory.database_path,
            table_name="interpreted_semantic_evidence",
        )
        semantic.interpret(message)
        manager.consolidate_and_release(
            individual_id=receiver_id,
            generation=1,
            episode_id=f"{receiver_id}-episode",
        )

    with sqlite3.connect(manager.heritage_path) as db:
        row = db.execute(
            """
            SELECT r.payload_json, COUNT(e.evidence_hash)
            FROM knowledge_records AS r
            JOIN knowledge_evidence AS e ON e.record_id = r.record_id
            WHERE r.kind = 'semantic-relation'
            GROUP BY r.record_id
            """
        ).fetchone()

    assert row is not None
    payload = json.loads(row[0])
    assert row[1] == 2
    assert payload["evidence_count"] == 2
    manager.close()
