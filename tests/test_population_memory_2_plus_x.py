"""A arquitetura 2+X mantém somente dois bancos compartilhados."""

from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def test_collective_memory_and_chat_deposit_reuse_the_two_shared_databases(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    collective = CollectiveMemory(manager.heritage_path)
    world = WorldKnowledgeMemory(
        manager.heritage_path,
        chat_database_path=manager.chat_path,
    )
    deposit = CollectiveExperienceDeposit(manager.chat_path)
    manager.acquire("agent-1")

    assert collective.database_path == manager.heritage_path
    assert world.database_path == manager.heritage_path
    assert world.chat_database_path == manager.chat_path
    assert deposit.path == manager.chat_path
    assert manager.database_count == 3
    assert len(tuple(tmp_path.glob("*.sqlite3"))) == 2
    assert len(tuple((tmp_path / "individuals").glob("individual-*.sqlite3"))) == 1


def test_chat_expiration_archives_in_the_same_shared_database_transaction(tmp_path):
    chat_path = tmp_path / "chat.sqlite3"
    world = WorldKnowledgeMemory(
        tmp_path / "heritage.sqlite3",
        chat_database_path=chat_path,
    )
    deposit = CollectiveExperienceDeposit(chat_path)
    world.configure_message_lifecycle(ttl_rounds=1, archiver=deposit.archive)

    with world.round():
        message_id = world.publish_message(
            map_id="phase-a:revision:1",
            sender_id="agent-a",
            generation=0,
            episode_id="life-a",
            tick=4,
            message_type="interaction-result",
            payload={"result": "success", "consequence": {"event": "door.opened"}},
        )
    with world.round():
        assert [item["message_id"] for item in world.read_all_messages(
            map_id="phase-a:revision:1"
        )] == [message_id]
    with world.round():
        assert world.read_all_messages(map_id="phase-a:revision:1") == ()

    baseline = deposit.baseline("phase-a:revision:1")
    assert len(baseline["events"]) == 1
    assert baseline["events"][0]["message_id"] == message_id
    assert world.stats()["chat"]["archived"] == 1
    assert world.stats()["chat"]["expired"] == 1
