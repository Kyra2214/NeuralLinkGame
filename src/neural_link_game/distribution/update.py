"""Planejamento e aplicação explícita de migrações não destrutivas do projeto."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from neural_link_game import __version__
from neural_link_game.core.errors import ProjectUpdateError
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.migrations import DocumentMigrationError, migrate_document
from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


@dataclass(frozen=True, slots=True)
class MigrationCandidate:
    relative_path: str
    kind: str
    source_schema: int
    target_schema: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.relative_path, "kind": self.kind,
            "source_schema": self.source_schema,
            "target_schema": self.target_schema,
        }


@dataclass(frozen=True, slots=True)
class UpdateIssue:
    severity: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "code": self.code, "message": self.message}


@dataclass(frozen=True, slots=True)
class ProjectUpdatePlan:
    project_root: Path
    application_version: str
    project_application_version: str | None
    project_schema_version: int | None
    migration_candidates: tuple[MigrationCandidate, ...]
    issues: tuple[UpdateIssue, ...]

    @property
    def can_migrate(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_root": str(self.project_root),
            "application_version": self.application_version,
            "project_application_version": self.project_application_version,
            "project_schema_version": self.project_schema_version,
            "migration_candidates": [item.to_dict() for item in self.migration_candidates],
            "issues": [item.to_dict() for item in self.issues],
            "can_migrate": self.can_migrate,
            "automatic_application_update": False,
        }


class ProjectUpdatePlanner:
    """Inspeção somente leitura; não baixa, instala, migra nem altera dados."""

    def plan(self, project_root: str | Path) -> ProjectUpdatePlan:
        root = Path(project_root).expanduser().resolve()
        issues: list[UpdateIssue] = []
        candidates: list[MigrationCandidate] = []
        metadata_path = root / ".neural_link_game" / "project.json"
        project_version = None
        project_schema = None
        if not root.exists():
            issues.append(UpdateIssue("error", "project.missing", "Pasta do projeto não existe."))
        elif any(parent.is_symlink() for parent in (metadata_path, *metadata_path.parents)):
            issues.append(UpdateIssue("error", "project.metadata_symlink", "Caminho dos metadados contém link simbólico."))
        elif metadata_path.exists():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                if not isinstance(metadata, dict) or metadata.get("kind") != "neural-link-game-project":
                    raise ValueError("Formato de metadados desconhecido.")
                project_version = metadata.get("application_version")
                project_schema = metadata.get("schema_version")
                if project_schema != 1:
                    issues.append(UpdateIssue(
                        "error", "project.schema_unsupported",
                        f"Schema do projeto não suportado: {project_schema!r}.",
                    ))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                issues.append(UpdateIssue("error", "project.metadata_invalid", str(exc)))
        else:
            issues.append(UpdateIssue(
                "warning", "project.uninitialized",
                "Projeto sem .neural_link_game/project.json; inicialize antes de atualizar.",
            ))

        search_roots = (root / "checkpoints", root / "experiments")
        for base in search_roots:
            if not base.exists():
                continue
            if base.is_symlink():
                issues.append(UpdateIssue("error", "project.data_symlink", f"Área de dados é link: {base}"))
                continue
            for path in sorted(base.rglob("*.json")):
                if path.is_symlink():
                    issues.append(UpdateIssue("error", "project.file_symlink", f"Arquivo é link: {path}"))
                    continue
                try:
                    relative = path.relative_to(root).as_posix()
                    document = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(document, dict):
                        continue
                    kind, version = document.get("kind"), document.get("schema_version")
                    candidate = None
                    if kind == "generation_checkpoint" and version == 1:
                        candidate = MigrationCandidate(relative, kind, 1, 2)
                    elif kind == "individual_snapshot" and version == 1:
                        candidate = MigrationCandidate(relative, kind, 1, 2)
                    elif kind in {"generation_checkpoint", "individual_snapshot"} and version != 2:
                        issues.append(UpdateIssue(
                            "error", "migration.unsupported",
                            f"{relative}: sem migração registrada para schema {version!r}.",
                        ))
                    if candidate is not None:
                        migrated_path = (
                            root / ".neural_link_game" / "migrations"
                            / f"{relative}.v{candidate.target_schema}.json"
                        )
                        if any(parent.is_symlink() for parent in (migrated_path, *migrated_path.parents)):
                            issues.append(UpdateIssue(
                                "error", "migration.destination_symlink",
                                f"Destino de migração contém link simbólico: {migrated_path}.",
                            ))
                        elif migrated_path.exists():
                            issues.append(UpdateIssue(
                                "warning", "migration.already_created",
                                f"Versão migrada já existe e foi preservada: {migrated_path}.",
                            ))
                        else:
                            candidates.append(candidate)
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    issues.append(UpdateIssue(
                        "warning", "project.json_unreadable", f"{path}: {exc}",
                    ))
        return ProjectUpdatePlan(
            root, __version__, project_version, project_schema,
            tuple(candidates), tuple(issues),
        )


class ProjectUpdateManager:
    """Aplica somente migrações selecionadas, preservando arquivos originais."""

    def __init__(self, planner: ProjectUpdatePlanner | None = None) -> None:
        self.planner = planner or ProjectUpdatePlanner()

    def apply_migrations(
        self,
        project_root: str | Path,
        selected_paths: tuple[str, ...],
        *,
        backup_path: str | Path | None = None,
    ) -> tuple[Path, ...]:
        if not selected_paths:
            raise ProjectUpdateError("Selecione explicitamente ao menos um arquivo para migrar.")
        if not Path(project_root).expanduser().exists():
            raise FileNotFoundError(f"O projeto não existe: {Path(project_root).expanduser()}")
        plan = self.planner.plan(project_root)
        if not plan.can_migrate:
            raise DocumentMigrationError("Projeto possui bloqueios; consulte o plano antes de migrar.")
        candidates = {item.relative_path: item for item in plan.migration_candidates}
        if len(selected_paths) != len(set(selected_paths)):
            raise ProjectUpdateError("Lista de migração contém caminhos duplicados.")
        unknown = set(selected_paths) - set(candidates)
        if unknown:
            absent = sorted(
                name for name in unknown if not (plan.project_root / name).exists()
            )
            if absent:
                raise FileNotFoundError(
                    "Arquivos de origem não encontrados: " + ", ".join(absent)
                )
            raise ProjectUpdateError("Arquivos não elegíveis para migração: " + ", ".join(sorted(unknown)))

        root = plan.project_root
        staged: list[tuple[Path, bytes]] = []
        for relative in selected_paths:
            source_candidate = root / relative
            if any(parent.is_symlink() for parent in (source_candidate, *source_candidate.parents)):
                raise ProjectUpdateError(f"Caminho de origem contém link simbólico: {relative}")
            source = source_candidate.resolve()
            if root != source and root not in source.parents:
                raise ProjectUpdateError(f"Caminho escapa do projeto: {relative}")
            document = json.loads(source.read_text(encoding="utf-8"))
            migrated = migrate_document(document)
            destination_root = root / ".neural_link_game" / "migrations"
            destination_candidate = destination_root / f"{relative}.v{candidates[relative].target_schema}.json"
            if any(parent.is_symlink() for parent in (destination_candidate, *destination_candidate.parents)):
                raise ProjectUpdateError("Caminho de destino da migração contém link simbólico.")
            destination = destination_candidate.resolve()
            if root != destination and root not in destination.parents:
                raise ProjectUpdateError("Destino de migração fora do projeto.")
            if destination.exists():
                raise FileExistsError(destination)
            encoded = json.dumps(
                migrated, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
            ).encode("utf-8") + b"\n"
            staged.append((destination, encoded))

        if backup_path is None:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            backup_path = root.parent / f"{root.name}-pre-update-{timestamp}.nlgbak"
        raw_backup = Path(backup_path).expanduser()
        if raw_backup.is_symlink():
            raise ProjectUpdateError("Destino do backup não pode ser link simbólico.")
        backup = raw_backup.resolve()
        if backup.exists():
            raise FileExistsError(backup)
        ProjectBackup(root).create(
            backup,
            directories=(
                "phases", "experiments", "checkpoints", "knowledge",
                "prefabs", "templates", ".neural_link_game",
            ),
        )

        written: list[Path] = []
        temporaries: list[Path] = []
        try:
            for destination, data in staged:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    "wb", dir=destination.parent, prefix=f".{destination.name}.",
                    suffix=".tmp", delete=False,
                ) as handle:
                    temporary = Path(handle.name)
                    temporaries.append(temporary)
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                link_or_copy_no_overwrite(temporary, destination)
                temporary.unlink(missing_ok=True)
                temporaries.remove(temporary)
                written.append(destination)
        except Exception:
            for temporary in temporaries:
                temporary.unlink(missing_ok=True)
            for destination in reversed(written):
                destination.unlink(missing_ok=True)
            raise
        return tuple(written)

    def restore_backup_to_new_project(
        self, backup_path: str | Path, destination: str | Path
    ) -> Path:
        """Restaura para uma nova pasta; nunca mescla nem sobrescreve um projeto existente."""
        import tempfile

        raw_target = Path(destination).expanduser()
        if raw_target.is_symlink():
            raise ProjectUpdateError("Destino de restauração não pode ser link simbólico.")
        target = raw_target.resolve()
        if target.exists():
            raise FileExistsError(target)
        # Valida o backup antes de criar qualquer pasta, para que uma origem
        # ausente ou inválida não deixe a pasta-pai do destino vazia.
        ProjectBackup(target).inspect(backup_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix=".nlg-rollback-", dir=target.parent
        ) as temporary:
            staging = Path(temporary) / "restored-project"
            staging.mkdir()
            ProjectBackup(staging).restore(backup_path, overwrite=False)
            if target.exists():
                raise FileExistsError(target)
            os.rename(staging, target)
        return target
