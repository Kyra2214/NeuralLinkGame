"""Atualização versionada e rollback não destrutivo de metadados do projeto."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any
import zipfile

from neural_link_game import __version__
from neural_link_game.distribution.project import ProjectInitializer
from neural_link_game.persistence.backup import ProjectBackup


PROJECT_SCHEMA_VERSION = 2
PROJECT_METADATA_RELATIVE = ".neural_link_game/project.json"
_BACKUP_DIRECTORIES = (
    "phases", "generations", "knowledge", "experiments",
    "checkpoints", ".neural_link_game",
)


class ProjectUpgradeError(ValueError):
    """Projeto não pode ser atualizado ou restaurado com segurança."""


class ProjectUpdater:
    """Atualiza metadados após backup e mantém dados científicos intactos.

    A migração v1→v2 altera apenas o manifesto do projeto. Migrações futuras
    de dados devem ser copy-on-write, mantendo os documentos originais.
    """

    def upgrade(
        self,
        project_root: str | Path,
        *,
        backup_path: str | Path | None = None,
    ) -> dict[str, Any]:
        root = Path(project_root).expanduser().resolve()
        metadata_path = root / PROJECT_METADATA_RELATIVE
        if not metadata_path.is_file() or metadata_path.is_symlink():
            raise ProjectUpgradeError("Projeto não inicializado ou manifesto inseguro.")
        metadata = ProjectInitializer._read_metadata(metadata_path)
        source_version = metadata.get("schema_version")
        if isinstance(source_version, bool) or not isinstance(source_version, int):
            raise ProjectUpgradeError("Versão do projeto inválida.")
        if source_version > PROJECT_SCHEMA_VERSION or source_version < 1:
            raise ProjectUpgradeError(
                f"Schema do projeto não suportado: {source_version}."
            )

        needs_schema_migration = source_version < PROJECT_SCHEMA_VERSION
        needs_version_update = metadata.get("application_version") != __version__
        if not needs_schema_migration and not needs_version_update:
            return {
                "changed": False,
                "backup_path": None,
                "metadata": metadata,
            }

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        if backup_path is None:
            backup = root.parent / f".{root.name}.backups" / f"pre-upgrade-{timestamp}.nlgbak"
        else:
            backup = Path(backup_path).expanduser().resolve()
        if root == backup or root in backup.parents:
            raise ProjectUpgradeError("O backup precisa ficar fora da pasta do projeto.")
        if backup.exists():
            raise FileExistsError(backup)

        ProjectBackup(root).create(backup, directories=_BACKUP_DIRECTORIES)
        updated = dict(metadata)
        if source_version == 1:
            updated = self._migrate_v1_to_v2(updated)
        updated["application_version"] = __version__
        updated["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_json_atomic(metadata_path, updated)
        return {
            "changed": True,
            "backup_path": backup,
            "metadata": updated,
        }

    def rollback(
        self,
        project_root: str | Path,
        backup_path: str | Path,
    ) -> dict[str, Any]:
        """Restaura somente o manifesto anterior; nunca reverte dados novos."""
        root = Path(project_root).expanduser().resolve()
        backup = Path(backup_path).expanduser().resolve()
        metadata_path = root / PROJECT_METADATA_RELATIVE
        manifest = ProjectBackup(root).inspect(backup)
        files = manifest.get("files", {})
        if PROJECT_METADATA_RELATIVE not in files:
            raise ProjectUpgradeError("Backup não contém o manifesto do projeto.")
        try:
            with zipfile.ZipFile(backup, "r") as archive:
                payload = json.loads(archive.read(PROJECT_METADATA_RELATIVE).decode("utf-8"))
        except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProjectUpgradeError(f"Não foi possível restaurar o manifesto: {exc}") from exc
        if (
            not isinstance(payload, dict)
            or payload.get("kind") != "neural-link-game-project"
            or payload.get("schema_version") not in {1, PROJECT_SCHEMA_VERSION}
        ):
            raise ProjectUpgradeError("Manifesto de projeto no backup não é suportado.")
        if metadata_path.is_symlink():
            raise ProjectUpgradeError("Manifesto atual não pode ser link simbólico.")
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_json_atomic(metadata_path, payload)
        return payload

    @staticmethod
    def _migrate_v1_to_v2(metadata: dict[str, Any]) -> dict[str, Any]:
        updated = dict(metadata)
        history = list(updated.get("migration_history", []))
        history.append({
            "from_schema": 1,
            "to_schema": 2,
            "migrated_at": datetime.now(timezone.utc).isoformat(),
            "operation": "project_metadata_only",
        })
        updated.update({
            "schema_version": 2,
            "migration_history": history,
            "supported_formats": {
                "phase": 1,
                "experiment": 1,
                "portable_bundle": 1,
            },
        })
        return updated

    @staticmethod
    def _write_json_atomic(path: Path, document: dict[str, Any]) -> None:
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n",
                dir=path.parent, prefix=f".{path.name}.", suffix=".tmp",
                delete=False,
            ) as handle:
                json.dump(document, handle, ensure_ascii=False, sort_keys=True, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
                temporary = Path(handle.name)
            os.replace(temporary, path)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
