"""Testes de D1 (publicação separada de recebimento) e D5 (filtro de publicação)."""
import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _runner() -> EpisodeRunner:
    return EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())


def test_defaults_are_off():
    runner = _runner()
    assert runner.collective_publish_enabled is False
    assert runner.collective_receive_mode == "off"
    assert runner.collective_communication_enabled is False


def test_legacy_shortcut_sets_both_flags():
    runner = _runner()
    runner.collective_communication_enabled = True
    assert runner.collective_publish_enabled and runner.collective_receive_mode == "continuous"
    runner.collective_communication_enabled = False
    assert not runner.collective_publish_enabled and runner.collective_receive_mode == "off"


def test_publish_with_batch_receive_is_not_continuous():
    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_receive_mode = "batch"
    assert runner.collective_communication_enabled is False


def test_invalid_receive_mode_is_rejected():
    with pytest.raises(ValueError):
        _runner().collective_receive_mode = "sempre"


def test_reset_preserves_flags():
    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_receive_mode = "batch"
    runner.reset()
    assert runner.collective_publish_enabled and runner.collective_receive_mode == "batch"

def test_voluntary_publication_is_opt_in_and_preserved_by_reset():
    runner = _runner()
    assert runner.collective_publish_decision_enabled is False
    # Só o bloco de rota (12, sempre ligado desde 2026-12-11).
    assert runner.extra_input_size == 12
    assert runner.extra_output_size == 0

    runner.collective_publish_enabled = True
    runner.collective_publish_decision_enabled = True
    assert runner.extra_input_size == 13
    assert runner.extra_output_size == 1

    runner.reset()
    assert runner.collective_publish_enabled is True
    assert runner.collective_publish_decision_enabled is True
    assert runner.extra_input_size == 13
    assert runner.extra_output_size == 1


def test_neural_publication_choice_publishes_or_withholds_pending_experience():
    class _WorldKnowledge:
        def __init__(self):
            self.sent = []

        def publish_message(self, **kwargs):
            self.sent.append(kwargs)
            return len(self.sent)

    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_publish_decision_enabled = True
    memory = _WorldKnowledge()
    runner.world_knowledge_memory = memory

    runner._queue_collective_publication(
        "experience-note", {"lesson": "safe passage"}, deferred=False
    )
    assert runner._compute_observation()[-13] == 1.0  # bloco de publicação (1) antes do bloco de rota (12, sempre ligado)
    runner._resolve_collective_publication_choice(0.8)
    assert len(memory.sent) == 1
    assert memory.sent[0]["message_type"] == "experience-note"
    assert memory.sent[0]["payload"] == {"lesson": "safe passage"}
    assert runner._pending_collective_publications == []

    runner._queue_collective_publication(
        "experience-note", {"lesson": "uncertain"}, deferred=False
    )
    runner._resolve_collective_publication_choice(-0.2)
    assert len(memory.sent) == 1
    assert runner._pending_collective_publications == []
    assert runner.collective_communication_stats["messages_sent"] == 1

def test_declining_publication_keeps_evidence_in_private_memory():
    class _WorldKnowledge:
        def __init__(self):
            self.sent = []

        def publish_message(self, **kwargs):
            self.sent.append(kwargs)
            return len(self.sent)

    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_publish_decision_enabled = True
    runner.world_knowledge_memory = _WorldKnowledge()
    private_records = []
    runner._record_own_publication = lambda **record: private_records.append(record)

    local_record = {
        "knowledge_key": "lesson:private",
        "kind": "experience-note",
        "payload": {"lesson": "found a safe route"},
        "outcome": "positive",
        "evidence": {"origin": "own-observation"},
    }
    runner._queue_collective_publication(
        "experience-note",
        {"lesson": "found a safe route"},
        local_record=local_record,
        deferred=False,
    )
    runner._resolve_collective_publication_choice(-0.7)

    assert private_records == [local_record]
    assert runner.world_knowledge_memory.sent == []
    assert runner.collective_communication_stats["messages_sent"] == 0
    assert runner._pending_collective_publications == []



def _publishing_runner():
    class _WorldKnowledge:
        def publish_message(self, **kwargs):
            return 1

    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_publish_decision_enabled = True
    runner.world_knowledge_memory = _WorldKnowledge()
    return runner


def test_stale_publication_opportunity_expires_before_observation_and_decision():
    runner = _publishing_runner()
    runner.collective_publication_max_age_ticks = 10
    runner._queue_collective_publication("experience-note", {"lesson": "old"}, deferred=False)
    runner._pending_collective_publications[0]["queued_tick"] -= 11

    assert runner._compute_observation()[-1] == 0.0
    assert runner._pending_collective_publications == []
    assert runner.collective_publication_stats["expired"] == 1
    # Sem pendência, a decisão neural é inócua e não altera as métricas de decisão.
    runner._resolve_collective_publication_choice(1.0)
    assert runner.collective_publication_stats["published"] == 0


def test_publication_expiry_can_be_disabled_and_is_preserved_by_reset():
    runner = _publishing_runner()
    runner.collective_publication_max_age_ticks = None
    runner._queue_collective_publication("experience-note", {"lesson": "kept"}, deferred=False)
    runner._pending_collective_publications[0]["queued_tick"] -= 100000
    assert runner._expire_collective_publications() == 0
    assert len(runner._pending_collective_publications) == 1

    runner.collective_publication_max_age_ticks = 42
    runner.reset()
    assert runner.collective_publication_max_age_ticks == 42
    assert runner._pending_collective_publications == []


def test_publication_queue_metrics_report_saturation_decisions_and_latency():
    runner = _publishing_runner()
    for index in range(34):
        runner._queue_collective_publication(
            "experience-note", {"lesson": str(index)}, deferred=False
        )
    stats = runner.collective_publication_stats
    assert stats["queued"] == 34
    assert stats["overflow_dropped"] == 2
    assert stats["max_queue_length"] == 32

    runner._resolve_collective_publication_choice(1.0)
    runner._resolve_collective_publication_choice(-1.0)
    report = runner.collective_publication_report()
    assert report["published"] == 1
    assert report["withheld"] == 1
    assert report["publish_rate"] == 0.5
    assert report["pending"] == 30
    assert report["mean_wait_ticks"] >= 0.0


def _scheduled_runner(interval=None):
    from types import SimpleNamespace

    runner = _runner()
    runner.world = SimpleNamespace(tick=0)  # só o relógio importa para o escalonamento
    calls = []

    def fake_query(context_id, *, limit=100):
        calls.append((int(runner.world.tick), context_id))
        return ({"context_id": context_id},)

    runner.query_collective_memory = fake_query
    if interval is not None:
        runner.collective_query_interval_ticks = interval
    return runner, calls


def test_collective_query_schedule_is_on_by_default_with_five_tick_window():
    runner, calls = _scheduled_runner()
    assert runner.collective_query_interval_ticks == 5
    base = 0
    for offset in range(0, 11):
        runner.world.tick = base + offset
        runner._scheduled_collective_memory("ctx-a")
    assert [tick - base for tick, _ in calls] == [0, 5, 10]
    assert runner.collective_query_stats == {"executed": 3, "reused": 8}


def test_collective_query_schedule_requeries_on_context_change_and_interval_one():
    runner, calls = _scheduled_runner()
    base = 0
    runner.world.tick = base
    runner._scheduled_collective_memory("ctx-a")
    runner.world.tick = base + 1
    runner._scheduled_collective_memory("ctx-b")
    assert [context for _, context in calls] == ["ctx-a", "ctx-b"]

    every_tick, every_calls = _scheduled_runner(interval=1)
    start = 0
    for offset in range(4):
        every_tick.world.tick = start + offset
        every_tick._scheduled_collective_memory("ctx-a")
    assert len(every_calls) == 4
    assert every_tick.collective_query_stats["reused"] == 0


def test_collective_query_interval_is_validated_and_preserved_by_reset():
    runner, _ = _scheduled_runner(interval=0)
    with pytest.raises(ValueError):
        runner._scheduled_collective_memory("ctx-a")
    runner = _runner()
    runner.collective_query_interval_ticks = 9
    runner.reset()
    assert runner.collective_query_interval_ticks == 9
    assert runner._collective_query_cache is None
