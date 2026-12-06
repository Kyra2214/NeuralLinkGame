"""Consolidação da política de retenção, serialização do curriculum e papéis de equipe."""

import copy
import hashlib
import json

import pytest

from neural_link_game.cooperation import SharedObjectiveBoard, TeamCommunicationBus
from neural_link_game.cooperation.team import CooperativeTeam, TeamRole
from neural_link_game.curriculum.progression import DifficultyChange, DifficultyScheduler
from neural_link_game.curriculum.skills import (
    SkillDefinition, SkillDemonstration, SkillLedger, SkillTransferRegistry, SkillTransferRule,
)
from neural_link_game.memory.decision import MemoryRetentionPolicy


# ------------------------------------------------- retenção: ramos do filtro
def _record(record_id, **override):
    base = {"record_id": record_id, "phase_id": "p", "phase_revision": "1", "context_id": "c",
            "status": "validated", "confidence": 1.0, "last_seen_at": 1.0, "payload": {"k": 1},
            "observation_count": 1}
    base.update(override)
    return base


def test_validated_only_can_be_disabled():
    pending = _record("r", status="pending")
    assert MemoryRetentionPolicy().filter_collective((pending,), current_generation=0) == ()
    kept = MemoryRetentionPolicy(validated_only=False).filter_collective((pending,), current_generation=0)
    assert [r["record_id"] for r in kept] == ["r"]


@pytest.mark.parametrize("confidence", ["abc", None, float("nan"), float("inf")])
def test_invalid_confidence_is_dropped(confidence):
    assert MemoryRetentionPolicy().filter_collective(
        (_record("r", confidence=confidence),), current_generation=0) == ()


def test_age_uses_evidence_and_latest_generation_and_drops_unknown_or_future():
    policy = MemoryRetentionPolicy(max_age_generations=2)
    cases = {
        "by-evidence": _record("by-evidence", evidence=[{"generation": 9}]),
        "by-latest": _record("by-latest", latest_generation=8),
        "too-old": _record("too-old", latest_generation=7),
        "future": _record("future", latest_generation=11),
        "no-generation": _record("no-generation"),
        "bool-gen": _record("bool-gen", latest_generation=True, evidence=[{"generation": False}]),
        "bad-evidence": _record("bad-evidence", evidence="x"),
    }
    kept = {r["record_id"] for r in policy.filter_collective(tuple(cases.values()), current_generation=10)}
    assert kept == {"by-evidence", "by-latest"}


def test_limit_is_per_context_and_order_is_most_recent_first():
    records = (
        _record("a1", last_seen_at=1.0), _record("a2", last_seen_at=3.0),
        _record("b1", context_id="other", last_seen_at=2.0),
        _record("b2", context_id="other", last_seen_at=0.5),
    )
    kept = MemoryRetentionPolicy(max_records_per_context=1).filter_collective(records, current_generation=0)
    assert [r["record_id"] for r in kept] == ["a2", "b1"]


def test_ties_are_broken_by_record_id_descending():
    kept = MemoryRetentionPolicy().filter_collective(
        (_record("a"), _record("c"), _record("b")), current_generation=0)
    assert [r["record_id"] for r in kept] == ["c", "b", "a"]


@pytest.mark.parametrize("generation", [-1, True, 1.0, "1", None])
def test_filters_reject_invalid_current_generation(generation):
    policy = MemoryRetentionPolicy()
    with pytest.raises(ValueError):
        policy.filter_collective((), current_generation=generation)
    with pytest.raises(ValueError):
        policy.filter_episodes((), current_generation=generation)


# --------------------------------------------- retenção: consolidação coletiva
def test_collective_duplicates_are_consolidated_with_stable_id():
    policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True)
    records = (
        _record("r2", last_seen_at=5.0, observation_count=3, confidence=0.9),
        _record("r1", last_seen_at=4.0, observation_count=0, confidence=0.7),
        _record("other", payload={"k": 2}, last_seen_at=1.0),
    )
    result = policy.filter_collective(records, current_generation=0)
    merged, single = result
    expected_id = "collective-" + hashlib.sha256(
        json.dumps(["r1", "r2"], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:24]
    assert merged["record_id"] == expected_id
    assert merged["source_record_ids"] == ["r1", "r2"]
    assert merged["support_count"] == 2
    assert merged["observation_count"] == 4  # 3 + max(1, 0)
    assert merged["confidence"] == 0.7  # mínimo do grupo
    assert single["record_id"] == "other" and "support_count" not in single
    # Mesma entrada, mesma ordem de chegada invertida: id estável.
    assert policy.filter_collective(records[::-1], current_generation=0)[0]["record_id"] == expected_id


def test_collective_consolidation_separates_by_status_context_and_skips_bad_payloads():
    policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True, validated_only=False)
    records = (
        _record("a"), _record("b", status="pending"), _record("c", context_id="z"),
        _record("d", payload="texto"), _record("e", payload={"k": float("nan")}),
    )
    result = policy.filter_collective(records, current_generation=0)
    assert {r["record_id"] for r in result} == {"a", "b", "c", "d", "e"}
    assert all("support_count" not in r for r in result)


def test_collective_consolidation_does_not_mutate_input():
    records = (_record("a"), _record("b"))
    snapshot = copy.deepcopy(records)
    MemoryRetentionPolicy(consolidate_exact_duplicates=True).filter_collective(records, current_generation=0)
    assert records == snapshot


# ---------------------------------------------- retenção: consolidação de episódios
def _episode(episode_id, **override):
    base = {"episode_id": episode_id, "phase_id": "p", "outcome": "success", "generation": 1,
            "recorded_at": 1.0, "experience": {"steps": [1, 2]}}
    base.update(override)
    return base


def test_exact_duplicate_episodes_are_consolidated():
    policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True)
    episodes = (
        _episode("e1", generation=2, recorded_at=5.0),
        _episode("e2", generation=4, recorded_at=9.0),
        _episode("e3", experience={"steps": [9]}, recorded_at=0.5),
    )
    merged, single = policy.filter_episodes(episodes, current_generation=5)
    assert merged["episode_id"].startswith("episodic-") and len(merged["episode_id"]) == len("episodic-") + 24
    assert merged["source_episode_ids"] == ["e1", "e2"]
    assert merged["support_count"] == 2
    assert (merged["generation"], merged["recorded_at"]) == (4, 9.0)
    assert single["episode_id"] == "e3"


def test_episode_consolidation_never_merges_across_phases_or_outcomes():
    policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True, successful_episodes_only=False)
    episodes = (_episode("a"), _episode("b", phase_id="q"), _episode("c", outcome="failure"))
    result = policy.filter_episodes(episodes, current_generation=1)
    assert {e["episode_id"] for e in result} == {"a", "b", "c"}
    assert all("support_count" not in e for e in result)


def test_episode_consolidation_ignores_non_dict_or_non_finite_experience():
    policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True)
    episodes = (
        _episode("a", experience="x"), _episode("b", experience="x"),
        _episode("c", experience={"v": float("inf")}), _episode("d", experience={"v": float("inf")}),
    )
    result = policy.filter_episodes(episodes, current_generation=1)
    assert len(result) == 4


def test_episode_filter_order_limit_and_invalid_generation_values():
    policy = MemoryRetentionPolicy(max_age_generations=3, max_records_per_context=2)
    episodes = (
        _episode("old", generation=5, experience={"v": 1}),
        _episode("new", generation=9, experience={"v": 2}),
        _episode("mid", generation=8, experience={"v": 3}, recorded_at=float("nan")),
        _episode("bad", generation=True, experience={"v": 4}),
        _episode("future", generation=20, experience={"v": 5}),
        _episode("fail", outcome="failure", generation=9, experience={"v": 6}),
    )
    kept = policy.filter_episodes(episodes, current_generation=10)
    assert [e["episode_id"] for e in kept] == ["new", "mid"]
    all_outcomes = MemoryRetentionPolicy(successful_episodes_only=False).filter_episodes(
        (_episode("f", outcome="failure"),), current_generation=1)
    assert [e["episode_id"] for e in all_outcomes] == ["f"]


@pytest.mark.parametrize("name", ["validated_only", "successful_episodes_only", "consolidate_exact_duplicates"])
def test_retention_policy_rejects_non_boolean_flags(name):
    with pytest.raises(TypeError):
        MemoryRetentionPolicy(**{name: 1})


# ------------------------------------------------------ progressão de dificuldade
def _scheduler(**kwargs):
    return DifficultyScheduler(window_size=2, adjustment=0.25, **kwargs)


def test_difficulty_change_flag_and_dict():
    same = DifficultyChange(0.5, 0.5, 0.5, 2, "stable")
    moved = DifficultyChange(0.5, 0.75, 1.0, 2, "advance")
    assert same.changed is False and moved.changed is True
    assert moved.to_dict() == {"previous": 0.5, "current": 0.75, "success_rate": 1.0,
                               "observations": 2, "reason": "advance", "changed": True}


def test_recent_outcomes_follow_window_and_clear_after_adjustment():
    s = _scheduler()
    assert s.observe(True) is None
    assert s.recent_outcomes == (True,)
    change = s.observe(True)
    assert change.reason == "advance" and s.current == 0.25
    assert s.recent_outcomes == ()  # janela limpa depois de ajustar
    s.observe(True); s.observe(False)
    assert s.observe(True).reason == "stable"
    assert s.recent_outcomes == (False, True)  # janela deslizante mantém o recente


def test_scheduler_round_trip_preserves_state_and_behavior():
    s = _scheduler(current=0.5)
    s.observe(True)
    clone = DifficultyScheduler.from_dict(json.loads(json.dumps(s.to_dict())))
    assert clone.to_dict() == s.to_dict()
    assert clone.recent_outcomes == (True,)
    assert clone.observe(True).current == s.observe(True).current == 0.75


def test_scheduler_from_dict_validation():
    good = _scheduler().to_dict()
    with pytest.raises(TypeError):
        DifficultyScheduler.from_dict([])
    for bad in ("x", [1], [True, True, True]):
        with pytest.raises(ValueError):
            DifficultyScheduler.from_dict({**good, "recent_outcomes": bad})
    with pytest.raises(ValueError):
        DifficultyScheduler.from_dict({**good, "current": 2.0})


def test_scheduler_from_dict_uses_defaults_for_missing_keys():
    assert DifficultyScheduler.from_dict({}).to_dict() == DifficultyScheduler().to_dict()


# ------------------------------------------------------------ habilidades
def _evidence(skill="goal_navigation", completed=("o1",), **kw):
    base = dict(member_id="m", skill_id=skill, phase_id="p", phase_revision=1, generation=0,
                objective_ids=("o1",), completed_objective_ids=completed, episode_id="e",
                body_id="b1", action_schema="direction_xy_v1",
                sensor_schema=(("goal_vector", 2), ("rays", 8)))
    base.update(kw)
    return SkillDemonstration(**base)


def test_definition_round_trip_and_validation():
    d = SkillDefinition("s", ("a", "b"), "desc")
    assert SkillDefinition.from_dict(d.to_dict()) == d
    assert SkillDefinition.from_dict({"skill_id": "s", "objective_ids": ["a"]}).description == ""
    with pytest.raises(TypeError):
        SkillDefinition.from_dict([])
    for kwargs in ({"skill_id": " ", "objective_ids": ("a",)}, {"skill_id": "s", "objective_ids": ()},
                   {"skill_id": "s", "objective_ids": ("a", "a")}, {"skill_id": "s", "objective_ids": ("",)}):
        with pytest.raises(ValueError):
            SkillDefinition(**kwargs)


def test_demonstration_to_dict_and_demonstrated_flag():
    done, partial = _evidence(), _evidence(completed=())
    assert done.demonstrated and not partial.demonstrated
    data = done.to_dict()
    assert data["demonstrated"] is True
    assert data["sensor_schema"] == [{"name": "goal_vector", "size": 2}, {"name": "rays", "size": 8}]
    assert data["objective_ids"] == ["o1"]


def test_ledger_demonstrated_filters_by_skill_and_completion_and_dedups():
    ledger = SkillLedger()
    assert ledger.record(_evidence()) is True
    assert ledger.record(_evidence()) is False  # mesma chave
    ledger.record(_evidence(generation=1, completed=()))
    ledger.record(_evidence(skill="other", generation=2))
    assert [e.generation for e in ledger.demonstrated("goal_navigation")] == [0]
    assert ledger.demonstrated("ausente") == ()
    with pytest.raises(TypeError):
        ledger.record({"x": 1})


def test_ledger_round_trip_and_invalid_state():
    ledger = SkillLedger()
    ledger.record(_evidence())
    ledger.record(_evidence(generation=3, completed=(), body_id="b2"))
    restored = SkillLedger.from_dict(json.loads(json.dumps(ledger.to_dict())))
    assert restored.to_dict() == ledger.to_dict()
    assert restored.record(_evidence()) is False  # chaves de deduplicação reconstruídas
    for bad in ([], {"demonstrations": "x"}):
        with pytest.raises(ValueError):
            SkillLedger.from_dict(bad)


def test_ledger_record_episode_requires_known_objectives_and_records_once():
    ledger = SkillLedger()
    definition = SkillDefinition("s", ("o1", "o2"))
    kwargs = dict(member_id="m", phase_id="p", phase_revision=1, generation=0, episode_id="e",
                  definitions=[definition], body_profile={"body_id": "b", "action_schema": "x",
                                                          "sensor_schema": [{"name": "rays", "size": 4}]})
    with pytest.raises(ValueError):
        ledger.record_episode(objective_statuses={"o1": "completed"}, **kwargs)
    (item,) = ledger.record_episode(objective_statuses={"o1": "completed", "o2": "failed"}, **kwargs)
    assert not item.demonstrated and item.completed_objective_ids == ("o1",)
    assert item.sensor_schema == (("rays", 4),)
    assert ledger.record_episode(objective_statuses={"o1": "completed", "o2": "completed"}, **kwargs) == ()


def test_transfer_registry_register_rejects_duplicates_and_rule_validates():
    registry = SkillTransferRegistry()
    registry.register(SkillTransferRule("s", ("rays",), ("a",)))
    with pytest.raises(ValueError):
        registry.register(SkillTransferRule("s", ("rays",), ("a",)))
    for args in (("", ("r",), ("a",)), ("s", (), ("a",)), ("s", ("r",), ()), ("s", ("r", "r"), ("a",))):
        with pytest.raises(ValueError):
            SkillTransferRule(*args)


# ------------------------------------------------------------ papéis de equipe
def test_team_role_vocabulary_and_role_ids_for():
    names = {"a": "scout", "b": "carrier", "c": "scout", "d": "medic", "e": "guard", "f": "alpha"}
    team = CooperativeTeam(
        "t", tuple(names), {m: TeamRole(r, ("x",)) for m, r in names.items()},
        SharedObjectiveBoard(("o",)), TeamCommunicationBus())
    assert team.role_vocabulary == ("alpha", "carrier", "guard", "medic", "scout")
    assert team.role_ids_for(("c", "b")) == ("scout", "carrier")
    assert team.role_ids_for(()) == ()
    with pytest.raises(KeyError):
        team.role_ids_for(("a", "zzz"))
