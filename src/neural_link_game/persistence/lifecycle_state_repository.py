"""Persistência atômica do estado temporal de um experimento."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


class LifecycleStateRepository:
    """Um arquivo por experimento; escrita atômica e leitura tolerante a ausência."""

    SCHEMA_VERSION = 1

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, state: dict[str, Any]) -> None:
        if not isinstance(state, dict):
            raise TypeError("state deve ser um objeto.")
        document = {"schema_version": self.SCHEMA_VERSION, "state": state}
        payload = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        with NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent, delete=False) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            temporary = Path(handle.name)
        os.replace(temporary, self.path)

    def load(self) -> dict[str, Any] | None:
        if not self.path.is_file():
            return None
        document = json.loads(self.path.read_text(encoding="utf-8"))
        if document.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("schema_version lifecycle incompatível.")
        state = document.get("state")
        if not isinstance(state, dict):
            raise ValueError("estado lifecycle inválido.")
        return state
