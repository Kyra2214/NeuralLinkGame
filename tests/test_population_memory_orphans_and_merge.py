"""Cobertura de `PopulationMemoryManager.orphaned_slots` e `_merge_inherited_payload`.

`orphaned_slots`: slots com arquivo em disco que não estão ativos nem comprovadamente
limpos (sobras de queda antes da consolidação confirmada).
`_merge_inherited_payload`: soma de contadores por tipo de registro herdado.
"""
from __future__ import annotations

import json

import pytest

from neural_link_game.memory.population_memory import PopulationMemoryManager

merge = PopulationMemoryManager._merge_inherited_payload


def _record(memory, individual_id, key="area:1:classification", episode_id="episode-a"):
    memory.record_knowledge(
        knowledge_key=key,
        kind="area-discovery",
        payload={"area": 1},
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=1,
        outcome="success",
        evidence={"observation": "entered-area"},
    )


# --------------------------------------------------------------------------- orphaned_slots


def test_orphaned_slots_empty_for_new_manager(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    assert manager.orphaned_slots == ()


def test_active_slot_is_not_orphaned(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    manager.acquire("agent-a")
    assert manager.orphaned_slots == ()


def test_slot_released_after_consolidation_is_not_orphaned(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    memory = manager.acquire("agent-a")
    _record(memory, "agent-a")
    manager.consolidate_and_release(individual_id="agent-a", generation=0, episode_id="episode-a")
    assert manager.orphaned_slots == ()
    assert manager.active_count == 0


def test_slot_left_by_a_crash_is_orphaned_in_a_new_manager(tmp_path):
    first = PopulationMemoryManager(tmp_path)
    memory = first.acquire("agent-a")
    _record(memory, "agent-a")
    # Sem consolidação: simula queda do processo. O arquivo do slot permanece.
    reopened = PopulationMemoryManager(tmp_path)
    assert reopened.orphaned_slots == ("individual-0001",)
    assert reopened.active_count == 0


def test_orphaned_slot_is_never_reused_and_next_slot_skips_it(tmp_path):
    PopulationMemoryManager(tmp_path).acquire("agent-a")
    reopened = PopulationMemoryManager(tmp_path)
    fresh = reopened.acquire("agent-b")
    assert fresh.slot_id == "individual-0002"
    assert reopened.orphaned_slots == ("individual-0001",)


def test_orphaned_slots_are_sorted_and_exclude_active_ones(tmp_path):
    first = PopulationMemoryManager(tmp_path)
    for name in ("agent-a", "agent-b", "agent-c"):
        first.acquire(name)
    reopened = PopulationMemoryManager(tmp_path)
    assert reopened.orphaned_slots == (
        "individual-0001", "individual-0002", "individual-0003",
    )
    active = reopened.acquire("agent-d")
    assert active.slot_id == "individual-0004"
    assert reopened.orphaned_slots == (
        "individual-0001", "individual-0002", "individual-0003",
    )


def test_cleared_slot_with_leftover_data_becomes_orphaned(tmp_path):
    first = PopulationMemoryManager(tmp_path)
    memory = first.acquire("agent-a")
    _record(memory, "agent-a")
    first.consolidate_and_release(individual_id="agent-a", generation=0, episode_id="episode-a")
    # O slot foi limpo e reutilizado, mas o novo indivíduo cai antes de consolidar.
    reused = first.acquire("agent-b")
    assert reused.slot_id == "individual-0001"
    _record(reused, "agent-b", key="area:2:classification", episode_id="episode-b")
    reopened = PopulationMemoryManager(tmp_path)
    assert reopened.orphaned_slots == ("individual-0001",)


def test_cleared_empty_slot_is_reusable_not_orphaned_after_restart(tmp_path):
    first = PopulationMemoryManager(tmp_path)
    memory = first.acquire("agent-a")
    _record(memory, "agent-a")
    first.consolidate_and_release(individual_id="agent-a", generation=0, episode_id="episode-a")
    reopened = PopulationMemoryManager(tmp_path)
    assert reopened.orphaned_slots == ()
    assert reopened.acquire("agent-b").slot_id == "individual-0001"


def test_orphaned_slots_ignore_files_outside_the_slot_pattern(tmp_path):
    manager = PopulationMemoryManager(tmp_path)
    (manager.individual_root / "notes.sqlite3").write_bytes(b"")
    (manager.individual_root / "individual-0007.txt").write_text("x")
    assert manager.orphaned_slots == ()


def test_orphaned_slot_counts_in_database_count(tmp_path):
    PopulationMemoryManager(tmp_path).acquire("agent-a")
    reopened = PopulationMemoryManager(tmp_path)
    assert reopened.database_count == 3  # heritage + chat + 1 slot órfão
    reopened.acquire("agent-b")
    assert reopened.database_count == 4


# --------------------------------------------------------------------- _merge_inherited_payload


def test_merge_unknown_kind_keeps_current_and_ignores_incoming():
    current = {"evidence_count": 2, "note": "a"}
    merged = merge("area-discovery", current, {"evidence_count": 5, "extra": 1})
    assert merged == {"evidence_count": 2, "note": "a"}
    assert merged is not current


@pytest.mark.parametrize(
    "kind",
    ["semantic-context", "learned-skill", "semantic-relation", "transition-evidence", "other"],
)
def test_merge_does_not_mutate_inputs(kind):
    current = {"evidence_count": 1, "count": 1, "consequences": {"a": 1}, "contributors_json": "[\"x\"]"}
    incoming = {"evidence_count": 2, "count": 2, "consequences": {"a": 2}, "contributors_json": "[\"y\"]"}
    current_before, incoming_before = json.loads(json.dumps(current)), json.loads(json.dumps(incoming))
    merge(kind, current, incoming)
    assert current == current_before
    assert incoming == incoming_before


def test_merge_semantic_context_sums_counters_and_takes_latest_seen():
    current = {
        "evidence_count": 3, "reward_sum": 1.5, "positive_count": 2,
        "negative_count": 1, "last_seen": 10, "label": "keep",
    }
    incoming = {
        "evidence_count": 2, "reward_sum": -0.5, "positive_count": 1,
        "negative_count": 1, "last_seen": 25, "label": "ignored",
    }
    assert merge("semantic-context", current, incoming) == {
        "evidence_count": 5, "reward_sum": 1.0, "positive_count": 3,
        "negative_count": 2, "last_seen": 25, "label": "keep",
    }


def test_merge_semantic_context_last_seen_keeps_larger_current():
    merged = merge("semantic-context", {"last_seen": 40}, {"last_seen": 7})
    assert merged["last_seen"] == 40


def test_merge_semantic_context_missing_fields_default_to_zero():
    merged = merge("semantic-context", {}, {})
    assert merged == {
        "evidence_count": 0, "reward_sum": 0, "positive_count": 0,
        "negative_count": 0, "last_seen": 0,
    }


def test_merge_semantic_context_field_only_in_incoming_is_added():
    merged = merge("semantic-context", {"evidence_count": 1}, {"positive_count": 4})
    assert merged["evidence_count"] == 1
    assert merged["positive_count"] == 4


def test_merge_semantic_relation_sums_five_counters_only():
    current = {
        "evidence_count": 1, "success_count": 1, "failure_count": 0,
        "partial_count": 2, "confidence_sum": 0.25, "last_seen": 9,
    }
    incoming = {
        "evidence_count": 4, "success_count": 0, "failure_count": 3,
        "partial_count": 1, "confidence_sum": 0.5, "last_seen": 99,
    }
    merged = merge("semantic-relation", current, incoming)
    assert merged == {
        "evidence_count": 5, "success_count": 1, "failure_count": 3,
        "partial_count": 3, "confidence_sum": 0.75, "last_seen": 9,
    }


def test_merge_transition_evidence_sums_counters_and_consequences():
    current = {"count": 3, "reward_sum": 1.0, "consequences": {"wall": 2, "goal": 1}}
    incoming = {"count": 2, "reward_sum": 0.5, "consequences": {"wall": 1, "trap": 4}}
    assert merge("transition-evidence", current, incoming) == {
        "count": 5, "reward_sum": 1.5, "consequences": {"wall": 3, "goal": 1, "trap": 4},
    }


def test_merge_transition_evidence_without_consequences_yields_empty_dict():
    merged = merge("transition-evidence", {"count": 1}, {"count": 1})
    assert merged == {"count": 2, "reward_sum": 0, "consequences": {}}


def test_merge_transition_evidence_incoming_only_consequences():
    merged = merge("transition-evidence", {}, {"consequences": {"goal": 2}})
    assert merged["consequences"] == {"goal": 2}


def test_merge_learned_skill_sums_counters_and_unions_contributors_sorted():
    current = {
        "evidence_count": 2, "success_count": 1, "failure_count": 1, "reward_sum": 0.5,
        "contributors_json": json.dumps(["b", "a"]), "last_seen": 3,
    }
    incoming = {
        "evidence_count": 3, "success_count": 1, "failure_count": 0, "reward_sum": 1.0,
        "contributors_json": json.dumps(["c", "a"]), "last_seen": 8,
    }
    merged = merge("learned-skill", current, incoming)
    assert merged["evidence_count"] == 5
    assert merged["success_count"] == 2
    assert merged["failure_count"] == 1
    assert merged["reward_sum"] == 1.5
    assert merged["contributors_json"] == '["a","b","c"]'
    assert merged["last_seen"] == 8


def test_merge_learned_skill_contributors_are_sorted_for_many_ids():
    # Com poucos nomes a ordem de um `set` pode coincidir com a ordenada por acaso;
    # com 10 ids a coincidência é desprezível, então a ordenação explícita é exigida.
    current_ids = [f"agent-{n:02d}" for n in (9, 3, 7, 1, 5)]
    incoming_ids = [f"agent-{n:02d}" for n in (8, 2, 6, 4, 0, 3)]
    merged = merge(
        "learned-skill",
        {"contributors_json": json.dumps(current_ids)},
        {"contributors_json": json.dumps(incoming_ids)},
    )
    expected = sorted(set(current_ids) | set(incoming_ids))
    assert len(expected) == 10
    assert json.loads(merged["contributors_json"]) == expected
    assert merged["contributors_json"] == json.dumps(expected, separators=(",", ":"))


def test_merge_learned_skill_missing_contributors_defaults_to_empty():
    merged = merge("learned-skill", {}, {})
    assert merged["contributors_json"] == "[]"
    assert merged["status"] == "candidate"
    assert merged["last_seen"] == 0


@pytest.mark.parametrize(
    ("successes", "failures", "expected"),
    [
        (0, 0, "candidate"),
        (2, 0, "candidate"),       # abaixo do mínimo de 3 sucessos
        (3, 0, "validated"),
        (3, 2, "validated"),       # sucessos > falhas
        (3, 3, "refuted"),         # empate com 3 ou mais falhas refuta
        (4, 4, "refuted"),
        (2, 2, "candidate"),       # empate abaixo do mínimo
        (0, 3, "refuted"),
        (1, 5, "refuted"),
        (2, 3, "refuted"),         # 3 falhas e falhas >= sucessos
        (5, 3, "validated"),
        (2, 1, "candidate"),
    ],
)
def test_merge_learned_skill_status_thresholds(successes, failures, expected):
    merged = merge(
        "learned-skill",
        {"success_count": successes, "failure_count": 0},
        {"success_count": 0, "failure_count": failures},
    )
    assert merged["status"] == expected


def test_merge_learned_skill_status_uses_merged_counts_not_each_side():
    # Nenhum dos lados valida sozinho; a soma (2 + 1 = 3 sucessos) valida.
    merged = merge(
        "learned-skill",
        {"success_count": 2, "failure_count": 0},
        {"success_count": 1, "failure_count": 0},
    )
    assert merged["status"] == "validated"


def test_merge_learned_skill_overwrites_previous_status():
    merged = merge(
        "learned-skill",
        {"success_count": 0, "failure_count": 3, "status": "validated"},
        {},
    )
    assert merged["status"] == "refuted"


def test_merge_learned_skill_invalid_contributors_json_raises():
    with pytest.raises(json.JSONDecodeError):
        merge("learned-skill", {"contributors_json": "{not json"}, {})
