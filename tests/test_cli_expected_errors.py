"""Decisões do CHECKPOINT_071 (F25-AQ): captura central em `main` e exceções de origem ausente.

* Itens 6–8: erros **esperados** viram mensagem clara em `stderr` e código 2; exceções
  inesperadas continuam com traceback; nada de `except Exception` genérico.
* Item 12: ausência de arquivo/pasta de origem é sempre `FileNotFoundError`; exceções
  específicas de domínio permanecem quando justificadas e erros diferentes não são
  convertidos só para padronizar.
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
from neural_link_game.core.errors import (
    BackupError, BinaryIntegrityError, ConfigurationError, ContractError,
    NeuralLinkGameError, PersistenceError, ProjectUpdateError,
)
from neural_link_game.distribution import PortableBundleError, PortableBundleManager, ProjectUpdateManager
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.migrations import DocumentMigrationError, migrate_file


# --------------------------------------------------------------------- helpers
def init_project(tmp_path: Path, name: str = "proj") -> Path:
    root = tmp_path / name
    assert cli.main(["init", "--project-dir", str(root), "--examples"]) == 0
    return root


def run_err(argv, capsys):
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def assert_clean_error(code, out, err, fragment):
    assert code == 2
    assert out == ""
    assert err.startswith("Erro: ") and err.endswith("\n")
    assert fragment in err
    assert "Traceback" not in err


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


# ------------------------------------------------ itens 6–8: erros esperados = 2
def test_validate_phase_missing_file_message_names_the_file(tmp_path, capsys):
    missing = tmp_path / "ausente.json"
    code, out, err = run_err(["validate-phase", str(missing)], capsys)
    assert_clean_error(code, out, err, str(missing))
    assert err == f"Erro: arquivo ou pasta não encontrado: {missing}\n"


def test_validate_phase_wrong_kind_persistence_error_is_code_2(tmp_path, capsys):
    bad = tmp_path / "x.json"
    bad.write_text(json.dumps({"x": 1}), encoding="utf-8")
    code, out, err = run_err(["validate-phase", str(bad)], capsys)
    assert_clean_error(code, out, err, "")


def test_backup_verify_missing_source_is_code_2(tmp_path, capsys):
    missing = tmp_path / "nao-existe"
    code, out, err = run_err(["backup", "verify", "--source", str(missing)], capsys)
    assert_clean_error(code, out, err, "Backup não encontrado")
    assert str(missing) in err


def test_backup_verify_corrupted_source_is_code_2(tmp_path, capsys):
    corrupted = tmp_path / "corrompido"
    corrupted.write_bytes(b"isto nao e um zip")
    code, out, err = run_err(["backup", "verify", "--source", str(corrupted)], capsys)
    assert_clean_error(code, out, err, "Não foi possível verificar o backup")


def test_restore_backup_missing_source_is_code_2(tmp_path, capsys):
    code, out, err = run_err(["restore-backup", "--source", str(tmp_path / "ausente"),
                              "--destination", str(tmp_path / "dest")], capsys)
    assert_clean_error(code, out, err, "Backup não encontrado")
    assert not (tmp_path / "dest").exists()


def test_restore_backup_existing_destination_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    archive = tmp_path / "bk"
    assert cli.main(["backup", "create", "--project-dir", str(root), "--output", str(archive)]) == 0
    capsys.readouterr()
    destination = tmp_path / "ja-existe"
    destination.mkdir()
    code, out, err = run_err(["restore-backup", "--source", str(archive),
                              "--destination", str(destination)], capsys)
    assert_clean_error(code, out, err, "já existe")
    assert str(destination.resolve()) in err


def test_backup_create_existing_output_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    output = tmp_path / "bk"
    output.write_text("existente", encoding="utf-8")
    capsys.readouterr()
    code, out, err = run_err(["backup", "create", "--project-dir", str(root),
                              "--output", str(output)], capsys)
    assert_clean_error(code, out, err, "já existe")
    assert output.read_text(encoding="utf-8") == "existente"


def test_backup_create_output_inside_project_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["backup", "create", "--project-dir", str(root),
                              "--output", str(root / "bk")], capsys)
    assert_clean_error(code, out, err, "fora da pasta do projeto")


def test_migrate_missing_project_is_code_2(tmp_path, capsys):
    missing = tmp_path / "nao-existe"
    code, out, err = run_err(["migrate", "--project-dir", str(missing), "--file", "a.json"], capsys)
    assert_clean_error(code, out, err, "O projeto não existe")
    assert not missing.exists()


def test_migrate_missing_source_file_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["migrate", "--project-dir", str(root),
                              "--file", "checkpoints/ausente.json"], capsys)
    assert_clean_error(code, out, err, "Arquivos de origem não encontrados: checkpoints/ausente.json")
    assert not (root / ".neural_link_game" / "migrations").exists()


def test_migrate_ineligible_file_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["migrate", "--project-dir", str(root),
                              "--file", "phases/reference-simple-route.json"], capsys)
    assert_clean_error(code, out, err, "não elegíveis")


def test_migrate_destination_already_exists_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    relative = write_checkpoint_v1(root)
    capsys.readouterr()
    existing_backup = tmp_path / "bk"
    existing_backup.write_text("x", encoding="utf-8")
    code, out, err = run_err(["migrate", "--project-dir", str(root), "--file", relative,
                              "--backup", str(existing_backup)], capsys)
    assert_clean_error(code, out, err, "já existe")


def test_bundle_import_missing_source_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["bundle", "import", "--project-dir", str(root),
                              "--source", str(tmp_path / "ausente")], capsys)
    assert_clean_error(code, out, err, "Pacote não encontrado")


def test_bundle_import_corrupted_source_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    broken = tmp_path / "quebrado"
    broken.write_bytes(b"nao e zip")
    capsys.readouterr()
    code, out, err = run_err(["bundle", "import", "--project-dir", str(root),
                              "--source", str(broken)], capsys)
    assert_clean_error(code, out, err, "Não foi possível abrir o pacote")


def test_bundle_export_existing_destination_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    bundle = tmp_path / "pk"
    assert cli.main(["bundle", "export", "--project-dir", str(root), "--output", str(bundle)]) == 0
    capsys.readouterr()
    code, out, err = run_err(["bundle", "export", "--project-dir", str(root),
                              "--output", str(bundle)], capsys)
    assert_clean_error(code, out, err, "já existe")


def test_bundle_export_unknown_phase_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["bundle", "export", "--project-dir", str(root),
                              "--output", str(tmp_path / "pk"), "--phase", "fantasma"], capsys)
    assert_clean_error(code, out, err, "Fases não encontradas: fantasma")
    assert not (tmp_path / "pk").exists()


def test_binary_manifest_missing_file_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["binary-manifest", "--project-dir", str(root),
                              "--file", "gone.bin"], capsys)
    assert_clean_error(code, out, err, "arquivo ou pasta não encontrado")
    assert "gone.bin" in err


def test_binary_manifest_existing_manifest_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    (root / "model.bin").write_bytes(b"abc")
    assert cli.main(["binary-manifest", "--project-dir", str(root), "--file", "model.bin"]) == 0
    capsys.readouterr()
    code, out, err = run_err(["binary-manifest", "--project-dir", str(root),
                              "--file", "model.bin"], capsys)
    assert_clean_error(code, out, err, "já existe")


def test_binary_manifest_duplicate_file_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    (root / "a.bin").write_bytes(b"abc")
    capsys.readouterr()
    code, out, err = run_err(["binary-manifest", "--project-dir", str(root),
                              "--file", "a.bin", "--file", "a.bin"], capsys)
    assert_clean_error(code, out, err, "Arquivo duplicado no manifesto")


def test_binary_manifest_path_outside_project_is_code_2(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    code, out, err = run_err(["binary-manifest", "--project-dir", str(root),
                              "--file", "../fora.bin"], capsys)
    assert code == 2 and out == "" and err.startswith("Erro: ")


# --- tipos que não são fáceis de provocar por arquivos: simulados por substituição
@pytest.mark.parametrize("error", [
    PersistenceError("documento persistido ilegível"),
    ConfigurationError("configuração incompatível"),
    DocumentMigrationError("documento não migrável"),
    PortableBundleError("pacote inseguro"),
    BackupError("backup recusado"),
    ProjectUpdateError("migração recusada"),
    BinaryIntegrityError("manifesto recusado"),
    NotADirectoryError("destino não é pasta"),
    FileNotFoundError("origem ausente"),
    FileExistsError("destino ocupado"),
])
def test_each_expected_error_type_is_reported_with_code_2(tmp_path, capsys, monkeypatch, error):
    root = init_project(tmp_path)
    capsys.readouterr()

    def boom(self, *args, **kwargs):
        raise error

    from neural_link_game.persistence.phase_gallery import PhaseGallery
    monkeypatch.setattr(PhaseGallery, "list_entries", boom)
    code, out, err = run_err(["gallery", "--project-dir", str(root)], capsys)
    assert_clean_error(code, out, err, str(error))


# -------------------------------- erros inesperados continuam com traceback
@pytest.mark.parametrize("error", [
    RuntimeError("defeito"),
    KeyError("chave"),
    TypeError("tipo"),
    ValueError("ValueError simples não é erro esperado"),
    ContractError("contrato violado é defeito de programação"),
    PermissionError("sem permissão"),
    OSError("falha de E/S genérica"),
    NeuralLinkGameError("base genérica não é capturada"),
])
def test_unexpected_exceptions_keep_their_traceback(tmp_path, capsys, monkeypatch, error):
    root = init_project(tmp_path)
    capsys.readouterr()

    def boom(self, *args, **kwargs):
        raise error

    from neural_link_game.persistence.phase_gallery import PhaseGallery
    monkeypatch.setattr(PhaseGallery, "list_entries", boom)
    with pytest.raises(type(error)) as info:
        cli.main(["gallery", "--project-dir", str(root)])
    assert info.value is error
    assert capsys.readouterr().err == ""


def test_keyboard_interrupt_is_not_swallowed(tmp_path, monkeypatch):
    root = init_project(tmp_path)
    from neural_link_game.persistence.phase_gallery import PhaseGallery

    def boom(self, *args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(PhaseGallery, "list_entries", boom)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["gallery", "--project-dir", str(root)])


def test_usage_errors_still_exit_through_argparse(capsys):
    with pytest.raises(SystemExit) as info:
        cli.main(["backup", "verify"])
    assert info.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_expected_errors_are_specific_not_generic():
    expected = cli._expected_errors()
    for broad in (Exception, BaseException, ValueError, OSError, PermissionError,
                  RuntimeError, TypeError, KeyError, NeuralLinkGameError, ContractError):
        assert broad not in expected
    for kind in (FileNotFoundError, FileExistsError, NotADirectoryError, PersistenceError,
                 ConfigurationError, BackupError, ProjectUpdateError, BinaryIntegrityError,
                 PortableBundleError, DocumentMigrationError):
        assert kind in expected


def test_successful_commands_print_nothing_on_stderr(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    assert cli.main(["gallery", "--project-dir", str(root)]) == 0
    assert capsys.readouterr().err == ""


# ---------------------------------------------------------------- _describe_error
def test_describe_error_uses_filename_of_os_errors():
    exc = FileNotFoundError(2, "No such file or directory", "/x/y.json")
    assert cli._describe_error(exc) == "arquivo ou pasta não encontrado: /x/y.json"
    assert cli._describe_error(FileExistsError(17, "File exists", "/x")) == "já existe: /x"
    assert cli._describe_error(NotADirectoryError(20, "Not a directory", "/x")) == "não é uma pasta: /x"


def test_describe_error_handles_path_only_argument():
    assert cli._describe_error(FileExistsError(Path("/x/destino"))) == "já existe: /x/destino"
    assert cli._describe_error(FileNotFoundError(Path("/x/falta"))) == "arquivo ou pasta não encontrado: /x/falta"


def test_describe_error_keeps_custom_messages_untouched():
    assert cli._describe_error(FileNotFoundError("Fases não encontradas: a")) == "Fases não encontradas: a"
    assert cli._describe_error(BackupError("Formato de backup incompatível.")) == "Formato de backup incompatível."


def test_describe_error_falls_back_to_class_name_when_message_is_empty():
    assert cli._describe_error(PersistenceError()) == "PersistenceError"


# ------------------------------------------- item 12: origem ausente = FileNotFoundError
def test_backup_inspect_missing_source_is_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="Backup não encontrado"):
        ProjectBackup(tmp_path).inspect(tmp_path / "ausente")


def test_backup_restore_missing_source_is_file_not_found_and_creates_nothing(tmp_path):
    target = tmp_path / "raiz"
    with pytest.raises(FileNotFoundError):
        ProjectBackup(target).restore(tmp_path / "ausente")
    assert not target.exists()


def test_backup_corrupted_source_is_backup_error_not_file_not_found(tmp_path):
    corrupted = tmp_path / "corrompido"
    corrupted.write_bytes(b"nao e zip")
    with pytest.raises(BackupError) as info:
        ProjectBackup(tmp_path).inspect(corrupted)
    assert not isinstance(info.value, FileNotFoundError)
    assert isinstance(info.value, ValueError)


def test_backup_create_missing_project_is_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        ProjectBackup(tmp_path / "ausente").create(tmp_path / "bk")


def test_restore_backup_to_new_project_missing_source_is_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        ProjectUpdateManager().restore_backup_to_new_project(tmp_path / "ausente", tmp_path / "d")
    assert not (tmp_path / "d").exists()


def test_bundle_import_missing_source_is_file_not_found(tmp_path):
    root = tmp_path / "proj"
    with pytest.raises(FileNotFoundError, match="Pacote não encontrado"):
        PortableBundleManager().import_bundle(tmp_path / "ausente", root)
    assert not root.exists()


def test_bundle_import_corrupted_source_stays_portable_bundle_error(tmp_path):
    broken = tmp_path / "quebrado"
    broken.write_bytes(b"nao e zip")
    with pytest.raises(PortableBundleError, match="Não foi possível abrir o pacote") as info:
        PortableBundleManager().import_bundle(broken, tmp_path / "proj")
    assert not isinstance(info.value, FileNotFoundError)


def test_bundle_import_source_that_is_a_directory_stays_portable_bundle_error(tmp_path):
    directory = tmp_path / "pasta"
    directory.mkdir()
    with pytest.raises(PortableBundleError):
        PortableBundleManager().import_bundle(directory, tmp_path / "proj")


def test_bundle_verify_missing_source_still_reports_invalid_instead_of_raising(tmp_path):
    report = PortableBundleManager().verify(tmp_path / "ausente")
    assert report["valid"] is False and report["issues"]


def test_apply_migrations_missing_project_is_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="O projeto não existe"):
        ProjectUpdateManager().apply_migrations(tmp_path / "ausente", ("a.json",))
    assert not (tmp_path / "ausente").exists()


def test_apply_migrations_missing_selected_file_is_file_not_found(tmp_path):
    root = init_project(tmp_path)
    with pytest.raises(FileNotFoundError, match="checkpoints/ausente.json"):
        ProjectUpdateManager().apply_migrations(root, ("checkpoints/ausente.json",))


def test_apply_migrations_existing_but_ineligible_file_stays_project_update_error(tmp_path):
    root = init_project(tmp_path)
    with pytest.raises(ProjectUpdateError, match="não elegíveis") as info:
        ProjectUpdateManager().apply_migrations(root, ("phases/reference-simple-route.json",))
    assert not isinstance(info.value, FileNotFoundError)


def test_apply_migrations_mixed_missing_and_ineligible_reports_the_missing_first(tmp_path):
    root = init_project(tmp_path)
    with pytest.raises(FileNotFoundError) as info:
        ProjectUpdateManager().apply_migrations(
            root, ("phases/reference-simple-route.json", "checkpoints/ausente.json"))
    assert "checkpoints/ausente.json" in str(info.value)
    assert "reference-simple-route" not in str(info.value)


def test_apply_migrations_duplicates_and_empty_selection_stay_project_update_error(tmp_path):
    root = init_project(tmp_path)
    relative = write_checkpoint_v1(root)
    with pytest.raises(ProjectUpdateError, match="duplicados"):
        ProjectUpdateManager().apply_migrations(root, (relative, relative))
    with pytest.raises(ProjectUpdateError, match="ao menos um arquivo"):
        ProjectUpdateManager().apply_migrations(root, ())


def test_migrate_file_missing_source_is_still_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        migrate_file(tmp_path / "ausente.json", tmp_path / "saida.json")
    assert not (tmp_path / "saida.json").exists()


def test_domain_errors_are_value_errors_and_application_errors():
    for kind in (BackupError, ProjectUpdateError, BinaryIntegrityError):
        assert issubclass(kind, ValueError) and issubclass(kind, NeuralLinkGameError)
        assert not issubclass(kind, OSError)
    assert issubclass(PortableBundleError, ValueError) and not issubclass(PortableBundleError, OSError)
    assert issubclass(DocumentMigrationError, ValueError)


def test_constructor_argument_errors_are_not_converted_to_domain_errors(tmp_path):
    with pytest.raises(ValueError) as info:
        ProjectBackup(tmp_path, max_file_bytes=0)
    assert not isinstance(info.value, BackupError)
    with pytest.raises(ValueError) as info:
        ProjectBackup(tmp_path, max_file_bytes=10, max_total_bytes=5)
    assert not isinstance(info.value, BackupError)


# ------------------------------------------------------------ processo real
def _module_env():
    src = Path(neural_link_game.__file__).resolve().parent.parent
    return {**os.environ, "PYTHONPATH": str(src)}


def test_module_entry_point_expected_error_exits_2_without_traceback(tmp_path):
    done = subprocess.run(
        [sys.executable, "-m", "neural_link_game", "validate-phase", str(tmp_path / "ausente.json")],
        capture_output=True, text=True, env=_module_env(), cwd=tmp_path,
    )
    assert done.returncode == 2
    assert done.stdout == ""
    assert done.stderr.startswith("Erro: arquivo ou pasta não encontrado: ")
    assert "Traceback" not in done.stderr
