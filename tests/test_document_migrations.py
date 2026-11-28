"""Testes de migração. Reservados à validação final."""
import json
import tempfile
import unittest
from pathlib import Path

from neural_link_game.persistence.migrations import (
    DocumentMigrationError, migrate_document, migrate_file,
)


class DocumentMigrationTests(unittest.TestCase):
    def test_checkpoint_v1_migrates_with_integrity_digest(self):
        document = {
            "kind": "generation_checkpoint", "schema_version": 1,
            "checkpoint_id": "generation-0001", "population_id": "pop-1",
            "generation": 1, "phase_id": "phase-a", "phase_revision": 1,
            "simulation_config": {}, "metadata": {"seed": 1}, "members": [],
        }
        migrated = migrate_document(document)
        self.assertEqual(migrated["schema_version"], 2)
        self.assertEqual(len(migrated["payload_sha256"]), 64)
        self.assertNotIn("payload_sha256", document)

    def test_snapshot_v1_gets_compatible_body_defaults(self):
        migrated = migrate_document({
            "kind": "individual_snapshot", "schema_version": 1,
            "entity_id": "agent-1",
            "body": {"visual_radius": 1, "visual_color": "blue", "collider_radius": 1},
        })
        self.assertEqual(migrated["schema_version"], 2)
        self.assertEqual(migrated["body"]["type"], "circle")
        self.assertEqual(migrated["body"]["inventory_items"], [])

    def test_file_migration_preserves_source_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source, destination = Path(directory) / "legacy.json", Path(directory) / "migrated.json"
            source.write_text(json.dumps({
                "kind": "individual_snapshot", "schema_version": 1,
                "entity_id": "agent-1",
                "body": {"visual_radius": 1, "visual_color": "blue", "collider_radius": 1},
            }), encoding="utf-8")
            original = source.read_bytes()
            migrate_file(source, destination)
            self.assertEqual(source.read_bytes(), original)
            with self.assertRaises(FileExistsError):
                migrate_file(source, destination)

    def test_unknown_schema_is_not_guessed(self):
        with self.assertRaises(DocumentMigrationError):
            migrate_document({"kind": "future", "schema_version": 99})


if __name__ == "__main__":
    unittest.main()
