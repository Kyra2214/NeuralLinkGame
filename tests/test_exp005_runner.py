import json
from pathlib import Path

from neural_link_game.examples.scenario_maps import create_scenarios
from neural_link_game.examples.exp005_runner import (
    DEFAULT_LIFE_MAX_STEPS,
    DEFAULT_MAX_GENERATIONS,
    DEFAULT_MAX_POPULATION_STEPS,
    DEFAULT_PENALTY_REGIME,
    DEFAULT_POPULATION_SIZE,
    build_scenario_arguments,
    run_scenarios,
)


def _option(arguments, name):
    return arguments[arguments.index(name) + 1]


def test_default_limits_and_cognitive_configuration():
    assert DEFAULT_POPULATION_SIZE == 10
    assert DEFAULT_MAX_GENERATIONS == 30
    assert DEFAULT_LIFE_MAX_STEPS == 150
    assert DEFAULT_MAX_POPULATION_STEPS == 10_000
    assert DEFAULT_PENALTY_REGIME == "contextual"


def test_each_scenario_gets_isolated_storage_and_required_limits(tmp_path):
    phases = create_scenarios()
    assert len(phases) == 5
    memory_paths = set()
    output_paths = set()
    for phase in phases:
        scenario = phase.metadata["scenario"]
        arguments = build_scenario_arguments(scenario, tmp_path)
        assert _option(arguments, "--scenario") == scenario
        assert _option(arguments, "--life-max-steps") == "150"
        assert _option(arguments, "--max-generations") == "30"
        assert _option(arguments, "--penalty-regime") == "contextual"
        assert _option(arguments, "--experiment-id") == f"scenario-{scenario}"
        memory_paths.add(_option(arguments, "--memory-dir"))
        output_paths.add(_option(arguments, "--output"))
        assert not any("disable" in value or value.endswith("_enabled") for value in arguments)
    assert len(memory_paths) == 5
    assert len(output_paths) == 5


def test_runner_executes_all_scenarios_even_when_some_do_not_reach_goal(tmp_path, monkeypatch):
    calls = []

    def fake_population(arguments):
        scenario = _option(arguments, "--scenario")
        output = Path(_option(arguments, "--output"))
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({
            "winner": {"individual_id": "winner"} if scenario in {"open", "guard"} else None,
            "stop_reason": "victory" if scenario in {"open", "guard"} else "generation_limit_reached_no_more_births",
            "population_steps": 123,
            "lives_created": 12,
            "maximum_generation_created": 30,
            "generation_limit_reached": True,
        }), encoding="utf-8")
        calls.append(scenario)
        return 0 if scenario in {"open", "guard"} else 1

    monkeypatch.setattr("neural_link_game.examples.exp005_runner.run_population", fake_population)
    report = run_scenarios(output_root=tmp_path)
    assert calls == ["open", "walls", "door_switch", "guard", "combined"]
    assert report["scenario_count"] == 5
    assert report["success_count"] == 2
    assert report["all_scenarios_found_B"] is False
    saved = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert saved["run_type"] == "independent-scenario-suite"
    assert saved["configuration"]["stop_scenario_immediately_on_B"] is True
    assert saved["configuration"]["scenarios_are_independent"] is True
