"""Testes de `main` (persistence/migrations.py) e de `migrate_file` visto pela linha de comando."""
from __future__ import annotations

import json
import runpy
import sys

import pytest

from neural_link_game.persistence import migrations
from neural_link_game.persistence.migrations import DocumentMigrationError

CHECKPOINT_V1 = {
    "kind": "generation_checkpoint", "schema_version": 1,
    "checkpoint_id": "generation-0001", "population_id": "pop-1",
    "generation": 1, "phase_id": "phase-a", "phase_revision": 1,
    "simulation_config": {}, "metadata": {"seed": 1}, "members": [],
}
SNAPSHOT_V1 = {
    "kind": "individual_snapshot", "schema_version": 1, "entity_id": "agent-é",
    "body": {"visual_radius": 1, "visual_color": "blue", "collider_radius": 1},
}


def write(path, document):
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return path


def run_main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["migrations", *map(str, args)])
    return migrations.main()


# --------------------------------------------------------------------------- sucesso
def test_main_migrates_the_file_and_prints_the_resolved_destination(tmp_path, monkeypatch, capsys):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    destination = tmp_path / "new.json"
    assert run_main(monkeypatch, source, destination) is None
    assert capsys.readouterr().out == f"{destination.resolve()}\n"
    migrated = json.loads(destination.read_text(encoding="utf-8"))
    assert migrated["schema_version"] == 2 and migrated["body"]["type"] == "circle"


def test_main_never_changes_the_source_and_leaves_no_temporary_file(tmp_path, monkeypatch):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    before = source.read_bytes()
    run_main(monkeypatch, source, tmp_path / "new.json")
    assert source.read_bytes() == before
    assert sorted(item.name for item in tmp_path.iterdir()) == ["new.json", "old.json"]


def test_main_writes_sorted_indented_utf8_json_with_a_final_newline(tmp_path, monkeypatch):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    destination = tmp_path / "new.json"
    run_main(monkeypatch, source, destination)
    text = destination.read_text(encoding="utf-8")
    assert text.endswith("}\n") and "agent-é" in text and '\n  "body": {' in text
    keys = [line.split('"')[1] for line in text.splitlines() if line.startswith('  "')]
    assert keys == sorted(keys)


def test_main_creates_missing_destination_directories(tmp_path, monkeypatch):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    destination = tmp_path / "a" / "b" / "new.json"
    run_main(monkeypatch, source, destination)
    assert destination.is_file()


def test_main_accepts_relative_paths(tmp_path, monkeypatch, capsys):
    write(tmp_path / "old.json", SNAPSHOT_V1)
    monkeypatch.chdir(tmp_path)
    run_main(monkeypatch, "old.json", "new.json")
    assert capsys.readouterr().out.strip() == str((tmp_path / "new.json").resolve())
    assert (tmp_path / "new.json").is_file()


def test_main_adds_an_integrity_digest_to_checkpoints(tmp_path, monkeypatch):
    source = write(tmp_path / "old.json", CHECKPOINT_V1)
    destination = tmp_path / "new.json"
    run_main(monkeypatch, source, destination)
    migrated = json.loads(destination.read_text(encoding="utf-8"))
    digest = migrated.pop("payload_sha256")
    assert migrated["schema_version"] == 2 and len(digest) == 64
    assert migrations._canonical_digest(migrated) == digest


def test_main_copies_current_version_documents_unchanged_in_content(tmp_path, monkeypatch):
    document = {"kind": "individual_snapshot", "schema_version": 2, "entity_id": "x", "body": {}}
    source = write(tmp_path / "old.json", document)
    destination = tmp_path / "new.json"
    run_main(monkeypatch, source, destination)
    assert json.loads(destination.read_text(encoding="utf-8")) == document


# ---------------------------------------------------------------------------- uso e erros
@pytest.mark.parametrize("args", [(), ("only-source.json",), ("a", "b", "c")])
def test_main_rejects_a_wrong_number_of_arguments(monkeypatch, capsys, args):
    with pytest.raises(SystemExit) as info:
        run_main(monkeypatch, *args)
    assert info.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_main_refuses_an_existing_destination_and_keeps_it(tmp_path, monkeypatch):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    destination = tmp_path / "new.json"
    destination.write_text("original", encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_main(monkeypatch, source, destination)
    assert destination.read_text(encoding="utf-8") == "original"


def test_main_fails_for_a_missing_source_without_creating_the_destination(tmp_path, monkeypatch):
    destination = tmp_path / "new.json"
    with pytest.raises(FileNotFoundError):
        run_main(monkeypatch, tmp_path / "absent.json", destination)
    assert not destination.exists()


def test_main_refuses_the_same_file_as_source_and_destination(tmp_path, monkeypatch):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    before = source.read_bytes()
    with pytest.raises(DocumentMigrationError, match="diferentes"):
        run_main(monkeypatch, source, source)
    assert source.read_bytes() == before


def test_main_reports_invalid_json_as_a_migration_error(tmp_path, monkeypatch, capsys):
    source = tmp_path / "old.json"
    source.write_text("{not-json", encoding="utf-8")
    destination = tmp_path / "new.json"
    with pytest.raises(DocumentMigrationError, match="Falha ao migrar"):
        run_main(monkeypatch, source, destination)
    assert not destination.exists() and capsys.readouterr().out == ""


@pytest.mark.parametrize("document", [
    {"kind": "future", "schema_version": 99},
    [1, 2],
    {"kind": "generation_checkpoint", "schema_version": 1},
    {"kind": "individual_snapshot", "schema_version": 1, "body": "texto"},
])
def test_main_does_not_guess_unsupported_or_incomplete_documents(tmp_path, monkeypatch, document):
    source = write(tmp_path / "old.json", document)
    destination = tmp_path / "new.json"
    with pytest.raises(DocumentMigrationError):
        run_main(monkeypatch, source, destination)
    assert not destination.exists()


@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_module_runs_as_a_script(tmp_path, monkeypatch, capsys):
    source = write(tmp_path / "old.json", SNAPSHOT_V1)
    destination = tmp_path / "new.json"
    monkeypatch.setattr(sys, "argv", ["migrations", str(source), str(destination)])
    runpy.run_module("neural_link_game.persistence.migrations", run_name="__main__")
    assert capsys.readouterr().out == f"{destination.resolve()}\n"
    assert destination.is_file()
