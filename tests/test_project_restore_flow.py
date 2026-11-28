import sqlite3

import pytest

from neural_link_game.distribution.update import ProjectUpdateManager
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.distribution import ProjectInitializer


def test_full_backup_restores_into_a_new_project_without_data_loss(tmp_path):
    source = tmp_path / "source-project"
    ProjectInitializer().initialize(source, include_examples=True)
    FilePhaseRepository(source).save(create_simple_route_phase())

    database = source / "knowledge" / "collective_memory.sqlite"
    database.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE discoveries (id TEXT PRIMARY KEY)")
    connection.execute("INSERT INTO discoveries(id) VALUES ('preserved')")
    connection.commit()
    connection.close()
    database.with_name(database.name + "-wal").write_bytes(b"stale-wal-sidecar")

    backup = tmp_path / "source-project.nlgbak"
    backup_manager = ProjectBackup(source)
    backup_manager.create(backup)
    assert backup_manager.inspect(backup)["kind"] == "neural_link_game_backup"

    destination = tmp_path / "restored-project"
    ProjectUpdateManager().restore_backup_to_new_project(backup, destination)

    assert FilePhaseRepository(destination).load("reference-simple-route").name
    restored_metadata = (destination / ".neural_link_game" / "project.json").read_text()
    assert "neural-link-game-project" in restored_metadata
    restored_db = sqlite3.connect(destination / "knowledge" / "collective_memory.sqlite")
    try:
        row = restored_db.execute("SELECT id FROM discoveries").fetchone()
    finally:
        restored_db.close()
    assert row == ("preserved",)
    assert not (destination / "knowledge" / "collective_memory.sqlite-wal").exists()


def test_backup_restore_refuses_existing_destination(tmp_path):
    source = tmp_path / "source-project"
    ProjectInitializer().initialize(source)
    backup = tmp_path / "source-project.nlgbak"
    ProjectBackup(source).create(backup)
    destination = tmp_path / "existing"
    destination.mkdir()

    with pytest.raises(FileExistsError):
        ProjectUpdateManager().restore_backup_to_new_project(backup, destination)


def test_backup_rejects_destination_inside_project_tree(tmp_path):
    root = tmp_path / "project"
    ProjectInitializer().initialize(root)
    with pytest.raises(ValueError, match="fora da pasta"):
        ProjectBackup(root).create(root / "backups" / "project.nlgbak")
