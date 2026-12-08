import sqlite3
from contextlib import contextmanager

import pytest

from neural_link_game.engine.events import AccessClass
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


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
