"""Memória espacial coletiva do mundo, independente da vida de cada indivíduo.

Cada observação é append-only e preserva origem, geração, episódio e instante.
A visão atual de uma célula é derivada do histórico, nunca substitui o histórico.
"""

import bisect
import inspect
import json
import math
import sqlite3
import threading
import time
import uuid
import weakref
from collections import deque
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

from neural_link_game.engine.events import AccessClass, is_evaluator_authorization
from neural_link_game.memory.access_policy import is_deliverable, sanitize_for_agent


_SCHEMA_VERSION = 3

# Mensagens do chat vivem poucas rodadas: publicada na rodada r, some no fim da rodada r+TTL.
DEFAULT_MESSAGE_TTL_ROUNDS = 2


def _encode(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )


# A memória coletiva transmite evidências e resultados, nunca instruções de movimento
# nem referências espaciais que possam ser interpretadas como coordenadas de destino.
# A política de sanitização é única e vive em memory/access_policy.py (módulo 01):
# este nome é só um alias para ela, de modo que o chat, a memória coletiva e o
# depósito de experiências compartilhem a mesma lista e o mesmo comportamento.
_sanitize_collective_payload = sanitize_for_agent


def _envelope_visible_to_reader(
    access_class_value: Any, recipient_id: str | None, reader_id: str
) -> bool:
    """Visibilidade de uma linha do chat para um leitor (módulo 09).

    Endereçamento + classe do envelope, decididos pela mesma função usada
    pelo sanitizador (:func:`is_deliverable`), para não haver duas lógicas
    divergentes: a linha precisa ser dirigida ao leitor (ou transmitida) E
    a classe do envelope precisa permitir a entrega a ele. Uma classe de
    envelope desconhecida (linha legada com valor inválido) é falha fechada:
    a linha fica invisível. ``PUBLIC`` transmitido é visível a todos;
    ``INDIVIDUAL`` transmitido (sem destinatário) não é visível a ninguém.
    """
    if recipient_id is not None and recipient_id != reader_id:
        return False
    try:
        access_class = AccessClass(str(access_class_value).strip().casefold())
    except ValueError:
        return False
    return is_deliverable(
        access_class, owner_id=recipient_id, recipient_id=reader_id
    )


_SYNCHRONOUS_MODES = ("OFF", "NORMAL", "FULL", "EXTRA")
_COUNTERS = (
    "connections_opened", "reads", "writes", "rows_written",
    "transactions", "rollbacks",
)
_SECONDS = ("db_seconds", "commit_seconds")


class PartialCommitError(sqlite3.Error):
    """Falha ao confirmar uma rodada depois de alguns arquivos já confirmados."""

    def __init__(
        self, cause: sqlite3.Error, *, committed: tuple[str, ...],
        rolled_back: tuple[str, ...], failed: str,
    ) -> None:
        self.cause = cause
        self.committed = committed
        self.rolled_back = rolled_back
        self.failed = failed
        super().__init__(
            "Commit parcial da rodada: "
            f"confirmados={committed}, revertidos={rolled_back}, falhou={failed}: {cause}"
        )


class _Handles:
    """Conexões abertas, separadas do objeto para poderem ser fechadas na coleta de lixo."""

    def __init__(self) -> None:
        self.connections: dict[str, sqlite3.Connection] = {}
        self.begun: set[str] = set()

    def close_all(self) -> None:
        for connection in list(self.connections.values()):
            try:
                connection.close()
            except sqlite3.Error:  # fechamento de melhor esforço
                pass
        self.connections.clear()
        self.begun.clear()


class WorldKnowledgeMemory:
    """Armazena fatos observados sobre células e mantém histórico de contradições.

    Armazenamento: por padrão, uma conexão persistente por arquivo, ``synchronous=NORMAL``
    (em WAL, um desligamento abrupto do aparelho pode perder as últimas transações
    confirmadas, mas nunca corrompe o banco) e uma transação por rodada: dentro de
    ``round()`` as gravações ficam numa única transação confirmada ao sair. Fora de uma
    rodada, cada operação continua confirmada na hora. ``persistent_connection=False``
    restaura o modo anterior (uma conexão por operação, ``synchronous=FULL``, sem
    transação por rodada) e existe para medir a diferença no mesmo código.
    """

    def __init__(
        self, database_path: str | Path, *,
        chat_database_path: str | Path | None = None,
        persistent_connection: bool = True,
        synchronous: str | None = None,
        experiment_id: str | None = None,
        allow_legacy_namespace_adoption: bool = False,
    ) -> None:
        if not isinstance(persistent_connection, bool):
            raise ValueError("persistent_connection deve ser booleano.")
        if type(allow_legacy_namespace_adoption) is not bool:
            raise ValueError("allow_legacy_namespace_adoption deve ser booleano.")
        if allow_legacy_namespace_adoption and experiment_id is None:
            raise ValueError(
                "A adoção de namespace legado exige experiment_id explícito."
            )
        if synchronous is None:
            synchronous = "NORMAL" if persistent_connection else "FULL"
        if not isinstance(synchronous, str) or synchronous.upper() not in _SYNCHRONOUS_MODES:
            raise ValueError(f"synchronous deve ser um de {_SYNCHRONOUS_MODES}.")
        self.persistent_connection = persistent_connection
        self.synchronous = synchronous.upper()
        if experiment_id is not None and (
            not isinstance(experiment_id, str) or not experiment_id.strip()
        ):
            raise ValueError("experiment_id deve ser texto não vazio ou None.")
        self.experiment_id = experiment_id
        self.database_path = Path(database_path).expanduser().resolve()
        self.chat_database_path = (
            Path(chat_database_path).expanduser().resolve()
            if chat_database_path is not None else self.database_path
        )
        if (
            allow_legacy_namespace_adoption
            and self.chat_database_path != self.database_path
        ):
            raise ValueError(
                "A adoção de namespace legado exige um único arquivo para conhecimento e chat."
            )
        self.allow_legacy_namespace_adoption = allow_legacy_namespace_adoption
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.chat_database_path.parent.mkdir(parents=True, exist_ok=True)
        # O bloqueio protege cada operação (não a rodada inteira): as threads do executor
        # chamam a memória enquanto a thread que abriu a rodada espera por elas.
        self._lock = threading.RLock()
        self._handles = _Handles()
        self._finalizer = weakref.finalize(self, self._handles.close_all)
        self._round_depth = 0
        self._round_operation_id: str | None = None
        self._totals: dict[str, float] = {name: 0 for name in _COUNTERS}
        self._totals.update({name: 0.0 for name in _SECONDS})
        self._rounds = {"count": 0, "operations": 0, "transactions": 0,
                        "db_seconds": 0.0, "commit_seconds": 0.0, "max_db_seconds": 0.0}
        self._round_start: dict[str, float] = {}
        self._last_round: dict[str, float] = {}
        # Chat da rodada: uma consulta ao banco serve a todos os indivíduos (V3) e as
        # mensagens de evidência são gravadas em lote no fim da rodada (V4).
        self._chat_cache: dict[str, dict[str, Any]] = {}
        self._pending_chat: list[tuple[Any, ...]] = []
        self._chat_stats = {"cache_loads": 0, "cache_hits": 0, "buffered": 0, "flushed": 0,
                            "expired": 0, "archived": 0}
        # Ciclo de vida da mensagem (TTL por rodada). Desligado por padrão: quem quer o
        # comportamento chama ``configure_message_lifecycle``. O TTL conta rodadas, não o
        # ``tick`` da mensagem, porque o tick é o da vida de cada indivíduo (reinicia a cada
        # nascimento) e não serve de relógio comum.
        self._message_ttl_rounds: int | None = None
        self._message_archiver: Callable[[str, tuple[dict[str, Any], ...]], Any] | None = None
        self._round_marks: dict[str, deque[int]] = {}
        self._initialize()
        if self.chat_database_path != self.database_path:
            self._initialize_chat_database()
        self._ensure_experiment_namespace("main")
        if self.chat_database_path != self.database_path:
            self._ensure_experiment_namespace("chat")

    def _ensure_experiment_namespace(self, kind: str) -> None:
        """Impede abrir um acervo marcado por outro experimento ou sem identidade."""
        with self._raw(kind) as connection:
            row = connection.execute(
                "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
            ).fetchone()
            stored = None if row is None else str(row["value"])
            if stored is not None and stored != self.experiment_id:
                raise ValueError(
                    "Banco de conhecimento já pertence a outro experimento; "
                    "não é permitido reutilizá-lo sem o namespace correto."
                )
            if stored is None and self.experiment_id is not None:
                tables = (
                    "cell_observations", "collective_messages",
                    "world_knowledge_operations",
                )
                has_history = any(
                    connection.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None
                    for table in tables if connection.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
                    ).fetchone() is not None
                )
                if has_history and not self.allow_legacy_namespace_adoption:
                    raise ValueError(
                        "Banco legado com histórico não pode receber experiment_id "
                        "retroativamente; use um banco isolado."
                    )
                connection.execute(
                    "INSERT INTO world_knowledge_metadata(key,value) VALUES('experiment_id',?) "
                    "ON CONFLICT(key) DO NOTHING",
                    (self.experiment_id,),
                )
                row = connection.execute(
                    "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
                ).fetchone()
                if row is None or str(row["value"]) != self.experiment_id:
                    raise ValueError(
                        "Banco de conhecimento já pertence a outro experimento; "
                        "não é permitido reutilizá-lo sem o namespace correto."
                    )

    # ------------------------------------------------------------------ conexões
    def _kind_path(self, kind: str) -> Path:
        return self.chat_database_path if kind == "chat" else self.database_path

    def _handle_key(self, kind: str) -> str:
        # Com um único arquivo, o chat e o conhecimento compartilham a mesma conexão: duas
        # conexões gravando no mesmo arquivo dentro de uma rodada travariam uma à outra.
        return "chat" if kind == "chat" and self.chat_database_path != self.database_path else "main"

    def _open(self, kind: str) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self._kind_path(kind), timeout=30.0, isolation_level=None,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA synchronous = {self.synchronous}")
        self._totals["connections_opened"] += 1
        return connection

    @contextmanager
    def _acquire(self, kind: str) -> Iterator[tuple[sqlite3.Connection, str]]:
        key = self._handle_key(kind)
        if not self.persistent_connection:
            connection = self._open(kind)
            try:
                yield connection, key
            finally:
                connection.close()
            return
        connection = self._handles.connections.get(key)
        if connection is None:
            connection = self._handles.connections[key] = self._open(kind)
        yield connection, key

    def _begin(self, connection: sqlite3.Connection, key: str) -> None:
        connection.execute("BEGIN IMMEDIATE")
        self._handles.begun.add(key)

    @contextmanager
    def _read(self, kind: str = "main") -> Iterator[sqlite3.Connection]:
        """Leitura: sem transação própria; dentro de uma rodada enxerga as gravações dela."""
        with self._lock, self._acquire(kind) as (connection, _key):
            started = time.perf_counter()
            self._totals["reads"] += 1
            try:
                yield connection
            finally:
                self._totals["db_seconds"] += time.perf_counter() - started

    @contextmanager
    def _write(self, kind: str = "main") -> Iterator[sqlite3.Connection]:
        """Gravação atômica: confirma na hora ou, dentro de uma rodada, no fim dela."""
        with self._lock, self._acquire(kind) as (connection, key):
            started = time.perf_counter()
            self._totals["writes"] += 1
            in_round = self._round_depth > 0 and self.persistent_connection
            try:
                if in_round:
                    if key not in self._handles.begun:
                        self._begin(connection, key)
                    connection.execute("SAVEPOINT nlg_operation")
                    try:
                        yield connection
                    except BaseException:
                        connection.execute("ROLLBACK TO nlg_operation")
                        connection.execute("RELEASE nlg_operation")
                        self._totals["rollbacks"] += 1
                        raise
                    connection.execute("RELEASE nlg_operation")
                else:
                    self._begin(connection, key)
                    try:
                        yield connection
                    except BaseException:
                        connection.execute("ROLLBACK")
                        self._handles.begun.discard(key)
                        self._totals["rollbacks"] += 1
                        raise
                    commit_started = time.perf_counter()
                    connection.execute("COMMIT")
                    self._handles.begun.discard(key)
                    self._totals["transactions"] += 1
                    self._totals["commit_seconds"] += time.perf_counter() - commit_started
            finally:
                self._totals["db_seconds"] += time.perf_counter() - started

    @contextmanager
    def _raw(self, kind: str = "main") -> Iterator[sqlite3.Connection]:
        """Acesso sem transação gerida (criação do esquema, PRAGMAs que exigem autocommit)."""
        with self._lock, self._acquire(kind) as (connection, _key):
            yield connection

    # ------------------------------------------------------------------ rodada
    @contextmanager
    def round(self, *, operation_id: str | None = None) -> Iterator["WorldKnowledgeMemory"]:
        """Agrupa as gravações de uma rodada numa única transação por arquivo.

        Reentrante: só a rodada mais externa confirma. Se o bloco levanta exceção, as
        gravações da rodada são desfeitas (a geração interrompida não vale). No modo sem
        conexão persistente a rodada é apenas contada e cada operação confirma na hora.
        ``operation_id`` identifica a rodada no journal de cada arquivo quando há mais de
        uma conexão; a presença do marcador após reinício prova o commit daquele arquivo.
        """
        if operation_id is not None and (
            not isinstance(operation_id, str) or not operation_id.strip()
        ):
            raise ValueError("operation_id deve ser texto não vazio ou None.")
        with self._lock:
            if self._round_depth > 0:
                if operation_id is not None and operation_id != self._round_operation_id:
                    raise ValueError("Rodadas aninhadas devem compartilhar o operation_id.")
            elif operation_id is not None:
                previous = self.operation_status(operation_id)
                if previous["status"] != "not_found":
                    raise ValueError(
                        "operation_id já possui marcador persistido; reconcilie a operação "
                        "antes de tentar outra gravação."
                    )
            if self._round_depth == 0:
                self._round_start = {
                    name: float(value) for name, value in self._totals.items()
                }
                self._round_operation_id = operation_id or uuid.uuid4().hex
            self._round_depth += 1
        try:
            yield self
        except BaseException:
            self._leave_round(failed=True)
            raise
        else:
            self._leave_round(failed=False)

    def _leave_round(self, *, failed: bool) -> None:
        flush_error: BaseException | None = None
        with self._lock:
            if self._round_depth == 1:
                if failed:
                    self._pending_chat.clear()
                else:
                    try:
                        self._flush_pending_chat()
                        self._expire_messages()
                    except BaseException as exc:  # a rodada inteira é desfeita
                        flush_error = exc
                        failed = True
            self._round_depth -= 1
            if self._round_depth > 0:
                return
            self._chat_cache.clear()
            error: BaseException | None = None
            committed_keys: list[str] = []
            rolled_back_keys: list[str] = []
            failed_key: str | None = None
            if not failed and self._round_operation_id is not None:
                for key in sorted(self._handles.begun):
                    connection = self._handles.connections.get(key)
                    if connection is None:
                        continue
                    try:
                        connection.execute(
                            "INSERT OR IGNORE INTO world_knowledge_operations "
                            "(operation_id, state, recorded_at) VALUES (?, 'committed', ?)",
                            (self._round_operation_id, time.time()),
                        )
                    except sqlite3.Error as exc:
                        error = exc
                        failed = True
                        failed_key = key
                        break
            for key in sorted(self._handles.begun):
                connection = self._handles.connections.get(key)
                if connection is None:
                    continue
                try:
                    if failed or error is not None:
                        connection.execute("ROLLBACK")
                        self._totals["rollbacks"] += 1
                        rolled_back_keys.append(key)
                    else:
                        started = time.perf_counter()
                        connection.execute("COMMIT")
                        elapsed = time.perf_counter() - started
                        self._totals["transactions"] += 1
                        self._totals["commit_seconds"] += elapsed
                        self._totals["db_seconds"] += elapsed
                        committed_keys.append(key)
                except sqlite3.Error as exc:
                    try:
                        connection.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                    self._totals["rollbacks"] += 1
                    error = exc
                    failed_key = key
                    rolled_back_keys.append(key)
            self._handles.begun.clear()
            self._record_round()
            self._last_round.update({
                "commit_status": (
                    "rolled_back" if failed and not committed_keys
                    else "partial" if error is not None and committed_keys
                    else "failed" if error is not None
                    else "committed"
                ),
                "committed_files": list(committed_keys),
                "rolled_back_files": list(rolled_back_keys),
                "failed_file": failed_key,
            })
            if flush_error is not None:
                self._round_operation_id = None
                raise flush_error
            if error is not None:
                if failed_key is not None and committed_keys:
                    self._round_operation_id = None
                    raise PartialCommitError(
                        error, committed=tuple(committed_keys),
                        rolled_back=tuple(rolled_back_keys), failed=failed_key,
                    ) from error
                self._round_operation_id = None
                raise error
            self._round_operation_id = None

    def operation_status(self, operation_id: str) -> dict[str, Any]:
        """Reconcilia o marcador durável da operação em cada arquivo SQLite.

        A consulta é deliberadamente diagnóstica: ``partial`` significa que um arquivo
        confirmou a operação e outro não. Não desfaz dados já confirmados nem executa retry
        automático, pois SQLite não fornece atomicidade global entre os arquivos.
        """
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id deve ser texto não vazio.")
        with self._lock:
            kinds = ["main"]
            if self.chat_database_path != self.database_path:
                kinds.append("chat")
            records: dict[str, dict[str, Any] | None] = {}
            for kind in kinds:
                with self._read(kind) as connection:
                    row = connection.execute(
                        "SELECT operation_id, state, recorded_at FROM world_knowledge_operations "
                        "WHERE operation_id=?",
                        (operation_id,),
                    ).fetchone()
                records[kind] = None if row is None else {
                    "operation_id": row["operation_id"],
                    "state": row["state"],
                    "recorded_at": row["recorded_at"],
                }
            committed = [kind for kind, record in records.items() if record is not None]
            pending = [kind for kind, record in records.items() if record is None]
            status = (
                "committed" if committed and not pending
                else "partial" if committed
                else "not_found"
            )
            return {
                "operation_id": operation_id,
                "status": status,
                "committed_files": committed,
                "pending_files": pending,
                "records": records,
            }

    def _record_round(self) -> None:
        delta = {
            name: float(self._totals[name]) - self._round_start.get(name, 0.0)
            for name in self._totals
        }
        operations = int(delta["reads"] + delta["writes"])
        self._last_round = {
            "operations": operations,
            "rows_written": int(delta["rows_written"]),
            "transactions": int(delta["transactions"]),
            "connections_opened": int(delta["connections_opened"]),
            "db_seconds": round(delta["db_seconds"], 6),
            "commit_seconds": round(delta["commit_seconds"], 6),
        }
        self._rounds["count"] += 1
        self._rounds["operations"] += operations
        self._rounds["transactions"] += int(delta["transactions"])
        self._rounds["db_seconds"] += delta["db_seconds"]
        self._rounds["commit_seconds"] += delta["commit_seconds"]
        self._rounds["max_db_seconds"] = max(self._rounds["max_db_seconds"], delta["db_seconds"])

    # ------------------------------------------------------------------ medição
    def stats(self) -> dict[str, Any]:
        """Contadores de tempo e de operações (JSON puro): total, por rodada e última rodada."""
        with self._lock:
            count = int(self._rounds["count"])
            totals = {
                name: (round(value, 6) if name in _SECONDS else int(value))
                for name, value in self._totals.items()
            }
            per_round = {
                "rounds": count,
                "operations": int(self._rounds["operations"]),
                "transactions": int(self._rounds["transactions"]),
                "db_seconds": round(self._rounds["db_seconds"], 6),
                "commit_seconds": round(self._rounds["commit_seconds"], 6),
                "max_db_seconds": round(self._rounds["max_db_seconds"], 6),
                "avg_db_ms": round(1000.0 * self._rounds["db_seconds"] / count, 4) if count else None,
                "avg_operations": round(self._rounds["operations"] / count, 3) if count else None,
                "avg_transactions": round(self._rounds["transactions"] / count, 3) if count else None,
            }
            return {
                "persistent_connection": self.persistent_connection,
                "synchronous": self.synchronous,
                "round_open": self._round_depth > 0,
                "totals": totals,
                "rounds": per_round,
                "last_round": dict(self._last_round),
                "chat": dict(self._chat_stats),
            }

    def reset_stats(self) -> None:
        with self._lock:
            for name in _COUNTERS:
                self._totals[name] = 0
            for name in _SECONDS:
                self._totals[name] = 0.0
            self._rounds = {"count": 0, "operations": 0, "transactions": 0,
                            "db_seconds": 0.0, "commit_seconds": 0.0, "max_db_seconds": 0.0}
            self._last_round = {}
            self._round_start = {}
            self._chat_stats = {k: 0 for k in self._chat_stats}

    # ------------------------------------------------------------------ ciclo de vida
    def close(self) -> None:
        """Confirma o que estiver pendente e fecha as conexões; o objeto reabre sob demanda."""
        close_error: Exception | None = None
        with self._lock:
            if self._pending_chat:
                try:
                    self._flush_pending_chat()
                except Exception as exc:  # preserve o lote para retry explícito
                    close_error = exc
            self._chat_cache.clear()
            for key in sorted(self._handles.begun):
                connection = self._handles.connections.get(key)
                if connection is not None:
                    try:
                        connection.execute("COMMIT")
                        self._totals["transactions"] += 1
                    except Exception as exc:
                        if close_error is None:
                            close_error = exc
                        try:
                            connection.execute("ROLLBACK")
                        except sqlite3.Error:
                            pass
            self._round_depth = 0
            self._handles.close_all()
        if close_error is not None:
            raise close_error

    def __enter__(self) -> "WorldKnowledgeMemory":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _initialize_chat_database(self) -> None:
        with self._raw("chat") as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS world_knowledge_metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS world_knowledge_operations (
                    operation_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS collective_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    map_id TEXT NOT NULL, sender_id TEXT NOT NULL,
                    generation INTEGER NOT NULL, episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL, message_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL, recipient_id TEXT,
                    created_at REAL NOT NULL,
                    access_class TEXT NOT NULL DEFAULT 'public'
                );
                CREATE INDEX IF NOT EXISTS idx_collective_messages_timeline
                    ON collective_messages(map_id, message_id);
                CREATE INDEX IF NOT EXISTS idx_collective_messages_recipient
                    ON collective_messages(map_id, recipient_id, message_id);
            """)
            columns = {
                item["name"] for item in connection.execute(
                    "PRAGMA table_info(collective_messages)"
                ).fetchall()
            }
            if "access_class" not in columns:
                connection.execute(
                    "ALTER TABLE collective_messages ADD COLUMN "
                    "access_class TEXT NOT NULL DEFAULT 'public'"
                )

    def latest_message_id(self, *, map_id: str) -> int:
        """Retorna o cursor atual para que recém-nascidos não recebam mensagens antigas."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        with self._read("chat") as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(message_id), 0) FROM collective_messages WHERE map_id=?",
                (map_id,),
            ).fetchone()
        return int(row[0])

    def read_all_messages(
        self, *, map_id: str, reader_id: str, after_message_id: int = 0,
        limit: int = 100_000,
    ) -> tuple[dict[str, Any], ...]:
        """Lê as mensagens do mapa VISÍVEIS a um leitor (módulo 24).

        Não existe mais leitura coletiva anónima: quem lê declara QUEM lê
        (``reader_id`` obrigatório) e cada linha passa pela mesma decisão
        única de entrega do módulo 09 (:func:`_envelope_visible_to_reader`,
        que reutiliza :func:`is_deliverable`) — a mesma que
        :meth:`read_messages` já aplicava. Um terceiro não vê mensagens
        INDIVIDUAL alheias (nem o envelope: destinatário, classe, tick e
        remetente), nem linhas legadas MISSION_SECRET/DEBUG ou de classe
        desconhecida (falha fechada). O operador passa
        ``reader_id="operator"`` e vê só o que é transmitido PUBLIC — os
        alertas do canal coletivo. O arquivo integral (antes de apagar, para
        o depósito) usa a variante interna
        :meth:`_read_all_messages_unfiltered`, só para ``_expire_messages`` e
        para o arquivador documentado — nunca como entrada do indivíduo.
        """
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        if not isinstance(reader_id, str) or not reader_id.strip():
            raise ValueError("reader_id deve ser texto não vazio.")
        with self._read("chat") as connection:
            rows = connection.execute(
                "SELECT * FROM collective_messages WHERE map_id=? AND message_id>? "
                "ORDER BY message_id ASC LIMIT ?",
                (map_id, int(after_message_id), int(limit)),
            ).fetchall()
        # O SQL não pré-filtra o endereçamento: a visibilidade é decidida
        # linha a linha pela mesma regra do sanitizador (módulo 09).
        visible = [
            row for row in rows
            if _envelope_visible_to_reader(
                row["access_class"], row["recipient_id"], reader_id
            )
        ]
        return tuple({
            "message_id": row["message_id"], "map_id": row["map_id"],
            "sender_id": row["sender_id"], "generation": row["generation"],
            "episode_id": row["episode_id"], "tick": row["tick"],
            "message_type": row["message_type"],
            "payload": _sanitize_collective_payload(
                json.loads(row["payload_json"]),
                recipient_id=reader_id, owner_id=row["recipient_id"],
            ),
            "recipient_id": row["recipient_id"], "created_at": row["created_at"],
            "access_class": row["access_class"],
        } for row in visible)

    def _read_all_messages_unfiltered(
        self, *, map_id: str, after_message_id: int = 0, limit: int = 100_000
    ) -> tuple[dict[str, Any], ...]:
        """Arquivo integral do chat (módulo 24) — USO INTERNO.

        Devolve TODAS as linhas do mapa, sem visibilidade por envelope: só
        a sanitização por conteúdo (módulo 01) se aplica ao payload. Os
        únicos chamadores legítimos são ``_expire_messages`` (arquivar antes
        de apagar, dentro da transação da rodada) e o arquivador durável
        (``examples/run_a_to_b_population.py::_archive_collective_chat``).
        Nunca é entrada do indivíduo nem do operador ao vivo: quem precisa
        de ler o chat usa :meth:`read_all_messages` com ``reader_id``.
        """
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        with self._read("chat") as connection:
            rows = connection.execute(
                "SELECT * FROM collective_messages WHERE map_id=? AND message_id>? "
                "ORDER BY message_id ASC LIMIT ?",
                (map_id, int(after_message_id), int(limit)),
            ).fetchall()
        return tuple({
            "message_id": row["message_id"], "map_id": row["map_id"],
            "sender_id": row["sender_id"], "generation": row["generation"],
            "episode_id": row["episode_id"], "tick": row["tick"],
            "message_type": row["message_type"], "payload": _sanitize_collective_payload(json.loads(row["payload_json"])),
            "recipient_id": row["recipient_id"], "created_at": row["created_at"],
            "access_class": row["access_class"],
        } for row in rows)

    # ------------------------------------------------------------------ ciclo de vida
    def configure_message_lifecycle(
        self, *, ttl_rounds: int | None = DEFAULT_MESSAGE_TTL_ROUNDS,
        archiver: Callable[[str, tuple[dict[str, Any], ...]], Any] | None = None,
    ) -> None:
        """Liga (ou desliga, com ``None``) a expiração das mensagens do chat por rodada.

        Uma mensagem fica legível nas ``ttl_rounds`` rodadas seguintes à sua publicação e é
        apagada no fim da última delas, dentro da transação da rodada. Antes de apagar, o
        ``archiver(map_id, mensagens)`` recebe o que vai sair, para que a informação chegue
        ao banco geral mesmo que ninguém a tenha lido. Se o arquivamento falha, a rodada
        inteira é desfeita e nada é apagado. Os ids nunca reiniciam; cada leitor usa cursor.
        """
        if ttl_rounds is not None and (
            isinstance(ttl_rounds, bool) or not isinstance(ttl_rounds, int) or ttl_rounds < 1
        ):
            raise ValueError("ttl_rounds deve ser inteiro positivo ou None.")
        if archiver is not None and not callable(archiver):
            raise ValueError("archiver deve ser chamável ou None.")
        with self._lock:
            self._message_ttl_rounds = ttl_rounds
            self._message_archiver = archiver
            # Reinicia a contagem para a nova configuração, mas mantém os mapas
            # que já tinham mensagens. Assim, a primeira rodada após a
            # configuração também marca o histórico existente e o TTL não fica
            # silenciosamente desabilitado até uma nova publicação.
            if ttl_rounds is None:
                self._round_marks = {}
            else:
                with self._read("chat") as connection:
                    maps = connection.execute(
                        "SELECT DISTINCT map_id FROM collective_messages"
                    ).fetchall()
                self._round_marks = {str(row[0]): deque() for row in maps}

    @property
    def message_ttl_rounds(self) -> int | None:
        return self._message_ttl_rounds

    def _track_map(self, map_id: str) -> None:
        if self._message_ttl_rounds is not None and map_id not in self._round_marks:
            self._round_marks[map_id] = deque()

    def _expire_messages(self) -> None:
        """Fim de rodada: marca o último id de cada mapa e apaga o que passou do TTL."""
        ttl = self._message_ttl_rounds
        if ttl is None:
            return
        for map_id, marks in self._round_marks.items():
            marks.append(self.latest_message_id(map_id=map_id))
            if len(marks) <= ttl:
                continue
            horizon = marks.popleft()  # último id da rodada que acaba de completar o TTL
            if horizon <= 0:
                continue
            doomed = self._read_all_messages_unfiltered(map_id=map_id, after_message_id=0, limit=1_000_000)
            doomed = tuple(m for m in doomed if int(m["message_id"]) <= horizon)
            if not doomed:
                continue
            if self._message_archiver is not None:
                owner = getattr(self._message_archiver, "__self__", None)
                archive_in_transaction = getattr(owner, "archive_in_transaction", None)
                deposit_path = getattr(owner, "path", None)
                if deposit_path is not None and Path(deposit_path).resolve() != self.chat_database_path:
                    archive_in_transaction = None
            else:
                archive_in_transaction = None
            with self._write("chat") as connection:
                if callable(archive_in_transaction):
                    # O depósito e o chat compartilham o mesmo SQLite: arquivar e
                    # apagar usam a mesma conexão/savepoint e nunca deixam lacunas.
                    if "operation_id" in inspect.signature(archive_in_transaction).parameters:
                        archive_in_transaction(
                            connection, map_id, doomed,
                            operation_id=self._round_operation_id,
                        )
                    else:
                        archive_in_transaction(connection, map_id, doomed)
                elif self._message_archiver is not None:
                    # Compatibilidade com depósitos externos em outro arquivo.
                    if "operation_id" in inspect.signature(self._message_archiver).parameters:
                        self._message_archiver(
                            map_id, doomed, operation_id=self._round_operation_id,
                        )
                    else:
                        self._message_archiver(map_id, doomed)
                if self._message_archiver is not None:
                    self._chat_stats["archived"] += len(doomed)
                cursor = connection.execute(
                    "DELETE FROM collective_messages WHERE map_id=? AND message_id<=?",
                    (map_id, horizon),
                )
                self._chat_stats["expired"] += int(cursor.rowcount)
            self._chat_cache.pop(map_id, None)

    def clear_messages(self, *, map_id: str) -> int:
        """Descarta mensagens do ciclo já processado; IDs nunca são reiniciados."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        with self._lock:
            self._chat_cache.pop(map_id, None)
        with self._write("chat") as connection:
            cursor = connection.execute(
                "DELETE FROM collective_messages WHERE map_id=?", (map_id,)
            )
            return int(cursor.rowcount)

    def _initialize(self) -> None:
        with self._raw() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS world_knowledge_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS world_knowledge_operations (
                    operation_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cell_observations (
                    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    observation_group_id TEXT NOT NULL,
                    map_id TEXT NOT NULL,
                    layer_id TEXT NOT NULL,
                    cell_x INTEGER NOT NULL,
                    cell_y INTEGER NOT NULL,
                    attribute_key TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    confidence REAL NOT NULL,
                    experience_delta INTEGER,
                    entry_direction TEXT,
                    experience_note TEXT,
                    observed_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_cell_observations_lookup
                    ON cell_observations(
                        map_id, layer_id, cell_x, cell_y, attribute_key,
                        observation_id
                    );
                CREATE INDEX IF NOT EXISTS idx_cell_observations_author
                    ON cell_observations(individual_id, generation, episode_id);
                CREATE TABLE IF NOT EXISTS collective_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    map_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    message_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recipient_id TEXT,
                    created_at REAL NOT NULL,
                    access_class TEXT NOT NULL DEFAULT 'public'
                );
                CREATE INDEX IF NOT EXISTS idx_collective_messages_timeline
                    ON collective_messages(map_id, message_id);
                CREATE INDEX IF NOT EXISTS idx_collective_messages_recipient
                    ON collective_messages(map_id, recipient_id, message_id);
                """
            )
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    "SELECT value FROM world_knowledge_metadata WHERE key='schema_version'"
                ).fetchone()
                if row is None:
                    connection.execute(
                        "INSERT INTO world_knowledge_metadata(key,value) VALUES('schema_version',?)",
                        (str(_SCHEMA_VERSION),),
                    )
                else:
                    current_version = int(row["value"])
                    if current_version == 1:
                        columns = {
                            item["name"] for item in connection.execute(
                                "PRAGMA table_info(cell_observations)"
                            ).fetchall()
                        }
                        if "experience_delta" not in columns:
                            connection.execute(
                                "ALTER TABLE cell_observations ADD COLUMN experience_delta INTEGER"
                            )
                        if "entry_direction" not in columns:
                            connection.execute(
                                "ALTER TABLE cell_observations ADD COLUMN entry_direction TEXT"
                            )
                        if "experience_note" not in columns:
                            connection.execute(
                                "ALTER TABLE cell_observations ADD COLUMN experience_note TEXT"
                            )
                        connection.execute(
                            "UPDATE world_knowledge_metadata SET value=? WHERE key='schema_version'",
                            ("2",),
                        )
                        current_version = 2
                    if current_version == 2:
                        columns = {
                            item["name"] for item in connection.execute(
                                "PRAGMA table_info(collective_messages)"
                            ).fetchall()
                        }
                        if "access_class" not in columns:
                            connection.execute(
                                "ALTER TABLE collective_messages ADD COLUMN "
                                "access_class TEXT NOT NULL DEFAULT 'public'"
                            )
                        connection.execute(
                            "UPDATE world_knowledge_metadata SET value=? WHERE key='schema_version'",
                            (str(_SCHEMA_VERSION),),
                        )
                    elif current_version != _SCHEMA_VERSION:
                        raise ValueError("Versão do banco de conhecimento espacial não suportada.")
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            connection.execute("COMMIT")

    def record_cell_observation(
        self,
        *,
        map_id: str,
        cell_x: int,
        cell_y: int,
        attributes: dict[str, Any],
        individual_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        layer_id: str = "default",
        confidence: float = 1.0,
        experience_delta: int | None = None,
        entry_direction: str | None = None,
        experience_note: str | None = None,
    ) -> int:
        """Registra atributos observados; nunca apaga nem sobrescreve evidência anterior."""
        for name, value in (
            ("map_id", map_id), ("layer_id", layer_id),
            ("individual_id", individual_id), ("episode_id", episode_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} deve ser texto não vazio.")
        for name, value in (("cell_x", cell_x), ("cell_y", cell_y),
                            ("generation", generation), ("tick", tick)):
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} deve ser inteiro.")
        if generation < 0 or tick < 0:
            raise ValueError("generation e tick devem ser não negativos.")
        if not isinstance(attributes, dict) or not attributes:
            raise ValueError("attributes deve conter ao menos um atributo observado.")
        if any(not isinstance(key, str) or not key.strip() for key in attributes):
            raise ValueError("As chaves dos atributos devem ser textos não vazios.")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence deve ser numérico.")
        confidence = float(confidence)
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence deve estar entre 0 e 1.")
        if experience_delta is not None and (
            isinstance(experience_delta, bool) or not isinstance(experience_delta, int)
        ):
            raise ValueError("experience_delta deve ser inteiro ou None.")
        if entry_direction is not None and (
            not isinstance(entry_direction, str) or not entry_direction.strip()
        ):
            raise ValueError("entry_direction deve ser texto não vazio ou None.")
        if experience_note is not None and (
            not isinstance(experience_note, str) or not experience_note.strip()
        ):
            raise ValueError("experience_note deve ser texto não vazio ou None.")
        encoded = {key: _encode(value) for key, value in attributes.items()}
        now = time.time()
        group_id = (
            f"{map_id}:{layer_id}:{cell_x}:{cell_y}:"
            f"{individual_id}:{episode_id}:{tick}:{now:.9f}"
        )
        with self._write() as connection:
            connection.executemany(
                """
                INSERT INTO cell_observations(
                    observation_group_id, map_id, layer_id, cell_x, cell_y,
                    attribute_key, value_json, individual_id, generation,
                    episode_id, tick, confidence, experience_delta,
                    entry_direction, experience_note, observed_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                [
                    (
                        group_id, map_id, layer_id, cell_x, cell_y, key, value,
                        individual_id, generation, episode_id, tick, confidence,
                        experience_delta, entry_direction, experience_note, now,
                    )
                    for key, value in encoded.items()
                ],
            )
            self._totals["rows_written"] += len(encoded)
            return len(encoded)

    def get_cell_knowledge(
        self,
        *,
        map_id: str,
        cell_x: int,
        cell_y: int,
        layer_id: str = "default",
        include_history: bool = True,
    ) -> dict[str, Any] | None:
        """Retorna o fato mais recente por atributo e, opcionalmente, todas as evidências."""
        with self._read() as connection:
            rows = connection.execute(
                """
                SELECT * FROM cell_observations
                WHERE map_id=? AND layer_id=? AND cell_x=? AND cell_y=?
                ORDER BY observation_id ASC
                """,
                (map_id, layer_id, cell_x, cell_y),
            ).fetchall()
        if not rows:
            return None
        latest: dict[str, dict[str, Any]] = {}
        history: list[dict[str, Any]] = []
        for row in rows:
            item = {
                "observation_group_id": row["observation_group_id"],
                "attribute": row["attribute_key"],
                "value": json.loads(row["value_json"]),
                "individual_id": row["individual_id"],
                "generation": row["generation"],
                "episode_id": row["episode_id"],
                "tick": row["tick"],
                "confidence": row["confidence"],
                "experience_delta": row["experience_delta"],
                "entry_direction": row["entry_direction"],
                "experience_note": row["experience_note"],
                "observed_at": row["observed_at"],
            }
            latest[row["attribute_key"]] = item
            if include_history:
                history.append(item)
        result: dict[str, Any] = {
            "map_id": map_id,
            "layer_id": layer_id,
            "cell": {"x": cell_x, "y": cell_y},
            "status": "observed",
            "attributes": {
                key: {k: v for k, v in value.items() if k != "attribute"}
                for key, value in latest.items()
            },
        }
        if include_history:
            result["history"] = history
            experience_groups: dict[str, dict[str, Any]] = {}
            for item in history:
                if item["experience_delta"] is not None:
                    experience_groups[item["observation_group_id"]] = {
                        key: value for key, value in item.items()
                        if key not in ("attribute", "value")
                    }
            result["experiences"] = list(experience_groups.values())
        return result

    @staticmethod
    def _validate_message(
        map_id: Any, sender_id: Any, generation: Any, episode_id: Any, tick: Any,
        message_type: Any, payload: Any, recipient_id: Any,
    ) -> str:
        for name, value in (
            ("map_id", map_id), ("sender_id", sender_id),
            ("episode_id", episode_id), ("message_type", message_type),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} deve ser texto não vazio.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        if recipient_id is not None and (
            not isinstance(recipient_id, str) or not recipient_id.strip()
        ):
            raise ValueError("recipient_id deve ser texto não vazio ou None.")
        if message_type == "area-discovery":
            raise ValueError(
                "area-discovery foi descontinuada: compartilhe o resultado da descoberta "
                "sem coordenadas ou instruções espaciais."
            )
        if not isinstance(payload, dict) or not payload:
            raise ValueError("payload deve conter a informação da mensagem.")
        # Validação no contexto de entrega do envelope: o destinatário é o
        # dono do conteúdo INDIVIDUAL que a mensagem carrega (módulo 09).
        # Sem destinatário (transmissão), conteúdo INDIVIDUAL é bloqueado e
        # a mensagem pode ficar vazia — falha fechada.
        sanitized = _sanitize_collective_payload(
            payload, recipient_id=recipient_id, owner_id=recipient_id
        )
        if not sanitized:
            raise ValueError(
                "A mensagem ficou vazia após remover coordenadas, vetores e comandos."
            )
        return _encode(sanitized)

    _INSERT_MESSAGE = (
        "INSERT INTO collective_messages(map_id, sender_id, generation, episode_id, tick, "
        "message_type, payload_json, recipient_id, created_at, access_class) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)"
    )

    @staticmethod
    def _validate_access_class(access_class: AccessClass, recipient_id: str | None) -> str:
        if not isinstance(access_class, AccessClass):
            raise ValueError("access_class deve ser uma classificação explícita.")
        if access_class in {AccessClass.RESTRICTED, AccessClass.MISSION_SECRET, AccessClass.DEBUG}:
            raise ValueError("Classes restritas não podem ser publicadas no canal coletivo.")
        if access_class is AccessClass.INDIVIDUAL and recipient_id is None:
            raise ValueError("Mensagem individual exige recipient_id explícito.")
        return access_class.value

    def _cache_append(self, map_id: str, message_id: int, row: tuple[Any, ...]) -> None:
        entry = self._chat_cache.get(map_id)
        if entry is not None and (not entry["ids"] or message_id > entry["ids"][-1]):
            entry["ids"].append(message_id)
            entry["rows"].append((message_id,) + row)

    def publish_message(
        self,
        *,
        map_id: str,
        sender_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        message_type: str,
        payload: dict[str, Any],
        recipient_id: str | None = None,
        access_class: AccessClass = AccessClass.PUBLIC,
    ) -> int:
        """Publica uma mensagem no mesmo histórico coletivo consultado por vivos e herdeiros.

        recipient_id=None significa mensagem para toda a população. Mensagens são
        append-only: a comunicação ao vivo e a herança histórica usam a mesma fonte.
        """
        encoded = self._validate_message(
            map_id, sender_id, generation, episode_id, tick, message_type, payload,
            recipient_id,
        )
        access_value = self._validate_access_class(access_class, recipient_id)
        row = (map_id, sender_id, generation, episode_id, tick, message_type, encoded,
               recipient_id, time.time(), access_value)
        with self._lock:
            with self._write("chat") as connection:
                cursor = connection.execute(self._INSERT_MESSAGE, row)
                message_id = int(cursor.lastrowid)
            self._cache_append(map_id, message_id, row)
            self._track_map(map_id)
            return message_id

    def queue_message(
        self,
        *,
        map_id: str,
        sender_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        message_type: str,
        payload: dict[str, Any],
        recipient_id: str | None = None,
        access_class: AccessClass = AccessClass.PUBLIC,
    ) -> int:
        """Como ``publish_message``, mas dentro de uma rodada grava em lote ao sair dela.

        Devolve o id quando grava na hora (fora de rodada ou sem conexão persistente) e 0
        quando a mensagem ficou na fila: ela só aparece para os leitores na rodada seguinte.
        """
        with self._lock:
            if self._round_depth == 0 or not self.persistent_connection:
                return self.publish_message(
                    map_id=map_id, sender_id=sender_id, generation=generation,
                    episode_id=episode_id, tick=tick, message_type=message_type,
                    payload=payload, recipient_id=recipient_id, access_class=access_class,
                )
            encoded = self._validate_message(
                map_id, sender_id, generation, episode_id, tick, message_type, payload,
                recipient_id,
            )
            access_value = self._validate_access_class(access_class, recipient_id)
            self._pending_chat.append((map_id, sender_id, generation, episode_id, tick,
                                       message_type, encoded, recipient_id, time.time(), access_value))
            self._chat_stats["buffered"] += 1
            self._track_map(map_id)
            return 0

    def _flush_pending_chat(self) -> None:
        with self._lock:
            if not self._pending_chat:
                return
            pending = list(self._pending_chat)
            with self._write("chat") as connection:
                ids = [int(connection.execute(self._INSERT_MESSAGE, row).lastrowid)
                       for row in pending]
            self._pending_chat.clear()
            for message_id, row in zip(ids, pending):
                self._cache_append(row[0], message_id, row)
            self._chat_stats["flushed"] += len(pending)

    @staticmethod
    def _message_from_tuple(
        row: tuple[Any, ...], *, reader_id: str | None = None
    ) -> dict[str, Any]:
        # O leitor é o destinatário e o destinatário do envelope é o dono do
        # conteúdo INDIVIDUAL (módulo 09): sem leitor conhecido, o padrão
        # seguro bloqueia conteúdo INDIVIDUAL.
        return {
            "message_id": row[0], "map_id": row[1], "sender_id": row[2],
            "generation": row[3], "episode_id": row[4], "tick": row[5],
            "message_type": row[6],
            "payload": _sanitize_collective_payload(
                json.loads(row[7]), recipient_id=reader_id, owner_id=row[8]
            ),
            "recipient_id": row[8], "created_at": row[9], "access_class": row[10],
        }

    def _read_messages_cached(
        self, map_id: str, reader_id: str, after_message_id: int, limit: int
    ) -> tuple[dict[str, Any], ...]:
        """Uma consulta por rodada serve todos os leitores; cada um recebe cópias próprias."""
        with self._lock:
            entry = self._chat_cache.get(map_id)
            if entry is None or after_message_id < entry["floor"]:
                with self._read("chat") as connection:
                    rows = connection.execute(
                        "SELECT * FROM collective_messages WHERE map_id=? AND message_id>? "
                        "ORDER BY message_id ASC", (map_id, after_message_id),
                    ).fetchall()
                tuples = [(r["message_id"], r["map_id"], r["sender_id"], r["generation"],
                           r["episode_id"], r["tick"], r["message_type"], r["payload_json"],
                           r["recipient_id"], r["created_at"], r["access_class"]) for r in rows]
                entry = {"floor": after_message_id, "ids": [t[0] for t in tuples],
                         "rows": tuples}
                self._chat_cache[map_id] = entry
                self._chat_stats["cache_loads"] += 1
            else:
                self._chat_stats["cache_hits"] += 1
            start = bisect.bisect_right(entry["ids"], after_message_id)
            selected: list[dict[str, Any]] = []
            for row in entry["rows"][start:]:
                if _envelope_visible_to_reader(row[10], row[8], reader_id):
                    selected.append(self._message_from_tuple(row, reader_id=reader_id))
                    if len(selected) >= limit:
                        break
            return tuple(selected)

    def read_messages(
        self,
        *,
        map_id: str,
        reader_id: str,
        after_message_id: int = 0,
        limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        """Lê mensagens dirigidas ao indivíduo e mensagens transmitidas à população.

        A mesma consulta serve para comunicação entre vidas ativas e para herdeiros.
        """
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        if not isinstance(reader_id, str) or not reader_id.strip():
            raise ValueError("reader_id deve ser texto não vazio.")
        if isinstance(after_message_id, bool) or not isinstance(after_message_id, int) or after_message_id < 0:
            raise ValueError("after_message_id deve ser inteiro não negativo.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit deve ser inteiro positivo.")
        with self._lock:
            if self._round_depth > 0 and self.persistent_connection:
                return self._read_messages_cached(map_id, reader_id, after_message_id, limit)
        with self._read("chat") as connection:
            rows = connection.execute(
                """
                SELECT * FROM collective_messages
                WHERE map_id=? AND message_id>?
                  AND (recipient_id IS NULL OR recipient_id=?)
                ORDER BY message_id ASC LIMIT ?
                """,
                (map_id, after_message_id, reader_id, limit),
            ).fetchall()
        # O SQL pré-filtra o endereçamento; a classe do envelope é decidida
        # aqui pela mesma regra do sanitizador (módulo 09).
        visible = [
            row for row in rows
            if _envelope_visible_to_reader(
                row["access_class"], row["recipient_id"], reader_id
            )
        ]
        return tuple({
            "message_id": row["message_id"],
            "map_id": row["map_id"],
            "sender_id": row["sender_id"],
            "generation": row["generation"],
            "episode_id": row["episode_id"],
            "tick": row["tick"],
            "message_type": row["message_type"],
            "payload": _sanitize_collective_payload(
                json.loads(row["payload_json"]),
                recipient_id=reader_id, owner_id=row["recipient_id"],
            ),
            "recipient_id": row["recipient_id"],
            "created_at": row["created_at"],
            "access_class": row["access_class"],
        } for row in visible)

    def read_recent_messages(
        self, *, map_id: str, reader_id: str, limit: int = 100
    ) -> tuple[dict[str, Any], ...]:
        """As ``limit`` mensagens mais recentes visíveis ao leitor, devolvidas em ordem crescente."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        if not isinstance(reader_id, str) or not reader_id.strip():
            raise ValueError("reader_id deve ser texto não vazio.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit deve ser inteiro positivo.")
        with self._read("chat") as connection:
            rows = connection.execute(
                """
                SELECT * FROM collective_messages
                WHERE map_id=? AND (recipient_id IS NULL OR recipient_id=?)
                ORDER BY message_id DESC LIMIT ?
                """,
                (map_id, reader_id, limit),
            ).fetchall()
        # O SQL pré-filtra o endereçamento; a classe do envelope é decidida
        # aqui pela mesma regra do sanitizador (módulo 09).
        visible = [
            row for row in rows
            if _envelope_visible_to_reader(
                row["access_class"], row["recipient_id"], reader_id
            )
        ]
        return tuple({
            "message_id": row["message_id"], "map_id": row["map_id"],
            "sender_id": row["sender_id"], "generation": row["generation"],
            "episode_id": row["episode_id"], "tick": row["tick"],
            "message_type": row["message_type"],
            "payload": _sanitize_collective_payload(
                json.loads(row["payload_json"]),
                recipient_id=reader_id, owner_id=row["recipient_id"],
            ),
            "recipient_id": row["recipient_id"], "created_at": row["created_at"],
            "access_class": row["access_class"],
        } for row in reversed(visible))

    def get_known_cells(
        self, *, map_id: str, layer_id: str = "default",
        reader_id: str, authorization: Any = None,
    ) -> tuple[dict[str, Any], ...]:
        """Lista células conhecidas com sua visão atual derivada do histórico.

        Módulo 26 (E3): a enumeração do conjunto conhecido é o que permite
        a triangulação por eliminação num mapa pequeno (8 visitadas ⇒ B é
        a 9ª). A leitura exige identidade — ``reader_id`` é obrigatório e
        sem default (quem esquece recebe TypeError, não uma visão
        degradada) — e devolve só as células que o próprio leitor observou;
        o conjunto integral é só do avaliador, com a capacidade do módulo
        23. O detalhe por célula continua a vir de ``get_cell_knowledge``
        (atributos de ambiente; células secretas já são excluídas da visão
        espacial pelo módulo 04).
        """
        if not isinstance(reader_id, str) or not reader_id.strip():
            raise ValueError("reader_id deve ser texto não vazio.")
        if is_evaluator_authorization(authorization):
            query = """
                SELECT DISTINCT cell_x, cell_y FROM cell_observations
                WHERE map_id=? AND layer_id=? ORDER BY cell_y, cell_x
                """
            parameters: tuple[Any, ...] = (map_id, layer_id)
        else:
            query = """
                SELECT DISTINCT cell_x, cell_y FROM cell_observations
                WHERE map_id=? AND layer_id=? AND individual_id=?
                ORDER BY cell_y, cell_x
                """
            parameters = (map_id, layer_id, reader_id)
        with self._read() as connection:
            coordinates = connection.execute(query, parameters).fetchall()
        cells = []
        for coordinate in coordinates:
            cell = self.get_cell_knowledge(
                map_id=map_id, layer_id=layer_id,
                cell_x=coordinate["cell_x"], cell_y=coordinate["cell_y"],
                include_history=False,
            )
            if cell is not None:
                cells.append(cell)
        return tuple(cells)
