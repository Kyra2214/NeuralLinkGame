from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _episode(memory, individual_id):
    episode = EpisodeRunner(
        create_single_goal_400_phase(),
        individual_id=individual_id,
    )
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    return episode


def test_individuals_receive_structured_discoveries_and_interaction_results(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    individual_a = _episode(memory, "individual-A")
    individual_b = _episode(memory, "individual-B")

    individual_a.send_collective_chat(
        "area-discovery",
        {
            "area": {"x": 84, "y": 0},
            "classification": "green",
            "evidence": "entered-unknown-area",
        },
    )
    individual_a.send_collective_chat(
        "interaction-result",
        {
            "target_id": "door-83",
            "tool": "key",
            "result": "success",
            "effect": "door-opened",
        },
    )

    individual_b._ingest_collective_messages()
    received = individual_b.collective_chat_knowledge
    pending = individual_b.pending_collective_map_messages()

    # Descobertas espaciais aguardam decisão voluntária; resultados de interação
    # entram diretamente no conhecimento recebido.
    assert len(received) == 1
    assert received[0]["sender_id"] == "individual-A"
    assert received[0]["message_type"] == "interaction-result"
    assert received[0]["payload"]["tool"] == "key"
    assert received[0]["payload"]["result"] == "success"
    assert len(pending) == 1
    assert pending[0]["sender_id"] == "individual-A"
    assert pending[0]["payload"]["area"] == {"x": 84, "y": 0}


def test_collective_chat_survives_sender_life_and_is_available_to_newborn(tmp_path):
    database = tmp_path / "world.sqlite3"
    memory = WorldKnowledgeMemory(database)
    predecessor = _episode(memory, "individual-dead")
    predecessor.send_collective_chat(
        "experience-note",
        {
            "subject": "monster-1",
            "action": "axe-attack",
            "result": "partial",
            "consequence": "monster-wounded-individual-died",
        },
    )

    # A nova vida abre o mesmo banco, sem depender da sobrevivência do autor.
    newborn = _episode(WorldKnowledgeMemory(database), "individual-newborn")
    newborn._ingest_collective_messages()

    assert len(newborn.collective_chat_knowledge) == 1
    assert newborn.collective_chat_knowledge[0]["sender_id"] == "individual-dead"
    assert newborn.collective_chat_knowledge[0]["payload"]["result"] == "partial"


def test_collective_chat_can_be_addressed_to_one_individual(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "sender")
    recipient = _episode(memory, "recipient")
    bystander = _episode(memory, "bystander")

    sender.send_collective_chat(
        "npc-dialogue",
        {"npc_id": "npc-1", "topic": "door-83", "response": "needs-key"},
        recipient_id="recipient",
    )

    recipient._ingest_collective_messages()
    bystander._ingest_collective_messages()

    assert len(recipient.collective_chat_knowledge) == 1
    assert bystander.collective_chat_knowledge == ()


def test_collective_chat_rejects_unknown_message_types(tmp_path):
    episode = _episode(
        WorldKnowledgeMemory(tmp_path / "world.sqlite3"),
        "individual-A",
    )

    try:
        episode.send_collective_chat("movement-command", {"direction": "east"})
    except ValueError:
        pass
    else:
        raise AssertionError("Comandos de movimento não podem ser mensagens de chat.")
