"""lab.storage_benchmark: validação, estrutura do relatório, limpeza de temporários e CLI (cargas mínimas)."""

import json

import pytest

from neural_link_game.lab import storage_benchmark as sb

SMALL = dict(individuals=2, rounds=4, repeat=1, observe_every=1, message_every=2)


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    directory = tmp_path_factory.mktemp("sb")
    result = sb.run_storage_benchmark(directory=directory, **SMALL)
    result["_dir"] = directory
    return result


def test_modes_are_the_three_documented_configurations():
    assert [name for name, _ in sb.MODES] == ["anterior", "persistente_full", "padrao"]
    assert dict(sb.MODES)["padrao"] == {"persistent_connection": True, "synchronous": "NORMAL"}
    assert dict(sb.MODES)["anterior"]["persistent_connection"] is False


def test_report_structure_parameters_and_environment(report):
    assert report["synthetic_workload"] is True
    assert report["parameters"] == {**SMALL, "member_reads": True}
    env = report["environment"]
    assert set(env) == {"python", "implementation", "sys_platform", "machine", "sqlite_library", "directory"}
    assert env["directory"] == str(report["_dir"])
    assert list(report["results"]) == ["anterior", "persistente_full", "padrao"]


def test_each_mode_has_runs_median_and_speedup(report):
    for label, item in report["results"].items():
        assert item["options"] == dict(sb.MODES)[label]
        assert len(item["ms_per_round_runs"]) == 1
        assert item["ms_per_round_median"] > 0
        run = item["median_run"]
        assert run["ms_per_round"] == pytest.approx(1000.0 * run["seconds"] / SMALL["rounds"])
        assert "storage" in run
    assert report["results"]["anterior"]["speedup_vs_anterior"] == 1.0


def test_workload_persists_expected_rows_and_messages(report):
    run = report["results"]["padrao"]["median_run"]
    # observe_every=1: toda rodada, todo indivíduo grava uma observação; cada observação
    # persiste uma linha por atributo (block_id e observed = 2 linhas).
    assert run["rows_persisted"] == 2 * SMALL["individuals"] * SMALL["rounds"]
    # message_every=2: (tick+index) % 2 == 0 -> metade das combinações
    expected = sum(1 for t in range(1, 5) for i in range(2) if (t + i) % 2 == 0)
    assert run["messages_persisted"] == expected


def test_temporary_databases_are_removed(report):
    assert list(report["_dir"].iterdir()) == []


def test_member_reads_flag_and_directory_default(tmp_path):
    result = sb.run_storage_benchmark(directory=tmp_path / "novo", member_reads=False, **SMALL)
    assert result["parameters"]["member_reads"] is False
    assert (tmp_path / "novo").is_dir()


@pytest.mark.parametrize(
    "name", ["individuals", "rounds", "repeat", "observe_every", "message_every"]
)
@pytest.mark.parametrize("bad", [0, -1, True, 1.5])
def test_validates_positive_integers(tmp_path, name, bad):
    kwargs = {**SMALL, name: bad}
    with pytest.raises(ValueError, match=name):
        sb.run_storage_benchmark(directory=tmp_path, **kwargs)


def test_speedup_is_none_when_median_is_zero(monkeypatch, tmp_path):
    monkeypatch.setattr(
        sb, "_run_once",
        lambda *a, **k: {"ms_per_round": 0.0, "seconds": 0.0, "rows_persisted": 0, "messages_persisted": 0, "storage": {}},
    )
    result = sb.run_storage_benchmark(directory=tmp_path, **SMALL)
    assert all(item["speedup_vs_anterior"] is None for item in result["results"].values())


def test_median_run_is_the_middle_by_time(monkeypatch, tmp_path):
    values = iter([5.0, 1.0, 3.0] * 3)
    monkeypatch.setattr(
        sb, "_run_once",
        lambda *a, **k: {"ms_per_round": next(values), "seconds": 0.0, "rows_persisted": 0, "messages_persisted": 0, "storage": {}},
    )
    result = sb.run_storage_benchmark(directory=tmp_path, **{**SMALL, "repeat": 3})
    item = result["results"]["anterior"]
    assert item["ms_per_round_median"] == 3.0
    assert item["median_run"]["ms_per_round"] == 3.0
    assert item["ms_per_round_runs"] == [5.0, 1.0, 3.0]


def test_format_report_lines(report):
    text = sb.format_report(report)
    lines = text.splitlines()
    assert len(lines) == 2 + 3
    assert lines[0].startswith("Python ") and "SQLite" in lines[0]
    assert "2 indivíduos x 4 rodadas" in lines[1] and "mediana de 1 execuções" in lines[1]
    assert all("ms/rodada" in line for line in lines[2:])
    assert lines[2].lstrip().startswith("anterior")


def test_main_prints_and_writes_json(tmp_path, capsys):
    out = tmp_path / "r.json"
    code = sb.main([
        "--individuals", "2", "--rounds", "3", "--repeat", "1", "--observe-every", "1",
        "--message-every", "2", "--no-member-reads", "--directory", str(tmp_path / "w"), "--output", str(out),
    ])
    assert code == 0
    assert "ms/rodada" in capsys.readouterr().out
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["parameters"]["member_reads"] is False and data["parameters"]["rounds"] == 3
