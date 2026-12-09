"""Testes de `neural_link_game.examples.run_reference.main`."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import neural_link_game
from neural_link_game.examples import run_reference as rr


def run_main(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["run_reference", *args])
    code = rr.main()
    return code, capsys.readouterr().out


def fields(out):
    return dict(line.split(": ", 1) for line in out.splitlines() if ": " in line)


def test_default_map_is_simple_and_report_has_five_lines(monkeypatch, capsys):
    code, out = run_main(monkeypatch, capsys, "--max-steps", "20")
    assert code == 0
    lines = out.splitlines()
    assert [l.split(":")[0] for l in lines] == [
        "Fase", "Resultado", "Passos", "Motivo", "Posições registradas"]
    f = fields(out)
    assert f["Fase"] == "reference-simple-route"
    assert f["Resultado"] == "timeout" and f["Motivo"] == "step_limit"
    assert f["Passos"] == "20" and f["Posições registradas"] == "21"


def test_alternative_map_selected(monkeypatch, capsys):
    _, out = run_main(monkeypatch, capsys, "--map", "alternative", "--max-steps", "10")
    assert fields(out)["Fase"] == "reference-alternative-route"


@pytest.mark.parametrize("steps", [1, 7])
def test_max_steps_limits_episode(monkeypatch, capsys, steps):
    _, out = run_main(monkeypatch, capsys, "--max-steps", str(steps))
    assert fields(out)["Passos"] == str(steps)


def test_same_seed_is_reproducible_and_seed_changes_record(tmp_path, monkeypatch, capsys):
    paths = {}
    for name, seed in (("a", 5), ("b", 5), ("c", 6)):
        paths[name] = tmp_path / f"{name}.json"
        run_main(monkeypatch, capsys, "--seed", str(seed), "--max-steps", "60", "--output", str(paths[name]))
    def load(name):
        document = json.loads(paths[name].read_text(encoding="utf-8"))
        # episode_id é um identificador único por execução; o resto deve ser determinístico.
        assert document["payload"]["metadata"].pop("episode_id")
        for event in document["payload"].get("events", []):
            event.pop("episode_id", None)
            event.pop("decision_id", None)
            event.pop("action_id", None)
        for action in document["payload"].get("actions", []):
            action.pop("decision_id", None)
            action.pop("action_id", None)
            action.pop("source", None)
        for trace in document["payload"].get("network_traces", []):
            trace.pop("decision_id", None)
        return document

    assert load("a") == load("b")
    assert load("a") != load("c")


def test_episode_id_is_unique_per_run(tmp_path, monkeypatch, capsys):
    ids = set()
    for i in range(2):
        target = tmp_path / f"{i}.json"
        run_main(monkeypatch, capsys, "--max-steps", "3", "--output", str(target))
        ids.add(json.loads(target.read_text(encoding="utf-8"))["payload"]["metadata"]["episode_id"])
    assert len(ids) == 2


def _record(tmp_path, monkeypatch, capsys, seed):
    target = tmp_path / f"seed{seed}.json"
    run_main(monkeypatch, capsys, "--seed", str(seed), "--max-steps", "60", "--output", str(target))
    return json.loads(target.read_text(encoding="utf-8"))["payload"]


def test_seed_is_recorded_in_config_and_drives_the_controller(tmp_path, monkeypatch, capsys):
    a = _record(tmp_path, monkeypatch, capsys, 5)
    b = _record(tmp_path, monkeypatch, capsys, 6)
    assert (a["metadata"]["seed"], b["metadata"]["seed"]) == (5, 6)
    # a trajetória só depende da semente do controlador aleatório
    assert a["trajectory"] != b["trajectory"]
    assert a["actions"] != b["actions"]
    assert a["trajectory"] == _record(tmp_path, monkeypatch, capsys, 5)["trajectory"]


def test_default_seed_is_zero_and_default_max_steps_is_10000(monkeypatch, capsys, tmp_path):
    target = tmp_path / "d.json"
    _, out = run_main(monkeypatch, capsys, "--output", str(target))
    assert fields(out)["Passos"] == "10000"
    metadata = json.loads(target.read_text(encoding="utf-8"))["payload"]["metadata"]
    assert metadata["seed"] == 0 and metadata["max_steps_per_episode"] == 10_000


def test_output_creates_parent_dirs_and_writes_json(tmp_path, monkeypatch, capsys):
    target = tmp_path / "x" / "y" / "registro.json"
    code, out = run_main(monkeypatch, capsys, "--max-steps", "5", "--output", str(target))
    assert code == 0
    assert out.splitlines()[-1] == f"Registro: {target}"
    document = json.loads(target.read_text(encoding="utf-8"))
    assert set(document) == {"kind", "payload", "schema_version"}


def test_without_output_nothing_is_written(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _, out = run_main(monkeypatch, capsys, "--max-steps", "5")
    assert "Registro" not in out
    assert list(tmp_path.iterdir()) == []


def test_invalid_arguments_exit_two(monkeypatch, capsys):
    for args in (["--map", "x"], ["--seed", "a"], ["--max-steps", "1.5"], ["--nope"]):
        with pytest.raises(SystemExit) as info:
            run_main(monkeypatch, capsys, *args)
        assert info.value.code == 2


def test_non_positive_max_steps_is_rejected(monkeypatch, capsys):
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--max-steps", "0")
    assert info.value.code == 2
    assert "--max-steps deve ser um inteiro positivo." in capsys.readouterr().err


def test_module_entry_point_subprocess(tmp_path):
    src = Path(neural_link_game.__file__).resolve().parent.parent
    done = subprocess.run(
        [sys.executable, "-m", "neural_link_game.examples.run_reference", "--max-steps", "3"],
        capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(src)})
    assert done.returncode == 0 and done.stdout.startswith("Fase: reference-simple-route")
