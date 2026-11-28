"""Repositório atômico para estados individuais."""

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.individual_state import IndividualStateCodec


_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class FileIndividualStateRepository:
    def __init__(self, project_root: str | Path) -> None:
        self.directory = Path(project_root).expanduser().resolve() / "individual_states"

    def save(self, state_id: str, individual: ModularIndividual) -> Path:
        self._validate_id(state_id)
        self.directory.mkdir(parents=True, exist_ok=True)
        destination = self.directory / f"{state_id}.json"
        document = IndividualStateCodec.capture(individual)
        content = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=self.directory,
                prefix=f".{state_id}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary.write(content)
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, destination)
        except OSError as exc:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise PersistenceError(f"Não foi possível salvar o estado individual: {exc}") from exc
        return destination

    def load(self, state_id: str) -> dict[str, Any]:
        self._validate_id(state_id)
        source = self.directory / f"{state_id}.json"
        try:
            document = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PersistenceError(f"Não foi possível carregar o estado {state_id!r}: {exc}") from exc
        if not isinstance(document, dict):
            raise PersistenceError("O estado individual salvo não é um objeto JSON.")
        return document

    def restore(self, state_id: str, individual: ModularIndividual) -> None:
        document = self.load(state_id)
        try:
            IndividualStateCodec.restore(individual, document)
        except (ValueError, KeyError, TypeError) as exc:
            raise PersistenceError(f"Estado individual incompatível: {exc}") from exc

    @staticmethod
    def _validate_id(state_id: str) -> None:
        if not _ID_PATTERN.fullmatch(state_id):
            raise PersistenceError("state_id contém caracteres não permitidos.")
