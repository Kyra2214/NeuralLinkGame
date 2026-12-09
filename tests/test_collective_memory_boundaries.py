from types import SimpleNamespace
import json
import sqlite3
import time

import pytest

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository


def test_collective_chat_strips_actions_and_spatial_coordinates(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    memory.publish_message(
        map_id="map",
        sender_id="agent-a",
        generation=1,
        episode_id="episode-a",
        tick=12,
        message_type="experience-note",
        payload={
            "result": "positive",
            "lesson": "door-opened",
            "action": {"vector": [0.1, 0.9]},
            "area": {"x": 12, "y": 8},
            "consequence": {
                "event": "door.opened",
                "position": {"x": 12, "y": 8},
            },
        },
    )

    messages = memory.read_messages(
        map_id="map", reader_id="agent-b", after_message_id=0
    )

    assert len(messages) == 1
    payload = messages[0]["payload"]
    assert payload["result"] == "positive"
    assert payload["lesson"] == "door-opened"
    assert payload["consequence"] == {"event": "door.opened"}
    assert "action" not in payload
    assert "area" not in payload


@pytest.mark.parametrize(
    "sensitive_key",
    (
        "goal_vector", "goal_position", "goal_direction", "goal_distance",
        "target_position", "target_direction", "target_distance", "destination",
        "waypoint", "objective_location", "objective_position", "objective_direction",
        "objective_distance", "distance_to_goal",
    ),
)
def test_collective_chat_strips_semantic_goal_aliases_recursively(tmp_path, sensitive_key):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    memory.publish_message(
        map_id="map",
        sender_id="agent-a",
        generation=1,
        episode_id="episode-a",
        tick=12,
        message_type="experience-note",
        payload={
            "result": "positive",
            "lesson": "door-opened",
            "nested": {sensitive_key: {"x": 12, "y": 8}},
        },
    )

    payload = memory.read_messages(
        map_id="map", reader_id="agent-b", after_message_id=0
    )[0]["payload"]

    assert payload == {
        "result": "positive", "lesson": "door-opened", "nested": {},
    }


def test_legacy_area_discovery_is_rejected_for_new_publications(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")

    with pytest.raises(ValueError, match="area-discovery foi descontinuada"):
        memory.publish_message(
            map_id="map",
            sender_id="agent-a",
            generation=1,
            episode_id="episode-a",
            tick=1,
            message_type="area-discovery",
            payload={"area": {"x": 1, "y": 2}, "classification": "green"},
        )


def test_collective_agent_query_exposes_results_not_actions_or_coordinates(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    discovery = "safe-door-interaction"
    first_evidence = {
        "state": {"x": 12, "y": 8, "sensor": [0.1, 0.2]},
        "action": {"move": [0.0, 1.0]},
        "consequence": {"event": "door.opened", "position": {"x": 12, "y": 8}},
        "lesson": "the key opened this door",
    }
    memory.classify_and_record(
        discovery,
        phase_id="phase",
        phase_revision=1,
        context_id="door-context",
        individual_id="agent-a",
        generation=2,
        episode_id="episode-a",
        tick=20,
        metadata=first_evidence,
        validated=True,
    )
    memory.classify_and_record(
        discovery,
        phase_id="phase",
        phase_revision=1,
        context_id="door-context",
        individual_id="agent-b",
        generation=2,
        episode_id="episode-b",
        tick=21,
        metadata={
            **first_evidence,
            "state": {"x": 13, "y": 8, "sensor": [0.2, 0.1]},
            "action": {"move": [0.1, 0.9]},
        },
        validated=True,
    )

    result = memory.query_for_agent(
        phase_id="phase", phase_revision=1, context_id="door-context"
    )

    assert len(result) == 1
    payload = result[0]["payload"]
    assert payload["consequence"] == {"event": "door.opened"}
    assert payload["metadata"]["lesson"] == "the key opened this door"
    assert "state" not in payload
    assert "action" not in payload["metadata"]
    assert "position" not in payload["consequence"]


def test_episodic_query_remains_private_even_with_legacy_shared_flag(tmp_path):
    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite3")
    result = SimpleNamespace(
        status="completed",
        score=5,
        final_tick=10,
        metrics={"steps": 10},
        experience=[],
        record_json="{}",
        initial_state={"sensor": 0.0},
        final_state={"sensor": 1.0},
    )
    repository.save_episode(
        episode_id="episode-a",
        individual_id="agent-a",
        generation=1,
        phase_id="phase",
        phase_revision=1,
        result=result,
    )
    repository.save_episode(
        episode_id="episode-b",
        individual_id="agent-b",
        generation=1,
        phase_id="phase",
        phase_revision=1,
        result=result,
    )
    runner = SimpleNamespace(
        episode_memory_repository=repository,
        phase=SimpleNamespace(phase_id="phase"),
        agent_id="agent-a",
        memory_retention_policy=None,
        shared_episodic_memory=True,
    )

    episodes = EpisodeRunner.query_episodic_memory(runner)

    assert [item["individual_id"] for item in episodes] == ["agent-a"]



def test_legacy_chat_rows_are_sanitized_when_read(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    with sqlite3.connect(memory.database_path) as db:
        db.execute(
            """INSERT INTO collective_messages(
                map_id, sender_id, generation, episode_id, tick, message_type,
                payload_json, recipient_id, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                "map", "old-agent", 1, "old-episode", 4, "experience-note",
                json.dumps({
                    "result": "positive",
                    "action": {"vector": [1.0, 0.0]},
                    "position": {"x": 5, "y": 8},
                    "evidence": {"event": "door.opened"},
                }),
                None, time.time(),
            ),
        )

    messages = memory.read_messages(
        map_id="map", reader_id="new-agent", after_message_id=0
    )

    assert messages[0]["payload"] == {
        "result": "positive", "evidence": {"event": "door.opened"}
    }


def test_experience_deposit_sanitizes_archived_and_inherited_events(tmp_path):
    deposit = CollectiveExperienceDeposit(tmp_path / "deposit.sqlite3")
    deposit.archive("map", [{
        "message_id": 1,
        "sender_id": "agent-a",
        "generation": 1,
        "tick": 8,
        "message_type": "interaction-result",
        "recipient_id": None,
        "payload": {
            "result": "success",
            "action": {"vector": [0.0, 1.0]},
            "coordinates": {"x": 4, "y": 9},
            "consequence": {"event": "door.opened"},
        },
    }])

    baseline = deposit.baseline("map")

    assert baseline["events"][0]["payload"] == {
        "result": "success", "consequence": {"event": "door.opened"}
    }
