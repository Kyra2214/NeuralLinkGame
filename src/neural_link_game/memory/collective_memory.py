"""Memória coletiva contextual e persistente de descobertas.

A primeira versão usa SQLite da biblioteca padrão. Registros e evidências são
append-only; validações alteram o estado atual sem apagar o histórico.
"""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
import threading
import time
from pathlib import Path
from typing import Any

from neural_link_game.engine.events import (
    EvaluatorAuthorization,
    is_evaluator_authorization,
)
from neural_link_game.domain.scoring_table import reward_for_discovery
from .access_policy import sanitize_for_agent
from .experiment_namespace import ensure_experiment_namespace, validate_experiment_id


_SCHEMA_VERSION = 3
_VALID_STATUSES = {"candidate", "validated", "refuted", "disputed"}
# Fase F: chave da linha de ``memory_metadata`` que guarda a versão
# incremental do conhecimento (ver ``knowledge_version``).
_KNOWLEDGE_VERSION_KEY = "knowledge_version"
# Fase F: contadores de ``stats()`` (mesmo formato de
# ``WorldKnowledgeMemory.stats()`` para comparar os dois bancos).
_COLLECTIVE_COUNTERS = (
    "connections_opened", "operations", "transactions", "rollbacks",
    "classifications",
)
_COLLECTIVE_SECONDS = ("commit_seconds", "db_seconds")


def _require_evaluator_authorization(
    authorization: EvaluatorAuthorization | None,
    surface: str,
) -> None:
    """Exige a capability do avaliador para superfícies brutas (módulo 33).

    ``search()``/``export_json()`` devolvem o acervo integral — payload com
    state/action/consequence (células e ticks brutos), evidência e histórico
    de validação — incluindo registros ``candidate`` ainda não validados.
    O módulo 20 as documentava como superfícies "só de operador/laboratório",
    mas a convenção não era imposta: o objeto era alcançável a partir do
    ``EpisodeRunner`` (``runner.collective_memory``) e qualquer leitor em
    processo lia o caminho integral de outro indivíduo, contornando toda a
    sanitização dos módulos 01/02/26 (a sonda do módulo 33 leu 86 registros
    brutos com ticks e células do caminho enquanto ``query_for_agent()``
    devolvia 0). A capability selada (módulo 23) é o que separa o papel de
    avaliador do papel de indivíduo: sem ela, a leitura bruta é recusada e
    o indivíduo usa ``query_for_agent()``/``pending_rewards()``.
    """
    if not is_evaluator_authorization(authorization):
        raise ValueError(
            f"{surface} exige a capability do avaliador "
            "(EvaluatorAuthorization); use query_for_agent()/pending_rewards() "
            "para a visão sanitizada do indivíduo."
        )


def _json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _record_identity(
    discovery_id: str,
    *,
    phase_id: str,
    phase_revision: str | int,
    context_id: str | None,
) -> tuple[str, str]:
    """Retorna a chave e o ID estáveis de uma descoberta.

    Células espaciais são fatos globais da fase/revisão: o contexto de decisão
    não pode criar uma segunda descoberta para a mesma célula. Descobertas
    semânticas continuam contextualizadas como antes. O ponto final B
    (``final-point-found``) é um fato global da mesma forma (Fase E): dois
    descobridores em estados de objetivo diferentes validam o MESMO
    registro — a localização de B não depende do contexto de decisão de
    quem a encontrou. O mesmo vale para as demais localizações
    compartilhadas (decisão 2026-12-10): chave (``item-collected``),
    inimigo (``enemy-found``), armadilha (``trap-found``) e teleporte
    (``teleporter-link``) — a localização é um fato da fase, não do
    contexto de quem a observou; sem isto, a "última localização
    conhecida" de um inimigo em movimento nunca se atualizaria entre
    contextos, e o mesmo item pagaria pontos uma vez por contexto em vez
    de uma única vez ao primeiro descobridor.
    """
    identity_context = (
        "spatial-global"
        if discovery_id.startswith((
            "spatial-cell:",
            "final-point-found:",
            "item-collected:",
            "enemy-found:",
            "trap-found:",
            "teleporter-link:",
        ))
        else context_id
    )
    context_key = _digest(_json({
        "phase_id": phase_id,
        "phase_revision": str(phase_revision),
        "context_id": identity_context,
    }))
    return context_key, _digest(f"{context_key}:{discovery_id}")


def _is_cell_int(value: Any) -> bool:
    """Inteiro de coordenada (bool não conta — ``True`` é ``int`` em Python)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_spatial_cell(raw_cell: Any) -> tuple[int, int] | None:
    """Célula ``(x, y)`` de um ``spatial_cell_json`` — ou ``None`` se ausente/inválido."""
    if not isinstance(raw_cell, str):
        return None
    try:
        cell = json.loads(raw_cell)
    except (ValueError, TypeError):
        return None
    if (
        not isinstance(cell, dict)
        or not _is_cell_int(cell.get("x"))
        or not _is_cell_int(cell.get("y"))
    ):
        return None
    return (int(cell["x"]), int(cell["y"]))


def _has_evidence(value: Any) -> bool:
    return value is not None and value != "" and value != [] and value != {}


def _payload_from_first_independent_evidence(
    connection: sqlite3.Connection, record_id: str
) -> dict[str, Any] | None:
    row = connection.execute(
        """
        SELECT state_json, action_json, consequence_json, metadata_json
        FROM discovery_evidence
        WHERE record_id=? AND independent_confirmation=1
        ORDER BY recorded_at, evidence_id LIMIT 1
        """,
        (record_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "state": None if row["state_json"] is None else json.loads(row["state_json"]),
        "action": None if row["action_json"] is None else json.loads(row["action_json"]),
        "consequence": (
            None if row["consequence_json"] is None
            else json.loads(row["consequence_json"])
        ),
        "metadata": json.loads(row["metadata_json"]),
    }


# Dados completos permanecem no acervo de auditoria. A consulta entregue ao cérebro
# contém apenas resultados/evidências, nunca observações brutas, ações ou localização.
# A política de sanitização é única e vive em memory/access_policy.py (módulo 01):
# este nome é só um alias para ela, de modo que o chat e a memória coletiva
# compartilhem a mesma lista e o mesmo comportamento.
_agent_safe_payload = sanitize_for_agent


class CollectiveMemory:
    """Registra descobertas independentemente do score ou vida do autor."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        experiment_id: str | None = None,
        allow_unscoped: bool = False,
        persistent_connection: bool = True,
    ) -> None:
        """Memória coletiva de UM experimento.

        Módulo 36 (N3): o isolamento entre experimentos era só por ficheiro
        + carimbo de namespace na abertura — e só valia quando pelo menos um
        dos lados declarava ``experiment_id``. Dois leitores sem escopo no
        mesmo ficheiro misturavam livremente (a sonda mediu a descoberta
        validada e o claim +2 de um "experimento" no ``query_for_agent`` /
        ``pending_rewards`` do outro): sem identidade não há o que filtrar —
        as tabelas nem têm coluna de experimento. Por isso o construtor
        exige agora ``experiment_id`` ou a declaração explícita
        ``allow_unscoped=True`` (ferramenta de operador / teste que assume
        o ficheiro como seu e aceita a mistura). A produção (CoreService e
        o exemplo de população) já passa sempre ``experiment_id``; nada de
        produção muda. Bancos legados sem escopo continuam a abrir-se com
        o flag — o que não volta é a abertura sem escopo por omissão.

        Fase F (persistência e desempenho): por padrão a instância mantém
        UMA conexão SQLite aberta (``persistent_connection=True``, o mesmo
        padrão de ``WorldKnowledgeMemory``) em vez de abrir/comitar/fechar
        uma conexão por operação. A forense mediu ~265.000 commits no
        experimento 12×12 — 3 conexões por relato de descoberta — e cada
        fechamento da última conexão fazia o checkpoint do próprio WAL:
        o custo fixo dominante era abrir + comitar + fechar, não o SQL.
        Com a conexão persistente, cada operação continua confirmada na
        hora (fora de uma rodada) e o WAL só é checkpointado no
        ``close()``/``checkpoint()``. ``persistent_connection=False``
        restaura o modo anterior (uma conexão por operação) e existe para
        medir a diferença no mesmo código. A durabilidade NÃO muda: o
        ``synchronous`` continua o padrão do SQLite (FULL) — nenhum
        enfraquecimento de consistência foi usado para ganhar desempenho.
        """
        if not isinstance(allow_unscoped, bool):
            raise TypeError("allow_unscoped deve ser booleano.")
        if not isinstance(persistent_connection, bool):
            raise TypeError("persistent_connection deve ser booleano.")
        if experiment_id is None and not allow_unscoped:
            raise ValueError(
                "CollectiveMemory exige experiment_id; sem escopo de "
                "experimento, dois leitores no mesmo ficheiro misturam "
                "dados. Passe experiment_id ou declare allow_unscoped=True "
                "para uma ferramenta de operador que assume o ficheiro."
            )
        validate_experiment_id(experiment_id)
        self.experiment_id = experiment_id
        self.allow_unscoped = allow_unscoped
        self.persistent_connection = persistent_connection
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        # A instância é compartilhada pelos workers da população; serializar a
        # transação completa evita BEGIN IMMEDIATE concorrente no mesmo SQLite.
        self._lock = threading.RLock()
        # Fase F: conexão persistente (uma por instância) e estado de rodada.
        self._held_connection: sqlite3.Connection | None = None
        self._round_depth = 0
        self._round_start: dict[str, float] = {}
        self._last_round: dict[str, Any] = {}
        self._rounds = {
            "count": 0, "operations": 0, "transactions": 0,
            "db_seconds": 0.0, "commit_seconds": 0.0, "max_db_seconds": 0.0,
        }
        self._totals: dict[str, float | int] = {
            name: 0 for name in _COLLECTIVE_COUNTERS
        }
        for name in _COLLECTIVE_SECONDS:
            self._totals[name] = 0.0
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30.0,
            isolation_level="IMMEDIATE",
            # Fase F: a conexão persistente é compartilhada pelos workers
            # (serializados pelo RLock, como em WorldKnowledgeMemory);
            # sem isto, um worker em thread levantaria ProgrammingError.
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        self._totals["connections_opened"] += 1
        return connection

    @contextmanager
    def _acquire(self):
        """Uma conexão por operação, ou a conexão persistente compartilhada."""
        if not self.persistent_connection:
            connection = self._connect()
            try:
                yield connection
            finally:
                connection.close()
            return
        if self._held_connection is None:
            self._held_connection = self._connect()
        yield self._held_connection

    @contextmanager
    def _connection(self):
        """Acesso transacional: confirma na hora ou, dentro de uma rodada, no fim dela.

        Fora de uma rodada o comportamento é o de antes (uma transação por
        operação, confirmada na saída — a durabilidade por operação não
        muda). Dentro de uma rodada, cada operação corre dentro de um
        SAVEPOINT: uma operação que falha desfaz só ela; a rodada confirma
        tudo junto ao sair (ver :meth:`round`).
        """
        with self._lock:
            started = time.perf_counter()
            self._totals["operations"] += 1
            in_round = self._round_depth > 0 and self.persistent_connection
            with self._acquire() as connection:
                try:
                    if in_round:
                        connection.execute("SAVEPOINT nlg_collective_operation")
                        try:
                            yield connection
                        except BaseException:
                            connection.execute("ROLLBACK TO nlg_collective_operation")
                            connection.execute("RELEASE nlg_collective_operation")
                            self._totals["rollbacks"] += 1
                            raise
                        connection.execute("RELEASE nlg_collective_operation")
                    else:
                        try:
                            yield connection
                        except BaseException:
                            connection.rollback()
                            self._totals["rollbacks"] += 1
                            raise
                        if connection.in_transaction:
                            commit_started = time.perf_counter()
                            connection.commit()
                            self._totals["transactions"] += 1
                            self._totals["commit_seconds"] += time.perf_counter() - commit_started
                finally:
                    self._totals["db_seconds"] += time.perf_counter() - started

    # ------------------------------------------------------------------ rodada
    @contextmanager
    def round(self):
        """Agrupa as gravações de uma rodada numa única transação (Fase F).

        É o mesmo desenho de ``WorldKnowledgeMemory.round()``: reentrante
        (só a rodada mais externa confirma), e se o bloco levantar exceção
        as gravações da rodada são desfeitas. No modo sem conexão
        persistente a rodada é apenas contada e cada operação confirma na
        hora. ``PopulationRunner.step_all`` entra nesta rodada a cada tick:
        os ~19 relatos de um tick (30 membros) viram 1 commit em vez de
        ~57. Como todos os membros partilham a mesma conexão, dentro da
        rodada cada relato enxerga as gravações dos outros membros do
        mesmo tick — a promoção por duas fontes funciona dentro da rodada
        exatamente como funcionava com commits por relato. A única
        diferença é de durabilidade: uma queda no meio da rodada perde no
        máximo os relatos daquele tick, nunca uma geração inteira.
        """
        with self._lock:
            if self._round_depth == 0:
                self._round_start = {
                    name: float(value) for name, value in self._totals.items()
                }
            self._round_depth += 1
        failed = False
        try:
            if self.persistent_connection and self._round_depth == 1:
                with self._lock, self._acquire() as connection:
                    if not connection.in_transaction:
                        connection.execute("BEGIN IMMEDIATE")
            yield self
        except BaseException:
            failed = True
            self._leave_round(failed=True)
            raise
        else:
            self._leave_round(failed=False)

    def _leave_round(self, *, failed: bool) -> None:
        error: BaseException | None = None
        with self._lock:
            self._round_depth -= 1
            if self._round_depth > 0:
                return
            if self.persistent_connection and self._held_connection is not None:
                connection = self._held_connection
                try:
                    if connection.in_transaction:
                        started = time.perf_counter()
                        if failed:
                            connection.execute("ROLLBACK")
                            self._totals["rollbacks"] += 1
                        else:
                            connection.execute("COMMIT")
                            self._totals["transactions"] += 1
                            self._totals["commit_seconds"] += time.perf_counter() - started
                except sqlite3.Error as exc:
                    error = exc
                    try:
                        connection.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                    self._totals["rollbacks"] += 1
            self._record_round()
        if error is not None:
            raise error

    def _record_round(self) -> None:
        delta = {
            name: float(self._totals[name]) - self._round_start.get(name, 0.0)
            for name in self._totals
        }
        operations = int(delta["operations"])
        self._last_round = {
            "operations": operations,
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
                name: (round(value, 6) if name in _COLLECTIVE_SECONDS else int(value))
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
                "round_open": self._round_depth > 0,
                "totals": totals,
                "rounds": per_round,
                "last_round": dict(self._last_round),
            }

    def reset_stats(self) -> None:
        with self._lock:
            for name in _COLLECTIVE_COUNTERS:
                self._totals[name] = 0
            for name in _COLLECTIVE_SECONDS:
                self._totals[name] = 0.0
            self._rounds = {"count": 0, "operations": 0, "transactions": 0,
                            "db_seconds": 0.0, "commit_seconds": 0.0, "max_db_seconds": 0.0}
            self._last_round = {}
            self._round_start = {}

    # ------------------------------------------------------------------ ciclo de vida
    def close(self) -> None:
        """Confirma o que estiver pendente e fecha a conexão persistente.

        Fechar a última conexão faz o checkpoint do WAL — é por isso que o
        ``finalize`` dos artefatos chama ``checkpoint()``/``close()``: sem
        isto, o ficheiro ``-wal`` pode ficar para trás e o banco parecer
        mais pequeno (ou mais velho) do que é.
        """
        close_error: Exception | None = None
        with self._lock:
            if self._held_connection is not None:
                connection = self._held_connection
                try:
                    if connection.in_transaction:
                        connection.execute("COMMIT")
                        self._totals["transactions"] += 1
                except Exception as exc:
                    close_error = exc
                    try:
                        connection.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                try:
                    connection.close()
                except sqlite3.Error as exc:
                    if close_error is None:
                        close_error = exc
                self._held_connection = None
            self._round_depth = 0
        if close_error is not None:
            raise close_error

    def __enter__(self) -> "CollectiveMemory":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def checkpoint(self) -> dict[str, int]:
        """Força o checkpoint do WAL (``wal_checkpoint(TRUNCATE)``).

        Devolve ``{busy, log_size, checkpointed}`` do SQLite. Não pode
        correr dentro de uma rodada (a transação da rodada está aberta).
        Sem checkpoint, o conteúdo confirmado vive no ficheiro ``-wal`` e
        só entra no ficheiro principal quando a última conexão fecha —
        copiar o ``.sqlite3`` sem checkpoint copia um banco incompleto.
        """
        with self._lock:
            if self._round_depth > 0:
                raise RuntimeError(
                    "Não é possível fazer checkpoint do WAL dentro de uma rodada."
                )
            with self._acquire() as connection:
                if connection.in_transaction:
                    raise RuntimeError(
                        "Não é possível fazer checkpoint do WAL com transação aberta."
                    )
                row = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
                return {
                    "busy": int(row[0]),
                    "log_size": int(row[1]),
                    "checkpointed": int(row[2]),
                }

    def table_counts(self) -> dict[str, int]:
        """Contagem de linhas por tabela (para o manifesto de artefatos)."""
        with self._connection() as connection:
            return {
                table: int(connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0])
                for table in (
                    "discoveries", "discovery_evidence", "validation_history",
                    "discovery_reward_claims", "orphaned_reward_claims",
                )
            }

    def database_size_bytes(self) -> dict[str, int]:
        """Tamanho em disco do banco e dos ficheiros WAL/SHM (0 se ausentes)."""
        sizes: dict[str, int] = {}
        total = 0
        for label, suffix in (
            ("database", ""), ("wal", "-wal"), ("shm", "-shm"),
        ):
            path = Path(str(self.database_path) + suffix)
            size = path.stat().st_size if path.exists() else 0
            sizes[label] = size
            total += size
        sizes["total"] = total
        return sizes

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS memory_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS discoveries (
                    record_id TEXT PRIMARY KEY,
                    discovery_id TEXT NOT NULL,
                    context_key TEXT NOT NULL,
                    phase_id TEXT NOT NULL,
                    phase_revision TEXT NOT NULL,
                    context_id TEXT,
                    status TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.0,
                    payload_json TEXT NOT NULL,
                    spatial_cell_json TEXT,
                    first_seen_at REAL NOT NULL,
                    last_seen_at REAL NOT NULL,
                    observation_count INTEGER NOT NULL DEFAULT 1,
                    UNIQUE(context_key, discovery_id)
                );
                CREATE INDEX IF NOT EXISTS idx_discoveries_context
                    ON discoveries(phase_id, phase_revision, context_id, status);
                CREATE TABLE IF NOT EXISTS discovery_evidence (
                    evidence_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL REFERENCES discoveries(record_id),
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    state_json TEXT,
                    action_json TEXT,
                    consequence_json TEXT,
                    metadata_json TEXT NOT NULL,
                    independent_confirmation INTEGER NOT NULL DEFAULT 0
                        CHECK(independent_confirmation IN (0, 1)),
                    recorded_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_evidence_record
                    ON discovery_evidence(record_id, generation, individual_id);
                CREATE TABLE IF NOT EXISTS validation_history (
                    validation_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL REFERENCES discoveries(record_id),
                    status TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    reviewer TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                -- Fase F: a exportação integral (e a versão antiga do
                -- conhecimento) varria validation_history por record_id
                -- sem índice — O(registros × validações) dentro de um
                -- custo que já era O(evidências) (forense módulo 09 §3.4).
                CREATE INDEX IF NOT EXISTS idx_validation_history_record
                    ON validation_history(record_id);
                CREATE TABLE IF NOT EXISTS discovery_reward_claims (
                    record_id TEXT PRIMARY KEY REFERENCES discoveries(record_id),
                    individual_id TEXT NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    amount INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    applied INTEGER NOT NULL DEFAULT 0,
                    applied_at REAL
                );
                CREATE INDEX IF NOT EXISTS idx_discovery_rewards_pending
                    ON discovery_reward_claims(applied, created_at);
                -- Fase B: claims órfãos resolvidos sem pagamento. Quando o
                -- primeiro observador já não existe na população atual e
                -- não há registro episódico para creditar, o claim é
                -- marcado como aplicado (para de ser pendente para sempre)
                -- e a baixa fica auditada aqui: o conhecimento validado
                -- permanece na memória coletiva; só o pagamento
                -- individual caduca. Ver ``resolve_orphaned_reward``.
                CREATE TABLE IF NOT EXISTS orphaned_reward_claims (
                    record_id TEXT PRIMARY KEY REFERENCES discoveries(record_id),
                    individual_id TEXT NOT NULL,
                    episode_id TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    resolved_at REAL NOT NULL
                );
                """
            )
            row = connection.execute(
                "SELECT value FROM memory_metadata WHERE key = 'schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO memory_metadata(key, value) VALUES('schema_version', ?)",
                    (str(_SCHEMA_VERSION),),
                )
            else:
                version = int(row["value"])
                # Fase F: as migrações abaixo ALTERAM o conteúdo (backfill
                # de claims, rebaixamento de validados legados) — uma
                # versão incremental guardada antes delas ficaria a
                # descrever o conteúdo antigo. Apagá-la força o recálculo
                # integral na próxima leitura (uma só vez por banco).
                content_migrated = False
                if version == 1:
                    # Fase B: o backfill legado também usa a tabela oficial
                    # (antes: +2 fixo no SQL). Reescrito em Python porque o
                    # valor depende do tipo da descoberta; a semântica é a
                    # mesma — primeira evidência por registro (ordem de
                    # registro), INSERT OR IGNORE, tipos sem valor oficial
                    # não geram claim.
                    candidates = connection.execute(
                        """
                        SELECT d.record_id, d.discovery_id, e.individual_id,
                               e.episode_id, e.tick, e.recorded_at
                        FROM discoveries d
                        JOIN discovery_evidence e ON e.record_id = d.record_id
                        WHERE d.status = 'validated'
                          AND EXISTS (
                              SELECT 1 FROM validation_history h
                              WHERE h.record_id = d.record_id
                                AND h.status = 'validated'
                                AND h.reviewer != 'episode-reporter'
                          )
                          AND NOT EXISTS (
                              SELECT 1 FROM validation_history h
                              WHERE h.record_id = d.record_id
                                AND h.status = 'validated'
                                AND h.reviewer = 'episode-reporter'
                          )
                        ORDER BY e.recorded_at, e.evidence_id
                        """
                    ).fetchall()
                    seen_records: set[str] = set()
                    for candidate in candidates:
                        record_id = str(candidate["record_id"])
                        if record_id in seen_records:
                            continue
                        seen_records.add(record_id)
                        amount = reward_for_discovery(str(candidate["discovery_id"]))
                        if amount is None:
                            continue
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO discovery_reward_claims(
                                record_id, individual_id, episode_id, tick,
                                amount, created_at
                            ) VALUES(?, ?, ?, ?, ?, ?)
                            """,
                            (
                                record_id,
                                candidate["individual_id"],
                                candidate["episode_id"],
                                candidate["tick"],
                                amount,
                                candidate["recorded_at"],
                            ),
                        )
                    version = 2
                    content_migrated = True
                    connection.execute(
                        "UPDATE memory_metadata SET value = '2' WHERE key = 'schema_version'"
                    )
                if version == 2:
                    columns = {
                        str(item[1])
                        for item in connection.execute("PRAGMA table_info(discovery_evidence)")
                    }
                    if "independent_confirmation" not in columns:
                        connection.execute(
                            "ALTER TABLE discovery_evidence ADD COLUMN "
                            "independent_confirmation INTEGER NOT NULL DEFAULT 0 "
                            "CHECK(independent_confirmation IN (0, 1))"
                        )
                    legacy_multi_source = connection.execute(
                        """
                        SELECT d.record_id
                        FROM discoveries d
                        WHERE d.status = 'validated'
                          AND (
                              SELECT COUNT(DISTINCT e.individual_id)
                              FROM discovery_evidence e
                              WHERE e.record_id = d.record_id
                          ) >= 2
                        """
                    ).fetchall()
                    for item in legacy_multi_source:
                        connection.execute(
                            "UPDATE discovery_evidence SET independent_confirmation=1 "
                            "WHERE record_id=?",
                            (str(item["record_id"]),),
                        )
                    legacy_single_source = connection.execute(
                        """
                        SELECT d.record_id
                        FROM discoveries d
                        WHERE d.status = 'validated'
                          AND (
                              SELECT COUNT(DISTINCT e.individual_id)
                              FROM discovery_evidence e
                              WHERE e.record_id = d.record_id
                          ) < 2
                        """
                    ).fetchall()
                    for item in legacy_single_source:
                        record_id = str(item["record_id"])
                        now = time.time()
                        validation_id = _digest(
                            f"migration-independent-confirmation:{record_id}"
                        )
                        connection.execute(
                            "UPDATE discoveries SET status='candidate', confidence=0.0 "
                            "WHERE record_id=?",
                            (record_id,),
                        )
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO validation_history(
                                validation_id, record_id, status, confidence,
                                reviewer, reason, recorded_at
                            ) VALUES(?, ?, 'candidate', 0.0, ?, ?, ?)
                            """,
                            (
                                validation_id, record_id,
                                "independent-confirmation-migration",
                                "Registro legado rebaixado a candidato: havia menos de "
                                "duas fontes individuais distintas.",
                                now,
                            ),
                        )
                    version = 3
                    content_migrated = True
                    connection.execute(
                        "UPDATE memory_metadata SET value = '3' WHERE key = 'schema_version'"
                    )
                if version != _SCHEMA_VERSION:
                    raise ValueError("Versão do banco de memória não suportada.")
                if content_migrated:
                    connection.execute(
                        "DELETE FROM memory_metadata WHERE key = ?",
                        (_KNOWLEDGE_VERSION_KEY,),
                    )
            # Fase E: coluna dedicada à célula semântica de B (só
            # ``final-point-found`` a preenche). Bancos criados antes
            # desta fase não a têm — a migração é idempotente e não muda
            # a versão do esquema: NULL significa "sem célula" e os
            # registros antigos continuam válidos (a célula é relatada
            # de novo na próxima descoberta).
            columns = {
                str(item[1])
                for item in connection.execute("PRAGMA table_info(discoveries)")
            }
            if "spatial_cell_json" not in columns:
                connection.execute(
                    "ALTER TABLE discoveries ADD COLUMN spatial_cell_json TEXT"
                )
            ensure_experiment_namespace(connection, self.experiment_id)

    # ------------------------------------------------------- versão do conhecimento
    def _bump_knowledge_version(
        self, connection: sqlite3.Connection, mutation: str
    ) -> None:
        """Encadeia a versão do conhecimento a uma mutação (Fase F).

        Deve correr DENTRO da mesma transação da mutação: se a transação
        for desfeita, a versão volta com ela. Sem linha guardada (banco
        antigo, ou versão nunca lida), não há nada para encadear — a
        próxima leitura de :attr:`knowledge_version` calcula o hash
        integral do conteúdo atual e guarda-o.
        """
        row = connection.execute(
            "SELECT value FROM memory_metadata WHERE key = ?",
            (_KNOWLEDGE_VERSION_KEY,),
        ).fetchone()
        if row is None:
            return
        version = hashlib.sha256(
            f"{row['value']}:{mutation}".encode("utf-8")
        ).hexdigest()[:20]
        connection.execute(
            "UPDATE memory_metadata SET value = ? WHERE key = ?",
            (version, _KNOWLEDGE_VERSION_KEY),
        )

    def classify_and_record(
        self,
        discovery_id: str,
        *,
        phase_id: str,
        phase_revision: str | int,
        individual_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        context_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        validated: bool = True,
        spatial_cell: tuple[int, int] | None = None,
        spatial_link: tuple[tuple[int, int], tuple[int, int]] | None = None,
    ) -> bool:
        """Registra evidência; a promoção exige duas fontes individuais distintas.

        validated=True indica que esta observação está elegível para confirmação.
        Repetições do mesmo indivíduo não contam como uma segunda fonte.

        spatial_cell (Fase E, generalizado): célula semântica de uma
        localização compartilhada — B (``final-point-found``), chave
        (``item-collected`` de item-chave), inimigo (``enemy-found``)
        ou armadilha (``trap-found``). Viaja FORA do payload — nunca em
        ``state``/``action``/``consequence``/``metadata`` — e vive numa
        coluna dedicada, lida só por :meth:`validated_discovery_location`
        (e, para B, :meth:`validated_final_point`). O payload da
        descoberta (o que ``search()``/``export_json()``/
        ``query_for_agent`` devolvem) continua sem coordenadas, como a
        Fase B exigiu; a primeira célula relatada vence e as seguintes
        só preenchem quando ainda não há nenhuma — EXCETO para
        ``enemy-found``: inimigos se movem, e a célula guardada é
        sempre a ÚLTIMA observada (localização conhecida mais recente,
        com o instante/geração da observação na evidência).

        spatial_link (teleporte): par de células semânticas
        ``(origem, destino)`` de uma ligação ``teleporter-link`` — a
        ligação é o aprendizado valioso; um pad sozinho sem o destino
        não serve. Vive na mesma coluna dedicada, como
        ``{"x", "y", "to_x", "to_y"}``, e só é lido por
        :meth:`validated_teleporter_links`. Não combine com
        ``spatial_cell`` no mesmo registro.
        """
        if spatial_cell is not None and spatial_link is not None:
            raise ValueError("spatial_cell e spatial_link não podem ser combinados.")
        if spatial_cell is not None and (
            not isinstance(spatial_cell, tuple)
            or len(spatial_cell) != 2
            or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in spatial_cell
            )
        ):
            raise ValueError("spatial_cell deve ser (x, y) com inteiros não negativos.")
        if spatial_link is not None and (
            not isinstance(spatial_link, tuple)
            or len(spatial_link) != 2
            or any(
                not isinstance(cell, tuple)
                or len(cell) != 2
                or any(
                    isinstance(value, bool) or not isinstance(value, int) or value < 0
                    for value in cell
                )
                for cell in spatial_link
            )
        ):
            raise ValueError(
                "spatial_link deve ser ((x, y), (to_x, to_y)) com inteiros não negativos."
            )
        required = {
            "discovery_id": discovery_id,
            "phase_id": phase_id,
            "individual_id": individual_id,
            "episode_id": episode_id,
        }
        if any(not isinstance(value, str) or not value.strip() for value in required.values()):
            raise ValueError("IDs de descoberta, fase, indivíduo e episódio são obrigatórios.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        if not isinstance(context_id, str) or not context_id.strip():
            raise ValueError("context_id é obrigatório para impedir deduplicação fora de contexto.")
        if not isinstance(validated, bool):
            raise TypeError("validated deve ser booleano.")

        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("metadata deve ser um objeto/dicionário.")
        details = dict(metadata or {})
        if validated and any(
            key not in details or not _has_evidence(details[key])
            for key in ("state", "action", "consequence")
        ):
            raise ValueError(
                "Confirmação independente exige state, action e consequence como evidências."
            )
        # Fase F: o ``metadata_json`` da evidência NÃO duplica
        # state/action/consequence — já vivem nas suas colunas próprias
        # (``state_json``/``action_json``/``consequence_json``). A forense
        # mediu amplificação ~3× do payload da observação (o mesmo
        # state/action/consequence em ``state_json`` + ``action_json`` +
        # ``consequence_json`` + dentro de ``metadata_json`` + dentro de
        # ``payload_json`` do registro): só esta cópia, por evidência
        # (88.332 no experimento), era ~1/3 do banco. O digest da
        # evidência é calculado SOBRE A FORMA ARMAZENADA — por isso a
        # importação continua a validar: linhas legadas guardam o
        # ``metadata`` completo e o digest antigo; linhas novas guardam o
        # ``metadata`` reduzido e o digest novo. ``payload`` (um por
        # registro) mantém o ``metadata`` completo, como antes.
        stored_metadata = {
            key: value
            for key, value in details.items()
            if key not in ("state", "action", "consequence")
        }
        metadata_json = _json(stored_metadata)
        phase_version = str(phase_revision)
        context_key, record_id = _record_identity(
            discovery_id,
            phase_id=phase_id,
            phase_revision=phase_version,
            context_id=context_id,
        )
        now = time.time()
        evidence = {
            "record_id": record_id,
            "individual_id": individual_id,
            "generation": generation,
            "episode_id": episode_id,
            "tick": tick,
            "state": details.get("state"),
            "action": details.get("action"),
            "consequence": details.get("consequence"),
            "metadata": stored_metadata,
        }
        evidence_id = _digest(_json(evidence))
        payload = {
            "state": details.get("state"),
            "action": details.get("action"),
            "consequence": details.get("consequence"),
            "metadata": details,
        }
        # Carimbo de interface (módulo 07): sob qual interface de
        # observação/ação a evidência foi produzida. O replay só reutiliza
        # registros com a mesma assinatura; registros antigos sem carimbo
        # são legados não identificados.
        interface_signature = details.get("interface_signature")
        if isinstance(interface_signature, str) and interface_signature:
            payload["interface_signature"] = interface_signature

        if spatial_link is not None:
            (from_x, from_y), (to_x, to_y) = spatial_link
            spatial_cell_json = _json(
                {"x": from_x, "y": from_y, "to_x": to_x, "to_y": to_y}
            )
        else:
            spatial_cell_json = (
                None if spatial_cell is None else _json({"x": spatial_cell[0], "y": spatial_cell[1]})
            )
        # Inimigos se movem: a célula guardada é a última observada.
        # Localizações fixas (B, chave, armadilha, pads) mantêm a
        # primeira célula relatada.
        overwrite_spatial_cell = discovery_id.startswith("enemy-found:")
        with self._connection() as connection:
            # Fase F: dentro de uma rodada a transação já está aberta
            # (``round()``) — um BEGIN aqui levantaria "cannot start a
            # transaction within a transaction". Fora dela, o BEGIN
            # explícito preserva o comportamento anterior.
            if not connection.in_transaction:
                connection.execute("BEGIN IMMEDIATE")
            self._totals["classifications"] += 1
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO discoveries(
                    record_id, discovery_id, context_key, phase_id, phase_revision,
                    context_id, status, confidence, payload_json, spatial_cell_json,
                    first_seen_at, last_seen_at, observation_count
                ) VALUES(?, ?, ?, ?, ?, ?, 'candidate', 0.0, ?, ?, ?, ?, 1)
                """,
                (
                    record_id, discovery_id, context_key, phase_id, phase_version,
                    context_id, _json(payload), spatial_cell_json, now, now,
                ),
            )
            is_new = cursor.rowcount == 1
            if not is_new:
                connection.execute(
                    """
                    UPDATE discoveries
                    SET last_seen_at = ?, observation_count = observation_count + 1,
                        spatial_cell_json = CASE
                            WHEN ? = 1 AND ? IS NOT NULL THEN ?
                            ELSE COALESCE(spatial_cell_json, ?)
                        END
                    WHERE record_id = ?
                    """,
                    (
                        now,
                        1 if overwrite_spatial_cell else 0,
                        spatial_cell_json,
                        spatial_cell_json,
                        spatial_cell_json,
                        record_id,
                    ),
                )

            connection.execute(
                """
                INSERT INTO discovery_evidence(
                    evidence_id, record_id, individual_id, generation, episode_id,
                    tick, state_json, action_json, consequence_json, metadata_json,
                    independent_confirmation, recorded_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(evidence_id) DO UPDATE SET
                    independent_confirmation = MAX(
                        discovery_evidence.independent_confirmation,
                        excluded.independent_confirmation
                    )
                """,
                (
                    evidence_id, record_id, individual_id, generation, episode_id,
                    tick,
                    None if evidence["state"] is None else _json(evidence["state"]),
                    None if evidence["action"] is None else _json(evidence["action"]),
                    None if evidence["consequence"] is None else _json(evidence["consequence"]),
                    metadata_json, int(validated), now,
                ),
            )

            was_candidate = False
            if validated:
                independent_sources = int(connection.execute(
                    """
                    SELECT COUNT(DISTINCT individual_id)
                    FROM discovery_evidence
                    WHERE record_id = ? AND independent_confirmation = 1
                    """,
                    (record_id,),
                ).fetchone()[0])
                current = connection.execute(
                    "SELECT status, payload_json FROM discoveries WHERE record_id = ?",
                    (record_id,),
                ).fetchone()
                current_status = str(current["status"])
                if current_status == "candidate" and independent_sources >= 2:
                    was_candidate = True
                    current_payload = json.loads(current["payload_json"])
                    if any(
                        not _has_evidence(current_payload.get(key))
                        for key in ("state", "action", "consequence")
                    ):
                        current_payload = (
                            _payload_from_first_independent_evidence(connection, record_id)
                            or current_payload
                        )
                    connection.execute(
                        """
                        UPDATE discoveries
                        SET status='validated', confidence=1.0, payload_json=?
                        WHERE record_id=?
                        """,
                        (_json(current_payload), record_id),
                    )
                    validation_status = "validated"
                    reviewer = "independent-evidence"
                    reason = (
                        "Duas fontes individuais distintas forneceram evidências "
                        "observacionais próprias no mesmo contexto."
                    )
                elif current_status in {"refuted", "disputed"} and independent_sources >= 2:
                    connection.execute(
                        "UPDATE discoveries SET status='disputed', confidence=0.5 "
                        "WHERE record_id=?",
                        (record_id,),
                    )
                    validation_status = "disputed"
                    reviewer = "independent-evidence"
                    reason = (
                        "Duas fontes distintas apresentaram novas evidências para "
                        "um registro anteriormente refutado ou disputado."
                    )
                else:
                    validation_status = None
                if validation_status is not None:
                    validation_id = _digest(
                        f"{record_id}:{evidence_id}:{validation_status}:{reviewer}"
                    )
                    connection.execute(
                        """
                        INSERT OR IGNORE INTO validation_history(
                            validation_id, record_id, status, confidence,
                            reviewer, reason, recorded_at
                        ) VALUES(?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            validation_id, record_id, validation_status,
                            1.0 if validation_status == "validated" else 0.5,
                            reviewer, reason, now,
                        ),
                    )

            if was_candidate:
                # Fase B: o valor do claim vem da tabela oficial de
                # pontuação (``domain/scoring_table.py``) — nunca mais o
                # +2 fixo. Tipo sem valor oficial (ex.:
                # ``objective-completion``, cujo feito já é pago pela
                # descoberta que o produziu) não gera claim: o registro
                # continua validado como conhecimento, mas nenhuma
                # recompensa arbitrária é atribuída (regra 10).
                amount = reward_for_discovery(discovery_id)
                if amount is not None:
                    first_evidence = connection.execute(
                        """
                        SELECT individual_id, episode_id, tick
                        FROM discovery_evidence
                        WHERE record_id = ? AND independent_confirmation = 1
                        ORDER BY recorded_at, evidence_id LIMIT 1
                        """,
                        (record_id,),
                    ).fetchone()
                    if first_evidence is not None:
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO discovery_reward_claims(
                                record_id, individual_id, episode_id, tick, amount, created_at
                            ) VALUES(?, ?, ?, ?, ?, ?)
                            """,
                            (
                                record_id,
                                first_evidence["individual_id"],
                                first_evidence["episode_id"],
                                first_evidence["tick"],
                                amount,
                                now,
                            ),
                        )
            # Fase F: a versão incremental do conhecimento muda com esta
            # gravação, na mesma transação (ver ``knowledge_version``).
            final_status = connection.execute(
                "SELECT status FROM discoveries WHERE record_id = ?",
                (record_id,),
            ).fetchone()["status"]
            self._bump_knowledge_version(
                connection, f"classify:{record_id}:{evidence_id}:{final_status}"
            )
            return is_new

    def is_validated(
        self,
        discovery_id: str,
        *,
        phase_id: str,
        phase_revision: str | int,
        context_id: str,
    ) -> bool:
        """Informa se a descoberta já alcançou o limiar de duas fontes independentes."""
        if not all(isinstance(value, str) and value.strip() for value in (
            discovery_id, phase_id, context_id
        )):
            raise ValueError("IDs da consulta de validação não podem ser vazios.")
        _context_key, record_id = _record_identity(
            discovery_id,
            phase_id=phase_id,
            phase_revision=phase_revision,
            context_id=context_id,
        )
        with self._connection() as connection:
            row = connection.execute(
                "SELECT status FROM discoveries WHERE record_id=?",
                (record_id,),
            ).fetchone()
        return row is not None and row["status"] == "validated"

    def validated_discovery_location(
        self,
        *,
        discovery_id: str,
        phase_id: str,
        phase_revision: str | int,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[int, int] | None:
        """Célula semântica de um registro validado que carrega localização.

        Generalização de :meth:`validated_final_point` (Fase E) para
        todo o aprendizado compartilhado: B, chave, inimigo (última
        localização conhecida) e armadilha. Só existe retorno quando
        HÁ um registro validado com este ``discovery_id`` — duas fontes
        individuais distintas, o mesmo limiar de qualquer descoberta.
        Os registros de localização são globais por identidade
        (``_record_identity``): a localização é um fato da fase, não do
        contexto de decisão de quem a observou — dois contextos
        diferentes validam o MESMO registro. O leitor devolve a célula
        do registro validado visto por último, o que para inimigos é a
        observação mais recente. O retorno é SÓ a célula ``(x, y)`` — sem state/action,
        sem rota, sem direção, sem vetor. Leitura de coluna dedicada:
        exige a capability do avaliador (módulo 33); a célula vive na
        coluna ``spatial_cell_json`` do registro (nunca no payload) e
        só é lida aqui. A cada chamada o status é re-verificado e a
        célula é relida — sem cache, porque a célula de um inimigo
        muda a cada nova observação.
        """
        _require_evaluator_authorization(authorization, "validated_discovery_location")
        if not isinstance(discovery_id, str) or not discovery_id.strip():
            raise ValueError("discovery_id não pode ser vazio.")
        if not isinstance(phase_id, str) or not phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        phase_version = str(phase_revision)
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT spatial_cell_json FROM discoveries
                WHERE discovery_id = ? AND phase_id = ?
                    AND phase_revision = ? AND status = 'validated'
                ORDER BY last_seen_at DESC, record_id LIMIT 1
                """,
                (discovery_id, phase_id, phase_version),
            ).fetchone()
            if row is None:
                return None
            raw_cell = row["spatial_cell_json"]
        return _parse_spatial_cell(raw_cell)

    def validated_teleporter_links(
        self,
        *,
        phase_id: str,
        phase_revision: str | int,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[tuple[tuple[int, int], tuple[int, int]], ...]:
        """Pares de células (origem, destino) das ligações de teleporte validadas.

        Cada ligação ``teleporter-link`` validada (duas fontes) devolve
        o par de pads — a ligação é o aprendizado valioso; um pad
        sozinho sem o destino não serve. Só células, sem rota, direção
        ou vetor; exige a capability do avaliador, como os demais
        leitores de localização.
        """
        _require_evaluator_authorization(authorization, "validated_teleporter_links")
        if not isinstance(phase_id, str) or not phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        phase_version = str(phase_revision)
        prefix = f"teleporter-link:{phase_id}:{phase_version}:"
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT spatial_cell_json FROM discoveries
                WHERE discovery_id LIKE ? AND phase_id = ?
                    AND phase_revision = ? AND status = 'validated'
                ORDER BY last_seen_at DESC, record_id
                """,
                (prefix + "%", phase_id, phase_version),
            ).fetchall()
        links: list[tuple[tuple[int, int], tuple[int, int]]] = []
        for row in rows:
            raw = row["spatial_cell_json"]
            if not isinstance(raw, str):
                continue
            try:
                cell = json.loads(raw)
            except (ValueError, TypeError):
                continue
            if (
                not isinstance(cell, dict)
                or not _is_cell_int(cell.get("x"))
                or not _is_cell_int(cell.get("y"))
                or not _is_cell_int(cell.get("to_x"))
                or not _is_cell_int(cell.get("to_y"))
            ):
                continue
            links.append(((int(cell["x"]), int(cell["y"])), (int(cell["to_x"]), int(cell["to_y"]))))
        return tuple(links)

    def validated_final_point(
        self,
        *,
        phase_id: str,
        phase_revision: str | int,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[int, int] | None:
        """Célula semântica de B de um registro ``final-point-found`` validado (Fase E).

        Política de visibilidade (decisão D-E1): a localização de B é
        conhecimento espacial da POPULAÇÃO — não do indivíduo antes da
        descoberta. Só existe retorno quando o registro foi validado por
        DUAS fontes individuais distintas (o mesmo limiar de qualquer
        descoberta); antes disso, ``None``. O retorno é SÓ a célula
        ``(x, y)`` — sem state/action, sem rota, sem direção, sem vetor:
        a partilha é feita pelo episódio, que semeia a célula no mapa
        individual (origem ``"memory"``); o sensor e a memória individual
        nunca recebem a célula antes da descoberta legítima.

        Leitura de coluna dedicada: exige a capability do avaliador
        (módulo 33) — o indivíduo consulta a memória coletiva por
        ``query_for_agent``, cuja sanitização remove coordenadas. A célula
        vive na coluna ``spatial_cell_json`` do registro (nunca no
        payload: ``search()``/``export_json()`` não a devolvem) e só é
        lida aqui, depois da validação.
        """
        _require_evaluator_authorization(authorization, "validated_final_point")
        if not isinstance(phase_id, str) or not phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        phase_version = str(phase_revision)
        discovery_id = f"final-point-found:{phase_id}:{phase_version}"
        return self.validated_discovery_location(
            discovery_id=discovery_id,
            phase_id=phase_id,
            phase_revision=phase_version,
            authorization=authorization,
        )

    def validated_spatial_offers(
        self,
        *,
        phase_id: str,
        phase_revision: str | int,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Ofertas de mapa de descobertas espaciais validadas (Fase 1 do chat dos vivos).

        Devolve os registros ``spatial-cell:<x>:<y>`` com status ``validated``
        (duas fontes individuais distintas) e célula guardada na coluna
        dedicada ``spatial_cell_json``, ordenados pela primeira observação.
        Cada oferta carrega a célula e a proveniência do PRIMEIRO descobridor
        (quem recebe os pontos; os demais recebem só a informação) — lida da
        evidência mais antiga do registro.

        Só células comuns entram aqui: ``final-point-found`` (B) NUNCA é
        oferta — B é semeado no mapa pelo episódio via
        :meth:`validated_final_point`, nunca via chat. Células secretas de
        objetivo também nunca são registradas como ``spatial-cell`` (o
        portão de segredo as exclui no relato), e o consumidor confirma
        isso de novo antes de aceitar.

        Leitura de coluna dedicada: exige a capability do avaliador (módulo
        33), como :meth:`validated_final_point` — o indivíduo consulta a
        memória coletiva por ``query_for_agent``, cuja sanitização remove
        coordenadas. A célula vive na coluna ``spatial_cell_json`` do
        registro (nunca no payload) e só é lida aqui, depois da validação.
        """
        _require_evaluator_authorization(authorization, "validated_spatial_offers")
        if not isinstance(phase_id, str) or not phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        phase_version = str(phase_revision)
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT record_id, discovery_id, spatial_cell_json, first_seen_at
                FROM discoveries
                WHERE phase_id = ? AND phase_revision = ?
                    AND status = 'validated'
                    AND discovery_id LIKE 'spatial-cell:%'
                    AND spatial_cell_json IS NOT NULL
                ORDER BY first_seen_at ASC, record_id ASC
                """,
                (phase_id, phase_version),
            ).fetchall()
            offers: list[dict[str, Any]] = []
            for record_id, discovery_id, raw_cell, _first_seen in rows:
                cell = _parse_spatial_cell(raw_cell)
                if cell is None:
                    continue
                first = connection.execute(
                    """
                    SELECT individual_id, generation, episode_id, tick
                    FROM discovery_evidence
                    WHERE record_id = ?
                    ORDER BY recorded_at ASC, evidence_id ASC
                    LIMIT 1
                    """,
                    (record_id,),
                ).fetchone()
                if first is None:
                    continue
                offers.append({
                    "record_id": record_id,
                    "discovery_id": discovery_id,
                    "cell": cell,
                    "sender_id": first[0],
                    "generation": int(first[1]),
                    "episode_id": first[2],
                    "tick": int(first[3]),
                })
        return tuple(offers)

    def query_for_agent(
        self,
        *,
        phase_id: str,
        phase_revision: str | int,
        context_id: str,
        limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        """Retorna fatos validados no contexto exato, sem carregar evidências históricas."""
        if not isinstance(context_id, str) or not context_id.strip():
            raise ValueError("context_id é obrigatório para consulta contextual.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit deve ser inteiro entre 1 e 10000.")
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT record_id, discovery_id, phase_id, phase_revision, context_id,
                       status, confidence, payload_json, observation_count, last_seen_at,
                       (SELECT MAX(generation) FROM discovery_evidence
                        WHERE discovery_evidence.record_id = discoveries.record_id) AS latest_generation
                FROM discoveries
                WHERE phase_id = ? AND phase_revision = ? AND context_id = ?
                  AND status = 'validated'
                ORDER BY last_seen_at DESC, record_id
                LIMIT ?
                """,
                (phase_id, str(phase_revision), context_id, limit),
            ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["payload"] = _agent_safe_payload(json.loads(item.pop("payload_json")))
            results.append(item)
        return tuple(results)

    def set_validation(
        self,
        record_id: str,
        *,
        status: str,
        confidence: float,
        reviewer: str,
        reason: str,
    ) -> None:
        if not isinstance(record_id, str) or not record_id:
            raise ValueError("record_id não pode ser vazio.")
        if status not in {"validated", "refuted", "disputed"}:
            raise ValueError("status deve ser validated, refuted ou disputed.")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence deve ser numérico.")
        if not 0.0 <= float(confidence) <= 1.0:
            raise ValueError("confidence deve estar entre 0 e 1.")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError("reviewer não pode ser vazio.")
        if not isinstance(reason, str):
            raise TypeError("reason deve ser texto.")
        now = time.time()
        validation_id = _digest(
            _json(
                {
                    "record_id": record_id,
                    "status": status,
                    "confidence": float(confidence),
                    "reviewer": reviewer,
                    "reason": reason,
                    "recorded_at": now,
                }
            )
        )
        with self._connection() as connection:
            # Fase F: ver ``classify_and_record`` — dentro de uma rodada a
            # transação já está aberta.
            if not connection.in_transaction:
                connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT status, payload_json FROM discoveries WHERE record_id = ?",
                (record_id,),
            ).fetchone()
            if current is None:
                raise KeyError(f"Descoberta não encontrada: {record_id}")
            if status == "validated":
                independent_sources = int(connection.execute(
                    """
                    SELECT COUNT(DISTINCT individual_id)
                    FROM discovery_evidence
                    WHERE record_id = ? AND independent_confirmation = 1
                    """,
                    (record_id,),
                ).fetchone()[0])
                if independent_sources < 2:
                    raise ValueError(
                        "Não é possível validar descoberta sem duas confirmações "
                        "de indivíduos distintos."
                    )
                payload = json.loads(current["payload_json"])
                if any(
                    not _has_evidence(payload.get(key))
                    for key in ("state", "action", "consequence")
                ):
                    raise ValueError(
                        "Não é possível validar descoberta sem state, action e consequence."
                    )
            connection.execute(
                """
                UPDATE discoveries
                SET status = ?, confidence = ?, last_seen_at = ?
                WHERE record_id = ?
                """,
                (status, float(confidence), now, record_id),
            )
            connection.execute(
                """
                INSERT INTO validation_history(
                    validation_id, record_id, status, confidence, reviewer, reason, recorded_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?)
                """,
                (validation_id, record_id, status, float(confidence), reviewer, reason, now),
            )
            if status == "validated":
                immediate_reward = connection.execute(
                    """
                    SELECT 1 FROM validation_history
                    WHERE record_id = ? AND status = 'validated'
                      AND reviewer = 'episode-reporter'
                    LIMIT 1
                    """,
                    (record_id,),
                ).fetchone()
                if immediate_reward is None:
                    connection.execute(
                        """
                        INSERT OR IGNORE INTO discovery_reward_claims(
                            record_id, individual_id, episode_id, tick, amount, created_at
                        )
                        SELECT record_id, individual_id, episode_id, tick, 2, ?
                        FROM discovery_evidence
                        WHERE record_id = ? AND independent_confirmation = 1
                        ORDER BY recorded_at, evidence_id
                        LIMIT 1
                        """,
                        (now, record_id),
                    )
            # Fase F: a versão incremental muda com esta validação, na
            # mesma transação (ver ``knowledge_version``).
            self._bump_knowledge_version(
                connection, f"set-validation:{record_id}:{validation_id}"
            )

    def pending_rewards(self) -> tuple[dict[str, Any], ...]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT claims.record_id, claims.individual_id, claims.episode_id,
                       claims.tick, claims.amount, claims.created_at,
                       discoveries.payload_json
                FROM discovery_reward_claims AS claims
                JOIN discoveries ON discoveries.record_id = claims.record_id
                WHERE claims.applied = 0
                ORDER BY claims.created_at, claims.record_id
                """
            ).fetchall()
        rewards = []
        for row in rows:
            reward = dict(row)
            # A recompensa é contabilidade do avaliador: o consumidor só usa
            # record_id/individual_id/episode_id/tick/amount. O payload de
            # evidência completo fica no banco (acervo de auditoria); o que
            # é entregue aqui é a visão sanitizada do módulo 01 — sem
            # state/action, sem célula/coordenadas, sem goal_distance/bearing
            # e sem next_observation — para que a recompensa de vitória não
            # transforme informação secreta do avaliador em conhecimento
            # transmissível/herdável. O discovery_id NÃO viaja no claim
            # (módulo 26, E2): era a identidade legível que ligava o +2 à
            # descoberta de fase que o herdeiro vê em query_for_agent; sem
            # ele, o claim é só um escalar com a contabilidade (record_id)
            # que o coordenador precisa para deduzir e marcar como aplicado.
            reward["payload"] = sanitize_for_agent(json.loads(reward.pop("payload_json")))
            rewards.append(reward)
        return tuple(rewards)

    def mark_rewards_applied(self, record_ids: Any) -> int:
        """Marca vários claims como aplicados numa só transação (Fase F).

        O coordenador aplicava um claim por conexão/commit (até 1.071 no
        experimento); o loteamento reduz isso a uma transação por geração.
        Devolve quantos claims mudaram de pendente para aplicado.
        """
        ids = [
            record_id
            for record_id in dict.fromkeys(record_ids)
            if isinstance(record_id, str) and record_id
        ]
        if not ids:
            return 0
        now = time.time()
        with self._connection() as connection:
            changed = 0
            for record_id in ids:
                cursor = connection.execute(
                    """
                    UPDATE discovery_reward_claims
                    SET applied = 1, applied_at = ?
                    WHERE record_id = ? AND applied = 0
                    """,
                    (now, record_id),
                )
                changed += cursor.rowcount
            if changed:
                self._bump_knowledge_version(
                    connection,
                    f"rewards-applied:{changed}:{_digest(','.join(sorted(ids)))}",
                )
            return changed

    def mark_reward_applied(self, record_id: str) -> bool:
        return self.mark_rewards_applied((record_id,)) == 1

    def resolve_orphaned_reward(
        self,
        record_id: str,
        *,
        individual_id: str,
        episode_id: str,
        amount: int,
        reason: str,
    ) -> bool:
        """Baixa um claim cujo autor não pode mais ser pago (Fase B).

        O claim só chega aqui quando o primeiro observador não existe na
        população atual E não há registro episódico para creditar (o
        coordenador tenta os dois antes). O claim é marcado como aplicado
        — para de ser devolvido por ``pending_rewards()`` para sempre — e
        a baixa fica auditada em ``orphaned_reward_claims``. O
        conhecimento validado NÃO é apagado: só o pagamento individual
        caduca. A recompensa pertence ao primeiro descobridor (regras do
        projeto §3); pagar o valor ao genoma/linhagem de outro indivíduo
        seria atribuir a outrem um feito que não foi dele — por isso o
        destino do órfão é a baixa auditada, não a transferência.
        """
        if not record_id or not individual_id or not episode_id:
            raise ValueError("record_id, individual_id e episode_id são obrigatórios.")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
            raise ValueError("amount deve ser inteiro positivo.")
        if not reason.strip():
            raise ValueError("reason não pode ser vazio.")
        now = time.time()
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE discovery_reward_claims
                SET applied = 1, applied_at = ?
                WHERE record_id = ? AND applied = 0
                """,
                (now, record_id),
            )
            if cursor.rowcount != 1:
                return False
            connection.execute(
                """
                INSERT OR IGNORE INTO orphaned_reward_claims(
                    record_id, individual_id, episode_id, amount, reason, resolved_at
                ) VALUES(?, ?, ?, ?, ?, ?)
                """,
                (record_id, individual_id, episode_id, amount, reason, now),
            )
            # Fase F: a baixa do órfão muda o conteúdo (claim + auditoria).
            self._bump_knowledge_version(
                connection, f"orphaned:{record_id}"
            )
            return True

    def orphaned_rewards(self) -> tuple[dict[str, Any], ...]:
        """Claims órfãos baixados sem pagamento, em ordem de resolução."""
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT record_id, individual_id, episode_id, amount, reason, resolved_at
                FROM orphaned_reward_claims
                ORDER BY resolved_at, record_id
                """
            ).fetchall()
        return tuple(dict(row) for row in rows)

    def search(
        self,
        *,
        phase_id: str | None = None,
        phase_revision: str | int | None = None,
        context_id: str | None = None,
        status: str | None = None,
        limit: int = 100,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Busca bruta no acervo — só avaliador (módulo 33).

        Devolve payload integral, evidência e histórico de validação,
        incluindo registros ``candidate`` não validados. Sem a capability
        do avaliador a chamada é recusada; a visão do indivíduo é
        :meth:`query_for_agent`.
        """
        _require_evaluator_authorization(authorization, "CollectiveMemory.search()")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit deve ser inteiro entre 1 e 10000.")
        if status is not None and status not in _VALID_STATUSES:
            raise ValueError("status de descoberta inválido.")
        clauses: list[str] = []
        parameters: list[Any] = []
        for column, value in (
            ("phase_id", phase_id),
            ("phase_revision", None if phase_revision is None else str(phase_revision)),
            ("context_id", context_id),
            ("status", status),
        ):
            if value is not None:
                clauses.append(f"{column} = ?")
                parameters.append(value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connection() as connection:
            rows = connection.execute(
                f"SELECT * FROM discoveries{where} ORDER BY last_seen_at DESC, record_id LIMIT ?",
                (*parameters, limit),
            ).fetchall()
            results: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                item.pop("spatial_cell_json", None)  # Fase E: só validated_final_point a lê
                item["payload"] = json.loads(item.pop("payload_json"))
                evidence_rows = connection.execute(
                    """
                    SELECT individual_id, generation, episode_id, tick, state_json,
                           action_json, consequence_json, metadata_json,
                           independent_confirmation, recorded_at
                    FROM discovery_evidence WHERE record_id = ? ORDER BY recorded_at, evidence_id
                    """,
                    (row["record_id"],),
                ).fetchall()
                item["evidence"] = []
                for evidence_row in evidence_rows:
                    evidence = dict(evidence_row)
                    for key in ("state_json", "action_json", "consequence_json", "metadata_json"):
                        raw = evidence.pop(key)
                        evidence[key.removesuffix("_json")] = None if raw is None else json.loads(raw)
                    item["evidence"].append(evidence)
                item["validation_history"] = [
                    dict(entry)
                    for entry in connection.execute(
                        """
                        SELECT status, confidence, reviewer, reason, recorded_at
                        FROM validation_history WHERE record_id = ? ORDER BY recorded_at, validation_id
                        """,
                        (row["record_id"],),
                    ).fetchall()
                ]
                results.append(item)
        return tuple(results)

    @property
    def knowledge_version(self) -> str:
        """Fingerprint estável do conteúdo atual da memória coletiva (Fase F).

        Só o hash (20 hex) viaja — nenhum conteúdo — por isso a propriedade
        continua aberta: o coordenador a grava como metadado do episódio e
        o laboratório a lê sem capability. O acervo bruto por trás do hash
        continua fechado por :meth:`export_json` (módulo 33).

        Antes desta fase, cada leitura exportava o acervo INTEGRAL para
        JSON e hasheava-o — O(N) por geração (forense módulo 09: 0,60 s
        com o banco vazio → 8,82 s com 88.332 linhas, pago 1× por geração
        em ``begin_generation``). Agora a versão é INCREMENTAL: cada
        mutação (``classify_and_record``, ``set_validation``,
        ``import_json``, marcação/baixa de claims) encadeia
        ``sha256(versão_anterior:mutação)`` na mesma transação, e a
        leitura é um SELECT na linha guardada em ``memory_metadata`` —
        O(1) em qualquer tamanho de banco. A igualdade com o hash da
        exportação integral só vale na PRIMEIRA leitura de um banco sem a
        linha guardada (aí a leitura calcula o hash integral uma vez e
        guarda-o); depois disso, a versão descreve o conteúdo pelo
        encadeamento, não pela exportação. A garantia que se mantém é a
        que importa: a versão muda se e só se o conteúdo muda (cada
        mutação encadeia; nenhuma leitura a altera), e é estável entre
        aberturas sem mutação.
        """
        with self._connection() as connection:
            row = connection.execute(
                "SELECT value FROM memory_metadata WHERE key = ?",
                (_KNOWLEDGE_VERSION_KEY,),
            ).fetchone()
            if row is not None:
                return str(row["value"])
            version = hashlib.sha256(
                self._export_json_raw().encode("utf-8")
            ).hexdigest()[:20]
            try:
                connection.execute(
                    "INSERT OR IGNORE INTO memory_metadata(key, value) VALUES(?, ?)",
                    (_KNOWLEDGE_VERSION_KEY, version),
                )
            except sqlite3.Error:
                # Banco só de leitura: devolve o hash sem o guardar.
                pass
            return version

    def export_json(
        self,
        *,
        authorization: EvaluatorAuthorization | None = None,
    ) -> str:
        """Exportação bruta do acervo — só avaliador (módulo 33).

        Devolve todos os registros com payload integral, evidência,
        histórico de validação e claims de recompensa. Sem a capability do
        avaliador a chamada é recusada. O laboratório (``lab/repository``)
        apresenta a sua; a visão do indivíduo é :meth:`query_for_agent`.
        """
        _require_evaluator_authorization(authorization, "CollectiveMemory.export_json()")
        return self._export_json_raw()

    def _export_json_raw(self) -> str:
        """Exportação bruta sem gate — só uso interno/operador autorizado."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM discoveries ORDER BY first_seen_at, record_id"
            ).fetchall()
            discoveries = []
            for row in rows:
                record = dict(row)
                record.pop("spatial_cell_json", None)  # Fase E: só validated_final_point a lê
                record["payload"] = json.loads(record.pop("payload_json"))
                record["evidence"] = [
                    dict(item)
                    for item in connection.execute(
                        "SELECT * FROM discovery_evidence WHERE record_id = ? ORDER BY recorded_at, evidence_id",
                        (row["record_id"],),
                    ).fetchall()
                ]
                record["validation_history"] = [
                    dict(item)
                    for item in connection.execute(
                        "SELECT * FROM validation_history WHERE record_id = ? ORDER BY recorded_at, validation_id",
                        (row["record_id"],),
                    ).fetchall()
                ]
                reward = connection.execute(
                    "SELECT * FROM discovery_reward_claims WHERE record_id = ?",
                    (row["record_id"],),
                ).fetchone()
                record["reward_claim"] = None if reward is None else dict(reward)
                discoveries.append(record)
        return _json({
            "kind": "collective_memory",
            "schema_version": _SCHEMA_VERSION,
            "experiment_id": self.experiment_id,
            "discoveries": discoveries,
        })

    def import_json(self, document_json: str) -> int:
        try:
            document = json.loads(document_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Exportação de memória inválida: {exc}") from exc
        if (
            not isinstance(document, dict)
            or document.get("kind") != "collective_memory"
            or document.get("schema_version") != _SCHEMA_VERSION
            or not isinstance(document.get("discoveries"), list)
        ):
            raise ValueError("Formato de exportação de memória incompatível.")
        if document.get("experiment_id") != self.experiment_id:
            raise ValueError(
                "Exportação de memória sem namespace compatível com este experimento."
            )
        imported = 0
        imported_record_ids: list[str] = []
        # Fase F: a versão incremental só muda se a importação mudar de
        # facto o conteúdo — re-importar o mesmo documento não a altera.
        changed = 0
        with self._connection() as connection:
            # Fase F: ver ``classify_and_record`` — dentro de uma rodada a
            # transação já está aberta.
            if not connection.in_transaction:
                connection.execute("BEGIN IMMEDIATE")
            for item in document["discoveries"]:
                required = {
                    "record_id", "discovery_id", "context_key", "phase_id",
                    "phase_revision", "status", "confidence", "payload",
                    "first_seen_at", "last_seen_at", "observation_count",
                }
                if not required.issubset(item):
                    raise ValueError("Registro exportado incompleto.")
                if item["status"] not in _VALID_STATUSES:
                    raise ValueError("Status inválido na exportação.")
                if not 0.0 <= float(item["confidence"]) <= 1.0:
                    raise ValueError("Confiança inválida na exportação.")
                if (
                    not isinstance(item.get("phase_id"), str)
                    or not item["phase_id"].strip()
                    or not isinstance(item.get("discovery_id"), str)
                    or not item["discovery_id"].strip()
                    or not isinstance(item.get("context_id"), str)
                    or not item["context_id"].strip()
                ):
                    raise ValueError("Fase, descoberta e contexto precisam ser identificados.")
                evidence_items = item.get("evidence", [])
                if not isinstance(evidence_items, list):
                    raise ValueError("Evidências exportadas precisam ser uma lista.")
                for evidence in evidence_items:
                    if not isinstance(evidence, dict):
                        raise ValueError("Evidência exportada inválida.")
                    confirmation = evidence.get("independent_confirmation", 0)
                    if confirmation not in (0, 1, False, True):
                        raise ValueError("Flag de confirmação independente inválida.")
                    decoded_evidence: dict[str, Any] = {}
                    for key in ("state_json", "action_json", "consequence_json", "metadata_json"):
                        raw = evidence.get(key)
                        if raw is not None:
                            try:
                                decoded_evidence[key] = json.loads(raw)
                            except (TypeError, json.JSONDecodeError) as exc:
                                raise ValueError(f"JSON inválido na evidência: {key}.") from exc
                    required_evidence_fields = {
                        "evidence_id", "record_id", "individual_id", "generation",
                        "episode_id", "tick", "state_json", "action_json",
                        "consequence_json", "metadata_json", "recorded_at",
                    }
                    if not required_evidence_fields.issubset(evidence):
                        raise ValueError("Evidência exportada incompleta.")
                    if confirmation in (1, True) and (
                        not isinstance(evidence.get("individual_id"), str)
                        or not evidence["individual_id"].strip()
                        or any(
                            not _has_evidence(decoded_evidence.get(key))
                            for key in ("state_json", "action_json", "consequence_json")
                        )
                    ):
                        raise ValueError(
                            "Cada confirmação independente exige autor, state, action e consequence."
                        )
                    try:
                        canonical_evidence = {
                            "record_id": evidence["record_id"],
                            "individual_id": evidence["individual_id"],
                            "generation": evidence["generation"],
                            "episode_id": evidence["episode_id"],
                            "tick": evidence["tick"],
                            "state": decoded_evidence.get("state_json"),
                            "action": decoded_evidence.get("action_json"),
                            "consequence": decoded_evidence.get("consequence_json"),
                            "metadata": decoded_evidence["metadata_json"],
                        }
                    except KeyError as exc:
                        raise ValueError("Metadados da evidência exportada ausentes.") from exc
                    if (
                        evidence["record_id"] != item["record_id"]
                        or not isinstance(evidence["evidence_id"], str)
                        or evidence["evidence_id"] != _digest(_json(canonical_evidence))
                    ):
                        raise ValueError("Identidade canônica da evidência inválida na exportação.")
                if item["status"] == "validated":
                    independent_evidence = [
                        evidence for evidence in evidence_items
                        if evidence.get("independent_confirmation") in (1, True)
                    ]
                    independent_sources = {
                        evidence.get("individual_id")
                        for evidence in independent_evidence
                        if isinstance(evidence.get("individual_id"), str)
                        and evidence["individual_id"].strip()
                    }
                    payload = item.get("payload")
                    if len(independent_sources) < 2:
                        raise ValueError(
                            "Descoberta validada exige duas fontes individuais distintas."
                        )
                    if not isinstance(payload, dict) or any(
                        not _has_evidence(payload.get(key))
                        for key in ("state", "action", "consequence")
                    ):
                        raise ValueError(
                            "Descoberta validada exige state, action e consequence."
                        )
                    for evidence in independent_evidence:
                        if any(
                            not _has_evidence(
                                json.loads(evidence[key])
                                if isinstance(evidence.get(key), str)
                                else evidence.get(key)
                            )
                            for key in ("state_json", "action_json", "consequence_json")
                        ):
                            raise ValueError(
                                "Cada confirmação independente exige state, action e consequence."
                            )
                expected_context_key, expected_record_id = _record_identity(
                    item["discovery_id"],
                    phase_id=item["phase_id"],
                    phase_revision=item["phase_revision"],
                    context_id=item.get("context_id"),
                )
                if (
                    item["context_key"] != expected_context_key
                    or item["record_id"] != expected_record_id
                ):
                    raise ValueError("Identidade contextual inválida na exportação.")
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO discoveries(
                        record_id, discovery_id, context_key, phase_id, phase_revision,
                        context_id, status, confidence, payload_json,
                        first_seen_at, last_seen_at, observation_count
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["record_id"], item["discovery_id"], item["context_key"],
                        item["phase_id"], str(item["phase_revision"]), item.get("context_id"),
                        item["status"], float(item["confidence"]), _json(item["payload"]),
                        float(item["first_seen_at"]), float(item["last_seen_at"]),
                        int(item["observation_count"]),
                    ),
                )
                imported += cursor.rowcount
                changed += cursor.rowcount
                if cursor.rowcount:
                    imported_record_ids.append(str(item["record_id"]))
                for evidence in item.get("evidence", []):
                    changed += connection.execute(
                        """
                        INSERT OR IGNORE INTO discovery_evidence(
                            evidence_id, record_id, individual_id, generation, episode_id,
                            tick, state_json, action_json, consequence_json, metadata_json,
                            independent_confirmation, recorded_at
                        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            evidence["evidence_id"], item["record_id"], evidence["individual_id"],
                            int(evidence["generation"]), evidence["episode_id"], int(evidence["tick"]),
                            evidence.get("state_json"), evidence.get("action_json"),
                            evidence.get("consequence_json"), evidence["metadata_json"],
                            int(evidence.get("independent_confirmation", 0)),
                            float(evidence["recorded_at"]),
                        ),
                    ).rowcount
                for validation in item.get("validation_history", []):
                    changed += connection.execute(
                        """
                        INSERT OR IGNORE INTO validation_history(
                            validation_id, record_id, status, confidence, reviewer, reason, recorded_at
                        ) VALUES(?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            validation["validation_id"], item["record_id"], validation["status"],
                            float(validation["confidence"]), validation["reviewer"],
                            validation["reason"], float(validation["recorded_at"]),
                        ),
                    ).rowcount
                reward = item.get("reward_claim")
                if reward is not None:
                    if (
                        reward.get("record_id") != item["record_id"]
                        or int(reward.get("amount", 0)) <= 0
                        or int(reward.get("tick", -1)) < 0
                    ):
                        raise ValueError("Reivindicação de recompensa inválida na exportação.")
                    changed += connection.execute(
                        """
                        INSERT OR IGNORE INTO discovery_reward_claims(
                            record_id, individual_id, episode_id, tick, amount,
                            created_at, applied, applied_at
                        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["record_id"], reward["individual_id"], reward["episode_id"],
                            int(reward["tick"]), int(reward["amount"]),
                            float(reward["created_at"]), int(reward["applied"]),
                            reward.get("applied_at"),
                        ),
                    ).rowcount

                # A importação pode juntar evidências de dois bancos que tinham
                # apenas um candidato cada. Recalcular a validação após o merge.
                current = connection.execute(
                    "SELECT status, payload_json FROM discoveries WHERE record_id=?",
                    (item["record_id"],),
                ).fetchone()
                independent_rows = connection.execute(
                    """
                    SELECT individual_id, episode_id, tick, evidence_id, recorded_at
                    FROM discovery_evidence
                    WHERE record_id=? AND independent_confirmation=1
                    ORDER BY recorded_at, evidence_id
                    """,
                    (item["record_id"],),
                ).fetchall()
                independent_sources = {
                    str(row["individual_id"]) for row in independent_rows
                    if str(row["individual_id"]).strip()
                }
                current_status = str(current["status"])
                if len(independent_sources) >= 2 and current_status in {
                    "candidate", "refuted", "disputed"
                }:
                    next_status = "validated" if current_status == "candidate" else "disputed"
                    confidence = 1.0 if next_status == "validated" else 0.5
                    current_payload = json.loads(current["payload_json"])
                    if next_status == "validated" and any(
                        not _has_evidence(current_payload.get(key))
                        for key in ("state", "action", "consequence")
                    ):
                        current_payload = (
                            _payload_from_first_independent_evidence(
                                connection, item["record_id"]
                            ) or current_payload
                        )
                    # A promoção muda sempre o status (candidate->validated
                    # ou ->disputed): é uma alteração real de conteúdo.
                    changed += 1
                    connection.execute(
                        """
                        UPDATE discoveries SET status=?, confidence=?, payload_json=?,
                            last_seen_at=MAX(last_seen_at, ?),
                            observation_count=MAX(observation_count, ?)
                        WHERE record_id=?
                        """,
                        (
                            next_status, confidence, _json(current_payload),
                            float(item["last_seen_at"]), len(independent_rows),
                            item["record_id"],
                        ),
                    )
                    evidence_signature = ",".join(sorted(
                        str(row["evidence_id"]) for row in independent_rows
                    ))
                    validation_id = _digest(
                        f"import-independent-validation:{item['record_id']}:"
                        f"{next_status}:{evidence_signature}"
                    )
                    changed += connection.execute(
                        """
                        INSERT OR IGNORE INTO validation_history(
                            validation_id, record_id, status, confidence,
                            reviewer, reason, recorded_at
                        ) VALUES(?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            validation_id, item["record_id"], next_status, confidence,
                            "import-independent-evidence",
                            "Evidências independentes de importações foram reunidas.",
                            time.time(),
                        ),
                    ).rowcount
                    if next_status == "validated":
                        first = connection.execute(
                            """
                            SELECT individual_id, episode_id, tick
                            FROM discovery_evidence
                            WHERE record_id=? AND independent_confirmation=1
                            ORDER BY recorded_at, evidence_id LIMIT 1
                            """,
                            (item["record_id"],),
                        ).fetchone()
                        changed += connection.execute(
                            """
                            INSERT OR IGNORE INTO discovery_reward_claims(
                                record_id, individual_id, episode_id, tick, amount, created_at
                            ) VALUES(?, ?, ?, ?, 2, ?)
                            """,
                            (
                                item["record_id"], first["individual_id"],
                                first["episode_id"], int(first["tick"]), time.time(),
                            ),
                        ).rowcount
                else:
                    # O WHERE só casa quando o valor realmente avança —
                    # sem isto, re-importar contaria como alteração.
                    changed += connection.execute(
                        """
                        UPDATE discoveries SET
                            last_seen_at=MAX(last_seen_at, ?),
                            observation_count=MAX(observation_count, ?)
                        WHERE record_id=?
                          AND (last_seen_at < ? OR observation_count < ?)
                        """,
                        (
                            float(item["last_seen_at"]), len(evidence_items),
                            item["record_id"],
                            float(item["last_seen_at"]), len(evidence_items),
                        ),
                    ).rowcount
            # Fase F: a versão incremental muda com esta importação, na
            # mesma transação — só quando algo foi de facto importado
            # (re-importar o mesmo documento não muda o conteúdo).
            if changed:
                self._bump_knowledge_version(
                    connection,
                    f"import:{changed}:"
                    f"{_digest(','.join(sorted(imported_record_ids)))}",
                )
        return imported
