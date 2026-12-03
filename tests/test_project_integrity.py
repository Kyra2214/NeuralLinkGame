"""Testes de integridade e backup. Executar somente na validação final."""
import json
import tempfile
import unittest
from pathlib import Path

from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.integrity import JsonIntegrityScanner


class ProjectIntegrityTests(unittest.TestCase):
    def test_scanner_reports_corrupt_json_without_deleting_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "phases" / "broken.json"
            target.parent.mkdir()
            target.write_text("{broken", encoding="utf-8")
            report = JsonIntegrityScanner(root).scan()
            self.assertFalse(report.is_valid)
            self.assertEqual(report.issues[0].code, "json.syntax")
            self.assertTrue(target.exists())

    def test_scanner_checks_sqlite_integrity_read_only(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "knowledge" / "memory.sqlite"
            database.parent.mkdir()
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE facts(id INTEGER PRIMARY KEY)")
            connection.commit()
            connection.close()
            report = JsonIntegrityScanner(root).scan()
            self.assertTrue(report.is_valid)
            self.assertEqual(report.checked_files, 1)

    def test_backup_uses_consistent_sqlite_snapshot(self):
        import sqlite3
        import zipfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            database = root / "knowledge" / "memory.sqlite"
            database.parent.mkdir(parents=True)
            connection = sqlite3.connect(database)
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("CREATE TABLE discoveries(value TEXT)")
            connection.execute("INSERT INTO discoveries VALUES('preserve-me')")
            connection.commit()
            backup_file = Path(directory) / "sqlite-backup.nlgbak"
            ProjectBackup(root).create(backup_file)
            connection.close()
            extracted = Path(directory) / "extracted.sqlite"
            with zipfile.ZipFile(backup_file) as archive:
                extracted.write_bytes(archive.read("knowledge/memory.sqlite"))
            restored = sqlite3.connect(extracted)
            self.assertEqual(
                restored.execute("SELECT value FROM discoveries").fetchone()[0],
                "preserve-me",
            )
            restored.close()

    def test_backup_rejects_file_above_configured_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            (root / "phases").mkdir(parents=True)
            (root / "phases" / "large.json").write_text('{"data":"123456"}', encoding="utf-8")
            backup = ProjectBackup(root, max_file_bytes=4, max_total_bytes=8)
            with self.assertRaises(ValueError):
                backup.create(Path(directory) / "limited.nlgbak")

    def test_backup_manifest_checksums_and_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            original = root / "phases" / "phase-a.json"
            original.parent.mkdir()
            original.write_text(json.dumps({"phase_id": "phase-a"}), encoding="utf-8")
            backup_file = Path(directory) / "project.nlgbak"
            backup = ProjectBackup(root)
            backup.create(backup_file)
            manifest = backup.inspect(backup_file)
            self.assertIn("phases/phase-a.json", manifest["files"])
            original.unlink()
            restored = backup.restore(backup_file)
            self.assertEqual(len(restored), 1)
            self.assertEqual(json.loads(original.read_text())["phase_id"], "phase-a")

    def test_restore_never_overwrites_without_explicit_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            source = root / "phases" / "phase-a.json"
            source.parent.mkdir(parents=True)
            source.write_text('{"value":1}', encoding="utf-8")
            backup_file = Path(directory) / "backup.nlgbak"
            backup = ProjectBackup(root)
            backup.create(backup_file)
            source.write_text('{"value":2}', encoding="utf-8")
            with self.assertRaises(FileExistsError):
                backup.restore(backup_file)
            self.assertEqual(json.loads(source.read_text())["value"], 2)

    def test_backup_detects_tampered_archive_payload(self):
        import zipfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            source = root / "knowledge" / "facts.json"
            source.parent.mkdir(parents=True)
            source.write_text('{"fact":"kept"}', encoding="utf-8")
            backup_file = Path(directory) / "backup.nlgbak"
            ProjectBackup(root).create(backup_file)
            # A duplicate ZIP member is the deliberate corruption under test.
            # Capture the standard-library warning so pytest reports only
            # unexpected warnings while the test still verifies the attack.
            with zipfile.ZipFile(backup_file, "a") as archive:
                with self.assertWarnsRegex(UserWarning, "Duplicate name"):
                    archive.writestr("knowledge/facts.json", '{"fact":"tampered"}')
            with self.assertRaises(ValueError):
                ProjectBackup(root).inspect(backup_file)


if __name__ == "__main__":
    unittest.main()
