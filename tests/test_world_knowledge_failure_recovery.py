import sqlite3
from contextlib import contextmanager

import pytest

from neural_link_game.engine.events import AccessClass
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.world_knowledge import PartialCommitError, WorldKnowledgeMemory


def _count(path, table):
    connection = sqlite3.connect(path)
    try:
        return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        connection.close()


def _queue(memory):
    memory._round_depth = 1
    memory.queue_message(
        map_id="map", sender_id="agent", generation=0, episode_id="ep",
        tick=1, message_type="experience-note", payload={"summary": "kept"},
        access_class=AccessClass.PUBLIC,
    )


def test_flush_failure_keeps_pending_batch_for_retry(tmp_path, monkeypatch):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _queue(memory)
    assert len(memory._pending_chat) == 1

    @contextmanager
    def broken_write(_kind):
        raise sqlite3.OperationalError("disk unavailable")
        yield

    monkeypatch.setattr(memory, "_write", broken_write)
    with pytest.raises(sqlite3.OperationalError):
        memory._flush_pending_chat()
    assert len(memory._pending_chat) == 1
    monkeypatch.undo()
    memory._round_depth = 0
    memory.close()


def test_close_surfaces_flush_failure_and_does_not_discard_batch(tmp_path, monkeypatch):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _queue(memory)

    def broken_flush():
        raise sqlite3.OperationalError("disk unavailable")

    monkeypatch.setattr(memory, "_flush_pending_chat", broken_flush)
    with pytest.raises(sqlite3.OperationalError, match="disk unavailable"):
        memory.close()
    assert len(memory._pending_chat) == 1


def test_round_flush_failure_keeps_pending_batch_for_retry(tmp_path, monkeypatch):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    memory._round_depth = 1
    memory.queue_message(
        map_id="map", sender_id="agent", generation=0, episode_id="ep",
        tick=1, message_type="experience-note", payload={"summary": "kept"},
        access_class=AccessClass.PUBLIC,
    )

    def broken_flush():
        raise sqlite3.OperationalError("disk unavailable")

    monkeypatch.setattr(memory, "_flush_pending_chat", broken_flush)
    with pytest.raises(sqlite3.OperationalError, match="disk unavailable"):
        memory._leave_round(failed=False)
    assert len(memory._pending_chat) == 1
    monkeypatch.undo()
    memory.close()


class _FailCommitConnection:
    def __init__(self, connection):
        self._connection = connection
        self._failed = False

    def execute(self, sql, *parameters):
        if sql == "COMMIT" and not self._failed:
            self._failed = True
            raise sqlite3.OperationalError("main commit unavailable")
        return self._connection.execute(sql, *parameters)

    def close(self):
        return self._connection.close()


class _FailDeleteConnection:
    def __init__(self, connection):
        self._connection = connection
        self._failed = False

    def execute(self, sql, *parameters):
        if sql.startswith("DELETE FROM collective_messages") and not self._failed:
            self._failed = True
            raise sqlite3.OperationalError("chat delete interrupted")
        return self._connection.execute(sql, *parameters)

    def close(self):
        return self._connection.close()


def test_second_file_commit_failure_reports_partial_state(tmp_path):
    knowledge = tmp_path / "world.sqlite3"
    chat = tmp_path / "chat.sqlite3"
    memory = WorldKnowledgeMemory(knowledge, chat_database_path=chat)
    operation_id = "round-partial-001"
    with pytest.raises(PartialCommitError) as raised:
        with memory.round(operation_id=operation_id):
            memory.record_cell_observation(
                map_id="map", cell_x=1, cell_y=0, attributes={"seen": True},
                individual_id="agent", generation=0, episode_id="ep", tick=1,
            )
            memory.queue_message(
                map_id="map", sender_id="agent", generation=0, episode_id="ep",
                tick=1, message_type="experience-note", payload={"summary": "partial"},
                access_class=AccessClass.PUBLIC,
            )
            original = memory._handles.connections["main"]
            memory._handles.connections["main"] = _FailCommitConnection(original)

    error = raised.value
    assert error.committed == ("chat",)
    assert error.failed == "main"
    assert error.rolled_back == ("main",)
    stats = memory.stats()
    assert stats["last_round"]["commit_status"] == "partial"
    assert stats["last_round"]["committed_files"] == ["chat"]
    assert stats["last_round"]["rolled_back_files"] == ["main"]
    assert stats["last_round"]["failed_file"] == "main"
    operation = memory.operation_status(operation_id)
    assert operation["status"] == "partial"
    assert operation["committed_files"] == ["chat"]
    assert operation["pending_files"] == ["main"]
    assert _count(knowledge, "cell_observations") == 0
    assert _count(chat, "collective_messages") == 1
    memory.close()
    reopened = WorldKnowledgeMemory(knowledge, chat_database_path=chat)
    assert reopened.operation_status(operation_id)["status"] == "partial"
    with pytest.raises(ValueError, match="operation_id já possui marcador"):
        with reopened.round(operation_id=operation_id):
            pass
    reopened.close()


def test_operation_journal_marks_both_files_after_success(tmp_path):
    memory = WorldKnowledgeMemory(
        tmp_path / "world.sqlite3", chat_database_path=tmp_path / "chat.sqlite3"
    )
    operation_id = "round-complete-001"
    with memory.round(operation_id=operation_id):
        memory.record_cell_observation(
            map_id="map", cell_x=2, cell_y=0, attributes={"seen": True},
            individual_id="agent", generation=0, episode_id="ep", tick=2,
        )
        memory.queue_message(
            map_id="map", sender_id="agent", generation=0, episode_id="ep",
            tick=2, message_type="experience-note", payload={"summary": "complete"},
            access_class=AccessClass.PUBLIC,
        )
    operation = memory.operation_status(operation_id)
    assert operation["status"] == "committed"
    assert operation["committed_files"] == ["main", "chat"]
    assert operation["pending_files"] == []
    with pytest.raises(ValueError, match="operation_id já possui marcador"):
        with memory.round(operation_id=operation_id):
            pass
    memory.close()


def test_separate_deposit_cursor_recovers_after_chat_delete_failure_and_restart(tmp_path):
    chat = tmp_path / "chat.sqlite3"
    heritage = tmp_path / "heritage.sqlite3"
    deposit_path = tmp_path / "deposit.sqlite3"
    deposit = CollectiveExperienceDeposit(deposit_path)
    memory = WorldKnowledgeMemory(heritage, chat_database_path=chat)
    memory.configure_message_lifecycle(ttl_rounds=1, archiver=deposit.archive)
    with memory.round():
        message_id = memory.publish_message(
            map_id="map", sender_id="agent", generation=0, episode_id="ep", tick=1,
            message_type="interaction-result", payload={"result": "success"},
        )
    memory._handles.connections["chat"] = _FailDeleteConnection(
        memory._handles.connections["chat"]
    )
    with pytest.raises(sqlite3.OperationalError, match="chat delete interrupted"):
        with memory.round():
            pass
    assert memory.read_all_messages(map_id="map", reader_id="operator")[0]["message_id"] == message_id
    assert deposit.last_archived_id("map") == message_id
    memory.close()

    reopened = WorldKnowledgeMemory(heritage, chat_database_path=chat)
    reopened.configure_message_lifecycle(ttl_rounds=1, archiver=deposit.archive)
    with reopened.round():
        pass
    with reopened.round():
        pass
    assert reopened.read_all_messages(map_id="map", reader_id="operator") == ()
    assert deposit.last_archived_id("map") == message_id
    assert len(deposit.baseline("map")["events"]) == 1
    reopened.close()


def test_separate_deposit_records_shared_operation_identity_and_retry_is_idempotent(tmp_path):
    chat = tmp_path / "chat.sqlite3"
    heritage = tmp_path / "heritage.sqlite3"
    deposit_path = tmp_path / "deposit.sqlite3"
    deposit = CollectiveExperienceDeposit(deposit_path)
    memory = WorldKnowledgeMemory(heritage, chat_database_path=chat)
    memory.configure_message_lifecycle(ttl_rounds=1, archiver=deposit.archive)
    with memory.round(operation_id="publish-op"):
        message_id = memory.publish_message(
            map_id="map", sender_id="agent", generation=0, episode_id="ep", tick=1,
            message_type="interaction-result", payload={"result": "success"},
        )
    memory._handles.connections["chat"] = _FailDeleteConnection(
        memory._handles.connections["chat"]
    )
    with pytest.raises(sqlite3.OperationalError, match="chat delete interrupted"):
        with memory.round(operation_id="archive-op"):
            pass
    marker = deposit.archive_operation_status("archive-op")
    assert marker["status"] == "committed"
    assert marker["map_id"] == "map"
    assert marker["cursor_after"] == message_id
    # Módulo 24: este é o arquivador — usa a variante interna sem filtro.
    assert deposit.archive("map", memory._read_all_messages_unfiltered(map_id="map"), operation_id="archive-op") == 1
    assert deposit.archive_operation_status("archive-op")["cursor_after"] == message_id
    memory.close()
