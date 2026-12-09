"""Armazenamento da memória coletiva: conexão persistente, transação por rodada e contadores."""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from neural_link_game.engine.events import AccessClass
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService

MAP_ID = "fase:revision:1"


def _observe(memory, tick, *, cell_x=1, individual_id="a"):
    return memory.record_cell_observation(
        map_id=MAP_ID, cell_x=cell_x, cell_y=0, attributes={"observed": True},
        individual_id=individual_id, generation=0, episode_id="e1", tick=tick,
    )


def _say(memory, tick, *, sender_id="a"):
    return memory.publish_message(
        map_id=MAP_ID, sender_id=sender_id, generation=0, episode_id="e1", tick=tick,
        message_type="aviso", payload={"tick": tick},
    )


def _count(path, table):
    """Contagem por uma conexão independente: só enxerga o que já foi confirmado."""
    connection = sqlite3.connect(path)
    try:
        return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        connection.close()


def test_defaults_use_one_persistent_connection_with_normal_synchronous(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "w.sqlite3")
    assert memory.persistent_connection is True and memory.synchronous == "NORMAL"
    _observe(memory, 1)
    _observe(memory, 2)
    # Módulo 26 (E3): leitura com identidade (as observações são de "a").
    memory.get_known_cells(map_id=MAP_ID, reader_id="a")
    with memory._raw() as connection:
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 1  # NORMAL
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    # Esquema + todas as operações usaram a mesma conexão.
    assert memory.stats()["totals"]["connections_opened"] == 1
    memory.close()


def test_invalid_storage_options_are_refused(tmp_path):
    with pytest.raises(ValueError):
        WorldKnowledgeMemory(tmp_path / "a.sqlite3", synchronous="RAPIDO")
    with pytest.raises(ValueError):
        WorldKnowledgeMemory(tmp_path / "b.sqlite3", persistent_connection="sim")


def test_each_write_outside_a_round_is_committed_immediately(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    _observe(memory, 1)
    assert _count(path, "cell_observations") == 1
    _say(memory, 1)
    assert _count(path, "collective_messages") == 1
    assert memory.stats()["totals"]["transactions"] == 2
    memory.close()


def test_a_round_commits_all_writes_in_one_transaction(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    before = memory.stats()["totals"]["transactions"]
    with memory.round():
        for tick in range(1, 6):
            _observe(memory, tick, cell_x=tick)
            _say(memory, tick)
        # Dentro da rodada nada foi confirmado para quem lê por outra conexão...
        assert _count(path, "cell_observations") == 0
        assert _count(path, "collective_messages") == 0
        # ...mas quem escreve enxerga as próprias gravações.
        assert len(memory.read_all_messages(map_id=MAP_ID, reader_id="operator")) == 5
        assert memory.get_cell_knowledge(map_id=MAP_ID, cell_x=3, cell_y=0) is not None
        assert memory.stats()["round_open"] is True
    assert _count(path, "cell_observations") == 5
    assert _count(path, "collective_messages") == 5
    stats = memory.stats()
    assert stats["totals"]["transactions"] - before == 1
    assert stats["round_open"] is False
    assert stats["last_round"]["transactions"] == 1
    assert stats["last_round"]["connections_opened"] == 0
    assert stats["rounds"]["rounds"] == 1
    memory.close()


def test_an_exception_rolls_back_the_whole_round(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    _observe(memory, 1)
    with pytest.raises(RuntimeError):
        with memory.round():
            _observe(memory, 2, cell_x=2)
            _say(memory, 2)
            raise RuntimeError("falha no meio da rodada")
    assert _count(path, "cell_observations") == 1
    assert _count(path, "collective_messages") == 0
    assert memory.stats()["totals"]["rollbacks"] >= 1
    # A memória continua utilizável depois da falha.
    _observe(memory, 3, cell_x=3)
    assert _count(path, "cell_observations") == 2
    memory.close()


def test_a_failed_operation_inside_a_round_does_not_undo_the_rest(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    with memory.round():
        _say(memory, 1)
        with pytest.raises(RuntimeError):
            with memory._write("chat") as connection:
                connection.execute(
                    "INSERT INTO collective_messages(map_id, sender_id, generation, episode_id, "
                    "tick, message_type, payload_json, recipient_id, created_at) "
                    "VALUES('m','x',0,'e',9,'t','{}',NULL,0)"
                )
                raise RuntimeError("operação interrompida")
        _say(memory, 2)
    assert _count(path, "collective_messages") == 2
    memory.close()


def test_nested_rounds_commit_only_at_the_outermost(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    with memory.round():
        with memory.round():
            _observe(memory, 1)
        assert _count(path, "cell_observations") == 0
    assert _count(path, "cell_observations") == 1
    assert memory.stats()["rounds"]["rounds"] == 1
    memory.close()


def test_separate_chat_database_is_committed_with_the_round(tmp_path):
    knowledge = tmp_path / "w.sqlite3"
    chat = tmp_path / "chat.sqlite3"
    memory = WorldKnowledgeMemory(knowledge, chat_database_path=chat)
    with memory.round():
        _observe(memory, 1)
        _say(memory, 1)
        assert _count(knowledge, "cell_observations") == 0
        assert _count(chat, "collective_messages") == 0
    assert _count(knowledge, "cell_observations") == 1
    assert _count(chat, "collective_messages") == 1
    assert memory.stats()["last_round"]["transactions"] == 2
    memory.close()


def test_threads_can_write_during_a_round_opened_by_another_thread(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    with memory.round():
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda tick: _observe(memory, tick, cell_x=tick), range(1, 9)))
    assert _count(path, "cell_observations") == 8
    memory.close()


def test_counters_report_operations_rows_and_time(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "w.sqlite3")
    memory.reset_stats()
    with memory.round():
        _observe(memory, 1)
        _say(memory, 1)
        memory.read_all_messages(map_id=MAP_ID, reader_id="operator")
    stats = memory.stats()
    json.dumps(stats)
    totals = stats["totals"]
    assert totals["writes"] == 2 and totals["reads"] == 1
    assert totals["rows_written"] == 1
    assert totals["transactions"] == 1
    assert totals["db_seconds"] > 0 and totals["commit_seconds"] >= 0
    last = stats["last_round"]
    assert last["operations"] == 3 and last["transactions"] == 1 and last["db_seconds"] > 0
    assert stats["rounds"]["avg_transactions"] == 1.0 and stats["rounds"]["avg_db_ms"] > 0
    memory.reset_stats()
    cleared = memory.stats()
    assert cleared["totals"]["writes"] == 0 and cleared["last_round"] == {}
    assert cleared["rounds"]["rounds"] == 0 and cleared["rounds"]["avg_db_ms"] is None
    memory.close()


def test_previous_mode_is_still_available_for_measurement(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path, persistent_connection=False)
    assert memory.synchronous == "FULL"
    opened_after_setup = memory.stats()["totals"]["connections_opened"]
    with memory.round():
        _observe(memory, 1)
        _say(memory, 1)
        # Sem conexão persistente cada operação confirma na hora, como antes.
        assert _count(path, "cell_observations") == 1
        assert _count(path, "collective_messages") == 1
    totals = memory.stats()["totals"]
    assert totals["connections_opened"] - opened_after_setup == 2
    assert totals["transactions"] == 2
    memory.close()


def test_close_commits_and_the_memory_reopens_on_demand(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    _observe(memory, 1)
    memory.close()
    memory.close()  # idempotente
    _observe(memory, 2, cell_x=2)  # reabre sozinha
    memory.close()
    reopened = WorldKnowledgeMemory(path)
    assert len(reopened.get_known_cells(map_id=MAP_ID, reader_id="a")) == 2
    reopened.close()


def test_runner_groups_a_step_into_one_round_and_rolls_back_on_failure(tmp_path):
    path = tmp_path / "w.sqlite3"
    memory = WorldKnowledgeMemory(path)
    population = SimpleNamespace(members=[
        SimpleNamespace(episode=SimpleNamespace(world_knowledge_memory=memory)),
        SimpleNamespace(episode=SimpleNamespace(world_knowledge_memory=memory)),
        SimpleNamespace(episode=SimpleNamespace(world_knowledge_memory=None)),
    ])
    runner = PopulationRunner.__new__(PopulationRunner)
    runner.population = population
    assert runner._round_memories() == (memory,)

    def good_step(*, parallel=False):
        for tick in range(1, 4):
            _observe(memory, tick, cell_x=tick)
        assert _count(path, "cell_observations") == 0
        return ()

    runner._step_all = good_step
    runner.step_all()
    assert _count(path, "cell_observations") == 3
    assert memory.stats()["rounds"]["rounds"] == 1

    def bad_step(*, parallel=False):
        _observe(memory, 9, cell_x=9)
        raise RuntimeError("falha no passo")

    runner._step_all = bad_step
    with pytest.raises(RuntimeError):
        runner.step_all()
    assert _count(path, "cell_observations") == 3
    memory.close()


def test_live_service_uses_one_connection_and_at_most_one_transaction_per_round(tmp_path):
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    created = service.handle("experiments.create", {
        "experiment_id": "ao-vivo", "phase_id": create_simple_route_phase().phase_id,
        "population_size": 4, "seed": 5, "max_steps_per_episode": 60,
    })
    assert created["ok"], created
    frame = None
    for _ in range(8):
        reply = service.handle("experiments.live_step", {"experiment_id": "ao-vivo", "steps": 1})
        assert reply["ok"], reply
        json.dumps(reply)
        frame = reply["result"]
    storage = frame["storage"]
    assert storage["persistent_connection"] is True and storage["synchronous"] == "NORMAL"
    assert storage["rounds"]["rounds"] == 8
    assert storage["rounds"]["avg_transactions"] <= 1.0
    assert storage["totals"]["connections_opened"] == 1
    assert storage["last_round"]["connections_opened"] == 0


def test_collective_chat_persists_access_class_and_rejects_restricted_data(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3", experiment_id="exp-a")
    message_id = memory.publish_message(
        map_id=MAP_ID, sender_id="a", generation=0, episode_id="e1", tick=1,
        message_type="private-result", payload={"result": "ok"},
        recipient_id="b", access_class=AccessClass.INDIVIDUAL,
    )
    message = memory.read_messages(map_id=MAP_ID, reader_id="b")[0]
    assert message["message_id"] == message_id
    assert message["access_class"] == "individual"
    assert memory.read_messages(map_id=MAP_ID, reader_id="c") == ()
    with pytest.raises(ValueError, match="Classes restritas"):
        memory.publish_message(
            map_id=MAP_ID, sender_id="a", generation=0, episode_id="e1", tick=2,
            message_type="secret", payload={"result": "hidden"},
            access_class=AccessClass.MISSION_SECRET,
        )


def test_world_knowledge_namespace_is_enforced_on_reopen(tmp_path):
    path = tmp_path / "world.sqlite3"
    WorldKnowledgeMemory(path, experiment_id="exp-a")
    WorldKnowledgeMemory(path, experiment_id="exp-a")
    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(path, experiment_id="exp-b")
    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(path)


def test_legacy_world_knowledge_history_requires_explicit_adoption(tmp_path):
    path = tmp_path / "legacy-world.sqlite3"
    legacy = WorldKnowledgeMemory(path)
    message_id = legacy.publish_message(
        map_id=MAP_ID, sender_id="legacy-agent", generation=0,
        episode_id="legacy-episode", tick=3, message_type="observation",
        payload={"finding": "kept"},
    )
    legacy.close()

    with pytest.raises(ValueError, match="não pode receber experiment_id retroativamente"):
        WorldKnowledgeMemory(path, experiment_id="exp-a")

    adopted = WorldKnowledgeMemory(
        path, experiment_id="exp-a", allow_legacy_namespace_adoption=True
    )
    messages = adopted.read_messages(map_id=MAP_ID, reader_id="reader")
    assert [message["message_id"] for message in messages] == [message_id]
    assert messages[0]["payload"] == {"finding": "kept"}
    adopted.close()

    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
        ).fetchone() == ("exp-a",)
        assert connection.execute(
            "SELECT COUNT(*) FROM collective_messages"
        ).fetchone() == (1,)

    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(path, experiment_id="exp-b")


def test_legacy_namespace_adoption_requires_explicit_single_database_context(tmp_path):
    with pytest.raises(ValueError, match="experiment_id explícito"):
        WorldKnowledgeMemory(
            tmp_path / "world.sqlite3", allow_legacy_namespace_adoption=True
        )
    with pytest.raises(ValueError, match="um único arquivo"):
        WorldKnowledgeMemory(
            tmp_path / "world.sqlite3",
            chat_database_path=tmp_path / "chat.sqlite3",
            experiment_id="exp-a",
            allow_legacy_namespace_adoption=True,
        )
