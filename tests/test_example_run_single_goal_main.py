"""Testes de `neural_link_game.examples.run_single_goal.main`."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from math import hypot
from pathlib import Path

import pytest

import neural_link_game
from neural_link_game.examples import run_single_goal as sg


def run_main(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["run_single_goal", *args])
    code = sg.main()
    return code, capsys.readouterr().out


def record(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))["payload"]


@pytest.fixture
def out_file(tmp_path):
    return tmp_path / "sub" / "r.json"


def test_report_layout_and_fixed_text(monkeypatch, capsys, out_file):
    code, out = run_main(monkeypatch, capsys, "--seed", "3", "--max-steps", "30", "--output", str(out_file))
    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 13
    assert lines[0] == "EXPERIMENTO: UM INDIVÍDUO, UMA REGRA"
    assert lines[1] == "Regra: Saia do ponto A e chegue ao ponto B."
    assert lines[2] == "Mundo: 400 x 400 | A: (0, 200) | B: (300, 200)"
    assert lines[3] == "Velocidade máxima: 6 unidades/s (1 unidade/tick em ação máxima)"
    assert lines[4] == "Seed: 3 | Limite: 30 passos"
    assert lines[5] == "Resultado: timeout | Motivo: step_limit"
    assert lines[6] == "Passos executados: 30"
    assert lines[11].startswith("Nota: rede neural inicializada com pesos aleatórios")
    assert lines[12] == f"Registro salvo em: {out_file}"


def test_positions_and_remaining_distance_are_consistent(monkeypatch, capsys, out_file):
    _, out = run_main(monkeypatch, capsys, "--seed", "3", "--max-steps", "30", "--output", str(out_file))
    num = r"\(([-\d.]+), ([-\d.]+)\)"
    start = re.search(r"Posição inicial: " + num, out).groups()
    final = re.search(r"Posição final: " + num, out).groups()
    remaining = float(re.search(r"Distância restante até B: ([\d.]+)", out).group(1))
    assert tuple(map(float, start)) == (0.5, 200.0)
    fx, fy = map(float, final)
    assert remaining == pytest.approx(hypot(300.0 - fx, 200.0 - fy), abs=2e-3)
    trajectory = record(out_file)["trajectory"]
    assert (trajectory[0]["x"], trajectory[0]["y"]) == (0.5, 200.0)
    assert (round(trajectory[-1]["x"], 3), round(trajectory[-1]["y"], 3)) == (fx, fy)
    assert len(trajectory) == 31


def test_score_line_matches_record(monkeypatch, capsys, out_file):
    _, out = run_main(monkeypatch, capsys, "--max-steps", "20", "--output", str(out_file))
    assert re.search(r"^Pontuação final: ", out, re.M)
    assert record(out_file)["outcome"] == "timeout"


def test_record_metadata_reflects_arguments(monkeypatch, capsys, out_file):
    run_main(monkeypatch, capsys, "--seed", "11", "--max-steps", "15", "--output", str(out_file))
    metadata = record(out_file)["metadata"]
    assert metadata["seed"] == 11
    assert metadata["max_steps_per_episode"] == 15
    assert metadata["individual_id"] == "single-agent-a-to-b"
    assert metadata["brain_id"] == "single-agent-brain-seed-11"
    assert metadata["fixed_delta_seconds"] == pytest.approx(1.0 / 60.0)


def test_network_topology_is_two_hidden_layers_16_and_12(monkeypatch, capsys, out_file):
    run_main(monkeypatch, capsys, "--max-steps", "3", "--output", str(out_file))
    trace = record(out_file)["network_traces"][0]["trace"]
    assert [len(layer) for layer in trace["activations"]] == [16, 12, 2]
    assert len(trace["outputs"]) == 2


def test_printed_score_is_the_episode_score(monkeypatch, capsys, out_file):
    from dataclasses import replace

    original = sg.EpisodeRunner.run_brain

    def patched(self, *a, **k):
        return replace(original(self, *a, **k), score=42, final_tick=77, reason="meta")

    monkeypatch.setattr(sg.EpisodeRunner, "run_brain", patched)
    _, out = run_main(monkeypatch, capsys, "--max-steps", "5", "--output", str(out_file))
    assert "Pontuação final: 42" in out
    assert "Passos executados: 77" in out
    assert "Motivo: meta" in out


def test_same_seed_reproducible_except_episode_id(tmp_path, monkeypatch, capsys):
    docs = []
    for name, seed in (("a", 4), ("b", 4), ("c", 5)):
        target = tmp_path / f"{name}.json"
        run_main(monkeypatch, capsys, "--seed", str(seed), "--max-steps", "60", "--output", str(target))
        doc = record(target)
        assert doc["metadata"].pop("episode_id")
        for event in doc.get("events", []):
            event.pop("episode_id", None)
            event.pop("decision_id", None)
            event.pop("action_id", None)
        for action in doc.get("actions", []):
            action.pop("decision_id", None)
            action.pop("action_id", None)
            action.pop("source", None)
        for trace in doc.get("network_traces", []):
            trace.pop("decision_id", None)
        docs.append(doc)
    assert docs[0] == docs[1]
    assert docs[0]["trajectory"] != docs[2]["trajectory"]  # a rede depende da semente


def test_defaults_seed_7_and_artifacts_output(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _, out = run_main(monkeypatch, capsys, "--max-steps", "5")
    assert "Seed: 7 | Limite: 5 passos" in out
    assert out.splitlines()[-1] == f"Registro salvo em: {Path('artifacts/single-goal-a-to-b.json')}"
    assert record(tmp_path / "artifacts" / "single-goal-a-to-b.json")["metadata"]["seed"] == 7


def test_default_max_steps_is_10000(monkeypatch, capsys, out_file):
    _, out = run_main(monkeypatch, capsys, "--output", str(out_file))
    assert "Limite: 10000 passos" in out
    assert record(out_file)["metadata"]["max_steps_per_episode"] == 10_000


def test_invalid_arguments_exit_two(monkeypatch, capsys):
    for args in (["--seed", "x"], ["--max-steps", "1.5"], ["--nope"]):
        with pytest.raises(SystemExit) as info:
            run_main(monkeypatch, capsys, *args)
        assert info.value.code == 2


def test_non_positive_max_steps_rejected_before_any_file(tmp_path, monkeypatch, capsys):
    target = tmp_path / "n" / "r.json"
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--max-steps", "0", "--output", str(target))
    assert info.value.code == 2
    assert "--max-steps deve ser um inteiro positivo." in capsys.readouterr().err
    assert not target.exists() and not target.parent.exists()


def test_module_entry_point_subprocess(tmp_path):
    src = Path(neural_link_game.__file__).resolve().parent.parent
    done = subprocess.run(
        [sys.executable, "-m", "neural_link_game.examples.run_single_goal",
         "--max-steps", "3", "--output", str(tmp_path / "o.json")],
        capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(src)})
    assert done.returncode == 0
    assert done.stdout.startswith("EXPERIMENTO: UM INDIVÍDUO, UMA REGRA")
    assert (tmp_path / "o.json").is_file()
