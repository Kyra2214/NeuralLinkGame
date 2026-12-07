from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory


def _message(message_id, sender, payload, *, result="success", generation=0):
    return {
        "message_id": message_id,
        "sender_id": sender,
        "generation": generation,
        "episode_id": f"episode-{sender}",
        "tick": message_id * 10,
        "message_type": "interaction-result",
        "payload": {"result": result, **payload},
    }


def test_interpreter_normalizes_door_tool_material_and_result(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    interpreted = memory.interpret(_message(
        1, "individual-B",
        {"tool": "key", "target_id": "door-83", "target_material": "wood",
         "effect": "door-opened"},
    ))

    assert interpreted["subject"] == "key"
    assert interpreted["relation"] == "used_on"
    assert interpreted["object"] == "door-83"
    assert interpreted["outcome"] == "success"

    door_evidence = memory.query_relation(subject="key", relation="used_on", object="door-83")
    assert door_evidence["successes"] == 1
    assert door_evidence["evidence"][0]["sender_id"] == "individual-B"
    # Abrir uma porta não ensina que a chave atua sobre madeira como material.
    assert memory.hypothesize_tool_material(tool="key", material="wood")["supported"] is False


def test_failed_stick_attempt_is_preserved_without_becoming_success(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    memory.interpret(_message(
        1, "individual-B",
        {"tool": "stick", "target_id": "door-83", "target_material": "wood",
         "effect": "no-effect"},
        result="failure",
    ))

    evidence = memory.query_relation(subject="stick", relation="used_on", object="door-83")
    assert evidence["evidence_count"] == 1
    assert evidence["successes"] == 0
    assert evidence["failures"] == 1


def test_axe_evidence_is_scoped_to_wood_not_every_obstacle(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    memory.interpret(_message(
        1, "individual-E",
        {"tool": "axe", "target_id": "door-83", "target_material": "wood",
         "effect": "destroyed"},
    ))

    wood = memory.hypothesize_tool_material(tool="axe", material="wood")
    stone = memory.hypothesize_tool_material(tool="axe", material="stone")

    assert wood["supported"] is True
    assert wood["confidence"] == 1.0
    assert stone["supported"] is False
    assert stone["evidence_count"] == 0


def test_partial_combat_and_death_consequence_are_retained(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    memory.interpret(_message(
        1, "individual-A",
        {"tool": "axe", "target_id": "monster-1", "target_kind": "monster",
         "damage": 1, "agent_died": True, "consequence": "monster-wounded"},
        result="partial",
    ))

    result = memory.query_relation(
        subject="axe", relation="used_on", object="monster"
    )
    assert result["partial"] == 1
    assert result["evidence"][0]["sender_id"] == "individual-A"
    assert result["evidence"][0]["consequences"]["agent_died"] is True
    assert result["evidence"][0]["consequences"]["damage"] == 1


def test_duplicate_message_is_not_counted_twice_and_new_life_inherits(tmp_path):
    path = tmp_path / "semantic.sqlite3"
    first_life = SemanticKnowledgeMemory(path)
    message = _message(
        1, "dead-individual",
        {"tool": "axe", "target_material": "wood", "effect": "destroyed"},
        generation=0,
    )
    first_life.interpret(message)
    first_life.interpret(message)

    next_generation = SemanticKnowledgeMemory(path)
    hypothesis = next_generation.hypothesize_tool_material(tool="axe", material="wood")
    assert hypothesis["evidence_count"] == 1
    assert hypothesis["provenance"][0]["generation"] == 0


def test_reused_message_id_with_different_origin_or_content_is_rejected(tmp_path):
    import pytest

    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    original = _message(
        7, "sender-A",
        {"tool": "axe", "target_material": "wood", "effect": "destroyed"},
    )
    memory.interpret(original)

    conflicting = _message(
        7, "sender-B",
        {"tool": "stick", "target_material": "stone", "effect": "no-effect"},
        result="failure",
    )
    with pytest.raises(ValueError, match="message_id já registrado"):
        memory.interpret(conflicting)

    assert memory.stats()["evidence"] == 1
    assert memory.query_relation(
        subject="axe", relation="can_destroy", object="wood"
    )["evidence_count"] == 1


def test_interpreter_ignores_nonsemantic_message_types(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    message = _message(1, "A", {"direction": "east"})
    message["message_type"] = "movement-command"
    assert memory.interpret(message) is None
    assert memory.stats()["evidence"] == 0

def test_episode_ingestion_interprets_message_before_next_brain_decision(tmp_path):
    from neural_link_game.engine.episode import EpisodeRunner
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

    shared_chat = WorldKnowledgeMemory(tmp_path / "chat.sqlite3")
    semantic = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = EpisodeRunner(create_single_goal_400_phase(), individual_id="sender")
    sender.world_knowledge_memory = shared_chat
    sender.send_collective_chat(
        "interaction-result",
        {"tool": "key", "target_id": "door-83", "target_material": "wood",
         "result": "success", "effect": "door-opened"},
    )

    receiver = EpisodeRunner(create_single_goal_400_phase(), individual_id="receiver")
    receiver.world_knowledge_memory = shared_chat
    receiver.semantic_knowledge_memory = semantic
    receiver.collective_communication_enabled = True
    receiver.observe()  # A ingestão ocorre antes da leitura sensorial usada pela rede.
    assert receiver.accept_collective_semantic_message(1) is True

    assert receiver._interpreted_collective_knowledge[0]["subject"] == "key"
    assert semantic.query_relation(subject="key", relation="used_on", object="door-83")["successes"] == 1
    assert semantic.hypothesize_tool_material(tool="key", material="wood")["supported"] is False


def test_collective_semantic_sensor_exposes_interpreted_evidence_to_brain(tmp_path):
    from neural_link_game.domain.sensors import CollectiveSemanticSensor

    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    memory.interpret(_message(
        1, "predecessor",
        {"tool": "axe", "target_material": "wood", "effect": "destroyed"},
    ))
    sensor = CollectiveSemanticSensor(memory)

    values = sensor.read(None, "newborn")

    assert sensor.descriptor.output_size == 4
    assert values == (0.05, 1.0, 0.0, 1.0)


def test_collective_semantic_sensor_snapshot_keeps_four_inputs():
    from neural_link_game.domain.individual_snapshot import _sensor_from_dict, _sensor_to_dict
    from neural_link_game.domain.sensors import CollectiveSemanticSensor

    class EmptyMemory:
        def features(self):
            return (0.0, 0.0, 0.0, 0.0)

    original = CollectiveSemanticSensor(EmptyMemory())
    serialized = _sensor_to_dict(original)
    restored = _sensor_from_dict(serialized)

    assert serialized["feature_count"] == 4
    assert restored.descriptor.output_size == 4
