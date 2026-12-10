"""Migração explícita de banco de conhecimento do mundo (D-5, Fase B §8.3).

Ferramenta de operador, fora do fluxo gerenciado: nunca é chamada por
``CoreService``, ``handle``, ``android_entry`` ou qualquer fluxo automático,
e nenhum desses módulos importa este ficheiro. A abertura normal continua a
recusar bancos legados com histórico (a adoção retroativa de namespace
continua proibida); só esta ferramenta, invocada deliberadamente por um
operador, pode dar a um banco legado com histórico um novo ``experiment_id``.

Contrato cumprido (Fase B §8.3 / Fase F §6):

1. Ferramenta de operador (função + CLI ``python -m``), fora do fluxo
   gerenciado.
2. Proveniência atestada, não verificada: o operador declara a origem
   (experimento de origem e motivo); a ferramenta regista a declaração — não
   afirma uma proveniência que o banco não prova.
3. Cópia validada, sem sobrescrever o original: lê a origem por snapshot
   consistente (API de backup do SQLite, cf.
   ``ProjectBackup._read_consistent_bytes``), escreve num ficheiro NOVO,
   verifica ``sha256`` e contagens por tabela antes/depois; o original fica
   intacto. Nota honesta: ``sha256_before`` é o hash do snapshot consistente
   (os bytes exactos copiados para o destino antes do carimbo), não o hash
   do ficheiro de origem — a API de backup reconstrói a imagem do ficheiro
   e os contadores de cabeçalho diferem dos do ficheiro vivo, embora o
   conteúdo lógico seja idêntico (verificado pelas contagens por tabela).
4. Marca de adoção em metadata: além de ``experiment_id``, grava
   ``namespace_adoption`` com origem declarada, data, hashes e operador — a
   adoção fica distinguível de um banco nativo para sempre.
5. Idempotência: re-executar a mesma migração sobre um destino já migrado é
   um no-op registado (nunca re-carimbo); qualquer outro destino existente é
   recusa explícita, nunca sobrescrita.
6. Log: cada migração regista origem, destino, hashes e operador (JSON-lines).
7. Teste de contaminação associado: a migração válida conserva a origem dos
   registos (D-5), provado em ``tests/test_f317_migration_contamination.py``
   e ``tests/test_f317_explicit_migration.py``.

Limites: migra um único ficheiro de banco de conhecimento do mundo (o caso
em que o chat partilha o mesmo ficheiro). Um banco cuja origem já pertence a
outro experimento nunca é re-migrado para um terceiro. Um banco sem histórico
não precisa de migração — a abertura normal carimba bancos vazios.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

_METADATA_TABLE = "world_knowledge_metadata"
_EXPERIMENT_ID_KEY = "experiment_id"
_ADOPTION_KEY = "namespace_adoption"

# As mesmas tabelas de histórico que a guarda de namespace usa para decidir
# se um banco sem carimbo pode receber um experiment_id (cf. a abertura
# normal: um banco com histórico nunca recebe carimbo retroativamente).
_HISTORY_TABLES = (
    "cell_observations",
    "collective_messages",
    "world_knowledge_operations",
)


class MigrationError(ValueError):
    """Recusa explícita da migração (nunca adoção silenciosa)."""


@dataclass(frozen=True)
class MigrationResult:
    """Resultado de uma migração (ou da repetição idempotente dela)."""

    source: Path
    destination: Path
    source_experiment_id: str
    target_experiment_id: str
    operator: str
    operator_note: str
    sha256_before: str
    sha256_after: str
    table_counts: dict[str, int]
    source_already_stamped: bool
    already_migrated: bool
    migrated_at: str
    log_path: Path

    def to_dict(self) -> dict:
        data = asdict(self)
        data["source"] = str(self.source)
        data["destination"] = str(self.destination)
        data["log_path"] = str(self.log_path)
        return data


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_text(value: str | None, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MigrationError(f"{name} deve ser texto não vazio.")
    return value.strip()


def _read_consistent_bytes(source: Path) -> bytes:
    """Snapshot consistente da origem via API de backup do SQLite.

    Espelha ``ProjectBackup._read_consistent_bytes``: abre a origem só para
    leitura e copia o conteúdo confirmado (incluindo o que está no WAL) para
    um ficheiro temporário, sem tocar nos bytes da origem.
    """
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=source.suffix, delete=False
        ) as handle:
            temporary_path = Path(handle.name)
        origin = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
        snapshot = sqlite3.connect(temporary_path)
        try:
            origin.backup(snapshot)
            snapshot.commit()
        finally:
            snapshot.close()
            origin.close()
        return temporary_path.read_bytes()
    except sqlite3.Error as exc:
        raise MigrationError(
            f"Origem não é um banco SQLite legível: {source} ({exc})"
        ) from exc
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _table_counts(connection: sqlite3.Connection) -> dict[str, int]:
    tables = [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    return {
        table: connection.execute(
            f"SELECT COUNT(*) FROM \"{table}\""
        ).fetchone()[0]
        for table in tables
    }


def _read_metadata(connection: sqlite3.Connection) -> dict[str, str]:
    exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (_METADATA_TABLE,),
    ).fetchone()
    if exists is None:
        raise MigrationError(
            "Origem não é um banco de conhecimento do mundo: falta a tabela "
            f"{_METADATA_TABLE}. Abra-o uma vez sem identidade para "
            "inicializar o esquema e volte a tentar."
        )
    return {
        str(row[0]): str(row[1])
        for row in connection.execute(
            f"SELECT key, value FROM {_METADATA_TABLE}"
        )
    }


def _has_history(connection: sqlite3.Connection) -> bool:
    for table in _HISTORY_TABLES:
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone()
        if exists is not None and connection.execute(
            f"SELECT 1 FROM {table} LIMIT 1"
        ).fetchone() is not None:
            return True
    return False


def _append_log(log_path: Path, entry: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True, ensure_ascii=False))
        handle.write("\n")


def _adoption_mark(
    *,
    source_experiment_id: str,
    target_experiment_id: str,
    source_path: Path,
    sha256_before: str,
    operator: str,
    operator_note: str,
    source_already_stamped: bool,
    at: str,
) -> dict:
    return {
        "source": "operator-migration",
        "at": at,
        "source_experiment_id": source_experiment_id,
        "source_path": str(source_path),
        "target_experiment_id": target_experiment_id,
        "sha256_before": sha256_before,
        "operator": operator,
        "operator_note": operator_note,
        "source_already_stamped": source_already_stamped,
    }


def migrate_world_knowledge(
    source: str | Path,
    destination: str | Path,
    *,
    target_experiment_id: str,
    source_experiment_id: str,
    operator: str,
    operator_note: str = "",
    log_path: str | Path | None = None,
) -> MigrationResult:
    """Migra explicitamente um banco legado com histórico para um novo id.

    A origem nunca é alterada; o destino é sempre um ficheiro novo (a
    repetição da mesma migração é um no-op registado). A origem declarada é
    atestada pelo operador, não verificada pelo banco.
    """
    source_path = Path(source).expanduser().resolve()
    destination_path = Path(destination).expanduser().resolve()
    target_id = _require_text(target_experiment_id, "target_experiment_id")
    declared_source_id = _require_text(
        source_experiment_id, "source_experiment_id"
    )
    operator_name = _require_text(operator, "operator")
    note = operator_note if isinstance(operator_note, str) else ""
    resolved_log = (
        Path(log_path).expanduser().resolve()
        if log_path is not None
        else destination_path.parent / "world-knowledge-migration-log.jsonl"
    )

    if not source_path.is_file():
        raise MigrationError(f"Origem não existe ou não é ficheiro: {source_path}")
    if source_path == destination_path:
        raise MigrationError(
            "Destino deve ser um ficheiro novo, diferente da origem."
        )

    snapshot = _read_consistent_bytes(source_path)
    sha256_before = hashlib.sha256(snapshot).hexdigest()

    # A repetição idempotente decide-se antes de qualquer escrita: um destino
    # já migrado com a mesma origem, o mesmo destino e o mesmo operador
    # declarado é um no-op registado, nunca um re-carimbo.
    if destination_path.exists():
        if not destination_path.is_file():
            raise MigrationError(
                f"Destino existe e não é ficheiro: {destination_path}"
            )
        try:
            with sqlite3.connect(destination_path) as connection:
                existing = _read_metadata(connection)
        except sqlite3.Error as exc:
            raise MigrationError(
                f"Destino existente não é um banco SQLite legível: "
                f"{destination_path} ({exc})"
            ) from exc
        mark_raw = existing.get(_ADOPTION_KEY)
        if mark_raw is not None:
            try:
                mark = json.loads(mark_raw)
            except (ValueError, TypeError):
                mark = None
            if (
                isinstance(mark, dict)
                and mark.get("source") == "operator-migration"
                and mark.get("sha256_before") == sha256_before
                and mark.get("target_experiment_id") == target_id
                and mark.get("source_experiment_id") == declared_source_id
            ):
                with sqlite3.connect(destination_path) as connection:
                    counts = _table_counts(connection)
                result = MigrationResult(
                    source=source_path,
                    destination=destination_path,
                    source_experiment_id=declared_source_id,
                    target_experiment_id=target_id,
                    operator=operator_name,
                    operator_note=note,
                    sha256_before=sha256_before,
                    sha256_after=hashlib.sha256(
                        destination_path.read_bytes()
                    ).hexdigest(),
                    table_counts=counts,
                    source_already_stamped=bool(
                        mark.get("source_already_stamped")
                    ),
                    already_migrated=True,
                    migrated_at=mark.get("at", ""),
                    log_path=resolved_log,
                )
                entry = result.to_dict()
                entry["event"] = "already_migrated"
                try:
                    _append_log(resolved_log, entry)
                except OSError as exc:
                    raise MigrationError(
                        "Migração já executada (destino intacto), mas o "
                        f"log não pôde ser escrito: {resolved_log} ({exc})"
                    ) from exc
                return result
        raise MigrationError(
            "Destino já existe e não é a mesma migração: nunca se "
            f"sobrescreve o destino. Destino: {destination_path}"
        )

    # Validação da origem sobre o snapshot (nunca sobre o ficheiro vivo).
    snapshot_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=source_path.suffix, delete=False
        ) as handle:
            snapshot_path = Path(handle.name)
        snapshot_path.write_bytes(snapshot)
        with sqlite3.connect(snapshot_path) as connection:
            metadata = _read_metadata(connection)
            stored_id = metadata.get(_EXPERIMENT_ID_KEY)
            if stored_id is not None and stored_id != target_id:
                raise MigrationError(
                    "Origem já pertence a outro experimento "
                    f"({stored_id!r}); não é permitido re-migrá-la para "
                    f"{target_id!r}."
                )
            source_already_stamped = stored_id == target_id
            if stored_id is None and not _has_history(connection):
                raise MigrationError(
                    "Origem sem histórico e sem carimbo: não precisa de "
                    "migração — a abertura normal carimba bancos vazios. "
                    "A migração explícita só existe para preservar o "
                    "histórico de um banco legado."
                )
            counts_before = _table_counts(connection)
    except sqlite3.Error as exc:
        raise MigrationError(
            f"Origem não é um banco SQLite legível: {source_path} ({exc})"
        ) from exc
    finally:
        if snapshot_path is not None:
            snapshot_path.unlink(missing_ok=True)

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(
            destination_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644
        )
    except FileExistsError as exc:
        raise MigrationError(
            "Destino já existe e não é a mesma migração: nunca se "
            f"sobrescreve o destino. Destino: {destination_path}"
        ) from exc
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(snapshot)
    except OSError as exc:
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            f"Não foi possível escrever o destino: {destination_path} ({exc})"
        ) from exc
    # Fidelidade da cópia: os bytes escritos têm de ser exactamente o
    # snapshot lido, antes de qualquer carimbo.
    if hashlib.sha256(destination_path.read_bytes()).hexdigest() != sha256_before:
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            "Verificação falhou: os bytes escritos no destino diferem do "
            "snapshot lido da origem; ficheiro removido."
        )

    migrated_at = _utc_now()
    mark = _adoption_mark(
        source_experiment_id=declared_source_id,
        target_experiment_id=target_id,
        source_path=source_path,
        sha256_before=sha256_before,
        operator=operator_name,
        operator_note=note,
        source_already_stamped=source_already_stamped,
        at=migrated_at,
    )
    try:
        with sqlite3.connect(destination_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    "INSERT INTO world_knowledge_metadata(key,value) VALUES('experiment_id',?) ON CONFLICT(key) DO NOTHING",
                    (target_id,),
                )
                connection.execute(
                    "INSERT INTO world_knowledge_metadata(key,value) VALUES('namespace_adoption',?) ON CONFLICT(key) DO NOTHING",
                    (json.dumps(mark, sort_keys=True),),
                )
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
            counts_after = _table_counts(connection)
            metadata_after = _read_metadata(connection)
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.Error as exc:
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            "Falha ao carimbar o destino; o ficheiro parcial foi removido: "
            f"{destination_path} ({exc})"
        ) from exc

    # Verificação pós-escrita: carimbo, marca e contagens.
    if metadata_after.get(_EXPERIMENT_ID_KEY) != target_id:
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            "Verificação falhou: o destino não ficou com o carimbo do "
            f"experimento de destino {target_id!r}; ficheiro removido."
        )
    try:
        mark_after = json.loads(metadata_after[_ADOPTION_KEY])
    except (KeyError, ValueError, TypeError) as exc:
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            "Verificação falhou: marca de adoção ilegível no destino; "
            "ficheiro removido."
        ) from exc
    if mark_after != mark:
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            "Verificação falhou: marca de adoção no destino difere da "
            "registada; ficheiro removido."
        )
    expected_delta = 1 if source_already_stamped else 2
    for table, before in counts_before.items():
        after = counts_after.get(table)
        if table == _METADATA_TABLE:
            if after != before + expected_delta:
                destination_path.unlink(missing_ok=True)
                raise MigrationError(
                    "Verificação falhou: contagem de metadata no destino "
                    f"({after}) difere do esperado ({before} + "
                    f"{expected_delta}); ficheiro removido."
                )
        elif after != before:
            destination_path.unlink(missing_ok=True)
            raise MigrationError(
                "Verificação falhou: contagem da tabela "
                f"{table!r} mudou ({before} -> {after}); ficheiro removido."
            )
    if set(counts_after) != set(counts_before):
        destination_path.unlink(missing_ok=True)
        raise MigrationError(
            "Verificação falhou: o conjunto de tabelas mudou na migração; "
            "ficheiro removido."
        )

    sha256_after = hashlib.sha256(destination_path.read_bytes()).hexdigest()
    result = MigrationResult(
        source=source_path,
        destination=destination_path,
        source_experiment_id=declared_source_id,
        target_experiment_id=target_id,
        operator=operator_name,
        operator_note=note,
        sha256_before=sha256_before,
        sha256_after=sha256_after,
        table_counts=counts_after,
        source_already_stamped=source_already_stamped,
        already_migrated=False,
        migrated_at=migrated_at,
        log_path=resolved_log,
    )
    entry = result.to_dict()
    entry["event"] = "migrated"
    try:
        _append_log(resolved_log, entry)
    except OSError as exc:
        raise MigrationError(
            "Migração concluída e verificada, mas o log não pôde ser "
            f"escrito: {resolved_log} ({exc}). O destino já está migrado; "
            "re-executar será um no-op registado."
        ) from exc
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Migração explícita de banco de conhecimento do mundo "
            "(operador, fora do fluxo gerenciado)."
        )
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--target-experiment-id", required=True)
    parser.add_argument(
        "--source-experiment-id", required=True,
        help="Origem declarada pelo operador (atestada, não verificada).",
    )
    parser.add_argument("--operator", required=True)
    parser.add_argument("--operator-note", default="")
    parser.add_argument("--log-path", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        result = migrate_world_knowledge(
            args.source,
            args.destination,
            target_experiment_id=args.target_experiment_id,
            source_experiment_id=args.source_experiment_id,
            operator=args.operator,
            operator_note=args.operator_note,
            log_path=args.log_path,
        )
    except MigrationError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
