from types import SimpleNamespace

import pytest

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.memory.collective_memory import CollectiveMemory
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
    memory = CollectiveMemory(tmp_path / "collective.sqlite3")
    memory.classify_and_record(
        "safe-door-interaction",
        phase_id="phase",
        phase_revision=1,
        context_id="door-context",
        individual_id="agent-a",
        generation=2,
        episode_id="episode-a",
        tick=20,
        metadata={
            "state": {"x": 12, "y": 8, "sensor": [0.1, 0.2]},
            "action": {"move": [0.0, 1.0]},
            "consequence": {
                "event": "door.opened",
                "position": {"x": 12, "y": 8},
            },
            "lesson": "the key opened this door",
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
