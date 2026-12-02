"""Chat por rodada: uma consulta serve todos (V3) e evidência em lote (V4)."""
import pytest

from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

MAP = "m:revision:1"


def _memory(tmp_path, **extra):
    return WorldKnowledgeMemory(tmp_path / "world.db", **extra)


def _publish(memory, sender="a", tick=1, kind="experience-note", recipient=None, **payload):
    return memory.publish_message(
        map_id=MAP, sender_id=sender, generation=0, episode_id=f"{sender}-ep", tick=tick,
        message_type=kind, payload=payload or {"summary": "observed experience"}, recipient_id=recipient,
    )


def _queue(memory, sender="a", tick=1, **payload):
    return memory.queue_message(
        map_id=MAP, sender_id=sender, generation=0, episode_id=f"{sender}-ep", tick=tick,
        message_type="transition-evidence", payload=payload or {"summary": "observed transition"},
    )


def _read(memory, reader, after=0, limit=100):
    return memory.read_messages(map_id=MAP, reader_id=reader, after_message_id=after, limit=limit)


def test_round_reads_chat_from_database_once_for_many_readers(tmp_path):
    memory = _memory(tmp_path)
    for n in range(3):
        _publish(memory, tick=n)
    with memory.round():
        for reader in ("a", "b", "c", "d"):
            assert len(_read(memory, reader)) == 3
        stats = memory.stats()["chat"]
    assert stats["cache_loads"] == 1
    assert stats["cache_hits"] == 3


def test_cached_read_matches_uncached_read(tmp_path):
    memory = _memory(tmp_path)
    _publish(memory, sender="a", tick=1)
    _publish(memory, sender="b", tick=1, recipient="c")
    _publish(memory, sender="b", tick=2, recipient="d")
    outside = {r: _read(memory, r) for r in ("a", "c", "d")}
    with memory.round():
        inside = {r: _read(memory, r) for r in ("a", "c", "d")}
    assert inside == outside
    assert len(inside["c"]) == 2 and len(inside["d"]) == 2 and len(inside["a"]) == 1


def test_cursor_limit_and_recipient_are_respected(tmp_path):
    memory = _memory(tmp_path)
    ids = [_publish(memory, tick=n) for n in range(5)]
    with memory.round():
        assert [m["message_id"] for m in _read(memory, "z", after=ids[1])] == ids[2:]
        assert len(_read(memory, "z", limit=2)) == 2
        assert _read(memory, "z", after=ids[-1]) == ()


def test_message_published_inside_round_is_visible_to_next_reader(tmp_path):
    memory = _memory(tmp_path)
    _publish(memory, tick=0)
    with memory.round():
        assert len(_read(memory, "b")) == 1
        new_id = _publish(memory, sender="a", tick=1)
        seen = _read(memory, "b")
    assert [m["message_id"] for m in seen][-1] == new_id


def test_readers_get_independent_payload_copies(tmp_path):
    memory = _memory(tmp_path)
    _publish(memory, items=[1])
    with memory.round():
        first = _read(memory, "b")[0]
        first["payload"]["items"].append(99)
        assert _read(memory, "c")[0]["payload"]["items"] == [1]


def test_lower_cursor_reloads_and_stays_correct(tmp_path):
    memory = _memory(tmp_path)
    ids = [_publish(memory, tick=n) for n in range(4)]
    with memory.round():
        assert len(_read(memory, "a", after=ids[2])) == 1
        assert len(_read(memory, "b", after=0)) == 4


def test_cache_does_not_survive_the_round(tmp_path):
    memory = _memory(tmp_path)
    _publish(memory)
    with memory.round():
        _read(memory, "b")
    _publish(memory, sender="z", tick=3)
    assert len(_read(memory, "b")) == 2
    with memory.round():
        assert len(_read(memory, "b")) == 2
        assert memory.stats()["chat"]["cache_loads"] >= 2


def test_queued_messages_are_written_in_one_batch_at_round_end(tmp_path):
    memory = _memory(tmp_path)
    with memory.round():
        assert _queue(memory, tick=1) == 0
        assert _queue(memory, tick=2) == 0
        assert _read(memory, "b") == ()
    assert len(_read(memory, "b")) == 2
    chat = memory.stats()["chat"]
    assert chat["buffered"] == 2 and chat["flushed"] == 2


def test_queue_outside_round_publishes_immediately(tmp_path):
    memory = _memory(tmp_path)
    assert _queue(memory) > 0
    assert len(_read(memory, "b")) == 1


def test_queue_without_persistent_connection_publishes_immediately(tmp_path):
    memory = _memory(tmp_path, persistent_connection=False)
    with memory.round():
        assert _queue(memory) > 0
    assert len(_read(memory, "b")) == 1


def test_failed_round_discards_queued_messages(tmp_path):
    memory = _memory(tmp_path)
    with pytest.raises(RuntimeError):
        with memory.round():
            _queue(memory)
            raise RuntimeError("falha")
    assert _read(memory, "b") == ()


def test_queue_validates_like_publish(tmp_path):
    memory = _memory(tmp_path)
    with memory.round():
        with pytest.raises(ValueError):
            memory.queue_message(
                map_id=MAP, sender_id="", generation=0, episode_id="e", tick=0,
                message_type="t", payload={"x": 1},
            )


def test_queued_message_reaches_cached_readers_after_flush(tmp_path):
    memory = _memory(tmp_path)
    with memory.round():
        _queue(memory)
    with memory.round():
        assert len(_read(memory, "b")) == 1
        _queue(memory, tick=2)
    assert len(_read(memory, "b")) == 2


def test_close_flushes_pending_messages(tmp_path):
    memory = _memory(tmp_path)
    memory._round_depth = 1  # simula fechamento abrupto durante uma rodada
    _queue(memory)
    memory.close()
    assert len(_read(_memory(tmp_path), "b")) == 1
