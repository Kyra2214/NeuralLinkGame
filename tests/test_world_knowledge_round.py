"""Armazenamento da memória coletiva: conexão persistente, transação por rodada e contadores."""
import gc
import hashlib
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


def test_legacy_world_knowledge_history_rejects_retroactive_namespace(tmp_path):
    """F3.17 — fecho definitivo (fase D; inversão do teste anterior).

    Antes, a adoção com o flag era o comportamento afirmado; agora a
    abertura de um banco legado com histórico e um ``experiment_id`` novo é
    recusada incondicionalmente (o parâmetro de adoção foi removido na
    fase C) e o banco fica sem carimbo. O histórico continua legível sem
    identidade (política aditiva do módulo 00-05).
    """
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
    # Nem a tentativa falhada nem outra identidade carimbam o banco.
    with pytest.raises(ValueError, match="não pode receber experiment_id retroativamente"):
        WorldKnowledgeMemory(path, experiment_id="exp-b")

    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
        ).fetchone() is None
        assert connection.execute(
            "SELECT COUNT(*) FROM collective_messages"
        ).fetchone() == (1,)

    # Sem identidade, o histórico continua legível.
    reopened = WorldKnowledgeMemory(path)
    messages = reopened.read_messages(map_id=MAP_ID, reader_id="reader")
    assert [message["message_id"] for message in messages] == [message_id]
    assert messages[0]["payload"] == {"finding": "kept"}
    reopened.close()


def test_legacy_adoption_flag_removed_and_rejection_unconditional(tmp_path):
    """F3.17 — fecho definitivo (fase D; reescrita do teste das guardas do flag).

    As validações testadas antes (o flag exige ``experiment_id`` explícito;
    a adoção exige um único arquivo) eram do parâmetro
    ``allow_legacy_namespace_adoption``, removido na fase C — por isso já
    não são testadas. O que este teste afirma agora:

    1. o construtor já não aceita o kwarg (``TypeError`` — a superfície de
       bypass deixou de existir em vez de ficar adormecida com default
       ``False``);
    2. a rejeição é incondicional: um banco legado com histórico é recusado
       com ``experiment_id`` novo mesmo com ``chat_database_path`` distinto
       (a antiga guarda de arquivo único também desapareceu, mas a recusa
       não depende dela).
    """
    with pytest.raises(TypeError, match="allow_legacy_namespace_adoption"):
        WorldKnowledgeMemory(
            tmp_path / "world.sqlite3",
            experiment_id="exp-a",
            allow_legacy_namespace_adoption=True,
        )

    path = tmp_path / "legacy-chat.sqlite3"
    legacy = WorldKnowledgeMemory(path)
    legacy.record_cell_observation(
        map_id=MAP_ID, cell_x=2, cell_y=0, attributes={"observed": True},
        individual_id="legacy-agent", generation=0,
        episode_id="legacy-episode", tick=1,
    )
    legacy.close()
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(
            path,
            chat_database_path=tmp_path / "chat.sqlite3",
            experiment_id="exp-a",
        )


# ------------------------------------------------- F3.17 — fecho definitivo (fase D)
# Matriz de namespace do grupo A: cada teste prova um caso da matriz da
# fase B §8.2 / fase C §3, com bancos temporários (nunca bancos reais).


def _legacy_with_history(path):
    """Banco legado (sem experiment_id) com histórico: uma mensagem e uma observação."""
    legacy = WorldKnowledgeMemory(path)
    message_id = legacy.publish_message(
        map_id=MAP_ID, sender_id="legacy-agent", generation=0,
        episode_id="legacy-episode", tick=3, message_type="observation",
        payload={"finding": "kept"},
    )
    legacy.record_cell_observation(
        map_id=MAP_ID, cell_x=3, cell_y=4, attributes={"color": "green"},
        individual_id="legacy-agent", generation=0,
        episode_id="legacy-episode", tick=3,
    )
    legacy.close()
    return message_id


def test_f317_namespace_new_database_is_stamped_with_experiment(tmp_path):
    """Grupo A.1 — banco novo recebe o namespace correto."""
    path = tmp_path / "world.sqlite3"
    memory = WorldKnowledgeMemory(path, experiment_id="exp-a")
    memory.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
        ).fetchone() == ("exp-a",)


def test_f317_namespace_same_experiment_database_reopens(tmp_path):
    """Grupo A.2 — banco do mesmo experimento pode ser reaberto (retomada legítima)."""
    path = tmp_path / "world.sqlite3"
    first = WorldKnowledgeMemory(path, experiment_id="exp-a")
    _observe(first, 1)
    first.close()
    second = WorldKnowledgeMemory(path, experiment_id="exp-a")
    assert _count(path, "cell_observations") == 1
    second.close()


def test_f317_namespace_other_experiment_database_is_refused(tmp_path):
    """Grupo A.3 — banco de outro experimento é recusado."""
    path = tmp_path / "world.sqlite3"
    first = WorldKnowledgeMemory(path, experiment_id="exp-a")
    first.close()
    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(path, experiment_id="exp-b")
    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(path)


def test_f317_namespace_legacy_database_without_history_is_stamped(tmp_path):
    """Grupo A.4 — banco legado sem namespace e sem histórico segue o contrato: carimba.

    Política aditiva do módulo 00-05, preservada pelo fecho: tabelas vazias
    não são histórico, por isso a abertura com ``experiment_id`` carimba o
    banco — e, depois de carimbado, outro experimento passa a ser recusado.
    """
    path = tmp_path / "legacy.sqlite3"
    legacy = WorldKnowledgeMemory(path)  # tabelas criadas, sem histórico
    legacy.close()
    adopted = WorldKnowledgeMemory(path, experiment_id="exp-a")
    adopted.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
        ).fetchone() == ("exp-a",)
    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(path, experiment_id="exp-b")


def test_f317_namespace_legacy_database_with_history_is_refused(tmp_path):
    """Grupo A.5 — banco legado sem namespace e com histórico é recusado."""
    path = tmp_path / "legacy.sqlite3"
    _legacy_with_history(path)
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(path, experiment_id="exp-a")
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
        ).fetchone() is None


def test_f317_namespace_refusal_leaves_database_bytes_unchanged(tmp_path):
    """Grupo A.6 — a recusa não altera o banco original (bytes/hash antes e depois)."""
    path = tmp_path / "legacy.sqlite3"
    _legacy_with_history(path)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(path, experiment_id="exp-a")
    gc.collect()  # finaliza as conexões da abertura recusada
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before
    assert not (tmp_path / "legacy.sqlite3-wal").exists()


def test_f317_namespace_refusal_preserves_original_records(tmp_path):
    """Grupo A.7 — conteúdo e registos originais permanecem íntegros após a recusa."""
    path = tmp_path / "legacy.sqlite3"
    message_id = _legacy_with_history(path)
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(path, experiment_id="exp-a")
    gc.collect()  # finaliza as conexões da abertura recusada
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM collective_messages"
        ).fetchone() == (1,)
        assert connection.execute(
            "SELECT COUNT(*) FROM cell_observations"
        ).fetchone() == (1,)
        assert connection.execute(
            "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
        ).fetchone() is None
        payload_json = connection.execute(
            "SELECT payload_json FROM collective_messages WHERE message_id=?",
            (message_id,),
        ).fetchone()[0]
    assert json.loads(payload_json) == {"finding": "kept"}
    # O banco continua utilizável sem identidade, com o histórico legível.
    reopened = WorldKnowledgeMemory(path)
    messages = reopened.read_messages(map_id=MAP_ID, reader_id="reader")
    assert [message["message_id"] for message in messages] == [message_id]
    cell = reopened.get_cell_knowledge(map_id=MAP_ID, cell_x=3, cell_y=4)
    assert cell["attributes"]["color"]["value"] == "green"
    reopened.close()
