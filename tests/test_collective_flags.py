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
    assert runner.extra_input_size == 0
    assert runner.extra_output_size == 0

    runner.collective_publish_enabled = True
    runner.collective_publish_decision_enabled = True
    assert runner.extra_input_size == 1
    assert runner.extra_output_size == 1

    runner.reset()
    assert runner.collective_publish_enabled is True
    assert runner.collective_publish_decision_enabled is True
    assert runner.extra_input_size == 1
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
    assert runner._compute_observation()[-1] == 1.0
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

