"""Testes de `neural_link_game.examples.render_spatial_map.main` (CLI do observatório)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import neural_link_game
from neural_link_game.examples import render_spatial_map as rsm

CELLS_SCHEMA = """
CREATE TABLE cell_observations (
    observation_id INTEGER PRIMARY KEY, observation_group_id TEXT NOT NULL, map_id TEXT NOT NULL,
    layer_id TEXT NOT NULL, cell_x INTEGER NOT NULL, cell_y INTEGER NOT NULL,
    attribute_key TEXT NOT NULL, value_json TEXT NOT NULL, individual_id TEXT NOT NULL,
    generation INTEGER NOT NULL, episode_id TEXT NOT NULL, tick INTEGER NOT NULL,
    confidence REAL NOT NULL, experience_delta INTEGER, entry_direction TEXT,
    experience_note TEXT, observed_at REAL NOT NULL)"""

EPISODES_SCHEMA = """
CREATE TABLE individual_episodes (
    episode_id TEXT PRIMARY KEY, individual_id TEXT NOT NULL, generation INTEGER NOT NULL,
    phase_id TEXT NOT NULL, phase_revision TEXT NOT NULL, outcome TEXT NOT NULL,
    score INTEGER NOT NULL, final_tick INTEGER NOT NULL, metrics_json TEXT NOT NULL,
    experience_json TEXT NOT NULL, record_json TEXT NOT NULL, initial_state_json TEXT NOT NULL,
    final_state_json TEXT NOT NULL, recorded_at REAL NOT NULL)"""


def make_heritage(path: Path, maps=("phase:1",)) -> Path:
    con = sqlite3.connect(path)
    con.execute(CELLS_SCHEMA)
    rows, oid = [], 0
    for map_id in maps:
        for ind, gen, ep, x, y, tick in (("000001", 0, "ep1", 0, 2, 0), ("000001", 0, "ep1", 1, 2, 1),
                                          ("000002", 1, "ep2", 1, 2, 0)):
            oid += 1
            rows.append((oid, f"g{oid}", map_id, "default", x, y, "observed", "true",
                         ind, gen, ep, tick, 1.0, None, None, "n", float(oid)))
    con.executemany("INSERT INTO cell_observations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit(); con.close()
    return path


def make_episodes(path: Path, count: int = 1) -> Path:
    con = sqlite3.connect(path)
    con.execute(EPISODES_SCHEMA)
    for i in range(count):
        record = {"kind": "episode_record", "schema_version": 1, "payload": {
            "metadata": {"individual_id": f"agent-{i}", "generation": i}, "events": [],
            "observations": [], "actions": [], "network_traces": [], "outcome": "completed",
            "final_tick": 2, "individual_state": {"initial": {}, "final": {}}}}
        con.execute("INSERT INTO individual_episodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"episode-{i}", f"agent-{i}", i, "phase:1", "1", "completed", 5, 2,
                     "{}", "{}", json.dumps(record), "{}", "{}", float(i)))
    con.commit(); con.close()
    return path


def run_main(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["render_spatial_map", *args])
    code = rsm.main()
    return code, capsys.readouterr().out


def data_of(html: str) -> dict:
    match = re.search(r"const DATA\s*=\s*(\{.*?\});\s*\n", html, re.S)
    assert match, "payload DATA não encontrado"
    return json.loads(match.group(1).replace("<\\/", "</"))


@pytest.fixture
def heritage(tmp_path):
    return make_heritage(tmp_path / "heritage.sqlite3")


def test_report_and_html_written(heritage, tmp_path, monkeypatch, capsys):
    out = tmp_path / "a" / "b" / "mapa.html"
    code, text = run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(out))
    assert code == 0
    assert text.splitlines() == [
        "Mapa: phase:1",
        "Células globais marcadas: 2",
        "Indivíduos com registros: 2",
        "Vidas completas carregadas: 0",
        f"Observatório salvo em: {out.resolve()}",
        "Os bancos SQLite foram abertos em modo somente leitura.",
    ]
    html = out.read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>") and "phase:1" in html


def test_width_height_and_data_embedded(heritage, tmp_path, monkeypatch, capsys):
    out = tmp_path / "m.html"
    run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(out),
             "--width", "50", "--height", "30")
    data = data_of(out.read_text(encoding="utf-8"))
    assert (data["width"], data["height"]) == (50, 30)
    assert data["map_id"] == "phase:1" and data["lives"] == []
    assert sorted(data["individuals"]) == ["000001", "000002"]
    assert len(data["cells"]) == 2


def test_default_size_400_and_default_output(heritage, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _, text = run_main(monkeypatch, capsys, "--database", str(heritage))
    target = tmp_path / "artifacts" / "spatial-map.html"
    assert target.is_file() and f"salvo em: {target.resolve()}" in text
    data = data_of(target.read_text(encoding="utf-8"))
    assert (data["width"], data["height"]) == (400, 400)


def test_episodes_database_adds_lives(heritage, tmp_path, monkeypatch, capsys):
    episodes = make_episodes(tmp_path / "ep.sqlite3", count=3)
    out = tmp_path / "v.html"
    _, text = run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(out),
                       "--episodes-database", str(episodes))
    assert "Vidas completas carregadas: 3" in text
    assert len(data_of(out.read_text(encoding="utf-8"))["lives"]) == 3


def test_map_id_selection_with_several_maps(tmp_path, monkeypatch, capsys):
    db = make_heritage(tmp_path / "h.sqlite3", maps=("phase:1", "phase:2"))
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(db), "--output", str(tmp_path / "x.html"))
    assert "mais de um mapa" in str(info.value) and "phase:2" in str(info.value)
    assert not (tmp_path / "x.html").exists()
    _, text = run_main(monkeypatch, capsys, "--database", str(db), "--map-id", "phase:2",
                       "--output", str(tmp_path / "y.html"))
    assert text.splitlines()[0] == "Mapa: phase:2"
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(db), "--map-id", "nope")
    assert "não encontrado" in str(info.value)


@pytest.mark.parametrize("w,h", [("0", "10"), ("10", "0"), ("-1", "5")])
def test_non_positive_dimensions_are_usage_errors(heritage, tmp_path, monkeypatch, capsys, w, h):
    out = tmp_path / "n.html"
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(out),
                 "--width", w, "--height", h)
    assert info.value.code == 2
    assert "--width e --height devem ser positivos." in capsys.readouterr().err
    assert not out.exists()


def test_missing_databases_are_usage_errors(heritage, tmp_path, monkeypatch, capsys):
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(tmp_path / "x.sqlite3"))
    assert info.value.code == 2 and "Banco não encontrado" in capsys.readouterr().err
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(tmp_path / "o.html"),
                 "--episodes-database", str(tmp_path / "nada.sqlite3"))
    assert info.value.code == 2 and "Banco episódico não encontrado" in capsys.readouterr().err
    assert not (tmp_path / "o.html").exists()


def test_database_argument_is_required(monkeypatch, capsys):
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys)
    assert info.value.code == 2


def test_databases_are_not_modified(heritage, tmp_path, monkeypatch, capsys):
    episodes = make_episodes(tmp_path / "ep.sqlite3")
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (heritage, episodes)]
    run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(tmp_path / "o.html"),
             "--episodes-database", str(episodes))
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in (heritage, episodes)] == before
    assert not list(tmp_path.glob("*-journal")) and not list(tmp_path.glob("*-wal"))


def test_invalid_databases_exit_with_message(tmp_path, monkeypatch, capsys):
    empty = tmp_path / "vazio.sqlite3"
    sqlite3.connect(empty).close()
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(empty))
    assert "sem tabela cell_observations" in str(info.value)
    heritage = make_heritage(tmp_path / "h.sqlite3")
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, capsys, "--database", str(heritage), "--output", str(tmp_path / "o.html"),
                 "--episodes-database", str(empty))
    assert "individual_episodes" in str(info.value)


def test_module_entry_point_subprocess(heritage, tmp_path):
    src = Path(neural_link_game.__file__).resolve().parent.parent
    out = tmp_path / "s.html"
    done = subprocess.run(
        [sys.executable, "-m", "neural_link_game.examples.render_spatial_map",
         "--database", str(heritage), "--output", str(out)],
        capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(src)})
    assert done.returncode == 0 and done.stdout.startswith("Mapa: phase:1")
    assert out.is_file()
