"""episode_benchmarks: cronômetro, instrumentação, parse de camadas, formatação e CLI."""

import json

import pytest

from neural_link_game.domain.sensors import RaySensor, SensorSuite
from neural_link_game.lab import episode_benchmarks as bench


@pytest.fixture(scope="module")
def report():
    return bench.run_episode_benchmark(phase="simple", individuals=2, steps=12, repeats=2, hidden=(4,), seed=3)


def test_stage_timer_accumulates_seconds_and_calls():
    timer = bench._StageTimer()
    timer.add("a", 0.5)
    timer.add("a", 0.25)
    timer.add("b", 1.0)
    assert timer.seconds == {"a": 0.75, "b": 1.0} and timer.calls == {"a": 2, "b": 1}


def test_instrumented_times_calls_and_restores_even_on_error():
    timer = bench._StageTimer()
    original = SensorSuite.observe
    own_before = "observe" in SensorSuite.__dict__
    with pytest.raises(RuntimeError):
        with bench._instrumented(timer):
            assert SensorSuite.observe is not original
            assert RaySensor.read is not None
            raise RuntimeError("falha no meio")
    assert SensorSuite.observe is original and ("observe" in SensorSuite.__dict__) == own_before


def test_instrumented_wrapper_counts_calls_and_returns_value():
    timer = bench._StageTimer()
    from neural_link_game.engine.world import World

    world = World()
    with bench._instrumented(timer):
        world.begin_step()
        world.begin_step()
    assert timer.calls["mundo_eventos"] == 2
    assert timer.seconds["mundo_eventos"] >= 0
    before = timer.calls["mundo_eventos"]
    world.begin_step()  # fora do contexto: não conta
    assert timer.calls["mundo_eventos"] == before


def test_parse_hidden_valid_and_invalid():
    assert bench._parse_hidden("16,12") == (16, 12)
    assert bench._parse_hidden("5") == (5,)
    for bad in ("0,3", "a,b", "-1", ""):
        with pytest.raises(ValueError):
            bench._parse_hidden(bad)


@pytest.mark.parametrize(
    "kwargs", [dict(steps=0), dict(repeats=0), dict(episode_max_steps=0), dict(individuals=-1)]
)
def test_run_rejects_non_positive_workload(kwargs):
    with pytest.raises(ValueError, match="positivos"):
        bench.run_episode_benchmark(**{"phase": "simple", **kwargs})


def test_phases_registry():
    assert set(bench.PHASES) == {"simple", "alternative", "exploration", "compound"}
    assert all(callable(factory) for factory in bench.PHASES.values())


def test_report_workload_and_environment(report):
    work = report["workload"]
    assert (work["phase"], work["individuals"], work["steps_per_individual"], work["repeats"]) == ("simple", 2, 12, 2)
    assert work["hidden_layers"] == [4] and work["parameter_count"] > 0
    assert report["warning"] == bench._WARNING
    assert {"python", "sys_platform", "machine"} <= set(report["environment"])
    assert len(report["result"]["ms_per_agent_tick_runs"]) == 2
    assert report["result"]["ms_per_agent_tick"] > 0
    assert set(report["memory"]) == {"rss_before_bytes", "rss_after_bytes"}


def test_breakdown_stage_rows_sorted_with_remainder_last(report):
    rows = report["breakdown"]["stages"]
    assert rows[-1]["etapa"] == "outros_nao_instrumentados" and rows[-1]["chamadas_por_passo"] is None
    measured = [row["ms_por_passo"] for row in rows[:-1]]
    assert measured == sorted(measured, reverse=True)
    assert all("/" not in row["etapa"] for row in rows)
    assert report["breakdown"]["instrumentation_overhead_ratio"] > 0


def test_format_report_contains_expected_sections(report):
    text = bench.format_report(report)
    assert text.startswith("Fase: simple | indivíduos: 2")
    assert "→4→" in text and "parâmetros" in text
    assert "Divisão por etapa" in text and "outros_nao_instrumentados" in text
    assert "Dentro de sensores" in text
    assert "Razão instrumentado/sem instrumentação" in text
    assert text.splitlines()[2] == ""


def test_format_report_without_sensor_detail():
    fake = {
        "workload": {"phase": "p", "individuals": 1, "steps_per_individual": 2, "input_size": 3,
                     "hidden_layers": [4, 5], "output_size": 2, "parameter_count": 9, "repeats": 1},
        "environment": {"python": "3", "sys_platform": "x", "machine": "y"},
        "result": {"ms_per_agent_tick": 1.0, "ms_per_agent_tick_runs": [1.0], "agent_ticks_per_second": 1000,
                   "agents_per_60fps_frame_estimate": 16, "episode_resets": 0, "episode_reset_ms_mean": 0.0},
        "breakdown": {"stages": [{"etapa": "fisica", "chamadas_por_passo": 1.0, "ms_por_passo": 0.5, "percentual": 50.0}],
                      "sensor_detail": [], "instrumentation_overhead_ratio": 1.1},
    }
    text = bench.format_report(fake)
    assert "3→4→5→2" in text and "Dentro de sensores" not in text and "chamadas/passo" in text


def test_write_report_noop_without_output_and_writes_utf8(tmp_path):
    bench.write_report({"a": 1}, "")
    assert list(tmp_path.iterdir()) == []
    target = tmp_path / "x" / "y.json"
    bench.write_report({"nome": "ção"}, str(target))
    text = target.read_text(encoding="utf-8")
    assert "ção" in text and text.endswith("\n") and json.loads(text) == {"nome": "ção"}


def test_main_prints_report_and_path(tmp_path, capsys):
    out = tmp_path / "o.json"
    code = bench.main(["--individuals", "1", "--steps", "5", "--repeats", "1", "--hidden", "3", "--output", str(out)])
    assert code == 0
    printed = capsys.readouterr().out
    assert "Fase: simple" in printed and "Relatório JSON:" in printed and str(out.resolve()) in printed
    assert json.loads(out.read_text(encoding="utf-8"))["workload"]["hidden_layers"] == [3]
    bench.main(["--individuals", "1", "--steps", "5", "--repeats", "1"])
    assert "Relatório JSON" not in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["--hidden", "0"], ["--steps", "0"], ["--phase", "nao-existe"]])
def test_main_reports_invalid_arguments_via_parser_error(capsys, argv):
    with pytest.raises(SystemExit) as exc:
        bench.main(argv)
    assert exc.value.code == 2
    assert capsys.readouterr().err
