"""Inicialização não destrutiva de projetos locais."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from neural_link_game import __version__


class ProjectInitializer:
    SCHEMA_VERSION = 2
    DIRECTORIES = (
        "phases",
        "experiments",
        "checkpoints",
        "knowledge",
        "prefabs",
        "templates",
        ".neural_link_game",
    )

    def initialize(
        self,
        project_root: str | Path,
        *,
        include_examples: bool = False,
    ) -> dict[str, Any]:
        root = Path(project_root).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        created_directories: list[Path] = []
        for relative in self.DIRECTORIES:
            directory = root / relative
            if directory.is_symlink():
                raise ValueError(f"Diretório do projeto não pode ser link simbólico: {directory}")
            if directory.exists() and not directory.is_dir():
                raise NotADirectoryError(f"O caminho reservado não é uma pasta: {directory}")
            if not directory.exists():
                directory.mkdir(parents=True)
                created_directories.append(directory)

        metadata_path = root / ".neural_link_game" / "project.json"
        if metadata_path.is_symlink():
            raise ValueError("Metadados do projeto não podem ser link simbólico.")
        created_metadata = False
        if metadata_path.exists():
            metadata = self._read_metadata(metadata_path)
        else:
            metadata = {
                "kind": "neural-link-game-project",
                "schema_version": self.SCHEMA_VERSION,
                "application_version": __version__,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "migration_history": [],
                "supported_formats": {
                    "phase": 1, "experiment": 1, "portable_bundle": 1,
                },
            }
            self._write_json_atomic(metadata_path, metadata)
            created_metadata = True

        example_files: tuple[Path, ...] = ()
        if include_examples:
            from neural_link_game.examples.__main__ import export_examples
            example_files = export_examples(root)

        return {
            "project_root": root,
            "created_directories": tuple(created_directories),
            "created_metadata": created_metadata,
            "metadata": metadata,
            "example_files": example_files,
        }

    @classmethod
    def _read_metadata(cls, path: Path) -> dict[str, Any]:
        try:
            metadata = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Metadados de projeto inválidos: {exc}") from exc
        if (
            not isinstance(metadata, dict)
            or metadata.get("kind") != "neural-link-game-project"
            or metadata.get("schema_version") not in {1, cls.SCHEMA_VERSION}
        ):
            raise ValueError("Tipo ou versão dos metadados do projeto não suportados.")
        return metadata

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
