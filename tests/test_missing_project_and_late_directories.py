"""Decisões do CHECKPOINT_070 (F25-AP): projeto ausente, pastas após validações, raiz da restauração.

1. `backup create` e `gallery` com pasta de projeto inexistente: erro claro, código 2,
   nenhum backup vazio e nenhuma pasta criada antes da validação.
2. Nenhuma pasta é criada antes das validações (`backup create`, `restore-backup`).
3. `backup restore` mantém a criação implícita da raiz do projeto.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from neural_link_game import __main__ as cli
from neural_link_game.distribution.update import ProjectUpdateManager
from neural_link_game.persistence.backup import ProjectBackup


def init_project(tmp_path: Path, name: str = "proj") -> Path:
    root = tmp_path / name
    assert cli.main(["init", "--project-dir", str(root), "--examples"]) == 0
    return root


def snapshot(directory: Path) -> list[str]:
    return sorted(str(p.relative_to(directory)) for p in directory.rglob("*"))


# ------------------------------------------------------------ 1. backup create
def test_cli_backup_create_missing_project_is_error_code_2(tmp_path, capsys):
    missing = tmp_path / "nao-existe"
    output = tmp_path / "saida" / "bk"
    code = cli.main(["backup", "create", "--project-dir", str(missing), "--output", str(output)])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "não existe" in captured.err and str(missing) in captured.err
    assert "Backup criado" not in captured.out + captured.err


def test_cli_backup_create_missing_project_creates_nothing(tmp_path, capsys):
    before = snapshot(tmp_path)
    cli.main(["backup", "create", "--project-dir", str(tmp_path / "nao-existe"),
              "--output", str(tmp_path / "novo" / "sub" / "bk")])
    capsys.readouterr()
    assert snapshot(tmp_path) == before
    assert not (tmp_path / "novo").exists()


def test_cli_backup_create_project_path_is_a_file_is_error_code_2(tmp_path, capsys):
    not_a_dir = tmp_path / "arquivo.txt"
    not_a_dir.write_text("x", encoding="utf-8")
    code = cli.main(["backup", "create", "--project-dir", str(not_a_dir),
                     "--output", str(tmp_path / "novo" / "bk")])
    captured = capsys.readouterr()
    assert code == 2 and "não é uma pasta" in captured.err
    assert not (tmp_path / "novo").exists()


def test_cli_backup_create_existing_project_still_succeeds(tmp_path, capsys):
    root = init_project(tmp_path)
    capsys.readouterr()
    archive = tmp_path / "novo" / "bk"
    code = cli.main(["backup", "create", "--project-dir", str(root), "--output", str(archive)])
    out = capsys.readouterr().out
    assert code == 0 and out.strip() == f"Backup criado: {archive}"
    assert archive.is_file()


def test_project_backup_create_missing_project_raises_without_side_effects(tmp_path):
    output = tmp_path / "novo" / "bk"
    with pytest.raises(FileNotFoundError, match="não existe"):
        ProjectBackup(tmp_path / "nao-existe").create(output)
    assert not output.exists() and not output.parent.exists()
    assert snapshot(tmp_path) == []


def test_project_backup_create_project_is_a_file_raises(tmp_path):
    not_a_dir = tmp_path / "arquivo.txt"
    not_a_dir.write_text("x", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        ProjectBackup(not_a_dir).create(tmp_path / "novo" / "bk")
    assert not (tmp_path / "novo").exists()


def test_project_backup_create_existing_empty_project_is_still_allowed(tmp_path):
    root = tmp_path / "vazio"
    root.mkdir()
    output = ProjectBackup(root).create(tmp_path / "bk")
    with zipfile.ZipFile(output) as archive:
        assert json.loads(archive.read("BACKUP_MANIFEST.json"))["files"] == {}


# ------------------------------------------------------------------- 1. gallery
def test_cli_gallery_missing_project_is_error_code_2(tmp_path, capsys):
    missing = tmp_path / "nao-existe"
    code = cli.main(["gallery", "--project-dir", str(missing)])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "não existe" in captured.err and str(missing) in captured.err
    assert not missing.exists()


def test_cli_gallery_missing_project_with_include_invalid_is_error_code_2(tmp_path, capsys):
    code = cli.main(["gallery", "--project-dir", str(tmp_path / "nao-existe"), "--include-invalid"])
    assert code == 2 and "não existe" in capsys.readouterr().err


def test_cli_gallery_project_path_is_a_file_is_error_code_2(tmp_path, capsys):
    not_a_dir = tmp_path / "arquivo.txt"
    not_a_dir.write_text("x", encoding="utf-8")
    code = cli.main(["gallery", "--project-dir", str(not_a_dir)])
    assert code == 2 and "não é uma pasta" in capsys.readouterr().err


def test_cli_gallery_existing_project_without_phases_keeps_silent_success(tmp_path, capsys):
    root = tmp_path / "proj"
    root.mkdir()
    code = cli.main(["gallery", "--project-dir", str(root)])
    captured = capsys.readouterr()
    assert (code, captured.out, captured.err) == (0, "", "")


# ----------------------------------------- 2. pastas só depois das validações
def test_project_backup_create_symlink_failure_leaves_no_parent_directory(tmp_path):
    root = tmp_path / "proj"
    (root / "phases").mkdir(parents=True)
    target = tmp_path / "fora.json"
    target.write_text("{}", encoding="utf-8")
    try:
        (root / "phases" / "link.json").symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("links simbólicos indisponíveis")
    output = tmp_path / "novo" / "sub" / "bk"
    with pytest.raises(ValueError, match="links simbólicos"):
        ProjectBackup(root).create(output)
    assert not (tmp_path / "novo").exists()


def test_project_backup_create_size_limit_failure_leaves_no_parent_directory(tmp_path):
    root = tmp_path / "proj"
    (root / "phases").mkdir(parents=True)
    (root / "phases" / "grande.json").write_text('{"data":"123456"}', encoding="utf-8")
    output = tmp_path / "novo" / "bk"
    with pytest.raises(ValueError, match="max_file_bytes"):
        ProjectBackup(root, max_file_bytes=4, max_total_bytes=8).create(output)
    assert not (tmp_path / "novo").exists()


def test_project_backup_create_total_limit_failure_leaves_no_parent_directory(tmp_path):
    root = tmp_path / "proj"
    (root / "phases").mkdir(parents=True)
    (root / "phases" / "a.json").write_text("1234", encoding="utf-8")
    (root / "phases" / "b.json").write_text("1234", encoding="utf-8")
    output = tmp_path / "novo" / "bk"
    with pytest.raises(ValueError, match="max_total_bytes"):
        ProjectBackup(root, max_file_bytes=4, max_total_bytes=7).create(output)
    assert not (tmp_path / "novo").exists()


def test_project_backup_create_inside_project_failure_leaves_no_new_directory(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    with pytest.raises(ValueError, match="fora da pasta do projeto"):
        ProjectBackup(root).create(root / "backups" / "bk")
    assert not (root / "backups").exists()


def test_project_backup_create_existing_output_leaves_no_new_directory(tmp_path):
    root = init_project(tmp_path)
    output = tmp_path / "bk"
    output.write_text("existente", encoding="utf-8")
    with pytest.raises(FileExistsError):
        ProjectBackup(root).create(output)
    assert output.read_text(encoding="utf-8") == "existente"


def test_project_backup_create_still_creates_missing_parent_after_validation(tmp_path):
    root = init_project(tmp_path)
    output = tmp_path / "novo" / "sub" / "bk"
    assert ProjectBackup(root).create(output) == output.resolve()
    assert output.is_file()
    assert [p.name for p in output.parent.iterdir()] == ["bk"]  # sem temporário


def _make_backup(tmp_path: Path) -> Path:
    root = init_project(tmp_path)
    archive = tmp_path / "bk"
    assert ProjectBackup(root).create(archive)
    return archive


def test_restore_backup_missing_source_leaves_no_parent_directory(tmp_path):
    destination = tmp_path / "novo" / "sub" / "projeto"
    with pytest.raises(FileNotFoundError, match="Backup não encontrado"):
        ProjectUpdateManager().restore_backup_to_new_project(tmp_path / "ausente", destination)
    assert not (tmp_path / "novo").exists()


def test_restore_backup_corrupted_source_leaves_no_parent_directory(tmp_path):
    corrupted = tmp_path / "corrompido"
    corrupted.write_bytes(b"isto nao e um zip")
    with pytest.raises(ValueError, match="Não foi possível verificar o backup"):
        ProjectUpdateManager().restore_backup_to_new_project(
            corrupted, tmp_path / "novo" / "projeto"
        )
    assert not (tmp_path / "novo").exists()


def test_restore_backup_tampered_hash_leaves_no_parent_directory(tmp_path):
    archive = _make_backup(tmp_path)
    tampered = tmp_path / "adulterado"
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(tampered, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "phases/reference-simple-route.json":
                data += b" "
            target.writestr(name, data)
    with pytest.raises(ValueError):
        ProjectUpdateManager().restore_backup_to_new_project(
            tampered, tmp_path / "novo" / "projeto"
        )
    assert not (tmp_path / "novo").exists()


def test_restore_backup_existing_destination_leaves_no_new_directory(tmp_path):
    archive = _make_backup(tmp_path)
    destination = tmp_path / "ja-existe"
    destination.mkdir()
    before = snapshot(tmp_path)
    with pytest.raises(FileExistsError):
        ProjectUpdateManager().restore_backup_to_new_project(archive, destination)
    assert snapshot(tmp_path) == before


def test_cli_restore_backup_missing_source_leaves_no_parent_directory(tmp_path, capsys):
    code = cli.main(["restore-backup", "--source", str(tmp_path / "ausente"),
                     "--destination", str(tmp_path / "novo" / "projeto")])
    assert code == 2 and "Backup não encontrado" in capsys.readouterr().err
    assert not (tmp_path / "novo").exists()


def test_restore_backup_valid_source_still_creates_missing_parent(tmp_path):
    archive = _make_backup(tmp_path)
    destination = tmp_path / "novo" / "sub" / "projeto"
    result = ProjectUpdateManager().restore_backup_to_new_project(archive, destination)
    assert result == destination.resolve()
    assert (destination / ".neural_link_game" / "project.json").is_file()
    assert [p.name for p in destination.parent.iterdir()] == ["projeto"]  # sem staging


# ------------------------------------- 3. backup restore cria a raiz implicitamente
def test_backup_restore_creates_missing_project_root_implicitly(tmp_path, capsys):
    archive = _make_backup(tmp_path)
    capsys.readouterr()
    target = tmp_path / "nova-raiz" / "projeto"
    assert not target.exists()
    code = cli.main(["backup", "restore", "--project-dir", str(target), "--source", str(archive)])
    out = capsys.readouterr().out
    assert code == 0 and out.splitlines()[0].endswith("arquivo(s) restaurado(s).")
    assert (target / "phases" / "reference-simple-route.json").is_file()
    assert not (target / ".restore-staging").exists()


def test_project_backup_restore_creates_missing_root(tmp_path):
    archive = _make_backup(tmp_path)
    target = tmp_path / "raiz-nova"
    restored = ProjectBackup(target).restore(archive)
    assert restored and all(path.is_file() for path in restored)
    assert target.is_dir()


def test_backup_restore_with_invalid_source_does_not_create_the_root(tmp_path):
    target = tmp_path / "raiz-nova"
    with pytest.raises(FileNotFoundError, match="Backup não encontrado"):
        ProjectBackup(target).restore(tmp_path / "ausente")
    assert not target.exists()
