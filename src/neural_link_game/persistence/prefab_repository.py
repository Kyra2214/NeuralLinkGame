"""Armazenamento seguro de prefabs de blocos do editor."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from neural_link_game.service.grid_phase import GridPhaseError, _block, _blocks_overlap

_PREFAB_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_MAX_BLOCKS = 2000
_MAX_SIDE = 2000


class PrefabRepositoryError(ValueError):
    """Erro de validação ou persistência de prefab."""


class FilePrefabRepository:
    SCHEMA_VERSION = 1

    def __init__(self, project_root: str | Path) -> None:
        self.directory = Path(project_root).expanduser().resolve() / "prefabs"
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, prefab_id: str) -> Path:
        if not isinstance(prefab_id, str) or not _PREFAB_ID.fullmatch(prefab_id):
            raise PrefabRepositoryError("prefab_id inválido.")
        return self.directory / f"{prefab_id}.json"

    @staticmethod
    def _validate(name: str, cols: Any, rows: Any, layers: Any, blocks: Any) -> dict[str, Any]:
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
            raise PrefabRepositoryError("O nome do prefab deve ter entre 1 e 80 caracteres.")
        for value, label in ((cols, "cols"), (rows, "rows")):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= _MAX_SIDE:
                raise PrefabRepositoryError(f"{label} deve ser inteiro entre 1 e {_MAX_SIDE}.")
        if not isinstance(layers, list) or not layers:
            raise PrefabRepositoryError("layers deve ser uma lista não vazia.")
        normalized_layers: list[dict[str, Any]] = []
        for index, layer in enumerate(layers):
            if not isinstance(layer, dict):
                raise PrefabRepositoryError(f"Camada {index + 1} inválida.")
            layer_id, layer_name = layer.get("layer_id"), layer.get("name")
            if not isinstance(layer_id, str) or not layer_id.strip():
                raise PrefabRepositoryError(f"Camada {index + 1}: layer_id inválido.")
            if not isinstance(layer_name, str) or not layer_name.strip():
                raise PrefabRepositoryError(f"Camada {index + 1}: name inválido.")
            normalized_layers.append({
                "layer_id": layer_id.strip(),
                "name": layer_name.strip(),
                "order": int(layer.get("order", index)),
                "visible": bool(layer.get("visible", True)),
                "locked": bool(layer.get("locked", False)),
            })
        layer_ids = {item["layer_id"] for item in normalized_layers}
        if len(layer_ids) != len(normalized_layers) or "default" not in layer_ids:
            raise PrefabRepositoryError("As camadas precisam ter IDs únicos e incluir 'default'.")
        if not isinstance(blocks, list) or not blocks or len(blocks) > _MAX_BLOCKS:
            raise PrefabRepositoryError(f"blocks deve conter entre 1 e {_MAX_BLOCKS} itens.")
        parsed = []
        try:
            parsed = [
                _block(item, index, cols, rows, layer_ids)
                for index, item in enumerate(blocks)
            ]
        except (GridPhaseError, TypeError, ValueError) as exc:
            raise PrefabRepositoryError(f"Bloco inválido no prefab: {exc}") from exc
        teleporter_pairs: dict[str, int] = {}
        for index, (raw, block) in enumerate(zip(blocks, parsed, strict=True)):
            if block.block_type == "teleporter":
                properties = raw.get("properties", {})
                if properties.get("target_entity_id"):
                    raise PrefabRepositoryError(
                        "Vínculos diretos de teletransportadores devem ser convertidos em pair_id antes de salvar o modelo."
                    )
                pair_id = properties.get("pair_id")
                if pair_id:
                    teleporter_pairs[pair_id] = teleporter_pairs.get(pair_id, 0) + 1
            if any(_blocks_overlap(block, other) for other in parsed[index + 1:]):
                raise PrefabRepositoryError("O prefab contém blocos sobrepostos.")
        invalid_pairs = [pair_id for pair_id, count in teleporter_pairs.items() if count != 2]
        if invalid_pairs:
            raise PrefabRepositoryError("Cada pair_id de teletransportador precisa aparecer exatamente duas vezes.")
        return {
            "name": name.strip(),
            "cols": cols,
            "rows": rows,
            "layers": normalized_layers,
            "blocks": blocks,
        }

    @staticmethod
    def _slug(name: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
        slug = re.sub(r"-+", "-", slug)[:64].rstrip("-")
        if not slug:
            raise PrefabRepositoryError("O nome não produz um ID de prefab válido.")
        return slug

    def list(self) -> list[dict[str, Any]]:
        entries = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                document = json.loads(path.read_text(encoding="utf-8"))
                if document.get("schema_version") != self.SCHEMA_VERSION:
                    continue
                entries.append({
                    "prefab_id": document["prefab_id"],
                    "name": document["name"],
                    "block_count": len(document["blocks"]),
                    "cols": document["cols"],
                    "rows": document["rows"],
                })
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return entries

    def save(
        self,
        *,
        name: str,
        cols: Any,
        rows: Any,
        layers: Any,
        blocks: Any,
        overwrite: bool = False,
    ) -> dict[str, Any]:
        payload = self._validate(name, cols, rows, layers, blocks)
        prefab_id = self._slug(payload["name"])
        path = self._path(prefab_id)
        if path.exists() and not overwrite:
            raise PrefabRepositoryError(
                f"O prefab {prefab_id!r} já existe; use overwrite=true para atualizá-lo."
            )
        document = {
            "schema_version": self.SCHEMA_VERSION,
            "prefab_id": prefab_id,
            **payload,
        }
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
        return {
            "prefab_id": prefab_id,
            "name": payload["name"],
            "block_count": len(payload["blocks"]),
            "saved": True,
        }

    def get(self, prefab_id: str) -> dict[str, Any]:
        path = self._path(prefab_id)
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise PrefabRepositoryError(f"Prefab inexistente: {prefab_id!r}.") from exc
        if document.get("schema_version") != self.SCHEMA_VERSION:
            raise PrefabRepositoryError("Versão de prefab não suportada.")
        return document

    def delete(self, prefab_id: str) -> None:
        path = self._path(prefab_id)
        try:
            path.unlink()
        except FileNotFoundError as exc:
            raise PrefabRepositoryError(f"Prefab inexistente: {prefab_id!r}.") from exc
