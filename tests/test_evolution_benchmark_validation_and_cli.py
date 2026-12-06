"""Benchmark multi-seed: validação de entradas, agregados, determinismo, falhas do serviço e CLI."""

import json

import pytest

from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.lab import evolution_benchmark as eb

SMALL = dict(generations=3, population_size=2, max_steps=6)


@pytest.fixture(scope="module")
def report():
    return eb.run_learning_benchmark(seeds=(3, 8), **SMALL)


# --- _mean ---------------------------------------------------------------

def test_mean_of_empty_is_zero_and_accepts_generators():
    assert eb._mean([]) == 0.0
    assert eb._mean(x for x in (1, 2, 6)) == 3.0
    assert eb._mean(iter(())) == 0.0


# --- validação de entradas ----------------------------------------------

@pytest.mark.parametrize("seeds", [(), [], (1.5,), ("7",), (True,), (1, None)])
def test_invalid_seeds_are_rejected(seeds):
    with pytest.raises(ValueError, match="ao menos um inteiro"):
        eb.run_learning_benchmark(seeds=seeds, **SMALL)


@pytest.mark.parametrize("kwargs", [
    {"generations": 2, "population_size": 2, "max_steps": 5},
    {"generations": 3, "population_size": 1, "max_steps": 5},
    {"generations": 3, "population_size": 2, "max_steps": 0},
])
def test_out_of_range_numeric_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError, match="generations >= 3"):
        eb.run_learning_benchmark(seeds=(1,), **kwargs)


def test_boundary_values_are_accepted():
    result = eb.run_learning_benchmark(seeds=(1,), generations=3, population_size=2, max_steps=1)
    assert result["configuration"]["max_steps_per_episode"] == 1


# --- estrutura e agregados -----------------------------------------------

def test_configuration_block_and_interpretation(report):
    config = report["configuration"]
    assert config["seeds"] == [3, 8]
    assert (config["generations"], config["population_size"], config["max_steps_per_episode"]) == (3, 2, 6)
    assert config["life_policy"] == {"max_steps": 1000, "minimum_score": -30}
    assert config["phase_id"] == "reference-simple-route"
    assert config["goal"] == [18.0, 6.0]
    assert config["selection_strategy_injected"] is False
    assert config["trajectory_injected"] is False
    assert "não prova causalidade" in report["interpretation"]
    assert [item["seed"] for item in report["seeds"]] == [3, 8]


def test_aggregate_matches_per_seed_data(report):
    aggregate = report["aggregate"]
    seeds = report["seeds"]
    baselines = [item["random_baseline"] for item in seeds]
    diversity = [v for item in seeds for v in item["evolution_history"]["diversity"]]
    first = [item["evolution"]["generations"][0] for item in seeds]

    assert aggregate["seed_count"] == 2
    assert aggregate["generation_observations"] == 6
    assert aggregate["mean_genetic_diversity"] == pytest.approx(sum(diversity) / len(diversity))
    assert aggregate["mean_random_success_rate"] == pytest.approx(
        sum(b["success_rate"] for b in baselines) / 2)
    assert aggregate["mean_random_progress"] == pytest.approx(
        sum(b["mean_progress"] for b in baselines) / 2)
    assert aggregate["mean_initial_neural_success_rate"] == pytest.approx(
        sum(g["success_rate"] for g in first) / 2)
    assert aggregate["mean_initial_neural_progress"] == pytest.approx(
        sum(g["mean_progress"] for g in first) / 2)
    assert aggregate["per_seed_learning_verdicts"] == [
        item["evolution"]["trend"]["verdict"] for item in seeds]


def test_report_is_json_serializable_with_stable_text(report):
    # `evolution.lives` usa chaves inteiras; o JSON as converte em texto, então a
    # igualdade direta após ida e volta não vale. A serialização, porém, é estável.
    text = json.dumps(report, sort_keys=True)
    assert json.dumps(json.loads(text), sort_keys=True) == text
    assert all(isinstance(key, int) for key in report["seeds"][0]["evolution"]["lives"])


def test_benchmark_is_deterministic_for_same_seeds():
    first = eb.run_learning_benchmark(seeds=(3,), **SMALL)
    second = eb.run_learning_benchmark(seeds=(3,), **SMALL)
    assert first == second


def test_benchmark_leaves_no_temporary_folder(monkeypatch):
    created = []
    real = eb.tempfile.TemporaryDirectory

    def spy(*args, **kwargs):
        directory = real(*args, **kwargs)
        created.append(directory.name)
        return directory

    monkeypatch.setattr(eb.tempfile, "TemporaryDirectory", spy)
    eb.run_learning_benchmark(seeds=(3,), **SMALL)
    import os
    assert len(created) == 1 and not os.path.exists(created[0])


# --- controle aleatório --------------------------------------------------

def test_random_baseline_is_reproducible_and_seed_dependent():
    policy = IndividualLifePolicy()
    first = eb._random_baseline(5, 2, 6, policy)
    assert first == eb._random_baseline(5, 2, 6, policy)
    assert first != eb._random_baseline(6, 2, 6, policy)


def test_random_baseline_statistics_are_consistent():
    baseline = eb._random_baseline(5, 3, 8, IndividualLifePolicy())
    people = baseline["individuals"]
    assert baseline["population_size"] == len(people) == 3
    assert baseline["mean_score"] == pytest.approx(sum(p["score"] for p in people) / 3)
    assert baseline["mean_progress"] == pytest.approx(sum(p["progress"] for p in people) / 3)
    assert baseline["success_rate"] == sum(p["status"] == "success" for p in people) / 3
    assert all(0.0 <= p["progress"] <= 1.0 for p in people)
    assert all(1 <= p["steps"] <= 8 for p in people)


def test_random_baseline_respects_step_limit_when_life_policy_is_longer():
    baseline = eb._random_baseline(5, 2, 4, IndividualLifePolicy(max_steps=1000))
    assert all(p["steps"] <= 4 for p in baseline["individuals"])


# --- falhas do serviço (CoreService simulado) ----------------------------

class _FakeService:
    fail_on = None

    def __init__(self, root):
        self.root = root

    def handle(self, command, payload):
        if command == self.fail_on:
            return {"ok": False, "error": f"falha em {command}"}
        if command == "experiments.learning":
            return {"ok": True, "result": {"generations": [], "trend": {}}}
        if command == "experiments.history":
            return {"ok": True, "result": {"diversity": []}}
        return {"ok": True, "result": {}}


@pytest.mark.parametrize("command, text", [
    ("experiments.create", "criar experimento 4"),
    ("experiments.run_generation", "Falha na geração do seed 4"),
    ("experiments.learning", "Falha na análise do seed 4"),
    ("experiments.history", "Falha ao ler histórico do seed 4"),
])
def test_service_errors_become_runtime_errors(monkeypatch, command, text):
    _FakeService.fail_on = command
    monkeypatch.setattr(eb, "CoreService", _FakeService)
    with pytest.raises(RuntimeError, match=text):
        eb.run_learning_benchmark(seeds=(4,), **SMALL)


def test_empty_analysis_gives_zero_aggregates_and_unavailable_verdict(monkeypatch):
    _FakeService.fail_on = None
    monkeypatch.setattr(eb, "CoreService", _FakeService)
    result = eb.run_learning_benchmark(seeds=(4,), **SMALL)
    aggregate = result["aggregate"]
    assert aggregate["generation_observations"] == 0
    assert aggregate["mean_genetic_diversity"] == 0.0
    assert aggregate["mean_initial_neural_success_rate"] == 0.0
    assert aggregate["mean_initial_neural_progress"] == 0.0
    assert aggregate["per_seed_learning_verdicts"] == ["unavailable"]


def test_initial_progress_none_is_treated_as_zero(monkeypatch):
    class Service(_FakeService):
        def handle(self, command, payload):
            if command == "experiments.learning":
                return {"ok": True, "result": {
                    "generations": [{"success_rate": 0.5, "mean_progress": None}],
                    "trend": {"verdict": "inconclusive"}}}
            return super().handle(command, payload)

    monkeypatch.setattr(eb, "CoreService", Service)
    aggregate = eb.run_learning_benchmark(seeds=(4,), **SMALL)["aggregate"]
    assert aggregate["mean_initial_neural_progress"] == 0.0
    assert aggregate["mean_initial_neural_success_rate"] == 0.5


# --- CLI -----------------------------------------------------------------

def test_main_writes_sorted_json_and_prints_aggregate(tmp_path, capsys):
    output = tmp_path / "nested" / "dir" / "bench.json"
    code = eb.main(["--seeds", " 3, 8 ,", "--generations", "3", "--population-size", "2",
                    "--max-steps", "6", "--output", str(output)])
    assert code == 0
    text = output.read_text(encoding="utf-8")
    assert text.endswith("}\n")
    saved = json.loads(text)
    assert saved["configuration"]["seeds"] == [3, 8]
    assert text == json.dumps(saved, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    printed = json.loads(capsys.readouterr().out)
    assert printed == saved["aggregate"]


def test_main_passes_defaults_to_benchmark(monkeypatch, tmp_path):
    captured = {}

    def fake(**kwargs):
        captured.update(kwargs)
        return {"aggregate": {"ok": 1}}

    monkeypatch.setattr(eb, "run_learning_benchmark", fake)
    assert eb.main(["--output", str(tmp_path / "o.json")]) == 0
    assert captured == {"seeds": (11, 23, 37), "generations": 6, "population_size": 8, "max_steps": 160}


@pytest.mark.parametrize("argv", [
    ["--seeds", "a,b"],
    ["--seeds", ""],
    ["--seeds", "5,5"],
    ["--seeds", "1", "--generations", "2"],
])
def test_main_reports_invalid_arguments_via_parser_error(argv, tmp_path, capsys):
    with pytest.raises(SystemExit) as info:
        eb.main(argv + ["--output", str(tmp_path / "x.json")])
    assert info.value.code == 2
    assert capsys.readouterr().err
    assert not (tmp_path / "x.json").exists()


def test_main_requires_output(capsys):
    with pytest.raises(SystemExit) as info:
        eb.main(["--seeds", "1"])
    assert info.value.code == 2


def test_main_turns_runtime_error_into_parser_error(monkeypatch, tmp_path, capsys):
    def boom(**kwargs):
        raise RuntimeError("serviço indisponível")

    monkeypatch.setattr(eb, "run_learning_benchmark", boom)
    with pytest.raises(SystemExit) as info:
        eb.main(["--output", str(tmp_path / "x.json")])
    assert info.value.code == 2
    assert "serviço indisponível" in capsys.readouterr().err
