"""Migração explícita de banco de conhecimento do mundo (D-5, Fase I).

Testes permanentes da ferramenta de operador
``neural_link_game.lab.migrate_world_knowledge`` (contrato da Fase B §8.3 /
Fase F §6): migração legítima preserva os registos; origem intacta; destino
com a identidade correta; origem e proveniência registadas; repetição não
duplica nem corrompe; origem não comprovada recusada; banco migrado não
reutilizável por outro experimento; migração fora do fluxo gerenciado.

Estes testes NÃO substituem os testes de contaminação da Fase F
(``tests/test_f317_migration_contamination.py``): a cópia manual continua a
não ser um caminho de migração (C-neg-2/C-neg-3), e a abertura normal
continua a recusar bancos legados com histórico. Só a ferramenta explícita,
invocada por um operador, carimba um banco com histórico — e deixa a marca
de adoção que a distingue de um banco nativo para sempre.
"""

import gc
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from neural_link_game.engine.spatial_grid import MINI_GRID_SUBDIVISIONS
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.lab.migrate_world_knowledge import (
    MigrationError,
    migrate_world_knowledge,
)
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service import CoreService

LEGACY_MAP = "legacy-map"
LEGACY_AGENT = "legacy-agent"
LEGACY_EPISODE = "legacy-episode"
LEGACY_MARKER = "LEGACY-F317-MARKER"
LEGACY_CELL = (3, 4)


def _seed_legacy_world_knowledge(database_path, phase_map_id):
    """Banco legado (sem experiment_id) com histórico: mensagem + células."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    legacy = WorldKnowledgeMemory(database_path)
    message_id = legacy.publish_message(
        map_id=LEGACY_MAP, sender_id=LEGACY_AGENT, generation=0,
        episode_id=LEGACY_EPISODE, tick=3, message_type="observation",
        payload={"finding": LEGACY_MARKER},
    )
    legacy.record_cell_observation(
        map_id=LEGACY_MAP, cell_x=LEGACY_CELL[0], cell_y=LEGACY_CELL[1],
        attributes={"color": "green"},
        individual_id=LEGACY_AGENT, generation=0,
        episode_id=LEGACY_EPISODE, tick=3,
    )
    legacy.record_cell_observation(
        map_id=phase_map_id, cell_x=LEGACY_CELL[0],
        cell_y=LEGACY_CELL[1], attributes={"color": "green"},
        individual_id=LEGACY_AGENT, generation=0,
        episode_id=LEGACY_EPISODE, tick=3,
    )
    legacy.close()
    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return message_id


def _table_counts(database_path):
    with sqlite3.connect(database_path) as connection:
        tables = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        return {
            table: connection.execute(
                f"SELECT COUNT(*) FROM \"{table}\""
            ).fetchone()[0]
            for table in tables
        }


def _metadata(database_path):
    with sqlite3.connect(database_path) as connection:
        return {
            str(row[0]): str(row[1])
            for row in connection.execute(
                "SELECT key, value FROM world_knowledge_metadata"
            )
        }


class ExplicitMigrationTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        self.phase = create_simple_route_phase()
        FilePhaseRepository(self.root).save(self.phase)
        self.phase_map_id = (
            f"{self.phase.phase_id}:revision:{self.phase.revision}"
            f":grid:{MINI_GRID_SUBDIVISIONS}"
        )
        self.service = CoreService(self.root)

    @staticmethod
    def _sha256(database_path):
        return hashlib.sha256(database_path.read_bytes()).hexdigest()

    @staticmethod
    def _snapshot_sha256(database_path):
        """Hash do snapshot consistente (os bytes exactos copiados).

        Não é o hash do ficheiro vivo: a API de backup reconstrói a imagem
        do ficheiro e os contadores de cabeçalho diferem, embora o conteúdo
        lógico seja idêntico. A referência independente é a implementação
        citada pelo contrato (``ProjectBackup._read_consistent_bytes``).
        """
        snapshot = ProjectBackup._read_consistent_bytes(database_path)
        return hashlib.sha256(snapshot).hexdigest()

    def _migrate(self, source, destination, target="exp-migrado",
                 source_id="exp-antigo", operator="operador-teste",
                 note="preservar run antiga"):
        return migrate_world_knowledge(
            source, destination,
            target_experiment_id=target,
            source_experiment_id=source_id,
            operator=operator,
            operator_note=note,
        )

    def test_legitimate_migration_preserves_records_and_source(self):
        """Migração legítima preserva os registos; a origem fica intacta."""
        source_path = self.root / "legado-original.sqlite3"
        message_id = _seed_legacy_world_knowledge(
            source_path, self.phase_map_id
        )
        source_sha = self._sha256(source_path)
        snapshot_sha = self._snapshot_sha256(source_path)
        source_counts = _table_counts(source_path)
        self.assertIsNone(_metadata(source_path).get("experiment_id"))

        destination = self.root / "runs" / "exp-migrado" / "world-knowledge.sqlite3"
        result = self._migrate(source_path, destination)

        self.assertFalse(result.already_migrated)
        self.assertEqual(result.sha256_before, snapshot_sha)
        self.assertNotEqual(result.sha256_after, snapshot_sha)
        # A origem fica intacta: mesmos bytes, mesmas contagens, sem carimbo.
        self.assertEqual(self._sha256(source_path), source_sha)
        self.assertEqual(_table_counts(source_path), source_counts)
        self.assertIsNone(_metadata(source_path).get("experiment_id"))

        # O destino tem as mesmas contagens em todas as tabelas de registos
        # e só ganha as duas chaves de metadata (carimbo + marca).
        destination_counts = _table_counts(destination)
        for table, count in source_counts.items():
            if table == "world_knowledge_metadata":
                self.assertEqual(destination_counts[table], count + 2)
            else:
                self.assertEqual(destination_counts[table], count, table)
        self.assertEqual(set(destination_counts), set(source_counts))

        # Os registos migrados lêem-se com a origem intacta.
        migrated = WorldKnowledgeMemory(destination, experiment_id="exp-migrado")
        try:
            messages = migrated.read_messages(
                map_id=LEGACY_MAP, reader_id="reader"
            )
            self.assertEqual(
                [message["message_id"] for message in messages],
                [message_id],
            )
            self.assertEqual(messages[0]["sender_id"], LEGACY_AGENT)
            self.assertEqual(
                messages[0]["payload"], {"finding": LEGACY_MARKER}
            )
            cell = migrated.get_cell_knowledge(
                map_id=LEGACY_MAP, cell_x=LEGACY_CELL[0],
                cell_y=LEGACY_CELL[1],
            )
            self.assertIsNotNone(cell)
            self.assertEqual(cell["attributes"]["color"]["value"], "green")
            self.assertEqual(
                cell["attributes"]["color"]["individual_id"], LEGACY_AGENT
            )
        finally:
            migrated.close()

    def test_destination_has_correct_identity_and_provenance_mark(self):
        """Destino com a identidade correta; origem e proveniência registadas."""
        source_path = self.root / "legado-original.sqlite3"
        _seed_legacy_world_knowledge(source_path, self.phase_map_id)
        source_sha = self._sha256(source_path)
        snapshot_sha = self._snapshot_sha256(source_path)
        destination = self.root / "runs" / "exp-migrado" / "world-knowledge.sqlite3"
        log_path = self.root / "migracao.jsonl"

        result = migrate_world_knowledge(
            source_path, destination,
            target_experiment_id="exp-migrado",
            source_experiment_id="exp-antigo",
            operator="operador-teste",
            operator_note="preservar run antiga",
            log_path=log_path,
        )

        metadata = _metadata(destination)
        self.assertEqual(metadata["experiment_id"], "exp-migrado")
        mark = json.loads(metadata["namespace_adoption"])
        self.assertEqual(mark["source"], "operator-migration")
        self.assertEqual(mark["source_experiment_id"], "exp-antigo")
        self.assertEqual(mark["target_experiment_id"], "exp-migrado")
        self.assertEqual(mark["sha256_before"], snapshot_sha)
        self.assertEqual(mark["sha256_before"], result.sha256_before)
        self.assertEqual(mark["operator"], "operador-teste")
        self.assertEqual(mark["operator_note"], "preservar run antiga")
        self.assertEqual(mark["source_path"], str(source_path.resolve()))
        self.assertFalse(mark["source_already_stamped"])
        self.assertEqual(mark["at"], result.migrated_at)
        # A marca distingue o banco migrado de um banco nativo para sempre:
        # um banco nativo nunca tem namespace_adoption.
        self.assertEqual(result.log_path, log_path.resolve())

        entries = [
            json.loads(line) for line in log_path.read_text().splitlines()
        ]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["event"], "migrated")
        self.assertEqual(entry["source"], str(source_path.resolve()))
        self.assertEqual(entry["destination"], str(destination.resolve()))
        self.assertEqual(entry["source_experiment_id"], "exp-antigo")
        self.assertEqual(entry["target_experiment_id"], "exp-migrado")
        self.assertEqual(entry["operator"], "operador-teste")
        self.assertEqual(entry["sha256_before"], snapshot_sha)
        self.assertEqual(entry["sha256_after"], result.sha256_after)

    def test_repeat_migration_is_idempotent_and_logged(self):
        """Repetição não duplica nem corrompe: no-op registado, bytes iguais."""
        source_path = self.root / "legado-original.sqlite3"
        _seed_legacy_world_knowledge(source_path, self.phase_map_id)
        destination = self.root / "runs" / "exp-migrado" / "world-knowledge.sqlite3"

        first = self._migrate(source_path, destination)
        first_sha = self._sha256(destination)
        first_counts = _table_counts(destination)

        second = self._migrate(source_path, destination)
        self.assertTrue(second.already_migrated)
        self.assertEqual(second.sha256_before, first.sha256_before)
        self.assertEqual(second.sha256_after, first_sha)
        self.assertEqual(self._sha256(destination), first_sha)
        self.assertEqual(_table_counts(destination), first_counts)
        metadata = _metadata(destination)
        self.assertEqual(metadata["experiment_id"], "exp-migrado")
        self.assertEqual(
            json.loads(metadata["namespace_adoption"]),
            json.loads(_metadata(destination)["namespace_adoption"]),
        )

        log_path = destination.parent / "world-knowledge-migration-log.jsonl"
        entries = [
            json.loads(line) for line in log_path.read_text().splitlines()
        ]
        self.assertEqual(
            [entry["event"] for entry in entries],
            ["migrated", "already_migrated"],
        )

    def test_migration_from_unproven_origin_is_refused(self):
        """Origem não comprovada recusada: destino nunca é criado."""
        # (a) Origem já pertence a outro experimento: não se re-migra para
        # um terceiro. Carimbar por abertura normal é impossível com
        # histórico; por isso o carimbo vem de uma migração legítima, e a
        # tentativa de re-migrar esse banco para outro id é recusada.
        stamped = self.root / "legado-original.sqlite3"
        _seed_legacy_world_knowledge(stamped, self.phase_map_id)
        migrated_once = self.root / "runs" / "exp-um" / "world-knowledge.sqlite3"
        self._migrate(stamped, migrated_once, target="exp-um")
        destination = self.root / "runs" / "exp-dois" / "world-knowledge.sqlite3"
        with self.assertRaisesRegex(MigrationError, "outro experimento"):
            self._migrate(migrated_once, destination, target="exp-dois")
        self.assertFalse(destination.exists())

        # (b) Origem sem histórico e sem carimbo: não precisa de migração.
        empty = self.root / "vazio.sqlite3"
        WorldKnowledgeMemory(empty).close()
        with sqlite3.connect(empty) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        destination = self.root / "runs" / "exp-vazio" / "world-knowledge.sqlite3"
        with self.assertRaisesRegex(MigrationError, "sem histórico"):
            self._migrate(empty, destination, target="exp-vazio")
        self.assertFalse(destination.exists())

        # (c) Origem que não é um banco de conhecimento do mundo.
        not_a_database = self.root / "nao-e-banco.sqlite3"
        not_a_database.write_bytes(b"isto nao e um banco sqlite")
        destination = self.root / "runs" / "exp-x" / "world-knowledge.sqlite3"
        with self.assertRaises(MigrationError):
            self._migrate(not_a_database, destination, target="exp-x")
        self.assertFalse(destination.exists())

        # (d) Origem inexistente e destino igual à origem.
        with self.assertRaises(MigrationError):
            self._migrate(
                self.root / "inexistente.sqlite3",
                self.root / "runs" / "exp-y" / "world-knowledge.sqlite3",
                target="exp-y",
            )
        with self.assertRaisesRegex(MigrationError, "diferente da origem"):
            self._migrate(stamped, stamped, target="exp-z")

    def test_migrated_database_not_reusable_by_another_experiment(self):
        """Banco migrado não reutilizável por outro experimento."""
        source_path = self.root / "legado-original.sqlite3"
        _seed_legacy_world_knowledge(source_path, self.phase_map_id)
        destination = self.root / "runs" / "exp-migrado" / "world-knowledge.sqlite3"
        self._migrate(source_path, destination)

        # Abertura direta com outro id: recusada pela guarda de namespace.
        with self.assertRaisesRegex(
            ValueError, "outro experimento"
        ):
            WorldKnowledgeMemory(destination, experiment_id="exp-outro")
        gc.collect()
        self.assertEqual(_metadata(destination)["experiment_id"], "exp-migrado")

        # Fluxo gerenciado com outro id sobre uma CÓPIA do banco migrado:
        # create recusado, sem sessão, carimbo intacto (a cópia não lava a
        # proveniência — nem a de um banco migrado).
        other_path = self.root / "runs" / "exp-outro" / "world-knowledge.sqlite3"
        other_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(destination, other_path)
        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-outro",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertFalse(created["ok"], created)
        self.assertEqual(created["error"]["type"], "ValueError")
        self.assertIn("outro experimento", created["error"]["message"])
        self.assertNotIn("exp-outro", self.service._sessions)
        self.assertEqual(_metadata(other_path)["experiment_id"], "exp-migrado")

        # Re-migração para outro id sobre o mesmo destino: nunca re-carimbo,
        # nunca sobrescrita.
        with self.assertRaisesRegex(MigrationError, "não é a mesma migração"):
            migrate_world_knowledge(
                source_path, destination,
                target_experiment_id="exp-outro",
                source_experiment_id="exp-antigo",
                operator="operador-teste",
            )
        self.assertEqual(_metadata(destination)["experiment_id"], "exp-migrado")

    def test_migration_is_operator_only_not_in_managed_flow(self):
        """A migração é só do operador: nenhum fluxo gerenciado a importa."""
        repo_root = Path(__file__).resolve().parent.parent
        src_root = repo_root / "src"
        python_files = sorted(src_root.rglob("*.py"))
        mentioning = [
            path for path in python_files
            if "migrate_world_knowledge" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(
            [str(path.relative_to(repo_root)) for path in mentioning],
            ["src/neural_link_game/lab/migrate_world_knowledge.py"],
        )
        # Em particular: o fluxo gerenciado não a conhece.
        for module_path in (
            "src/neural_link_game/service/core_service.py",
            "src/neural_link_game/memory/world_knowledge.py",
            "src/neural_link_game/__main__.py",
            "src/neural_link_game/service/android_entry.py",
        ):
            text = (repo_root / module_path).read_text(encoding="utf-8")
            self.assertNotIn("migrate_world_knowledge", text)
            self.assertNotIn("namespace_adoption", text)

        # E o fluxo gerenciado continua a recusar o legado sem migração.
        legacy_path = self.root / "runs" / "exp-novo" / "world-knowledge.sqlite3"
        _seed_legacy_world_knowledge(legacy_path, self.phase_map_id)
        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-novo",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertFalse(created["ok"], created)
        self.assertIn("retroativamente", created["error"]["message"])

    def test_cli_migrates_and_reports_json(self):
        """O CLI do operador migra e devolve o resultado em JSON."""
        repo_root = Path(__file__).resolve().parent.parent
        source_path = self.root / "legado-original.sqlite3"
        _seed_legacy_world_knowledge(source_path, self.phase_map_id)
        destination = self.root / "runs" / "exp-migrado" / "world-knowledge.sqlite3"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(repo_root / "src")
        completed = subprocess.run(
            [
                sys.executable, "-m",
                "neural_link_game.lab.migrate_world_knowledge",
                "--source", str(source_path),
                "--destination", str(destination),
                "--target-experiment-id", "exp-migrado",
                "--source-experiment-id", "exp-antigo",
                "--operator", "operador-cli",
                "--operator-note", "via CLI",
            ],
            capture_output=True, text=True, env=env, cwd=self.root,
            timeout=60,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report["target_experiment_id"], "exp-migrado")
        self.assertEqual(report["operator"], "operador-cli")
        self.assertFalse(report["already_migrated"])
        self.assertEqual(_metadata(destination)["experiment_id"], "exp-migrado")

        # Repetição via CLI: no-op (exit 0) e recusa de outro destino (exit 2).
        repeated = subprocess.run(
            [
                sys.executable, "-m",
                "neural_link_game.lab.migrate_world_knowledge",
                "--source", str(source_path),
                "--destination", str(destination),
                "--target-experiment-id", "exp-migrado",
                "--source-experiment-id", "exp-antigo",
                "--operator", "operador-cli",
            ],
            capture_output=True, text=True, env=env, cwd=self.root,
            timeout=60,
        )
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertTrue(json.loads(repeated.stdout)["already_migrated"])
        refused = subprocess.run(
            [
                sys.executable, "-m",
                "neural_link_game.lab.migrate_world_knowledge",
                "--source", str(source_path),
                "--destination", str(destination),
                "--target-experiment-id", "exp-outro",
                "--source-experiment-id", "exp-antigo",
                "--operator", "operador-cli",
            ],
            capture_output=True, text=True, env=env, cwd=self.root,
            timeout=60,
        )
        self.assertEqual(refused.returncode, 2)
        self.assertIn("erro:", refused.stderr)


if __name__ == "__main__":
    unittest.main()
