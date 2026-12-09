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
    def __init__(
        self,
        project_root: str | Path,
        *,
        experiment_id: str | None = None,
        namespace: str | None = None,
        allow_legacy: bool = False,
    ) -> None:
        self.directory = Path(project_root).expanduser().resolve() / "individuals"
        self.experiment_id = experiment_id
        self.namespace = namespace
        self.allow_legacy = allow_legacy

    def save(self, snapshot: IndividualSnapshot) -> Path:
        if not _ID_PATTERN.fullmatch(snapshot.entity_id):
            raise PersistenceError("entity_id contém caracteres não permitidos.")
        self._validate_context(snapshot.experiment_id, snapshot.namespace)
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
        self._validate_context(snapshot.experiment_id, snapshot.namespace)
        return snapshot

    def _validate_context(self, experiment_id: str | None, namespace: str | None) -> None:
        # Módulo 27 (F5): um repositório sem contexto NÃO pode carregar um
        # documento com contexto — sem escopo próprio, ele não consegue
        # verificar se o namespace confere, e carregar seria herdar
        # conhecimento de outro experimento sem protesto. Só documentos
        # sem escopo (legados) passam num repositório sem escopo; quem
        # precisa ler dados de um experimento constrói o repositório COM
        # esse experimento (explícito). O caminho inverso continua como
        # antes: repositório com contexto recusa documento de outro
        # contexto, e documento legado sem ids só passa com allow_legacy.
        if self.experiment_id is None and self.namespace is None:
            if experiment_id is not None or namespace is not None:
                raise PersistenceError(
                    "Snapshot com experiment_id/namespace não pode ser "
                    "carregado por um repositório sem contexto; construa o "
                    "repositório com o experiment_id/namespace do snapshot."
                )
            return
        if experiment_id is None or namespace is None:
            if self.allow_legacy:
                return
            raise PersistenceError(
                "Snapshot legado sem experiment_id/namespace; use allow_legacy=True para leitura explícita."
            )
        if self.experiment_id is not None and experiment_id != self.experiment_id:
            raise PersistenceError("Snapshot pertence a outro experiment_id.")
        if self.namespace is not None and namespace != self.namespace:
            raise PersistenceError("Snapshot pertence a outro namespace.")
