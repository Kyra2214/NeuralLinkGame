"""A arquitetura 2+X mantém somente dois bancos compartilhados."""

from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
import pytest


def test_two_core_databases_plus_experiment_scoped_collective_store(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    collective_path = tmp_path / "collective.sqlite3"
    collective = CollectiveMemory(collective_path, allow_unscoped=True)
    world = WorldKnowledgeMemory(
        manager.heritage_path,
        chat_database_path=manager.chat_path,
    )
    deposit = CollectiveExperienceDeposit(collective_path)
    manager.acquire("agent-1")

    assert collective.database_path == collective_path
    assert world.database_path == manager.heritage_path
    assert world.chat_database_path == manager.chat_path
    assert deposit.path == collective_path
    assert manager.database_count == 3  # dois centrais + um slot individual
    assert len(tuple(tmp_path.glob("*.sqlite3"))) == 3  # inclui o auxiliar do experimento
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
            map_id="phase-a:revision:1", reader_id="operator"
        )] == [message_id]
    with world.round():
        assert world.read_all_messages(
            map_id="phase-a:revision:1", reader_id="operator"
        ) == ()

    baseline = deposit.baseline("phase-a:revision:1")
    assert len(baseline["events"]) == 1
    assert baseline["events"][0]["message_id"] == message_id
    assert world.stats()["chat"]["archived"] == 1
    assert world.stats()["chat"]["expired"] == 1


def test_population_memory_namespace_is_persisted_and_cannot_be_reused_by_another_experiment(tmp_path):
    PopulationMemoryManager(tmp_path, experiment_id="experiment-a")
    reopened = PopulationMemoryManager(tmp_path, experiment_id="experiment-a")
    assert reopened.experiment_id == "experiment-a"
    with pytest.raises(ValueError, match="outro experimento"):
        PopulationMemoryManager(tmp_path, experiment_id="experiment-b")
    with pytest.raises(ValueError, match="outro experimento"):
        PopulationMemoryManager(tmp_path)


def test_experiment_namespace_cannot_be_attached_retroactively_to_legacy_history(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    manager.acquire("agent-a")
    with pytest.raises(ValueError, match="histórico"):
        PopulationMemoryManager(tmp_path, experiment_id="new-experiment")



def test_collective_memory_and_deposit_share_experiment_namespace(tmp_path):
    path = tmp_path / "collective.sqlite3"
    collective = CollectiveMemory(path, experiment_id="experiment-a")
    deposit = CollectiveExperienceDeposit(path, experiment_id="experiment-a")

    assert collective.experiment_id == "experiment-a"
    assert deposit.experiment_id == "experiment-a"
    with pytest.raises(ValueError, match="outro experimento"):
        CollectiveMemory(path, experiment_id="experiment-b")
    with pytest.raises(ValueError, match="outro experimento"):
        CollectiveExperienceDeposit(path, experiment_id="experiment-b")
    with pytest.raises(ValueError, match="outro experimento"):
        CollectiveMemory(path, allow_unscoped=True)


def test_legacy_collective_history_cannot_be_marked_with_experiment_id(tmp_path):
    path = tmp_path / "collective.sqlite3"
    memory = CollectiveMemory(path, allow_unscoped=True)
    memory.classify_and_record(
        "finding",
        phase_id="phase-a",
        phase_revision=1,
        context_id="context-a",
        individual_id="agent-a",
        generation=0,
        episode_id="episode-a",
        tick=1,
        validated=False,
    )

    with pytest.raises(ValueError, match="histórico"):
        CollectiveExperienceDeposit(path, experiment_id="experiment-a")


def test_legacy_experience_deposit_history_cannot_be_marked_retroactively(tmp_path):
    path = tmp_path / "deposit.sqlite3"
    deposit = CollectiveExperienceDeposit(path)
    deposit.archive("map-a", [{
        "message_id": 1,
        "sender_id": "agent-a",
        "generation": 0,
        "tick": 1,
        "message_type": "interaction-result",
        "recipient_id": None,
        "payload": {"result": "success"},
    }])

    with pytest.raises(ValueError, match="histórico"):
        CollectiveMemory(path, experiment_id="experiment-a")
