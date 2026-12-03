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


def test_world_fact_keeps_location_for_living_agents_without_sharing_commands(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "explorer")
    receiver = _episode(memory, "receiver")

    sender.send_collective_chat(
        "world-fact",
        {
            "fact_key": "door:56:43",
            "category": "door",
            "payload": {
                "area": {"x": 56, "y": 43},
                "requires": "key",
                "action": "must-not-be-shared-as-command",
            },
        },
    )
    receiver._ingest_collective_messages()

    assert len(receiver.collective_chat_knowledge) == 1
    message = receiver.collective_chat_knowledge[0]
    assert message["payload"]["payload"]["area"] == {"x": 56, "y": 43}
    assert "action" not in message["payload"]["payload"]
    pending = receiver.pending_collective_map_messages()
    assert len(pending) == 1
    assert receiver._offer_cell(pending[0]) == (56, 43)


def test_world_fact_catalog_is_append_only_and_reads_latest_fact(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    common = {
        "map_id": "map-1", "fact_key": "enemy:20:32", "category": "enemy",
        "individual_id": "explorer", "generation": 0, "episode_id": "life-1",
        "tick": 10, "confidence": 1.0,
    }
    first = memory.record_world_fact(
        **common, payload={"area": {"x": 20, "y": 32}, "hits_to_defeat": 3},
        status="observed",
    )
    second = memory.record_world_fact(
        **common, payload={"area": {"x": 20, "y": 32}, "hits_to_defeat": 3},
        status="confirmed",
    )

    facts = memory.read_world_facts(map_id="map-1")
    assert len(facts) == 1
    assert facts[0]["fact_id"] == second
    assert facts[0]["fact_id"] > first
    assert facts[0]["category"] == "enemy"
    assert facts[0]["payload"]["hits_to_defeat"] == 3
    assert memory.read_world_facts(map_id="map-1", categories=("mission",)) == ()


def test_world_fact_requires_valid_provenance_and_confidence(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    import pytest
    with pytest.raises(ValueError):
        memory.record_world_fact(
            map_id="map", fact_key="bad", category="npc", payload={"name": "shop"},
            individual_id="a", generation=0, episode_id="ep", tick=1, confidence=1.5,
        )


def test_report_world_fact_persists_for_newborn_and_reaches_living_population(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "explorer")
    receiver = _episode(memory, "living-agent")

    sender.report_world_fact(
        "mission",
        "mission:activate-switch:3:4",
        {
            "name": "activate-switch",
            "area": {"x": 3, "y": 4},
            "required_for_goal": True,
            "status": "undiscovered",
        },
    )

    facts = memory.read_world_facts(map_id=sender.spatial_map_id)
    assert len(facts) == 1
    assert facts[0]["category"] == "mission"
    assert facts[0]["payload"]["area"] == {"x": 3, "y": 4}

    receiver._ingest_collective_messages()
    received = receiver.collective_chat_knowledge
    assert len(received) == 1
    assert received[0]["message_type"] == "world-fact"
    assert received[0]["payload"]["payload"]["area"] == {"x": 3, "y": 4}
    assert receiver._offer_cell(receiver.pending_collective_map_messages()[0]) == (3, 4)


def test_structured_chat_facts_are_also_consolidated_for_future_births(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "explorer")
    sender.send_collective_chat(
        "npc-dialogue",
        {"npc_id": "merchant-1", "topic": "shop", "response": "sells-sword"},
    )
    facts = memory.read_world_facts(map_id=sender.spatial_map_id)
    assert len(facts) == 1
    assert facts[0]["category"] == "npc_dialogue"
    assert facts[0]["payload"]["response"] == "sells-sword"


def test_newborn_snapshot_exposes_known_locations_as_optional_neural_offers(tmp_path):
    episode = _episode(WorldKnowledgeMemory(tmp_path / "world.sqlite3"), "newborn")
    episode.seed_collective_world_knowledge((
        {
            "fact_id": 12, "fact_key": "mission:3:4", "category": "mission",
            "payload": {"area": {"x": 3, "y": 4}, "required_for_goal": True},
            "individual_id": "predecessor", "generation": 2,
            "episode_id": "old-life", "tick": 80, "status": "discovered",
        },
    ))

    assert len(episode.collective_world_knowledge) == 1
    offers = episode.pending_collective_map_messages()
    assert len(offers) == 1
    assert episode._offer_cell(offers[0]) == (3, 4)
    assert episode._spatial_chat_decision_features()[0] == 1.0


def test_world_fact_is_interpreted_as_semantic_evidence(tmp_path):
    from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory

    memory = SemanticKnowledgeMemory(tmp_path / "individual.sqlite3")
    interpreted = memory.interpret({
        "message_id": -7,
        "sender_id": "ancestor",
        "generation": 2,
        "episode_id": "ancestor-life",
        "tick": 45,
        "message_type": "world-fact",
        "payload": {
            "fact_key": "mission:3:4",
            "category": "mission",
            "status": "confirmed",
            "payload": {"area": {"x": 3, "y": 4}, "required_for_goal": True},
        },
    })

    assert interpreted["relation"] == "has_fact"
    assert interpreted["subject"] == "mission"
    evidence = memory.query_relation(
        subject="mission", relation="has_fact", object="mission:3:4"
    )
    assert evidence["evidence_count"] == 1
    assert evidence["evidence"][0]["context"]["fact_payload"]["area"] == {"x": 3, "y": 4}


def test_individuals_start_with_different_collective_reference_positions(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    facts = (
        {
            "fact_id": 20, "fact_key": "mission:a", "category": "mission",
            "payload": {"area": {"x": 3, "y": 4}},
            "individual_id": "old-a", "generation": 0, "episode_id": "a", "tick": 1,
        },
        {
            "fact_id": 10, "fact_key": "mission:b", "category": "mission",
            "payload": {"area": {"x": 30, "y": 40}},
            "individual_id": "old-b", "generation": 0, "episode_id": "b", "tick": 1,
        },
    )
    first = _episode(memory, "agent-0")
    second = _episode(memory, "agent-5")
    first.seed_collective_world_knowledge(facts)
    second.seed_collective_world_knowledge(facts)

    assert first._offer_cell(first.pending_collective_map_messages()[0]) != (
        second._offer_cell(second.pending_collective_map_messages()[0])
    )
