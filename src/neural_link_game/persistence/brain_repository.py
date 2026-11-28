"""Persistência atômica de redes neurais."""

import json
import os
import re
import tempfile
from pathlib import Path

from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.brain import NeuralNetwork


_BRAIN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class FileBrainRepository:
    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve()
        self.directory = self.root / "brains"

    def save(self, brain_id: str, brain: NeuralNetwork) -> Path:
        self._validate_id(brain_id)
        self.directory.mkdir(parents=True, exist_ok=True)
        destination = self.directory / f"{brain_id}.json"
        content = json.dumps(
            brain.to_dict(),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=self.directory,
                prefix=f".{brain_id}.",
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
            raise PersistenceError(f"Não foi possível salvar o cérebro: {exc}") from exc
        return destination

    def load(self, brain_id: str) -> NeuralNetwork:
        self._validate_id(brain_id)
        source = self.directory / f"{brain_id}.json"
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
            return NeuralNetwork.from_dict(data)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise PersistenceError(f"Não foi possível carregar o cérebro {brain_id!r}: {exc}") from exc

    @staticmethod
    def _validate_id(brain_id: str) -> None:
        if not _BRAIN_ID_PATTERN.fullmatch(brain_id):
            raise PersistenceError("brain_id contém caracteres não permitidos.")
