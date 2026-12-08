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


def test_individuals_receive_structured_experiences_and_interaction_results(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    individual_a = _episode(memory, "individual-A")
    individual_b = _episode(memory, "individual-B")

    individual_a.send_collective_chat(
        "experience-note",
        {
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

    # O resumo da descoberta e o resultado da interação são compartilhados sem
    # coordenadas, ações ou comandos espaciais.
    assert len(received) == 2
    by_type = {item["message_type"]: item for item in received}
    assert by_type["experience-note"]["payload"]["classification"] == "green"
    assert by_type["experience-note"]["payload"]["evidence"] == "entered-unknown-area"
    assert by_type["interaction-result"]["sender_id"] == "individual-A"
    assert by_type["interaction-result"]["payload"]["tool"] == "key"
    assert by_type["interaction-result"]["payload"]["result"] == "success"
    assert pending == ()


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


def test_unknown_received_message_type_is_observable_without_auto_acceptance(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "sender")
    recipient = _episode(memory, "recipient")

    sender.publish_collective_message(
        "future-experience-v9",
        {"opaque_fact": {"value": 42}},
    )
    recipient._ingest_collective_messages()

    assert recipient.collective_chat_knowledge == ()
    assert len(recipient.unhandled_collective_messages) == 1
    message = recipient.unhandled_collective_messages[0]
    assert message["message_type"] == "future-experience-v9"
    assert message["payload"] == {"opaque_fact": {"value": 42}}
    assert recipient.collective_communication_stats["unknown_messages"] == 1
    assert recipient.collective_communication_stats["messages_received"] == 1
