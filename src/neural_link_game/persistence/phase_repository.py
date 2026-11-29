"""Armazenamento local atômico de fases em JSON versionado."""

import os
import re
import tempfile
from pathlib import Path
from typing import Any

from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.persistence.phase_codec import decode_phase, encode_phase


_PHASE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class FilePhaseRepository:
    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve()
        self.phase_directory = self.root / "phases"

    def save(self, phase: PhaseDocument) -> Path:
        phase.validate()
        if not _PHASE_ID_PATTERN.fullmatch(phase.phase_id):
            raise PersistenceError("phase_id contém caracteres não permitidos.")
        self.phase_directory.mkdir(parents=True, exist_ok=True)
        destination = self.phase_directory / f"{phase.phase_id}.json"
        content = encode_phase(phase)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=self.phase_directory,
                prefix=f".{phase.phase_id}.",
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
            raise PersistenceError(f"Não foi possível salvar a fase: {exc}") from exc
        return destination

    def load(self, phase_id: str) -> PhaseDocument:
        if not _PHASE_ID_PATTERN.fullmatch(phase_id):
            raise PersistenceError("phase_id contém caracteres não permitidos.")
        source = self.phase_directory / f"{phase_id}.json"
        try:
            content = source.read_text(encoding="utf-8")
        except OSError as exc:
            raise PersistenceError(f"Não foi possível abrir a fase {phase_id!r}: {exc}") from exc
        phase = decode_phase(content)
        if phase.phase_id != phase_id:
            raise PersistenceError("O ID interno da fase não corresponde ao nome do arquivo.")
        return phase

    def list_phase_ids(self) -> tuple[str, ...]:
        if not self.phase_directory.exists():
            return ()
        return tuple(sorted(path.stem for path in self.phase_directory.glob("*.json")))
