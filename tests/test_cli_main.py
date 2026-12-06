"""Testes da interface de linha de comando (`neural_link_game.__main__`).

Cobrem `_build_parser` (padrões, obrigatórios, opções repetidas, erros de uso) e
`main` (cada subcomando, códigos de saída, saída impressa e efeitos em disco).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import neural_link_game
from neural_link_game import __main__ as cli
from neural_link_game.core.errors import PersistenceError


# --------------------------------------------------------------------- helpers
def run(argv, capsys):
    """Executa `main` e devolve (código, stdout)."""
    code = cli.main(list(argv))
    return code, capsys.readouterr().out


def run_err(argv, capsys):
    """Executa `main` e devolve (código, stdout, stderr) — para erros esperados (código 2)."""
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def init_project(tmp_path: Path, name: str = "proj", examples: bool = True) -> Path:
    root = tmp_path / name
    args = ["init", "--project-dir", str(root)]
    if examples:
        args.append("--examples")
    assert cli.main(args) == 0
    return root


def write_checkpoint_v1(root: Path, name: str = "generation-0001") -> str:
    relative = f"checkpoints/{name}.json"
    (root / "checkpoints").mkdir(parents=True, exist_ok=True)
    (root / relative).write_text(json.dumps({
        "kind": "generation_checkpoint", "schema_version": 1,
        "checkpoint_id": name, "population_id": "pop-1", "generation": 1,
        "phase_id": "phase-a", "phase_revision": 1,
        "simulation_config": {}, "metadata": {"seed": 1}, "members": [],
    }), encoding="utf-8")
    return relative


# --------------------------------------------------------------- _build_parser
@pytest.fixture
def parser():
    return cli._build_parser()


def test_parser_program_name_and_no_command_is_none(parser):
    assert parser.prog == "neural-link-game"
    assert parser.parse_args([]).command is None


def test_parser_version_flag_prints_program_and_version(parser, capsys):
    with pytest.raises(SystemExit) as info:
        parser.parse_args(["--version"])
    assert info.value.code == 0
    assert capsys.readouterr().out.strip() == f"neural-link-game {neural_link_game.__version__}"


def test_parser_lists_every_subcommand(parser):
    action = next(a for a in parser._actions if getattr(a, "choices", None) and a.dest == "command")
    assert set(action.choices) == {
        "init", "update-check", "migrate", "restore-backup", "backup", "examples",
        "validate-phase", "gallery", "binary-manifest", "verify-binaries", "bundle",
    }


@pytest.mark.parametrize("command", ["init", "update-check", "examples", "gallery", "verify-binaries"])
def test_project_dir_defaults_to_current_directory(command, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # o padrão é lido quando o parser é montado
    args = cli._build_parser().parse_args([command])
    assert args.project_dir == Path.cwd()
    assert isinstance(args.project_dir, Path)


def test_parser_init_flags(parser):
    args = parser.parse_args(["init"])
    assert args.examples is False
    args = parser.parse_args(["init", "--examples", "--project-dir", "x"])
    assert args.examples is True and args.project_dir == Path("x")


def test_parser_gallery_include_invalid_flag(parser):
    assert parser.parse_args(["gallery"]).include_invalid is False
    assert parser.parse_args(["gallery", "--include-invalid"]).include_invalid is True


def test_parser_migrate_requires_file_and_repeats(parser, capsys):
    with pytest.raises(SystemExit) as info:
        parser.parse_args(["migrate"])
    assert info.value.code == 2
    assert "--file" in capsys.readouterr().err
    args = parser.parse_args(["migrate", "--file", "a.json", "--file", "b.json", "--backup", "bk"])
    assert args.files == ["a.json", "b.json"]
    assert args.backup == Path("bk")
    assert parser.parse_args(["migrate", "--file", "a.json"]).backup is None


def test_parser_restore_backup_requires_source_and_destination(parser):
    for argv in (["restore-backup"], ["restore-backup", "--source", "s"], ["restore-backup", "--destination", "d"]):
        with pytest.raises(SystemExit) as info:
            parser.parse_args(argv)
        assert info.value.code == 2
    args = parser.parse_args(["restore-backup", "--source", "s", "--destination", "d"])
    assert (args.source, args.destination) == (Path("s"), Path("d"))


def test_parser_backup_requires_a_subcommand(parser, capsys):
    with pytest.raises(SystemExit) as info:
        parser.parse_args(["backup"])
    assert info.value.code == 2
    assert "backup_command" in capsys.readouterr().err


def test_parser_backup_subcommands_and_required_arguments(parser):
    assert parser.parse_args(["backup", "create", "--output", "o"]).backup_command == "create"
    assert parser.parse_args(["backup", "verify", "--source", "s"]).backup_command == "verify"
    restore = parser.parse_args(["backup", "restore", "--project-dir", "p", "--source", "s"])
    assert restore.backup_command == "restore" and restore.project_dir == Path("p")
    for argv in (["backup", "create"], ["backup", "verify"], ["backup", "restore", "--source", "s"],
                 ["backup", "restore", "--project-dir", "p"]):
        with pytest.raises(SystemExit):
            parser.parse_args(argv)


def test_parser_validate_phase_takes_a_path_positional(parser):
    assert parser.parse_args(["validate-phase", "f.json"]).file == Path("f.json")
    with pytest.raises(SystemExit):
        parser.parse_args(["validate-phase"])


def test_parser_binary_manifest_defaults_and_required_file(parser):
    args = parser.parse_args(["binary-manifest", "--file", "a", "--file", "b"])
    assert args.files == ["a", "b"]
    assert args.output == Path(".neural_link_game/binary-manifest.json")
    with pytest.raises(SystemExit):
        parser.parse_args(["binary-manifest"])


def test_parser_verify_binaries_default_manifest(parser):
    assert parser.parse_args(["verify-binaries"]).manifest == Path(".neural_link_game/binary-manifest.json")


def test_parser_bundle_export_options(parser):
    args = parser.parse_args(["bundle", "export", "--output", "o"])
    assert args.bundle_command == "export"
    assert args.phase_ids is None and args.experiment_ids is None
    assert args.no_project_data is False and args.external_files == []
    args = parser.parse_args([
        "bundle", "export", "--output", "o", "--phase", "p1", "--phase", "p2",
        "--experiment", "e1", "--no-project-data",
        "--external-file", "n=c.txt", "--external-file", "m=d.txt",
    ])
    assert args.phase_ids == ["p1", "p2"] and args.experiment_ids == ["e1"]
    assert args.no_project_data is True and args.external_files == ["n=c.txt", "m=d.txt"]
    with pytest.raises(SystemExit):
        parser.parse_args(["bundle", "export"])


def test_parser_bundle_requires_subcommand_and_known_names(parser):
    for argv in (["bundle"], ["bundle", "unknown"], ["bundle", "import"], ["bundle", "verify"]):
        with pytest.raises(SystemExit) as info:
            parser.parse_args(argv)
        assert info.value.code == 2


def test_parser_rejects_unknown_command_and_option(parser):
    for argv in (["bogus"], ["init", "--nope"]):
        with pytest.raises(SystemExit) as info:
            parser.parse_args(argv)
        assert info.value.code == 2


# ------------------------------------------------------------------------ main
def test_main_without_command_prints_banner_and_help(capsys):
    code, out = run([], capsys)
    assert code == 0
    assert out.splitlines()[0] == f"NeuralLinkGame {neural_link_game.__version__}"
    assert "usage: neural-link-game" in out
    assert "validate-phase" in out


def test_main_without_argv_reads_sys_argv(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["nlg"])
    assert cli.main() == 0
    assert "NeuralLinkGame" in capsys.readouterr().out


def test_main_version_exits_zero(capsys):
    with pytest.raises(SystemExit) as info:
        cli.main(["--version"])
    assert info.value.code == 0
    assert neural_link_game.__version__ in capsys.readouterr().out


def test_main_unknown_command_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as info:
        cli.main(["bogus"])
    assert info.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_main_unhandled_command_falls_through_to_parser_error(monkeypatch, capsys):
    def with_ghost():
        import argparse
        parser = argparse.ArgumentParser(prog="x")
        parser.add_subparsers(dest="command").add_parser("ghost")
        return parser

    monkeypatch.setattr(cli, "_build_parser", with_ghost)
    with pytest.raises(SystemExit) as info:
        cli.main(["ghost"])
    assert info.value.code == 2
    assert "Comando não reconhecido: ghost" in capsys.readouterr().err


# ------------------------------------------------------------------------ init
def test_init_creates_structure_and_reports(tmp_path, capsys):
    root = tmp_path / "novo"
    code, out = run(["init", "--project-dir", str(root)], capsys)
    assert code == 0
    assert f"Projeto inicializado: {root.resolve()}" in out
    assert "Pastas criadas: 7" in out
    assert "Metadados criados." in out
    assert "Fases demonstrativas adicionadas: 0" in out
    for name in ("checkpoints", "experiments", "knowledge", "phases", "prefabs", "templates"):
        assert (root / name).is_dir()
    assert (root / ".neural_link_game" / "project.json").is_file()
    assert list((root / "phases").iterdir()) == []


def test_init_with_examples_adds_four_phases(tmp_path, capsys):
    root = tmp_path / "ex"
    code, out = run(["init", "--project-dir", str(root), "--examples"], capsys)
    assert code == 0
    assert "Fases demonstrativas adicionadas: 4" in out
    assert len(list((root / "phases").glob("*.json"))) == 4


def test_init_is_idempotent_and_preserves_metadata(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    metadata = (root / ".neural_link_game" / "project.json").read_bytes()
    code, out = run(["init", "--project-dir", str(root), "--examples"], capsys)
    assert code == 0
    assert "Pastas criadas: 0" in out
    assert "Metadados existentes preservados." in out
    assert "Fases demonstrativas adicionadas: 0" in out
    assert (root / ".neural_link_game" / "project.json").read_bytes() == metadata


def test_init_defaults_to_current_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code, out = run(["init"], capsys)
    assert code == 0
    assert (tmp_path / "phases").is_dir()
    assert str(tmp_path.resolve()) in out


# -------------------------------------------------------------------- examples
def test_examples_installs_then_reports_nothing_new(tmp_path, capsys):
    root = tmp_path / "e"
    code, out = run(["examples", "--project-dir", str(root)], capsys)
    assert code == 0
    assert f"4 fase(s) demonstrativa(s) adicionada(s) em {root}." in out
    lines = out.splitlines()
    assert len(lines) == 5 and all(line.endswith(".json") for line in lines[1:])
    assert "já existem" not in out
    contents = {p.name: p.read_bytes() for p in (root / "phases").glob("*.json")}
    code, out = run(["examples", "--project-dir", str(root)], capsys)
    assert code == 0
    assert "0 fase(s) demonstrativa(s)" in out
    assert "As fases de exemplo já existem; nenhum arquivo foi sobrescrito." in out
    assert {p.name: p.read_bytes() for p in (root / "phases").glob("*.json")} == contents


# --------------------------------------------------------------- validate-phase
def test_validate_phase_valid_document(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out = run(["validate-phase", str(root / "phases" / "reference-simple-route.json")], capsys)
    assert code == 0
    report = json.loads(out)
    assert report == {
        "phase_id": "reference-simple-route", "name": "Percurso de referência",
        "valid": True, "issues": [],
    }


def test_validate_phase_reports_issues_with_exit_code_two(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    document = json.loads((root / "phases" / "reference-simple-route.json").read_text(encoding="utf-8"))
    payload = document["payload"]
    payload["entities"] = [e for e in payload["entities"] if e["entity_type"] != "goal"]
    bad = tmp_path / "sem-meta.json"
    bad.write_text(json.dumps(document), encoding="utf-8")
    code, out = run(["validate-phase", str(bad)], capsys)
    assert code == 2
    report = json.loads(out)
    assert report["phase_id"] == "reference-simple-route"
    assert report["valid"] is False
    assert {"severity": "error", "code": "objective.target"} .items() <= next(
        i for i in report["issues"] if i["code"] == "objective.target").items()
    for issue in report["issues"]:
        assert set(issue) == {"severity", "code", "message", "entity_id"}


def test_validate_phase_issue_carries_the_entity_id(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    source = root / "phases" / "reference-compound-interaction.json"
    document = json.loads(source.read_text(encoding="utf-8"))
    payload = document["payload"]
    doors = [e["entity_id"] for e in payload["entities"] if e["entity_type"] == "door"]
    assert doors, "a fase de referência deveria ter uma porta"
    payload["entities"] = [e for e in payload["entities"] if e["entity_type"] != "key"]
    bad = tmp_path / "sem-chave.json"
    bad.write_text(json.dumps(document), encoding="utf-8")
    code, out = run(["validate-phase", str(bad)], capsys)
    assert code == 2
    issues = [i for i in json.loads(out)["issues"] if i["code"] == "reference.door_key"]
    assert issues and {i["entity_id"] for i in issues} == set(doors)
    assert {i["severity"] for i in issues} == {"error"}


def test_validate_phase_warnings_alone_keep_exit_zero(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    document = json.loads((root / "phases" / "reference-simple-route.json").read_text(encoding="utf-8"))
    payload = document["payload"]
    payload["entities"] = [e for e in payload["entities"] if e["entity_type"] != "start"]
    warn = tmp_path / "sem-inicio.json"
    warn.write_text(json.dumps(document), encoding="utf-8")
    code, out = run(["validate-phase", str(warn)], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["valid"] is True
    assert [(i["severity"], i["code"]) for i in report["issues"]] == [("warning", "phase.no_start")]


def test_validate_phase_wrong_document_kind_is_expected_error_code_2(tmp_path, capsys):
    bad = tmp_path / "other.json"
    bad.write_text(json.dumps({"x": 1}), encoding="utf-8")
    code, out, err = run_err(["validate-phase", str(bad)], capsys)
    assert code == 2 and out == "" and err.startswith("Erro: ")
    assert "Traceback" not in err


def test_validate_phase_missing_file_is_expected_error_code_2(tmp_path, capsys):
    missing = tmp_path / "ausente.json"
    code, out, err = run_err(["validate-phase", str(missing)], capsys)
    assert code == 2 and out == ""
    assert err == f"Erro: arquivo ou pasta não encontrado: {missing}\n"


# ---------------------------------------------------------------------- gallery
def test_gallery_lists_valid_phases_in_order(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out = run(["gallery", "--project-dir", str(root)], capsys)
    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 4 and all(line.startswith("[OK] ") for line in lines)
    ids = [line.split(" | ")[0][5:] for line in lines]
    assert ids == sorted(ids)
    assert "reference-simple-route | Percurso de referência | " in out
    assert str(root.resolve() / "phases" / "reference-simple-route.json") in out


def test_gallery_empty_project_succeeds_silently(tmp_path, capsys):
    root = init_project(tmp_path, examples=False)
    capsys.readouterr()
    code, out = run(["gallery", "--project-dir", str(root)], capsys)
    assert (code, out) == (0, "")


def test_gallery_invalid_phase_hidden_by_default_shown_with_flag(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    (root / "phases" / "broken.json").write_text("{ not json", encoding="utf-8")
    code, out = run(["gallery", "--project-dir", str(root)], capsys)
    assert code == 0 and "INVALID" not in out
    code, out = run(["gallery", "--project-dir", str(root), "--include-invalid"], capsys)
    assert code == 2
    assert "[INVALID] broken.json" in out
    assert "  erro: " in out
    assert out.count("[OK]") == 4


# ----------------------------------------------------------------- update-check
def test_update_check_clean_project(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out = run(["update-check", "--project-dir", str(root)], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["can_migrate"] is True
    assert report["migration_candidates"] == [] and report["issues"] == []
    assert report["automatic_application_update"] is False
    assert report["application_version"] == neural_link_game.__version__
    assert Path(report["project_root"]) == root.resolve()


def test_update_check_lists_candidates_without_modifying_data(tmp_path, capsys):
    root = init_project(tmp_path)
    relative = write_checkpoint_v1(root)
    capsys.readouterr()
    before = (root / relative).read_bytes()
    code, out = run(["update-check", "--project-dir", str(root)], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["migration_candidates"] == [{
        "path": relative, "kind": "generation_checkpoint", "source_schema": 1, "target_schema": 2,
    }]
    assert (root / relative).read_bytes() == before
    assert not (root / ".neural_link_game" / "migrations").exists()


def test_update_check_blocking_issue_returns_two(tmp_path, capsys):
    root = init_project(tmp_path)
    (root / "checkpoints" / "future.json").write_text(json.dumps({
        "kind": "generation_checkpoint", "schema_version": 9,
    }), encoding="utf-8")
    capsys.readouterr()
    code, out = run(["update-check", "--project-dir", str(root)], capsys)
    assert code == 2
    report = json.loads(out)
    assert report["can_migrate"] is False
    assert any(issue["code"] == "migration.unsupported" for issue in report["issues"])


# ---------------------------------------------------------------------- migrate
def test_migrate_writes_new_version_and_preserves_original(tmp_path, capsys):
    root = init_project(tmp_path)
    relative = write_checkpoint_v1(root)
    original = (root / relative).read_bytes()
    capsys.readouterr()
    backup = tmp_path / "pre.nlgbak"
    code, out = run(
        ["migrate", "--project-dir", str(root), "--file", relative, "--backup", str(backup)], capsys
    )
    assert code == 0
    destination = root.resolve() / ".neural_link_game" / "migrations" / f"{relative}.v2.json"
    assert out.splitlines() == [str(destination)]
    assert json.loads(destination.read_text(encoding="utf-8"))["schema_version"] == 2
    assert (root / relative).read_bytes() == original
    assert backup.exists()


def test_migrate_second_run_no_longer_eligible(tmp_path, capsys):
    root = init_project(tmp_path)
    relative = write_checkpoint_v1(root)
    assert cli.main(["migrate", "--project-dir", str(root), "--file", relative,
                     "--backup", str(tmp_path / "b1")]) == 0
    capsys.readouterr()
    code, out, err = run_err(["migrate", "--project-dir", str(root), "--file", relative,
                              "--backup", str(tmp_path / "b2")], capsys)
    assert code == 2 and out == "" and "não elegíveis" in err


def test_migrate_rejects_ineligible_and_duplicate_files(tmp_path, capsys):
    root = init_project(tmp_path)
    relative = write_checkpoint_v1(root)
    capsys.readouterr()
    code, out, err = run_err(
        ["migrate", "--project-dir", str(root), "--file", "phases/reference-simple-route.json"], capsys)
    assert code == 2 and "não elegíveis" in err
    code, out, err = run_err(
        ["migrate", "--project-dir", str(root), "--file", relative, "--file", relative], capsys)
    assert code == 2 and "duplicados" in err
    assert not (root / ".neural_link_game" / "migrations").exists()


# ---------------------------------------------------------------- binary files
def test_binary_manifest_then_verify_ok_and_tamper(tmp_path, capsys):
    root = init_project(tmp_path, examples=False)
    (root / "model.bin").write_bytes(b"pesos")
    capsys.readouterr()
    code, out = run(["binary-manifest", "--project-dir", str(root), "--file", "model.bin"], capsys)
    assert code == 0
    manifest = root.resolve() / ".neural_link_game" / "binary-manifest.json"
    assert out.strip() == f"Manifesto binário criado: {manifest}"
    assert manifest.is_file()

    code, out = run(["verify-binaries", "--project-dir", str(root)], capsys)
    assert code == 0
    assert json.loads(out) == {"checked_files": 1, "valid": True, "issues": []}

    (root / "model.bin").write_bytes(b"PESOS")  # mesmo tamanho: só o hash difere
    code, out = run(["verify-binaries", "--project-dir", str(root)], capsys)
    assert code == 2
    report = json.loads(out)
    assert report["valid"] is False
    assert report["issues"] == [
        {"path": "model.bin", "code": "binary.integrity", "message": "SHA-256 divergente."}
    ]


def test_binary_manifest_multiple_files_and_custom_output(tmp_path, capsys):
    root = init_project(tmp_path, examples=False)
    (root / "a.bin").write_bytes(b"a")
    (root / "b.bin").write_bytes(b"b")
    capsys.readouterr()
    code, out = run(["binary-manifest", "--project-dir", str(root), "--file", "a.bin", "--file", "b.bin",
                     "--output", "custom.json"], capsys)
    assert code == 0 and "custom.json" in out
    code, out = run(["verify-binaries", "--project-dir", str(root), "--manifest", "custom.json"], capsys)
    assert code == 0 and json.loads(out)["checked_files"] == 2


def test_verify_binaries_detects_missing_file(tmp_path, capsys):
    root = init_project(tmp_path, examples=False)
    (root / "gone.bin").write_bytes(b"x")
    assert cli.main(["binary-manifest", "--project-dir", str(root), "--file", "gone.bin"]) == 0
    (root / "gone.bin").unlink()
    capsys.readouterr()
    code, out = run(["verify-binaries", "--project-dir", str(root)], capsys)
    assert code == 2
    report = json.loads(out)
    assert report["valid"] is False and report["issues"][0]["path"] == "gone.bin"


# ----------------------------------------------------------------------- backup
def test_backup_create_verify_restore_roundtrip(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    archive = tmp_path / "backup1"
    code, out = run(["backup", "create", "--project-dir", str(root), "--output", str(archive)], capsys)
    assert code == 0 and out.strip() == f"Backup criado: {archive}"
    assert archive.exists()

    code, out = run(["backup", "verify", "--source", str(archive)], capsys)
    assert code == 0
    manifest = json.loads(out)
    assert ".neural_link_game/project.json" in manifest["files"]
    assert "phases/reference-simple-route.json" in manifest["files"]
    assert all({"sha256", "size"} <= set(info) for info in manifest["files"].values())

    target = tmp_path / "restaurado"
    code, out = run(["backup", "restore", "--project-dir", str(target), "--source", str(archive)], capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == f"{len(manifest['files'])} arquivo(s) restaurado(s)."
    assert len(lines) == 1 + len(manifest["files"])
    assert (target / "phases" / "reference-simple-route.json").read_bytes() == \
        (root / "phases" / "reference-simple-route.json").read_bytes()


def test_backup_restore_never_overwrites_existing_files(tmp_path, capsys):
    root = init_project(tmp_path)
    archive = tmp_path / "bk"
    assert cli.main(["backup", "create", "--project-dir", str(root), "--output", str(archive)]) == 0
    capsys.readouterr()
    guarded = root / "phases" / "reference-simple-route.json"
    guarded.write_text("mudou", encoding="utf-8")
    code, out, err = run_err(
        ["backup", "restore", "--project-dir", str(root), "--source", str(archive)], capsys)
    assert code == 2 and out == "" and "não sobrescreve" in err
    assert guarded.read_text(encoding="utf-8") == "mudou"


def test_backup_verify_rejects_missing_archive(tmp_path, capsys):
    code, out, err = run_err(["backup", "verify", "--source", str(tmp_path / "nao-existe")], capsys)
    assert code == 2 and out == "" and "Backup não encontrado" in err


def test_restore_backup_creates_new_project_and_refuses_existing(tmp_path, capsys):
    root = init_project(tmp_path)
    archive = tmp_path / "bk"
    assert cli.main(["backup", "create", "--project-dir", str(root), "--output", str(archive)]) == 0
    capsys.readouterr()
    destination = tmp_path / "novo-projeto"
    code, out = run(["restore-backup", "--source", str(archive), "--destination", str(destination)], capsys)
    assert code == 0
    assert out.strip() == f"Backup restaurado em novo projeto: {destination.resolve()}"
    assert (destination / ".neural_link_game" / "project.json").is_file()
    code, out, err = run_err(
        ["restore-backup", "--source", str(archive), "--destination", str(destination)], capsys)
    assert code == 2 and out == "" and err == f"Erro: já existe: {destination.resolve()}\n"


# ----------------------------------------------------------------------- bundle
def export_bundle(root: Path, output: Path, *extra: str) -> int:
    return cli.main(["bundle", "export", "--project-dir", str(root), "--output", str(output), *extra])


def test_bundle_export_verify_import_roundtrip(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    bundle = tmp_path / "pacote"
    code, out = run(["bundle", "export", "--project-dir", str(root), "--output", str(bundle)], capsys)
    assert code == 0 and out.strip() == f"Pacote exportado: {bundle}"

    code, out = run(["bundle", "verify", "--source", str(bundle)], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["valid"] is True and report["issues"] == []
    assert report["kind"] == "neural-link-game-portable-bundle"
    assert len(report["phase_ids"]) == 4

    target = tmp_path / "importado"
    code, out = run(["bundle", "import", "--project-dir", str(target), "--source", str(bundle)], capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == f"4 arquivo(s) importado(s) em {target}."
    assert len(lines) == 5
    assert sorted(p.name for p in (target / "phases").glob("*.json")) == \
        sorted(p.name for p in (root / "phases").glob("*.json"))


def test_bundle_export_filters_phases(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    bundle = tmp_path / "um"
    assert export_bundle(root, bundle, "--phase", "reference-simple-route") == 0
    capsys.readouterr()
    code, out = run(["bundle", "verify", "--source", str(bundle)], capsys)
    assert code == 0 and json.loads(out)["phase_ids"] == ["reference-simple-route"]


def test_bundle_export_includes_external_file(tmp_path, capsys):
    root = init_project(tmp_path)
    notes = tmp_path / "notas.txt"
    notes.write_text("conhecimento", encoding="utf-8")
    capsys.readouterr()
    bundle = tmp_path / "ext"
    assert export_bundle(root, bundle, "--external-file", f"notas.txt={notes}") == 0
    capsys.readouterr()
    code, out = run(["bundle", "verify", "--source", str(bundle)], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["valid"] is True and report["file_count"] == report["entry_count"] == 5
    target = tmp_path / "dest"
    assert cli.main(["bundle", "import", "--project-dir", str(target), "--source", str(bundle)]) == 0
    assert (target / "knowledge" / "external" / "notas.txt").read_text(encoding="utf-8") == "conhecimento"


def test_bundle_export_includes_project_data_unless_disabled(tmp_path, capsys):
    root = init_project(tmp_path)
    (root / "knowledge").mkdir(exist_ok=True)
    (root / "knowledge" / "nota.txt").write_text("memória", encoding="utf-8")
    capsys.readouterr()

    com = tmp_path / "com-dados"
    assert export_bundle(root, com) == 0
    destino_com = tmp_path / "destino-com"
    assert cli.main(["bundle", "import", "--project-dir", str(destino_com), "--source", str(com)]) == 0
    assert (destino_com / "knowledge" / "nota.txt").read_text(encoding="utf-8") == "memória"

    sem = tmp_path / "sem-dados"
    assert export_bundle(root, sem, "--no-project-data") == 0
    destino_sem = tmp_path / "destino-sem"
    assert cli.main(["bundle", "import", "--project-dir", str(destino_sem), "--source", str(sem)]) == 0
    assert not (destino_sem / "knowledge").exists()
    assert len(list((destino_sem / "phases").glob("*.json"))) == 4


def test_bundle_export_filters_experiments(tmp_path, capsys):
    from neural_link_game.lab.repository import ExperimentRepository

    root = init_project(tmp_path)
    repository = ExperimentRepository(root)
    repository.create_experiment("exp-a", name="A", metadata={"seed": 1})
    repository.create_experiment("exp-b", name="B", metadata={"seed": 2})
    capsys.readouterr()

    bundle = tmp_path / "so-a"
    assert export_bundle(root, bundle, "--experiment", "exp-a") == 0
    capsys.readouterr()
    code, out = run(["bundle", "verify", "--source", str(bundle)], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["experiment_ids"] == ["exp-a"]
    assert report["phase_ids"] == []  # filtro por experimento exclui as fases

    todos = tmp_path / "todos"
    assert export_bundle(root, todos) == 0
    capsys.readouterr()
    code, out = run(["bundle", "verify", "--source", str(todos)], capsys)
    assert json.loads(out)["experiment_ids"] == ["exp-a", "exp-b"]


def test_bundle_export_unknown_selection_raises_without_creating_bundle(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    assert export_bundle(root, tmp_path / "a", "--phase", "fantasma") == 2
    assert "Fases não encontradas: fantasma" in capsys.readouterr().err
    (root / "experiments").rmdir()
    assert export_bundle(root, tmp_path / "b", "--experiment", "x") == 2
    assert "experiments/" in capsys.readouterr().err
    (root / "experiments").mkdir()
    assert export_bundle(root, tmp_path / "c", "--experiment", "x") == 2
    assert "Experimentos não encontrados" in capsys.readouterr().err
    assert not (tmp_path / "b").exists() and not (tmp_path / "c").exists()
    assert not (tmp_path / "a").exists()


@pytest.mark.parametrize("spec", ["sem-igual", "=caminho", "nome=", "="])
def test_bundle_export_rejects_malformed_external_file(tmp_path, spec, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    with pytest.raises(SystemExit) as info:
        export_bundle(root, tmp_path / "x", "--external-file", spec)
    assert info.value.code == 2
    assert "--external-file exige o formato NOME=CAMINHO." in capsys.readouterr().err
    assert not (tmp_path / "x").exists()


def test_bundle_external_file_splits_only_on_first_equals(tmp_path, capsys):
    root = init_project(tmp_path)
    odd = tmp_path / "a=b.txt"
    odd.write_text("igual", encoding="utf-8")
    capsys.readouterr()
    bundle = tmp_path / "eq"
    assert export_bundle(root, bundle, "--external-file", f"nome={odd}") == 0
    target = tmp_path / "dest-eq"
    assert cli.main(["bundle", "import", "--project-dir", str(target), "--source", str(bundle)]) == 0
    assert (target / "knowledge" / "external" / "nome").read_text(encoding="utf-8") == "igual"


def test_bundle_verify_flags_corrupted_bundle_with_exit_two(tmp_path, capsys):
    import zipfile

    root = init_project(tmp_path)
    bundle = tmp_path / "corrompido"
    assert export_bundle(root, bundle) == 0
    capsys.readouterr()
    rewritten = tmp_path / "adulterado"
    with zipfile.ZipFile(bundle) as src, zipfile.ZipFile(rewritten, "w") as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename.endswith("reference-simple-route.json"):
                data = data + b" "  # conteúdo difere do hash/tamanho do manifesto
            dst.writestr(info.filename, data)
    code, out = run(["bundle", "verify", "--source", str(rewritten)], capsys)
    assert code == 2
    report = json.loads(out)
    assert report["valid"] is False and report["issues"]


def test_bundle_import_does_not_overwrite_existing_data(tmp_path, capsys):
    root = init_project(tmp_path)
    bundle = tmp_path / "pk"
    assert export_bundle(root, bundle) == 0
    capsys.readouterr()
    target = root / "phases" / "reference-simple-route.json"
    target.write_text("local", encoding="utf-8")
    code, out, err = run_err(
        ["bundle", "import", "--project-dir", str(root), "--source", str(bundle)], capsys)
    assert code == 2 and out == "" and "não sobrescreve" in err
    assert target.read_text(encoding="utf-8") == "local"


# --------------------------------------------------------------- como módulo
def _module_env():
    src = Path(neural_link_game.__file__).resolve().parent.parent
    return {**os.environ, "PYTHONPATH": str(src)}


def test_module_entry_point_runs_as_subprocess(tmp_path):
    done = subprocess.run(
        [sys.executable, "-m", "neural_link_game", "--version"],
        capture_output=True, text=True, env=_module_env(), cwd=tmp_path,
    )
    assert done.returncode == 0
    assert done.stdout.strip() == f"neural-link-game {neural_link_game.__version__}"


def test_module_entry_point_exit_code_propagates(tmp_path):
    env = _module_env()
    root = tmp_path / "p"
    assert subprocess.run([sys.executable, "-m", "neural_link_game", "init", "--project-dir", str(root)],
                          env=env, capture_output=True).returncode == 0
    (root / "checkpoints" / "future.json").write_text(
        json.dumps({"kind": "generation_checkpoint", "schema_version": 9}), encoding="utf-8")
    done = subprocess.run([sys.executable, "-m", "neural_link_game", "update-check", "--project-dir", str(root)],
                          env=env, capture_output=True, text=True)
    assert done.returncode == 2
