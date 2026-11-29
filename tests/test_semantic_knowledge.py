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
    assert interpreted["object"] == "wood"
    assert interpreted["outcome"] == "success"

    hypothesis = memory.hypothesize_tool_material(tool="key", material="wood")
    assert hypothesis["supported"] is True
    assert hypothesis["successes"] == 1
    assert hypothesis["provenance"][0]["sender_id"] == "individual-B"


def test_failed_stick_attempt_is_preserved_without_becoming_success(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    memory.interpret(_message(
        1, "individual-B",
        {"tool": "stick", "target_id": "door-83", "target_material": "wood",
         "effect": "no-effect"},
        result="failure",
    ))

    hypothesis = memory.hypothesize_tool_material(tool="stick", material="wood")
    assert hypothesis["evidence_count"] == 1
    assert hypothesis["successes"] == 0
    assert hypothesis["failures"] == 1
    assert hypothesis["supported"] is False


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


def test_interpreter_ignores_nonsemantic_message_types(tmp_path):
    memory = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    message = _message(1, "A", {"direction": "east"})
    message["message_type"] = "movement-command"
    assert memory.interpret(message) is None
    assert memory.stats()["evidence"] == 0
