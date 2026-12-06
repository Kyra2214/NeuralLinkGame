"""lab.benchmarks (física, relatório, CLI) e ExperimentMetadataBuilder com colaboradores simulados."""

import hashlib
import json
import sys
from types import SimpleNamespace

import pytest

from neural_link_game.lab import benchmarks
from neural_link_game.lab.benchmarks import BenchmarkResult, BenchmarkSuite, write_report
from neural_link_game.lab.metadata import ExperimentMetadataBuilder


# ------------------------------------------------------------------ benchmarks
def test_world_builder_places_grid_of_agents():
    world = BenchmarkSuite._world(10)
    ids = [e.entity_id for e in world.entities]
    assert ids == [f"agent-{i:05d}" for i in range(10)]
    xs = sorted({e.transform.position.x for e in world.entities})
    assert xs == [0.0, 3.0, 6.0]  # 3 colunas (int(sqrt(10)))
    assert world.get_entity("agent-00004").transform.position.y == 3.0
    assert len(BenchmarkSuite._world(1).entities) == 1


def test_physics_benchmark_reports_workload_and_pair_counts():
    result = BenchmarkSuite().physics(9, 3)
    assert isinstance(result, BenchmarkResult)
    assert result.name == "physics_broadphase"
    assert result.workload == {"entities": 9, "steps": 3}
    assert result.elapsed_seconds >= 0
    if result.elapsed_seconds:
        assert result.operations_per_second == pytest.approx(9 * 3 / result.elapsed_seconds)
    details = result.details
    assert details["possible_pairs_last_step"] == 9 * 8 // 2
    assert 0 <= details["candidate_pairs_last_step"] <= details["possible_pairs_last_step"]
    assert details["candidate_ratio_last_step"] == pytest.approx(
        details["candidate_pairs_last_step"] / details["possible_pairs_last_step"]
    )


def test_single_entity_has_zero_ratio_without_division_error():
    result = BenchmarkSuite().physics(1, 2)
    assert result.details["possible_pairs_last_step"] == 0
    assert result.details["candidate_ratio_last_step"] == 0.0


def test_benchmark_result_is_frozen():
    result = BenchmarkResult("n", {}, 0.0, 0.0, {})
    with pytest.raises(AttributeError):
        result.name = "x"  # type: ignore[misc]


def test_write_report_returns_json_and_writes_file_only_when_requested(tmp_path):
    report = {"warning": "çã", "benchmarks": [1]}
    assert json.loads(write_report(report, "")) == report
    assert list(tmp_path.iterdir()) == []
    target = tmp_path / "a" / "b" / "r.json"
    encoded = write_report(report, str(target))
    text = target.read_text(encoding="utf-8")
    assert text == encoded + "\n" and "çã" in text  # ensure_ascii=False
    assert json.loads(text) == report


def test_main_prints_report_and_writes_output(monkeypatch, capsys, tmp_path):
    out = tmp_path / "bench.json"
    monkeypatch.setattr(sys, "argv", ["b", "--entities", "4", "--steps", "2", "--output", str(out)])
    benchmarks.main()
    printed = json.loads(capsys.readouterr().out)
    assert "warning" in printed
    assert printed["benchmarks"][0]["workload"] == {"entities": 4, "steps": 2}
    assert json.loads(out.read_text(encoding="utf-8")) == printed


@pytest.mark.parametrize("argv", [["--entities", "0"], ["--steps", "0"], ["--entities", "-3"]])
def test_main_rejects_non_positive_arguments(monkeypatch, capsys, argv):
    monkeypatch.setattr(sys, "argv", ["b", *argv])
    with pytest.raises(SystemExit) as exc:
        benchmarks.main()
    assert exc.value.code == 2
    assert "positivos" in capsys.readouterr().err


# -------------------------------------------------------------------- metadata
class _Phase:
    phase_id = "ph"
    revision = 3

    def to_dict(self):
        return {"b": 2, "a": "ç"}


def _population(members=True, chat=None):
    network = SimpleNamespace(
        input_size=4, hidden_layers=(5, 6), output_size=2, hidden_activation="tanh", output_activation="linear"
    )
    member = SimpleNamespace(
        episode=SimpleNamespace(
            phase=_Phase(),
            config=SimpleNamespace(seed=9, fixed_delta_seconds=0.5, max_steps_per_episode=100),
        ),
        brain=SimpleNamespace(config=network, parameter_count=77),
    )
    metadata = {} if chat is None else {"neural_interface": {"chat_decision": chat}}
    return SimpleNamespace(
        members=(member,) if members else (), population_id="pop", generation=2, size=8, metadata=metadata
    )


def _coordinator(memory=True, budget=True, life=True, retention=True):
    return SimpleNamespace(
        collective_memory=SimpleNamespace(knowledge_version="kv-1") if memory else None,
        selection=SimpleNamespace(policy=SimpleNamespace(survival_ratio=0.5, minimum_survivors=2, elite_count=1)),
        breeder=SimpleNamespace(
            mutation=SimpleNamespace(
                config=SimpleNamespace(parameter_probability=0.1, gaussian_sigma=0.2, ensure_at_least_one=True)
            ),
            diversity=SimpleNamespace(policy=SimpleNamespace(parent_pool_size=4)),
        ),
        stagnation=SimpleNamespace(patience=3, minimum_improvement=0.01),
        execution_budget=SimpleNamespace(
            max_population_steps=1, max_wall_seconds=2.0, max_workers=3, max_population_size=4,
            max_entities_per_world=5, max_memory_bytes=6, hard_memory_limit_bytes=7,
        ) if budget else None,
        life_policy=SimpleNamespace(max_steps=10, minimum_score=-5) if life else None,
        memory_replay_enabled=True,
        memory_replay_maximum_state_distance=0.25,
        memory_retention_policy=SimpleNamespace(
            max_age_generations=5, max_records_per_context=6, minimum_confidence=0.7, validated_only=True,
            successful_episodes_only=False, consolidate_exact_duplicates=True,
        ) if retention else None,
    )


def test_metadata_full_document():
    meta = ExperimentMetadataBuilder.build(_population(chat=True), _coordinator(), name="exp", notes="n")
    expected_json = json.dumps({"b": 2, "a": "ç"}, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":"), allow_nan=False)
    assert meta["name"] == "exp" and meta["notes"] == "n"
    assert meta["code_version"] == "0.1.0" and meta["knowledge_version"] == "kv-1"
    assert meta["phase"] == {
        "phase_id": "ph", "revision": 3, "sha256": hashlib.sha256(expected_json.encode("utf-8")).hexdigest(),
    }
    assert meta["chat_decision"] is True
    assert meta["population"] == {"population_id": "pop", "generation": 2, "size": 8}
    assert meta["simulation"] == {"seed": 9, "fixed_delta_seconds": 0.5, "max_steps_per_episode": 100}
    assert meta["network"] == {
        "input_size": 4, "hidden_layers": [5, 6], "output_size": 2,
        "hidden_activation": "tanh", "output_activation": "linear", "parameter_count": 77,
    }
    assert meta["evolution"]["selection_policy"] == {"survival_ratio": 0.5, "minimum_survivors": 2, "elite_count": 1}
    assert meta["evolution"]["mutation_config"] == {
        "parameter_probability": 0.1, "gaussian_sigma": 0.2, "ensure_at_least_one": True,
    }
    assert meta["evolution"]["diversity_policy"] == {"parent_pool_size": 4}
    assert meta["evolution"]["stagnation_patience"] == 3
    assert meta["evolution"]["stagnation_minimum_improvement"] == 0.01
    assert meta["execution_budget"]["max_wall_seconds"] == 2.0 and meta["execution_budget"]["hard_memory_limit_bytes"] == 7
    assert meta["life_policy"] == {"max_steps": 10, "minimum_score": -5}
    assert meta["memory"]["replay_enabled"] is True and meta["memory"]["maximum_state_distance"] == 0.25
    assert meta["memory"]["knowledge_version"] == "kv-1"
    assert meta["memory"]["retention_policy"]["minimum_confidence"] == 0.7
    assert meta["memory"]["retention_policy"]["deletes_persisted_records"] is False
    json.dumps(meta)  # serializável


def test_metadata_optional_sections_become_none_or_defaults():
    meta = ExperimentMetadataBuilder.build(
        _population(), _coordinator(memory=False, budget=False, life=False, retention=False), name="x"
    )
    assert meta["knowledge_version"] == "no-collective-memory"
    assert meta["memory"]["knowledge_version"] == "no-collective-memory"
    assert meta["execution_budget"] is None and meta["life_policy"] is None
    assert meta["memory"]["retention_policy"] is None
    assert meta["chat_decision"] is False and meta["notes"] == ""
    coordinator = _coordinator()
    del coordinator.life_policy  # atributo ausente é tolerado (getattr)
    assert ExperimentMetadataBuilder.build(_population(), coordinator, name="x")["life_policy"] is None
    assert ExperimentMetadataBuilder.build(_population(chat=False), _coordinator(), name="x")["chat_decision"] is False


def test_metadata_requires_members_and_phase_hash_is_stable():
    with pytest.raises(ValueError, match="vazia"):
        ExperimentMetadataBuilder.build(_population(members=False), _coordinator(), name="x")
    a = ExperimentMetadataBuilder.build(_population(), _coordinator(), name="a")["phase"]["sha256"]
    b = ExperimentMetadataBuilder.build(_population(), _coordinator(), name="b")["phase"]["sha256"]
    assert a == b
