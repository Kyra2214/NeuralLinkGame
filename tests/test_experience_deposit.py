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


def test_baseline_context_is_frozen_at_the_birth_cursor(tmp_path):
    deposit = CollectiveExperienceDeposit(tmp_path / "d.sqlite3")
    deposit.archive(MAP, [_transition(1, "a"), _transition(2, "b", reward=2.0)])
    birth = deposit.last_archived_id(MAP)
    # Arquivamento posterior ao nascimento não pode aparecer na linha de base congelada.
    deposit.archive(MAP, [_transition(3, "a"), _transition(4, "c", outcome="negative", reward=-1.0)])

    frozen = deposit.baseline_context(MAP, "ctx", as_of=birth)
    assert [(row["outcome"], row["count"], row["reward_sum"]) for row in frozen] == [
        ("positive", 2, 3.0)
    ]
    latest = deposit.baseline_context(MAP, "ctx", as_of=deposit.last_archived_id(MAP))
    assert {(row["outcome"], row["count"]) for row in latest} == {("positive", 3), ("negative", 1)}


def test_baseline_context_matches_eager_baseline_and_excludes_lineage(tmp_path):
    deposit = CollectiveExperienceDeposit(tmp_path / "d.sqlite3")
    deposit.archive(MAP, [_transition(1, "morto"), _transition(2, "pai"), _transition(3, "x", "other")])
    cursor = deposit.last_archived_id(MAP)
    eager = {
        (row["context_signature"], row["outcome"]): (row["count"], row["reward_sum"])
        for row in deposit.baseline(MAP, exclude_senders=("pai",))["contexts"]
    }
    lazy = {}
    for signature in ("ctx", "other"):
        for row in deposit.baseline_context(MAP, signature, as_of=cursor, exclude_senders=("pai",)):
            lazy[(row["context_signature"], row["outcome"])] = (row["count"], row["reward_sum"])
    assert lazy == eager
    assert deposit.baseline(MAP, include_contexts=False)["contexts"] == ()


def test_semantic_memory_fetches_baseline_context_once_on_demand(tmp_path):
    from neural_link_game.memory.semantic_memory import SemanticMemory

    memory = SemanticMemory(tmp_path / "s.sqlite3")
    observation = (0.1, 0.2, 0.3)
    signature = SemanticMemory.signature(observation)
    calls = []

    def provider(context_hash):
        calls.append(context_hash)
        return [{"context_signature": context_hash, "outcome": "positive", "count": 4, "reward_sum": 8.0}]

    memory.set_collective_baseline_provider(provider)
    assert calls == []  # nada é copiado no nascimento
    first = memory.query(observation)
    memory._cache.clear()
    second = memory.query(observation)
    assert calls == [signature]  # busca única por contexto
    assert first["evidence_count"] == second["evidence_count"] == 4
