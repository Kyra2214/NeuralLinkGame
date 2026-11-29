"""Biblioteca de prefabs, templates, pacotes e metadados de projeto."""

from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Callable

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity, PhaseLayer
from neural_link_game.editor.model import PhaseEditorModel
from neural_link_game.persistence.phase_codec import encode_phase, PHASE_SCHEMA_VERSION
from neural_link_game.persistence.phase_repository import FilePhaseRepository


@dataclass(frozen=True, slots=True)
class PhaseThumbnail:
    phase_id: str
    name: str
    world_width: float
    world_height: float
    entity_count: int
    objective_count: int
    entity_types: tuple[str, ...]
    preview: tuple[dict[str, Any], ...]

    @classmethod
    def from_phase(cls, phase: PhaseDocument, *, maximum_entities: int = 80) -> "PhaseThumbnail":
        if isinstance(maximum_entities, bool) or not isinstance(maximum_entities, int) or maximum_entities < 1:
            raise ValueError("maximum_entities deve ser inteiro positivo.")
        entities = sorted(phase.entities, key=lambda item: (item.layer_id, item.entity_id))
        preview = tuple({
            "entity_type": item.entity_type,
            "x": item.transform.position.x / phase.world_width,
            "y": item.transform.position.y / phase.world_height,
            "rotation": item.transform.rotation_radians,
            "color": str(item.properties.get("color", "#697586")),
            "width": float(item.properties.get("width", item.properties.get("radius", 0.5) * 2)),
            "height": float(item.properties.get("height", item.properties.get("radius", 0.5) * 2)),
        } for item in entities[:maximum_entities])
        return cls(
            phase_id=phase.phase_id,
            name=phase.name,
            world_width=phase.world_width,
            world_height=phase.world_height,
            entity_count=len(entities),
            objective_count=len(phase.objectives.objectives),
            entity_types=tuple(sorted({item.entity_type for item in entities})),
            preview=preview,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase_id": self.phase_id,
            "name": self.name,
            "world_width": self.world_width,
            "world_height": self.world_height,
            "entity_count": self.entity_count,
            "objective_count": self.objective_count,
            "entity_types": list(self.entity_types),
            "preview": [dict(item) for item in self.preview],
        }


class PhaseMigrationRegistry:
    """Registro explícito de migrações encadeadas entre schemas de fase."""

    def __init__(self, current_version: int = 1) -> None:
        if isinstance(current_version, bool) or not isinstance(current_version, int) or current_version < 1:
            raise ValueError("current_version deve ser inteiro positivo.")
        self.current_version = current_version
        self._migrations: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}

    def register(self, source_version: int, migration: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        if isinstance(source_version, bool) or not isinstance(source_version, int) or source_version < 1:
            raise ValueError("source_version deve ser inteiro positivo.")
        if source_version >= self.current_version:
            raise ValueError("A migração precisa apontar para uma versão anterior à atual.")
        if source_version in self._migrations:
            raise ValueError("Já existe migração registrada para esta versão.")
        if not callable(migration):
            raise TypeError("migration deve ser chamável.")
        self._migrations[source_version] = migration

    def migrate(self, payload: dict[str, Any], source_version: int) -> dict[str, Any]:
        if isinstance(source_version, bool) or not isinstance(source_version, int):
            raise ValueError("source_version deve ser inteiro.")
        if source_version > self.current_version or source_version < 1:
            raise ValueError(f"Schema de fase não suportado: {source_version}.")
        result = deepcopy(payload)
        version = source_version
        while version < self.current_version:
            migration = self._migrations.get(version)
            if migration is None:
                raise ValueError(f"Migração ausente do schema {version} para {version + 1}.")
            result = migration(result)
            if not isinstance(result, dict):
                raise TypeError("Migração deve retornar um objeto.")
            version += 1
            result["schema_version"] = version
        return result


class PhasePackageManager:
    def __init__(self, migrations: PhaseMigrationRegistry | None = None) -> None:
        self.migrations = migrations or PhaseMigrationRegistry()

    def export_phase(self, phase: PhaseDocument, destination: str | Path) -> Path:
        phase.validate()
        path = Path(destination).expanduser().resolve()
        self._atomic_write(path, encode_phase(phase))
        return path

    def import_phase(self, source: str | Path) -> PhaseDocument:
        path = Path(source).expanduser().resolve()
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError("Arquivo de fase deve conter um objeto JSON.")
        if "kind" in document:
            if document.get("kind") != "phase":
                raise ValueError("O pacote importado não é uma fase.")
            version = document.get("schema_version")
            payload = document.get("payload")
            if not isinstance(version, int) or isinstance(version, bool):
                raise ValueError("schema_version ausente ou inválido.")
            if not isinstance(payload, dict):
                raise ValueError("payload de fase ausente ou inválido.")
        else:
            payload = document
            version = payload.get("schema_version", PHASE_SCHEMA_VERSION)
        migrated = self.migrations.migrate(payload, version)
        phase = PhaseDocument.from_dict(migrated)
        if phase.schema_version != self.migrations.current_version:
            raise ValueError("Schema do payload diverge da versão atual após migração.")
        phase.validate()
        return phase

    def import_into_repository(
        self,
        source: str | Path,
        repository: FilePhaseRepository,
        *,
        overwrite: bool = False,
    ) -> Path:
        phase = self.import_phase(source)
        if not overwrite and phase.phase_id in repository.list_phase_ids():
            raise FileExistsError(f"A fase {phase.phase_id!r} já existe no projeto.")
        return repository.save(phase)

    @staticmethod
    def _atomic_write(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n",
                dir=path.parent, prefix=f".{path.name}.", suffix=".tmp",
                delete=False,
            ) as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
                temporary = Path(handle.name)
            os.replace(temporary, path)
        except OSError:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise


class PrefabLibrary:
    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve() / "prefabs"

    def save(
        self,
        phase: PhaseDocument,
        entity_ids: set[str] | tuple[str, ...] | list[str],
        *,
        prefab_id: str,
        name: str,
        description: str = "",
    ) -> Path:
        if not prefab_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in prefab_id):
            raise ValueError("prefab_id deve conter somente letras, números, '_' ou '-'.")
        selected_ids = set(entity_ids)
        selected = [deepcopy(item) for item in phase.entities if item.entity_id in selected_ids]
        if not selected:
            raise ValueError("Selecione ao menos uma entidade para criar um prefab.")
        layer_ids = {item.layer_id for item in selected}
        layers = [deepcopy(layer) for layer in phase.layers if layer.layer_id in layer_ids]
        document = PhaseDocument(
            phase_id=f"prefab-{prefab_id}",
            name=name,
            width_cells=phase.width_cells,
            height_cells=phase.height_cells,
            cell_width=phase.cell_width,
            cell_height=phase.cell_height,
            layers=layers or [PhaseLayer("default", "Default")],
            entities=selected,
            metadata={"prefab": True, "description": description},
        )
        document.validate()
        path = self.root / f"{prefab_id}.json"
        PhasePackageManager._atomic_write(path, encode_phase(document))
        return path

    def load(self, prefab_id: str) -> PhaseDocument:
        if not prefab_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in prefab_id):
            raise ValueError("prefab_id inválido.")
        path = self.root / f"{prefab_id}.json"
        phase = decode_phase(path.read_text(encoding="utf-8"))
        phase.validate()
        return phase

    def instantiate(
        self,
        model: PhaseEditorModel,
        prefab_id: str,
        *,
        offset_x: float = 1.0,
        offset_y: float = 1.0,
    ) -> tuple[str, ...]:
        prefab = self.load(prefab_id)
        return model.instantiate_entities(
            prefab.entities,
            offset=Vector2(offset_x, offset_y),
        )

    def list_prefabs(self) -> tuple[str, ...]:
        if not self.root.exists():
            return ()
        return tuple(sorted(item.stem for item in self.root.glob("*.json")))


class PhaseTemplateRepository:
    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve() / "templates"

    def save(self, phase: PhaseDocument, template_id: str) -> Path:
        if not template_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in template_id):
            raise ValueError("template_id inválido.")
        template = deepcopy(phase)
        template.phase_id = f"template-{template_id}"
        template.name = f"Template: {phase.name}"
        template.revision = 1
        template.validate()
        path = self.root / f"{template_id}.json"
        PhasePackageManager._atomic_write(path, encode_phase(template))
        return path

    def load(self, template_id: str, *, phase_id: str, name: str | None = None) -> PhaseDocument:
        if not template_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in template_id):
            raise ValueError("template_id inválido.")
        phase = decode_phase((self.root / f"{template_id}.json").read_text(encoding="utf-8"))
        phase.phase_id = phase_id
        if name:
            phase.name = name
        else:
            phase.name = phase.name.removeprefix("Template: ")
        phase.revision = 1
        phase.validate()
        return phase

    def list_templates(self) -> tuple[str, ...]:
        if not self.root.exists():
            return ()
        return tuple(sorted(item.stem for item in self.root.glob("*.json")))


class PhaseProjectIndex:
    """Metadados de organização independentes do documento de fase."""

    def __init__(self, project_root: str | Path) -> None:
        self.path = Path(project_root).expanduser().resolve() / ".neural_link_game" / "phase_index.json"
        self._entries: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("phases", {}), dict):
                raise ValueError("Índice de projeto inválido.")
            self._entries = payload.get("phases", {})

    def assign(
        self,
        phase_id: str,
        *,
        folder: str = "",
        category: str = "",
        tags: tuple[str, ...] = (),
        description: str = "",
    ) -> None:
        if not phase_id:
            raise ValueError("phase_id não pode ser vazio.")
        if not isinstance(folder, str) or Path(folder).is_absolute() or ".." in Path(folder.replace("\\", "/")).parts:
            raise ValueError("folder deve ser um caminho relativo seguro.")
        self._entries[phase_id] = {
            "folder": folder,
            "category": category,
            "tags": sorted(set(tags)),
            "description": description,
        }
        self._save()

    def find(self, *, folder: str | None = None, category: str | None = None,
             tag: str | None = None) -> tuple[str, ...]:
        results = []
        for phase_id, metadata in self._entries.items():
            if folder is not None and metadata.get("folder", "") != folder:
                continue
            if category is not None and metadata.get("category", "") != category:
                continue
            if tag is not None and tag not in metadata.get("tags", []):
                continue
            results.append(phase_id)
        return tuple(sorted(results))

    def metadata(self, phase_id: str) -> dict[str, Any]:
        return deepcopy(self._entries.get(phase_id, {}))

    def _save(self) -> None:
        PhasePackageManager._atomic_write(
            self.path,
            json.dumps({"schema_version": 1, "phases": self._entries},
                       ensure_ascii=False, indent=2, allow_nan=False),
        )
