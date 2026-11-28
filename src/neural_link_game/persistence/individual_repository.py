"""Persistência atômica de snapshots individuais."""

import json
import os
import re
import tempfile
from pathlib import Path

from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.individual_snapshot import IndividualSnapshot


_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class FileIndividualRepository:
    def __init__(self, project_root: str | Path) -> None:
        self.directory = Path(project_root).expanduser().resolve() / "individuals"

    def save(self, snapshot: IndividualSnapshot) -> Path:
        if not _ID_PATTERN.fullmatch(snapshot.entity_id):
            raise PersistenceError("entity_id contém caracteres não permitidos.")
        self.directory.mkdir(parents=True, exist_ok=True)
        destination = self.directory / f"{snapshot.entity_id}.json"
        content = json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2, allow_nan=False)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=self.directory,
                prefix=f".{snapshot.entity_id}.",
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
            raise PersistenceError(f"Não foi possível salvar o indivíduo: {exc}") from exc
        return destination

    def load(self, entity_id: str) -> IndividualSnapshot:
        if not _ID_PATTERN.fullmatch(entity_id):
            raise PersistenceError("entity_id contém caracteres não permitidos.")
        source = self.directory / f"{entity_id}.json"
        try:
            snapshot = IndividualSnapshot.from_dict(json.loads(source.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise PersistenceError(f"Não foi possível carregar o indivíduo {entity_id!r}: {exc}") from exc
        if snapshot.entity_id != entity_id:
            raise PersistenceError("O ID interno do indivíduo não corresponde ao arquivo.")
        return snapshot
