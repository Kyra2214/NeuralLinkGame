"""Testes do depósito durável de experiências coletivas (D2/D3)."""
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.examples.run_a_to_b_population import _lineage_sender_ids

MAP = "fase:revision:1"


def _message(message_id, sender, message_type, payload, recipient=None):
    return {
        "message_id": message_id, "sender_id": sender, "generation": 0, "episode_id": "e",
        "tick": message_id, "message_type": message_type, "payload": payload,
        "recipient_id": recipient,
    }


def _transition(message_id, sender, signature="ctx", outcome="positive", reward=1.0):
    return _message(message_id, sender, "transition-evidence",
                    {"context_signature": signature, "outcome": outcome, "reward": reward})


def test_archive_is_idempotent(tmp_path):
    deposit = CollectiveExperienceDeposit(tmp_path / "d.sqlite3")
    messages = [_transition(1, "a"), _transition(2, "a")]
    assert deposit.archive(MAP, messages) == 2
    assert deposit.archive(MAP, messages) == 0
    contexts = deposit.baseline(MAP)["contexts"]
    assert contexts[0]["count"] == 2 and contexts[0]["reward_sum"] == 2.0
    assert deposit.last_archived_id(MAP) == 2


def test_spatial_offers_warnings_and_directed_messages_are_excluded(tmp_path):
    deposit = CollectiveExperienceDeposit(tmp_path / "d.sqlite3")
    deposit.archive(MAP, [
        _message(1, "a", "area-discovery", {"area": {"x": 1, "y": 1}}),
        _message(2, "a", "repeated-cell-warning", {}),
        _message(3, "a", "inactivity-warning", {}),
        _message(4, "a", "interaction-result", {"ok": True}, recipient="b"),
        _message(5, "a", "interaction-result", {"ok": True}),
    ])
    baseline = deposit.baseline(MAP)
    assert [event["message_id"] for event in baseline["events"]] == [5]
    assert baseline["contexts"] == ()


def test_baseline_survives_chat_clearing_and_excludes_lineage(tmp_path):
    deposit = CollectiveExperienceDeposit(tmp_path / "d.sqlite3")
    deposit.archive(MAP, [_transition(1, "morto"), _transition(2, "pai"),
                          _message(3, "pai", "object-property", {"k": 1})])
    reopened = CollectiveExperienceDeposit(tmp_path / "d.sqlite3")
    baseline = reopened.baseline(MAP, exclude_senders=("pai",))
    assert baseline["contexts"][0]["count"] == 1
    assert baseline["events"] == ()


def test_lineage_sender_ids_walks_ancestors():
    chain = _lineage_sender_ids("pai", {"pai": "avo", "avo": None})
    assert chain == ("pai", "avo")
    assert _lineage_sender_ids(None, {}) == ()
