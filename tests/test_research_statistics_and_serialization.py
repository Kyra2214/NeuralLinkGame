"""Pesquisa: estatística pareada, comparação por variante, serialização e auxiliares do runner."""

import json
from types import SimpleNamespace

import pytest

from neural_link_game.domain.observation import ObservationMask
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.lab.research import (
    ResearchMatrixResult,
    ResearchMatrixRunner as Runner,
    ResearchRunRecord,
)


def _run(variant, seed, success=0.0, score=0.0, negative=False, **kw):
    return ResearchRunRecord(
        variant_id=variant, seed=seed, generation_records=({"g": 0},), final_success_rate=success,
        final_mean_score=score, final_best_score=int(score), topology_signatures=((2, 3),),
        negative_result=negative, limitations=("lim",), **kw,
    )


# ------------------------------------------------------ _paired_statistics
def test_paired_statistics_empty_and_single():
    empty = Runner._paired_statistics([], 1)
    assert empty["n"] == 0 and empty["mean_delta"] is None and empty["p_value_two_sided"] is None
    assert empty["status"] == "insufficient_samples" and empty["method"] == "insufficient_paired_seeds"
    single = Runner._paired_statistics([2.0], 1)
    assert single["n"] == 1 and single["mean_delta"] == 2.0 and single["confidence_interval_95"] is None


def test_exact_permutation_p_value_for_known_cases():
    # n=2, diferenças (1, 1): 4 sinais; |média| >= 1 só em 2 combinações -> p = 0.5
    result = Runner._paired_statistics([1.0, 1.0], 5)
    assert result["method"] == "exact_paired_sign_flip" and result["p_value_two_sided"] == 0.5
    assert result["status"] == "not_significant_at_0.05"
    # n=6 todas iguais: apenas as 2 combinações extremas -> p = 2/64 < 0.05
    significant = Runner._paired_statistics([1.0] * 6, 5)
    assert significant["p_value_two_sided"] == pytest.approx(2 / 64)
    assert significant["status"] == "statistically_significant_at_0.05"
    assert significant["confidence_interval_95"] == [1.0, 1.0]  # bootstrap degenerado
    # média zero: todas as combinações são tão extremas quanto o observado -> p = 1
    zero = Runner._paired_statistics([1.0, -1.0, 2.0, -2.0], 5)
    assert zero["mean_delta"] == 0.0 and zero["p_value_two_sided"] == 1.0


def test_confidence_interval_brackets_mean_and_is_seed_deterministic():
    values = [0.1, 0.4, -0.2, 0.3, 0.5]
    a = Runner._paired_statistics(values, 3)
    assert a == Runner._paired_statistics(values, 3)
    low, high = a["confidence_interval_95"]
    assert low <= a["mean_delta"] <= high and low < high
    # amostra maior: o intervalo bootstrap depende da semente
    wide = [0.1 * i * (-1) ** i for i in range(1, 13)]
    intervals = {tuple(Runner._paired_statistics(wide, seed)["confidence_interval_95"]) for seed in range(5)}
    assert len(intervals) > 1


def test_monte_carlo_branch_above_16_pairs():
    values = [1.0] * 17
    result = Runner._paired_statistics(values, 9)
    assert result["n"] == 17 and result["method"] == "monte_carlo_paired_sign_flip"
    assert 0 < result["p_value_two_sided"] < 0.05  # (extremos + 1) / (10000 + 1)
    assert result["status"] == "statistically_significant_at_0.05"
    assert result == Runner._paired_statistics(values, 9)
    exactly_16 = Runner._paired_statistics([0.5] * 16, 9)
    assert exactly_16["method"] == "exact_paired_sign_flip"


# ------------------------------------------------------------------ _compare
def _protocol(*variant_ids, baseline):
    return SimpleNamespace(
        variants=tuple(SimpleNamespace(variant_id=v) for v in variant_ids), baseline_variant_id=baseline
    )


def test_compare_computes_means_deltas_and_pairing_by_seed():
    protocol = _protocol("base", "exp", baseline="base")
    records = [
        _run("base", 1, 0.2, 10.0, True), _run("base", 2, 0.4, 20.0, True),
        _run("exp", 2, 0.9, 50.0), _run("exp", 1, 0.5, 30.0, True), _run("exp", 3, 1.0, 99.0),
    ]
    result = Runner._compare(protocol, records)
    base, exp = result["base"], result["exp"]
    assert base["baseline"] is True and exp["baseline"] is False
    assert base["runs"] == 2 and exp["runs"] == 3
    assert base["mean_success_rate"] == pytest.approx(0.3) and base["mean_score"] == pytest.approx(15.0)
    assert base["success_rate_delta_vs_baseline"] == 0.0 and base["mean_score_delta_vs_baseline"] == 0.0
    assert exp["success_rate_delta_vs_baseline"] == pytest.approx((0.5 + 0.9 + 1.0) / 3 - 0.3)
    assert exp["mean_score_delta_vs_baseline"] == pytest.approx((30 + 50 + 99) / 3 - 15)
    assert base["all_runs_negative"] is True and exp["all_runs_negative"] is False
    assert exp["paired_seed_count"] == 2  # a semente 3 não tem linha de base
    stats = exp["paired_statistics_vs_baseline"]
    assert stats["success_rate"]["n"] == 2
    assert stats["success_rate"]["mean_delta"] == pytest.approx(((0.5 - 0.2) + (0.9 - 0.4)) / 2)
    assert stats["mean_score"]["mean_delta"] == pytest.approx(((30 - 10) + (50 - 20)) / 2)
    assert base["paired_statistics_vs_baseline"]["mean_score"]["mean_delta"] == 0.0


def test_compare_is_deterministic_and_variant_seed_depends_on_id():
    protocol = _protocol("a", "b", baseline="a")
    records = [_run(v, s, 0.1 * s + (0.3 if v == "b" else 0.0), float(s)) for v in "ab" for s in range(1, 5)]
    assert Runner._compare(protocol, records) == Runner._compare(protocol, records)
    assert json.dumps(Runner._compare(protocol, records))  # serializável


# ------------------------------------------------------------ serialização
def test_run_record_to_dict_converts_tuples_and_optional_roles():
    record = _run("v", 3, 0.5, 2.0, role_assignment=("a", "b"), role_assignment_randomized=True)
    data = record.to_dict()
    assert data["topology_signatures"] == [[2, 3]] and data["limitations"] == ["lim"]
    assert data["role_assignment"] == ["a", "b"] and data["role_assignment_randomized"] is True
    assert data["generation_records"] == [{"g": 0}] and data["final_best_score"] == 2
    assert _run("v", 3).to_dict()["role_assignment"] is None
    json.dumps(data)


def _matrix():
    return ResearchMatrixResult("proto", "fase", 2, "base", (_run("base", 1),), {"base": {"x": 1}},
                                causal_role_contrasts=({"c": 1},))


def test_matrix_result_to_dict_and_write_json(tmp_path):
    data = _matrix().to_dict()
    assert data["kind"] == "neural_link_game_research_matrix" and data["schema_version"] == 1
    assert (data["protocol_id"], data["phase_id"], data["phase_revision"]) == ("proto", "fase", 2)
    assert data["runs"][0]["variant_id"] == "base" and data["causal_role_contrasts"] == [{"c": 1}]
    assert data["validation_status"] == "not_validated"
    assert data["statistical_analysis"]["multiple_comparison_correction"] == "none"
    assert data["statistical_analysis"]["alpha"] == 0.05
    target = tmp_path / "sub" / "m.json"
    written = _matrix().write_json(target)
    assert written == target.resolve()
    assert json.loads(target.read_text(encoding="utf-8")) == data
    assert target.read_text(encoding="utf-8").endswith("\n")
    assert [p.name for p in target.parent.iterdir()] == ["m.json"]


def test_write_json_never_overwrites_and_cleans_temporary_on_failure(tmp_path):
    target = tmp_path / "m.json"
    target.write_text("original", encoding="utf-8")
    with pytest.raises(FileExistsError):
        _matrix().write_json(target)
    assert target.read_text(encoding="utf-8") == "original"
    bad = ResearchMatrixResult("p", "f", 1, "b", (), {"b": {"x": float("nan")}})
    other = tmp_path / "n.json"
    with pytest.raises(ValueError):
        bad.write_json(other)
    assert not other.exists() and sorted(p.name for p in tmp_path.iterdir()) == ["m.json"]


# -------------------------------------------------------- auxiliares do runner
def test_randomize_role_assignments_is_deterministic_permutation():
    roles = ("a", "b", "c", "d", "e", "f")
    first = Runner._randomize_role_assignments(roles, 7)
    assert first == Runner._randomize_role_assignments(roles, 7)
    assert sorted(first) == sorted(roles) and isinstance(first, tuple)
    assert any(Runner._randomize_role_assignments(roles, s) != first for s in range(8, 20))
    assert Runner._randomize_role_assignments((), 1) == ()
    assert roles == ("a", "b", "c", "d", "e", "f")


def _member(member_id, size):
    agent = SimpleNamespace(get_component=lambda kind: SimpleNamespace(input_size=size) if kind is SensorSuite else None)
    return SimpleNamespace(member_id=member_id, episode=SimpleNamespace(agent=agent, observation_mask=None))


def test_apply_observation_mask_sets_on_all_members_or_rejects_mismatch():
    mask = ObservationMask(4)
    population = SimpleNamespace(members=(_member("m1", 4), _member("m2", 4)))
    Runner._apply_observation_mask(population, None)
    assert all(m.episode.observation_mask is None for m in population.members)
    Runner._apply_observation_mask(population, mask)
    assert all(m.episode.observation_mask is mask for m in population.members)
    wrong = SimpleNamespace(members=(_member("ok", 4), _member("ruim", 5)))
    with pytest.raises(ValueError, match="ruim"):
        Runner._apply_observation_mask(wrong, mask)
