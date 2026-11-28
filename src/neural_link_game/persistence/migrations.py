"""Migra documentos JSON versionados sem sobrescrever a origem."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any


class DocumentMigrationError(ValueError):
    """Documento não suportado ou inconsistente para migração."""


def _canonical_digest(document: dict[str, Any]) -> str:
    encoded = json.dumps(document, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def migrate_document(document: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise DocumentMigrationError("A raiz precisa ser um objeto JSON.")
    migrated = json.loads(json.dumps(document, ensure_ascii=False, allow_nan=False))
    kind, version = migrated.get("kind"), migrated.get("schema_version")
    if kind == "generation_checkpoint" and version == 1:
        required = {"checkpoint_id", "population_id", "generation", "phase_id",
                    "phase_revision", "simulation_config", "metadata", "members"}
        missing = required - migrated.keys()
        if missing:
            raise DocumentMigrationError("Checkpoint v1 incompleto: " + ", ".join(sorted(missing)))
        migrated["schema_version"] = 2
        migrated["payload_sha256"] = _canonical_digest(migrated)
        return migrated
    if kind == "individual_snapshot" and version == 1:
        body = migrated.get("body")
        if not isinstance(body, dict):
            raise DocumentMigrationError("Snapshot v1 não contém body válido.")
        defaults = {
            "type": "circle", "visual_width": 0.0, "visual_height": 0.0,
            "collider_width": 0.0, "collider_height": 0.0, "wheel_base": 0.0,
            "left_command": 0.0, "right_command": 0.0,
            "health_current": 3.0, "health_maximum": 3.0, "inventory_items": [],
        }
        for key, value in defaults.items():
            body.setdefault(key, value)
        migrated["schema_version"] = 2
        return migrated
    if kind in {"generation_checkpoint", "individual_snapshot"} and version == 2:
        return migrated
    raise DocumentMigrationError(
        f"Sem migração registrada para kind={kind!r}, schema_version={version!r}."
    )


def migrate_file(source: str | Path, destination: str | Path) -> Path:
    source_path = Path(source).expanduser().resolve()
    destination_path = Path(destination).expanduser().resolve()
    if source_path == destination_path:
        raise DocumentMigrationError("Origem e destino devem ser diferentes.")
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if destination_path.exists():
        raise FileExistsError(destination_path)
    try:
        original = json.loads(source_path.read_text(encoding="utf-8"))
        migrated = migrate_document(original)
        encoded = json.dumps(migrated, ensure_ascii=False, sort_keys=True,
                             indent=2, allow_nan=False) + "\n"
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        if isinstance(exc, DocumentMigrationError):
            raise
        raise DocumentMigrationError(f"Falha ao migrar {source_path}: {exc}") from exc
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=destination_path.parent,
            prefix=f".{destination_path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
            temporary = Path(handle.name)
        if destination_path.exists():
            raise FileExistsError(destination_path)
        os.replace(temporary, destination_path)
        if hasattr(os, "O_DIRECTORY"):
            descriptor = os.open(destination_path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
    except Exception:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise
    return destination_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Migração segura de documentos NeuralLinkGame")
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    print(migrate_file(args.source, args.destination))


if __name__ == "__main__":
    main()
