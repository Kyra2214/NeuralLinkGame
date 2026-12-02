"""Ciclo de vida da mensagem do chat (TTL por rodada, arquivamento) e histórico recente."""
import pytest

from neural_link_game.memory.world_knowledge import (
    DEFAULT_MESSAGE_TTL_ROUNDS, WorldKnowledgeMemory,
)

MAP = "m:revision:1"


def _memory(tmp_path, **lifecycle):
    memory = WorldKnowledgeMemory(tmp_path / "world.db")
    if lifecycle is not None:
        memory.configure_message_lifecycle(**lifecycle)
    return memory


def _publish(memory, sender="a", tick=1, kind="experience-note", recipient=None):
    return memory.publish_message(
        map_id=MAP, sender_id=sender, generation=0, episode_id=f"{sender}-ep", tick=tick,
        message_type=kind, payload={"summary": f"experience-at-{tick}"}, recipient_id=recipient,
    )


def _ids(memory, reader="z", after=0):
    return [m["message_id"] for m in memory.read_messages(
        map_id=MAP, reader_id=reader, after_message_id=after, limit=1000)]


def _rounds(memory, count):
    for _ in range(count):
        with memory.round():
            pass


def test_default_ttl_is_two_rounds():
    assert DEFAULT_MESSAGE_TTL_ROUNDS == 2


def test_message_published_in_round_t_disappears_at_t_plus_ttl_plus_one(tmp_path):
    memory = _memory(tmp_path, ttl_rounds=2)
    with memory.round():  # rodada t
        message_id = _publish(memory)
    with memory.round():  # t+1: ainda legível
        assert _ids(memory) == [message_id]
    with memory.round():  # t+2: ainda legível durante a rodada
        assert _ids(memory) == [message_id]
    with memory.round():  # t+3 = t + TTL + 1: já apagada
        assert _ids(memory) == []


def test_queued_message_follows_the_same_ttl(tmp_path):
    memory = _memory(tmp_path, ttl_rounds=1)
    with memory.round():
        memory.queue_message(
            map_id=MAP, sender_id="a", generation=0, episode_id="a-ep", tick=1,
            message_type="transition-evidence", payload={"summary": "observed transition"},
        )
    with memory.round():
        assert len(_ids(memory)) == 1
    with memory.round():
        assert _ids(memory) == []


def test_lifecycle_is_off_by_default(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.db")
    with memory.round():
        _publish(memory)
    _rounds(memory, 5)
    assert len(_ids(memory)) == 1
    assert memory.message_ttl_rounds is None


def test_reader_keeps_information_after_message_is_deleted(tmp_path):
    memory = _memory(tmp_path, ttl_rounds=2)
    with memory.round():
        _publish(memory, sender="a")
    with memory.round():
        received = memory.read_messages(map_id=MAP, reader_id="b")
    _rounds(memory, 3)
    assert _ids(memory, reader="b") == []
    assert len(received) == 1 and received[0]["sender_id"] == "a"  # cópia em memória do leitor


def test_archiver_receives_messages_nobody_read_before_deletion(tmp_path):
    archived = []
    memory = _memory(
        tmp_path, ttl_rounds=2,
        archiver=lambda map_id, messages: archived.append((map_id, [m["sender_id"] for m in messages])),
    )
    with memory.round():
        _publish(memory, sender="a")
    _rounds(memory, 3)
    assert archived == [(MAP, ["a"])]
    assert memory.stats()["chat"]["archived"] == 1
    assert memory.stats()["chat"]["expired"] == 1


def test_failing_archiver_undoes_the_round_and_keeps_the_message(tmp_path):
    def broken(_map_id, _messages):
        raise RuntimeError("depósito indisponível")

    memory = _memory(tmp_path, ttl_rounds=1)
    with memory.round():
        _publish(memory)
    memory.configure_message_lifecycle(ttl_rounds=1, archiver=broken)
    with memory.round():
        pass  # primeira marca da nova configuração
    with pytest.raises(RuntimeError):
        _rounds(memory, 2)
    assert len(_ids(memory)) == 1  # nada foi apagado sem estar arquivado


def test_newborn_cursor_stays_correct_after_deletion(tmp_path):
    memory = _memory(tmp_path, ttl_rounds=1)
    with memory.round():
        _publish(memory)
    _rounds(memory, 2)
    cursor = memory.latest_message_id(map_id=MAP)  # nasce depois do apagamento
    assert cursor == 0 or _ids(memory, after=cursor) == []
    with memory.round():
        new_id = _publish(memory, sender="b")
    assert new_id > 1  # ids nunca reiniciam
    assert _ids(memory, after=cursor) == [new_id]


def test_directed_messages_expire_too(tmp_path):
    memory = _memory(tmp_path, ttl_rounds=1)
    with memory.round():
        _publish(memory, recipient="c")
    _rounds(memory, 2)
    assert _ids(memory, reader="c") == []


@pytest.mark.parametrize("bad", [0, -1, True, 1.5, "2"])
def test_invalid_ttl_is_rejected(tmp_path, bad):
    memory = WorldKnowledgeMemory(tmp_path / "world.db")
    with pytest.raises(ValueError):
        memory.configure_message_lifecycle(ttl_rounds=bad)


# ---------------------------------------------------------------- C4: histórico recente
def test_recent_messages_return_the_latest_in_ascending_order(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.db")
    ids = [_publish(memory, tick=n) for n in range(10)]
    recent = memory.read_recent_messages(map_id=MAP, reader_id="z", limit=3)
    assert [m["message_id"] for m in recent] == ids[-3:]


def test_recent_messages_with_fewer_than_limit_return_all_ascending(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.db")
    ids = [_publish(memory, tick=n) for n in range(3)]
    recent = memory.read_recent_messages(map_id=MAP, reader_id="z", limit=50)
    assert [m["message_id"] for m in recent] == ids


def test_recent_messages_respect_recipient(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.db")
    public = _publish(memory, tick=1)
    _publish(memory, tick=2, recipient="other")
    mine = _publish(memory, tick=3, recipient="z")
    recent = memory.read_recent_messages(map_id=MAP, reader_id="z", limit=10)
    assert [m["message_id"] for m in recent] == [public, mine]
