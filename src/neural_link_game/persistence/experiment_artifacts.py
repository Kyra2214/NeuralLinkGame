"""Artefatos duráveis de um experimento (Fase F — persistência e desempenho).

Causa raiz (forense 12×12, RELATORIO-CONSOLIDADO §2/§3 P1-4 e P3-2): a
memória coletiva SQLite e o run.log do experimento viviam em
``/tmp/nlg-12x12-memory`` (tmpfs) e **perderam-se** — com eles,
perderam-se a composição das 1.071 descobertas por tipo, os claims
órfãos, os candidatos nunca validados, o isolamento por ``experiment_id``
no banco real e qualquer recontagem por geração. Os dados que
sobreviveram (``results.json``/JSONL) não chegam para reproduzir nada:
sem genealogia/``parent_ids``, sem genomas, sem trajetória por tick e
sem o banco, a transmissão do vencedor e a diversidade ficaram NÃO
VERIFICÁVEIS. Os dados perdidos **não podem ser recuperados** — não há
fonte real deles — e este módulo existe para que a perda não se repita.

O que este módulo faz:

- **Um diretório durável único por experimento** (``output_dir``), com
  layout explícito e documentado: ``memory/collective.sqlite3`` (memória
  coletiva), ``memory/world-knowledge.sqlite3`` (memória do mundo),
  ``generations/`` (checkpoints com genomas + ``parent_ids`` +
  genealogia), ``run_logs/`` (diário de recuperação — o estado temporal
  da rodada) e ``episodes/episode-memory.sqlite3`` (trajetórias e eventos
  por episódio). Cada tipo de dado da Fase F tem a sua casa, e a casa é
  sempre o mesmo diretório durável.
- **Recusa de armazenamento efémero por padrão**: o diretório é verificado
  contra ``/proc/mounts`` e um ``tmpfs``/``ramfs`` é recusado com
  ``PersistenceError``, a menos que o operador declare explicitamente
  ``allow_ephemeral=True`` (e aceite a perda). A escolha do experimento
  12×12 — ``--memory-dir /tmp/...`` — passa a ser um erro, não um default.
- **Finalização com manifesto**: ``finalize()`` faz o checkpoint do WAL
  (sem ele, copiar o ``.sqlite3`` copia um banco incompleto), fecha a
  memória, e escreve ``manifest.json`` (escrita atómica + fsync) com
  SHA-256 e tamanhos dos ficheiros, contagens por tabela,
  ``knowledge_version``, estatísticas da memória e o estado do diário —
  o suficiente para verificar a integridade do pacote e reproduzir a
  rodada a partir dele.

O que este módulo NÃO faz: não recupera os artefatos perdidos do
experimento 12×12 (não há fonte), não move bancos já existentes
(``finalize()`` só os checkpointa e descreve), e não substitui os
repositórios — apenas os constrói no mesmo diretório durável.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from neural_link_game.core.errors import PersistenceError
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experiment_namespace import validate_experiment_id
from neural_link_game.persistence.experience_repository import (
    EpisodeMemoryRepository,
)
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)
from neural_link_game.persistence.run_recovery import RunRecoveryJournal


_EPHEMERAL_FILESYSTEMS = frozenset({"tmpfs", "ramfs"})
_MANIFEST_SCHEMA_VERSION = 1


def filesystem_type(path: str | Path) -> str | None:
    """Tipo do sistema de ficheiros que contém ``path`` (Linux, via ``/proc/mounts``).

    Devolve ``None`` quando não é possível determinar (sem ``/proc/mounts``
    ou sem ponto de montagem correspondente): nesse caso o chamador não
    pode provar que o local é efémero e deixa passar, documentado.
    """
    target = Path(path).expanduser().resolve()
    try:
        mounts = Path("/proc/mounts").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    best: tuple[int, str] | None = None
    for line in mounts:
        parts = line.split()
        if len(parts) < 3:
            continue
        mount_point = Path(parts[1].replace("\\040", " "))
        fstype = parts[2]
        if target == mount_point or mount_point in target.parents:
            depth = len(mount_point.parts)
            if best is None or depth > best[0]:
                best = (depth, fstype)
    return None if best is None else best[1]


def is_ephemeral_filesystem(path: str | Path) -> bool:
    """True quando ``path`` está num sistema de ficheiros efémero (tmpfs/ramfs)."""
    fstype = filesystem_type(path)
    return fstype is not None and fstype in _EPHEMERAL_FILESYSTEMS


def resolve_durable_directory(
    path: str | Path, *, allow_ephemeral: bool = False, create: bool = True
) -> Path:
    """Resolve e cria um diretório, recusando armazenamento efémero por padrão.

    Um diretório em tmpfs/ramfs perde todo o conteúdo no reinício (ou
    quando o tmpfs enche) — foi exatamente assim que o SQLite da memória
    coletiva e o run.log do experimento 12×12 se perderam. Com
    ``allow_ephemeral=True`` o operador declara que aceita a perda; sem
    ele, a recusa é um ``PersistenceError`` com o caminho e o tipo do
    sistema de ficheiros. Com ``create=False`` só valida, sem criar —
    para caminhos que só devem existir depois de todas as recusas.
    """
    if not isinstance(allow_ephemeral, bool):
        raise TypeError("allow_ephemeral deve ser booleano.")
    if not isinstance(create, bool):
        raise TypeError("create deve ser booleano.")
    resolved = Path(path).expanduser().resolve()
    fstype = filesystem_type(resolved)
    if (
        fstype is not None
        and fstype in _EPHEMERAL_FILESYSTEMS
        and not allow_ephemeral
    ):
        raise PersistenceError(
            f"Diretório de artefatos em sistema de ficheiros efémero "
            f"({fstype}): {resolved}. Dados de experimento perdem-se no "
            f"reinício — use um diretório durável ou declare "
            f"allow_ephemeral=True se aceitar a perda."
        )
    if create:
        resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_entry(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
    }


class ExperimentArtifacts:
    """Layout durável único dos artefatos de um experimento.

    ``output_dir`` é o diretório do experimento; tudo o resto vive
    dentro dele. Os construtores abaixo devolvem os mesmos repositórios
    que o ``CoreService`` já usava (checkpoints, memória episódica,
    diário, memória coletiva), só que construídos sobre o mesmo
    diretório durável e verificado — em vez de cada um por si, com o
    risco de um deles ir parar a um tmpfs.
    """

    SCHEMA_VERSION = _MANIFEST_SCHEMA_VERSION

    def __init__(
        self,
        output_dir: str | Path,
        experiment_id: str,
        *,
        allow_ephemeral: bool = False,
    ) -> None:
        validate_experiment_id(experiment_id)
        if not isinstance(experiment_id, str) or not experiment_id.strip():
            raise ValueError("experiment_id deve ser texto não vazio.")
        self.output_dir = resolve_durable_directory(
            output_dir, allow_ephemeral=allow_ephemeral
        )
        self.experiment_id = experiment_id

    # ------------------------------------------------------------ layout
    @property
    def memory_dir(self) -> Path:
        return self.output_dir / "memory"

    @property
    def collective_path(self) -> Path:
        return self.memory_dir / "collective.sqlite3"

    @property
    def world_knowledge_path(self) -> Path:
        return self.memory_dir / "world-knowledge.sqlite3"

    @property
    def episodes_path(self) -> Path:
        return self.output_dir / "episodes" / "episode-memory.sqlite3"

    @property
    def manifest_path(self) -> Path:
        return self.output_dir / "manifest.json"

    # ------------------------------------------------------------ repositórios
    def collective_memory(
        self, *, persistent_connection: bool = True
    ) -> CollectiveMemory:
        """Memória coletiva do experimento, no diretório durável."""
        return CollectiveMemory(
            self.collective_path,
            experiment_id=self.experiment_id,
            persistent_connection=persistent_connection,
        )

    def checkpoint_repository(self) -> FileGenerationCheckpointRepository:
        """Checkpoints de geração (genomas + ``parent_ids`` + genealogia)."""
        return FileGenerationCheckpointRepository(
            self.output_dir, experiment_id=self.experiment_id
        )

    def recovery_journal(
        self, run_id: str | None = None
    ) -> RunRecoveryJournal:
        """Diário de recuperação — o estado temporal da rodada."""
        return RunRecoveryJournal(
            self.output_dir, run_id=run_id or self.experiment_id
        )

    def episode_memory_repository(self) -> EpisodeMemoryRepository:
        """Memória episódica (trajetórias e eventos por episódio)."""
        return EpisodeMemoryRepository(
            self.episodes_path, experiment_id=self.experiment_id
        )

    # ------------------------------------------------------------ medição
    def collect_persistence_metrics(
        self,
        collective_memory: CollectiveMemory | None = None,
    ) -> dict[str, Any]:
        """Métricas de persistência para o manifesto (e para o operador).

        Sem ``collective_memory``, descreve só os ficheiros em disco
        (tamanhos e hashes); com ela, inclui contagens por tabela,
        ``knowledge_version`` e as estatísticas de transações/rodadas.
        A leitura da versão é feita ANTES do hash dos ficheiros: a
        primeira leitura da versão escreve a linha guardada no banco —
        se o hash fosse calculado antes, o manifesto descreveria o
        ficheiro anterior à escrita.
        """
        collective: dict[str, Any] = {"path": str(self.collective_path)}
        if collective_memory is not None:
            collective.update({
                "table_counts": collective_memory.table_counts(),
                "database_size_bytes": collective_memory.database_size_bytes(),
                "knowledge_version": collective_memory.knowledge_version,
                "stats": collective_memory.stats(),
            })
        collective.update({
            "file": _file_entry(self.collective_path),
            "wal": _file_entry(Path(str(self.collective_path) + "-wal")),
        })
        try:
            checkpoints = [
                {
                    "checkpoint_id": item["checkpoint_id"],
                    "valid": item["valid"],
                    "generation": item.get("generation"),
                }
                for item in self.checkpoint_repository().list_checkpoints()
            ]
        except Exception as exc:  # o manifesto regista o erro, não falha
            checkpoints = [{"error": str(exc)}]
        try:
            journal_state = self.recovery_journal().read()
        except Exception as exc:  # noqa: BLE001 - o manifesto regista o erro
            journal_state = {"error": str(exc)}
        return {
            "collective": collective,
            "checkpoints": checkpoints,
            "journal": journal_state,
            "world_knowledge": _file_entry(self.world_knowledge_path),
            "episode_memory": _file_entry(self.episodes_path),
        }

    # ------------------------------------------------------------ finalização
    def finalize(
        self,
        *,
        collective_memory: CollectiveMemory | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Checkpoint do WAL + manifesto atómico dos artefatos.

        O checkpoint é obrigatório antes de qualquer cópia ou leitura
        externa do banco: sem ele, o conteúdo confirmado vive no
        ficheiro ``-wal`` e o ``.sqlite3`` sozinho está incompleto. O
        manifesto é escrito por publicação atómica (temporário + fsync +
        ``os.replace`` + fsync do diretório), como os checkpoints de
        geração. A memória coletiva é FECHADA no fim (o fecho é o que
        faz o checkpoint final do WAL): ``finalize()`` é o passo de
        encerramento da rodada — depois dele, a memória não é usada
        mais. Devolve o manifesto escrito.
        """
        checkpoint_info: dict[str, Any] = {"status": "skipped-no-memory"}
        if collective_memory is not None:
            try:
                # A primeira leitura da versão escreve a linha guardada;
                # fazê-la ANTES do checkpoint garante que o checkpoint a
                # inclui — e que nada escreve depois dele.
                collective_memory.knowledge_version
                checkpoint_info = dict(collective_memory.checkpoint())
                checkpoint_info["status"] = "ok"
            except Exception as exc:  # noqa: BLE001 - registado no manifesto
                checkpoint_info = {"status": "error", "error": str(exc)}
        manifest = {
            "kind": "neural_link_game_experiment_artifacts",
            "schema_version": self.SCHEMA_VERSION,
            "experiment_id": self.experiment_id,
            "artifacts_dir": str(self.output_dir),
            "finalized_at": datetime.now(timezone.utc).isoformat(),
            "layout": {
                "collective": "memory/collective.sqlite3",
                "world_knowledge": "memory/world-knowledge.sqlite3",
                "generations": "generations/",
                "run_logs": "run_logs/",
                "episode_memory": "episodes/episode-memory.sqlite3",
                "manifest": "manifest.json",
            },
            "wal_checkpoint": checkpoint_info,
            "persistence": self.collect_persistence_metrics(
                collective_memory=collective_memory
            ),
            "extra": dict(extra or {}),
        }
        # Fechar a memória ANTES de escrever o manifesto: o fecho faz o
        # checkpoint final do WAL e, com o checkpoint já feito e sem
        # escritas depois dele, não altera o ficheiro — o hash do
        # manifesto continua a descrever o ficheiro final. Só se fecha
        # quando o checkpoint correu bem (dentro de uma rodada, o
        # checkpoint falha e fechar confirmaria trabalho parcial).
        if collective_memory is not None and checkpoint_info.get("status") == "ok":
            try:
                collective_memory.close()
            except Exception:  # noqa: BLE001 - o manifesto já descreve o estado
                pass
        self.output_dir.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=self.output_dir,
                prefix=".manifest.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary.write(
                    json.dumps(manifest, ensure_ascii=False, indent=2)
                )
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, self.manifest_path)
            temporary_path = None
            if hasattr(os, "O_DIRECTORY"):
                descriptor = os.open(self.output_dir, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
        return manifest
