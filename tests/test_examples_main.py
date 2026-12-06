"""Testes de `neural_link_game.examples.__main__` (`export_examples` e `main`)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

import neural_link_game
from neural_link_game.examples import __main__ as ex
from neural_link_game.examples.reference_maps import (
    create_alternative_route_phase,
    create_compound_interaction_phase,
    create_exploration_return_phase,
    create_simple_route_phase,
)
from neural_link_game.persistence.phase_repository import FilePhaseRepository

IDS = sorted(f().phase_id for f in (
    create_simple_route_phase, create_alternative_route_phase,
    create_exploration_return_phase, create_compound_interaction_phase,
))


def run_main(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["neural-link-game-examples", *args])
    code = ex.main()
    return code, capsys.readouterr().out


# ------------------------------------------------------------ export_examples
def test_export_examples_writes_four_phases_in_factory_order(tmp_path):
    written = ex.export_examples(tmp_path)
    assert isinstance(written, tuple) and len(written) == 4
    assert [p.stem for p in written] == [
        "reference-simple-route", "reference-alternative-route",
        "reference-exploration-return", "reference-compound-interaction",
    ]
    assert all(p.is_file() and p.parent == tmp_path / "phases" for p in written)
    assert sorted(FilePhaseRepository(tmp_path).list_phase_ids()) == IDS


def test_export_examples_accepts_str_path(tmp_path):
    assert len(ex.export_examples(str(tmp_path))) == 4


def test_export_examples_is_idempotent_and_does_not_overwrite(tmp_path):
    first = ex.export_examples(tmp_path)
    before = {p: p.read_bytes() for p in first}
    assert ex.export_examples(tmp_path) == ()
    assert {p: p.read_bytes() for p in first} == before


def test_export_examples_writes_only_missing_phases(tmp_path):
    ex.export_examples(tmp_path)
    removed = tmp_path / "phases" / "reference-alternative-route.json"
    removed.unlink()
    kept = tmp_path / "phases" / "reference-simple-route.json"
    kept.write_text("editado pelo usuário", encoding="utf-8")
    written = ex.export_examples(tmp_path)
    assert [p.name for p in written] == ["reference-alternative-route.json"]
    assert kept.read_text(encoding="utf-8") == "editado pelo usuário"


def test_exported_phases_load_back_equal_to_factories(tmp_path):
    ex.export_examples(tmp_path)
    repo = FilePhaseRepository(tmp_path)
    for factory in (create_simple_route_phase, create_compound_interaction_phase):
        phase = factory()
        assert repo.load(phase.phase_id).name == phase.name


# ---------------------------------------------------------------------- main
def test_main_installs_and_prints_paths(tmp_path, monkeypatch, capsys):
    code, out = run_main(monkeypatch, capsys, "--project-dir", str(tmp_path))
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "4 fase(s) demonstrativa(s) adicionada(s)."
    assert len(lines) == 5
    assert sorted(Path(l).stem for l in lines[1:]) == IDS
    assert "já existem" not in out


def test_main_second_run_reports_nothing_new(tmp_path, monkeypatch, capsys):
    run_main(monkeypatch, capsys, "--project-dir", str(tmp_path))
    code, out = run_main(monkeypatch, capsys, "--project-dir", str(tmp_path))
    assert code == 0
    assert out.splitlines() == [
        "0 fase(s) demonstrativa(s) adicionada(s).",
        "As fases de exemplo já existem; nenhum arquivo foi sobrescrito.",
    ]


def test_main_defaults_to_current_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code, _ = run_main(monkeypatch, capsys)
    assert code == 0
    assert len(list((tmp_path / "phases").glob("*.json"))) == 4


def test_main_rejects_unknown_option(monkeypatch, capsys):
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--nope")
    assert info.value.code == 2


def test_main_help_describes_project_dir(monkeypatch, capsys):
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--help")
    assert info.value.code == 0
    out = capsys.readouterr().out
    assert "--project-dir" in out and "fases demonstrativas" in out


def test_module_entry_point_subprocess(tmp_path):
    src = Path(neural_link_game.__file__).resolve().parent.parent
    done = subprocess.run(
        [sys.executable, "-m", "neural_link_game.examples", "--project-dir", str(tmp_path / "p")],
        capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(src)},
    )
    assert done.returncode == 0
    assert done.stdout.splitlines()[0] == "4 fase(s) demonstrativa(s) adicionada(s)."
    assert len(list((tmp_path / "p" / "phases").glob("*.json"))) == 4
