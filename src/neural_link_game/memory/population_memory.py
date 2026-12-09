"""Memória populacional 2+X com herança por referência e consolidação idempotente.

Dois bancos compartilhados:
- heritage.sqlite3: conhecimento canônico, evidências e referências de linhagem.
- chat.sqlite3: mensagens temporárias agrupadas por ciclo.

Cada indivíduo ativo recebe um SQLite próprio. O arquivo é reutilizado somente
depois da consolidação confirmada e da limpeza das tabelas de vida.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator


_SCHEMA_VERSION = 1


def _json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@contextmanager
def _transaction(path: Path) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(path, timeout=30.0, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    try:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _execute_script(connection: sqlite3.Connection, script: str) -> None:
    """Executa DDL dentro da transação aberta sem o COMMIT implícito de executescript()."""
    statement = ""
    for line in script.splitlines():
        statement += line + "\n"
        if sqlite3.complete_statement(statement):
            sql = statement.strip()
            if sql:
                connection.execute(sql)
            statement = ""
    if statement.strip():
        raise ValueError("Script SQL incompleto durante a inicialização do schema.")


class LazyEvidence(Iterable[dict[str, Any]]):
    """Sequência de evidências canônicas que só consulta o banco ao ser iterada."""

    def __init__(self, manager: "PopulationMemoryManager", record_id: str) -> None:
        self._manager = manager
        self._record_id = record_id

    def __iter__(self):
        offset = 0
        page_size = 500
        while True:
            page = self._manager.query_inherited_evidence(
                self._record_id, limit=page_size, offset=offset
            )
            if not page:
                break
            yield from page
            offset += len(page)
            if len(page) < page_size:
                break


@dataclass(frozen=True, slots=True)
class InheritedKnowledge:
    """Payload agregado mais referência; evidências canônicas são lazy."""

    record_id: str
    knowledge_key: str
    kind: str
    payload: dict[str, Any]
    original_source_id: str
    evidence: Iterable[dict[str, Any]] = ()


@dataclass(frozen=True, slots=True)
class ConsolidationResult:
    consolidation_id: str
    knowledge_records: int
    evidence_records: int
    already_consolidated: bool


class IndividualMemory:
    """Memória privada de uma vida, incluindo referências herdadas sem payload copiado."""

    def __init__(self, database_path: str | Path, *, slot_id: str) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        self.slot_id = slot_id
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        with _transaction(self.database_path) as db:
            _execute_script(db, """
                CREATE TABLE IF NOT EXISTS individual_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS inherited_refs (
                    record_id TEXT PRIMARY KEY,
                    original_source_id TEXT NOT NULL,
                    inherited_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS inherited_snapshots (
                    record_id TEXT PRIMARY KEY,
                    knowledge_key TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    original_source_id TEXT NOT NULL,
                    inherited_at REAL NOT NULL,
                    evidence_json TEXT NOT NULL DEFAULT '[]'
                );
                CREATE TABLE IF NOT EXISTS local_knowledge (
                    knowledge_key TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS local_evidence (
                    evidence_hash TEXT PRIMARY KEY,
                    knowledge_key TEXT NOT NULL
                        REFERENCES local_knowledge(knowledge_key) ON DELETE CASCADE,
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    outcome TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_local_evidence_knowledge
                    ON local_evidence(knowledge_key, recorded_at);
            """)
            inherited_columns = {
                str(item[1]) for item in db.execute("PRAGMA table_info(inherited_snapshots)")
            }
            if "evidence_json" not in inherited_columns:
                db.execute(
                    "ALTER TABLE inherited_snapshots ADD COLUMN evidence_json TEXT NOT NULL DEFAULT '[]'"
                )
            row = db.execute(
                "SELECT value FROM individual_metadata WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                db.execute(
                    "INSERT INTO individual_metadata(key,value) VALUES('schema_version',?)",
                    (str(_SCHEMA_VERSION),),
                )
                db.execute(
                    "INSERT INTO individual_metadata(key,value) VALUES('slot_id',?)",
                    (self.slot_id,),
                )
            elif int(row["value"]) != _SCHEMA_VERSION:
                raise ValueError("Versão do banco individual não suportada.")

    def add_inherited_reference(
        self, record_id: str, *, original_source_id: str
    ) -> None:
        with _transaction(self.database_path) as db:
            db.execute(
                """INSERT OR IGNORE INTO inherited_refs(
                    record_id, original_source_id, inherited_at
                ) VALUES(?,?,?)""",
                (record_id, original_source_id, time.time()),
            )

    def inherited_reference_ids(self) -> tuple[str, ...]:
        with sqlite3.connect(self.database_path) as db:
            rows = db.execute(
                "SELECT record_id FROM inherited_refs ORDER BY record_id"
            ).fetchall()
        return tuple(str(row[0]) for row in rows)

    def add_inherited_snapshot(
        self, *, record_id: str, knowledge_key: str, kind: str,
        payload: dict[str, Any], original_source_id: str,
        evidence: list[dict[str, Any]] | None = None,
    ) -> None:
        """Persiste fatos locais do pai ou agregados que diferem da herança canônica."""
        with _transaction(self.database_path) as db:
            db.execute(
                """INSERT INTO inherited_snapshots(
                    record_id, knowledge_key, kind, payload_json,
                    original_source_id, inherited_at, evidence_json
                ) VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(record_id) DO UPDATE SET
                    knowledge_key=excluded.knowledge_key,
                    kind=excluded.kind,
                    payload_json=excluded.payload_json,
                    original_source_id=excluded.original_source_id,
                    inherited_at=excluded.inherited_at,
                    evidence_json=excluded.evidence_json""",
                (
                    record_id, knowledge_key, kind, _json(payload),
                    original_source_id, time.time(), _json(evidence or []),
                ),
            )

    def inherited_snapshot_records(self) -> tuple[dict[str, Any], ...]:
        with sqlite3.connect(self.database_path) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT * FROM inherited_snapshots ORDER BY knowledge_key"
            ).fetchall()
        return tuple({
            "record_id": row["record_id"],
            "knowledge_key": row["knowledge_key"],
            "kind": row["kind"],
            "payload": json.loads(row["payload_json"]),
            "original_source_id": row["original_source_id"],
            "evidence": json.loads(row["evidence_json"]),
        } for row in rows)

    def record_knowledge(
        self,
        *,
        knowledge_key: str,
        kind: str,
        payload: dict[str, Any],
        individual_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        outcome: str,
        evidence: dict[str, Any],
    ) -> str:
        """Registra fato local e evidência rastreável, sem sobrescrever evidências anteriores."""
        for name, value in (
            ("knowledge_key", knowledge_key), ("kind", kind),
            ("individual_id", individual_id), ("episode_id", episode_id),
            ("outcome", outcome),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} deve ser texto não vazio.")
        if not isinstance(payload, dict) or not isinstance(evidence, dict):
            raise TypeError("payload e evidence devem ser objetos.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        payload_json = _json(payload)
        evidence_data = {
            "knowledge_key": knowledge_key,
            "individual_id": individual_id,
            "generation": generation,
            "episode_id": episode_id,
            "tick": tick,
            "outcome": outcome,
            "evidence": evidence,
        }
        evidence_hash = _digest(_json(evidence_data))
        now = time.time()
        with _transaction(self.database_path) as db:
            db.execute(
                """INSERT INTO local_knowledge(
                    knowledge_key, kind, payload_json, updated_at
                ) VALUES(?,?,?,?)
                ON CONFLICT(knowledge_key) DO UPDATE SET
                    kind=excluded.kind, payload_json=excluded.payload_json,
                    updated_at=excluded.updated_at""",
                (knowledge_key, kind, payload_json, now),
            )
            db.execute(
                """INSERT OR IGNORE INTO local_evidence(
                    evidence_hash, knowledge_key, individual_id, generation,
                    episode_id, tick, outcome, evidence_json, recorded_at
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    evidence_hash, knowledge_key, individual_id, generation,
                    episode_id, tick, outcome, _json(evidence), now,
                ),
            )
        return evidence_hash

    def query_local_knowledge(self, *, kind: str | None = None) -> tuple[dict[str, Any], ...]:
        """Consulta somente o aprendizado produzido nesta vida."""
        query = "SELECT knowledge_key, kind, payload_json, updated_at FROM local_knowledge"
        parameters: tuple[Any, ...] = ()
        if kind is not None:
            query += " WHERE kind=?"
            parameters = (kind,)
        query += " ORDER BY knowledge_key"
        with sqlite3.connect(self.database_path) as db:
            rows = db.execute(query, parameters).fetchall()
        return tuple({
            "knowledge_key": row[0], "kind": row[1],
            "payload": json.loads(row[2]), "updated_at": row[3],
        } for row in rows)

    def query_local_evidence(self, *, kind: str | None = None) -> tuple[dict[str, Any], ...]:
        """Retorna evidências locais append-only, opcionalmente filtradas pelo tipo de conhecimento."""
        query = (
            "SELECT e.evidence_hash, e.knowledge_key, e.individual_id, e.generation, "
            "e.episode_id, e.tick, e.outcome, e.evidence_json, e.recorded_at "
            "FROM local_evidence e JOIN local_knowledge k "
            "ON k.knowledge_key=e.knowledge_key"
        )
        parameters: tuple[Any, ...] = ()
        if kind is not None:
            query += " WHERE k.kind=?"
            parameters = (kind,)
        query += " ORDER BY e.recorded_at, e.evidence_hash"
        with sqlite3.connect(self.database_path) as db:
            rows = db.execute(query, parameters).fetchall()
        return tuple({
            "evidence_hash": row[0], "knowledge_key": row[1],
            "individual_id": row[2], "generation": int(row[3]),
            "episode_id": row[4], "tick": int(row[5]), "outcome": row[6],
            "evidence": json.loads(row[7]), "recorded_at": float(row[8]),
        } for row in rows)

    def _export_for_consolidation(
        self, *, individual_id: str, generation: int, episode_id: str,
        exclude_inherited_evidence_hashes: set[str] | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        with sqlite3.connect(self.database_path) as db:
            db.row_factory = sqlite3.Row
            knowledge = [
                dict(row) for row in db.execute(
                    "SELECT * FROM local_knowledge ORDER BY knowledge_key"
                ).fetchall()
            ]
            evidence = [
                dict(row) for row in db.execute(
                    "SELECT * FROM local_evidence ORDER BY recorded_at, evidence_hash"
                ).fetchall()
            ]
            tables = {
                row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "inherited_snapshots" in tables:
                for row in db.execute("SELECT * FROM inherited_snapshots").fetchall():
                    snapshot_evidence = json.loads(row["evidence_json"])
                    if (
                        exclude_inherited_evidence_hashes is not None
                        and snapshot_evidence
                        and all(item["evidence_hash"] in exclude_inherited_evidence_hashes for item in snapshot_evidence)
                    ):
                        continue
                    knowledge.append({
                        "knowledge_key": row["knowledge_key"],
                        "kind": row["kind"],
                        "payload_json": row["payload_json"],
                        "updated_at": float(row["inherited_at"]),
                    })
                    evidence.extend(snapshot_evidence)

            def add_record(key: str, kind: str, payload: dict[str, Any],
                           source: dict[str, Any], outcome: str = "observed",
                           stable_evidence_id: str | None = None) -> None:
                payload_json = _json(payload)
                knowledge.append({
                    "knowledge_key": key, "kind": kind,
                    "payload_json": payload_json, "updated_at": time.time(),
                })
                evidence_data = {"knowledge_key": key, "source": source}
                evidence_hash = _digest(stable_evidence_id) if stable_evidence_id else _digest(_json(evidence_data))
                evidence.append({
                    "evidence_hash": evidence_hash,
                    "knowledge_key": key,
                    "individual_id": str(source.get("individual_id", "unknown")),
                    "generation": int(source.get("generation", 0)),
                    "episode_id": str(source.get("episode_id", "unknown")),
                    "tick": int(source.get("tick", 0)),
                    "outcome": outcome,
                    "evidence_json": _json(source),
                    "recorded_at": float(source.get("recorded_at", time.time())),
                })

            if "semantic_contexts" in tables:
                rows = db.execute("SELECT * FROM semantic_contexts").fetchall()
                for row in rows:
                    item = dict(row)
                    knowledge.append({
                        "knowledge_key": f"semantic-context:{item['context_hash']}",
                        "kind": "semantic-context",
                        "payload_json": _json(item),
                        "updated_at": float(item["last_seen"]),
                    })
            if "semantic_evidence" in tables:
                rows = db.execute("SELECT * FROM semantic_evidence").fetchall()
                for row in rows:
                    item = dict(row)
                    key = f"semantic-context:{item['context_hash']}"
                    evidence_data = {"knowledge_key": key, "source": item}
                    evidence.append({
                        "evidence_hash": _digest(_json(evidence_data)),
                        "knowledge_key": key,
                        "individual_id": str(item["individual_id"]),
                        "generation": int(item["generation"]),
                        "episode_id": str(item["episode_id"]),
                        "tick": int(item["tick"]),
                        "outcome": "positive" if float(item["reward"]) > 0 else "negative",
                        "evidence_json": _json(item),
                        "recorded_at": float(item["recorded_at"]),
                    })
            if "learned_skills" in tables:
                rows = db.execute("SELECT * FROM learned_skills").fetchall()
                for row in rows:
                    item = dict(row)
                    add_record(
                        f"learned-skill:{item['skill_key']}", "learned-skill",
                        item, {"tick": 0, "recorded_at": float(item["last_seen"]), **item},
                        str(item["status"]),
                        stable_evidence_id=f"learned-skill:{individual_id}:{item['skill_key']}",
                    )
            if "interpreted_semantic_evidence" in tables:
                rows = db.execute("SELECT * FROM interpreted_semantic_evidence").fetchall()
                for row in rows:
                    item = dict(row)
                    key = "semantic-relation:" + _digest(_json({
                        "message_type": item["message_type"],
                        "subject": item["subject"], "relation": item["relation"],
                        "object": item["object"],
                    }))
                    outcome = str(item.get("outcome") or "").lower()
                    payload = {k: v for k, v in item.items() if k != "evidence_id"}
                    payload.update({
                        "evidence_count": 1,
                        "success_count": int(outcome in {"success", "successful", "opened", "destroyed", "killed", "true"}),
                        "failure_count": int(outcome in {"failure", "failed", "no_effect", "false"}),
                        "partial_count": int(outcome in {"partial", "wounded", "partially_successful"}),
                        "confidence_sum": float(item.get("confidence") or 0.0),
                    })
                    # A mensagem coletiva é a unidade de evidência, não cada receptor.
                    # O message_id é global no banco de chat deste experimento; por isso,
                    # todos os indivíduos que interpretam a mesma mensagem produzem o
                    # mesmo hash canônico durante a consolidação.
                    source = {
                        **item,
                        "individual_id": item.get("sender_id", individual_id),
                    }
                    source_message_id = _json({
                        "namespace": "collective-message",
                        "sender_id": str(source["sender_id"]),
                        "episode_id": str(source["episode_id"]),
                        "message_id": str(source["message_id"]),
                    })
                    add_record(
                        key, "semantic-relation", payload, source,
                        outcome or "observed",
                        stable_evidence_id=source_message_id,
                    )
        # One canonical row per key; evidence remains independent and append-only.
        unique_knowledge: dict[str, dict[str, Any]] = {}
        for item in knowledge:
            key = item["knowledge_key"]
            if key not in unique_knowledge:
                unique_knowledge[key] = item
                continue
            current = unique_knowledge[key]
            if current["kind"] == item["kind"]:
                current_payload = json.loads(current["payload_json"])
                incoming_payload = json.loads(item["payload_json"])
                merged_payload = PopulationMemoryManager._merge_inherited_payload(
                    item["kind"], current_payload, incoming_payload
                )
                unique_knowledge[key] = {
                    **current,
                    "payload_json": _json(merged_payload),
                    "updated_at": max(current["updated_at"], item["updated_at"]),
                }
        return list(unique_knowledge.values()), evidence

    def clear_after_consolidation(self) -> None:
        """Limpa dados da vida em todos os módulos; mantém schema e identidade do slot."""
        with _transaction(self.database_path) as db:
            for table in (
                "local_evidence", "local_knowledge", "inherited_refs", "inherited_snapshots",
                "semantic_evidence", "semantic_contexts", "learned_skills",
                "interpreted_semantic_evidence",
            ):
                exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (table,),
                ).fetchone()
                if exists is not None:
                    db.execute(f"DELETE FROM {table}")


class ChatMemory:
    """Canal compartilhado temporário. Mensagens não recebidas não viram pendências."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        with _transaction(self.database_path) as db:
            _execute_script(db, """
                CREATE TABLE IF NOT EXISTS chat_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chat_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id INTEGER NOT NULL,
                    sender_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    message_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recipient_id TEXT,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_cycle
                    ON chat_messages(cycle_id, message_id);
                CREATE INDEX IF NOT EXISTS idx_chat_recipient
                    ON chat_messages(cycle_id, recipient_id, message_id);
            """)
            row = db.execute(
                "SELECT value FROM chat_metadata WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                db.execute(
                    "INSERT INTO chat_metadata(key,value) VALUES('schema_version',?)",
                    (str(_SCHEMA_VERSION),),
                )
            elif int(row["value"]) != _SCHEMA_VERSION:
                raise ValueError("Versão do banco de chat não suportada.")

    def publish(
        self, *, cycle_id: int, sender_id: str, generation: int,
        episode_id: str, tick: int, message_type: str,
        payload: dict[str, Any], recipient_id: str | None = None,
    ) -> int:
        if isinstance(cycle_id, bool) or not isinstance(cycle_id, int) or cycle_id < 0:
            raise ValueError("cycle_id deve ser inteiro não negativo.")
        if not all(isinstance(value, str) and value.strip() for value in (
            sender_id, episode_id, message_type
        )):
            raise ValueError("Identificadores e tipo da mensagem são obrigatórios.")
        if not isinstance(payload, dict) or not payload:
            raise ValueError("payload deve conter a mensagem.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        if recipient_id is not None and (
            not isinstance(recipient_id, str) or not recipient_id.strip()
        ):
            raise ValueError("recipient_id deve ser texto não vazio ou None.")
        with _transaction(self.database_path) as db:
            cursor = db.execute(
                """INSERT INTO chat_messages(
                    cycle_id, sender_id, generation, episode_id, tick,
                    message_type, payload_json, recipient_id, created_at
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    cycle_id, sender_id, generation, episode_id, tick,
                    message_type, _json(payload), recipient_id, time.time(),
                ),
            )
            return int(cursor.lastrowid)

    def read_cycle(self, *, cycle_id: int, reader_id: str) -> tuple[dict[str, Any], ...]:
        if isinstance(cycle_id, bool) or not isinstance(cycle_id, int) or cycle_id < 0:
            raise ValueError("cycle_id deve ser inteiro não negativo.")
        if not isinstance(reader_id, str) or not reader_id.strip():
            raise ValueError("reader_id deve ser texto não vazio.")
        with sqlite3.connect(self.database_path) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """SELECT * FROM chat_messages
                WHERE cycle_id=? AND (recipient_id IS NULL OR recipient_id=?)
                ORDER BY message_id""",
                (cycle_id, reader_id),
            ).fetchall()
        return tuple({
            "message_id": int(row["message_id"]),
            "cycle_id": int(row["cycle_id"]),
            "sender_id": row["sender_id"],
            "generation": int(row["generation"]),
            "episode_id": row["episode_id"],
            "tick": int(row["tick"]),
            "message_type": row["message_type"],
            "payload": json.loads(row["payload_json"]),
            "recipient_id": row["recipient_id"],
            "created_at": float(row["created_at"]),
        } for row in rows)

    def clear_cycle(self, cycle_id: int) -> int:
        """Descarta todas as mensagens do ciclo, inclusive as que ninguém recebeu."""
        if isinstance(cycle_id, bool) or not isinstance(cycle_id, int) or cycle_id < 0:
            raise ValueError("cycle_id deve ser inteiro não negativo.")
        with _transaction(self.database_path) as db:
            cursor = db.execute(
                "DELETE FROM chat_messages WHERE cycle_id=?", (cycle_id,)
            )
            return int(cursor.rowcount)


class PopulationMemoryManager:
    """Gerencia bancos compartilhados e slots sob um namespace de experimento."""

    def __init__(self, root: str | Path, *, experiment_id: str | None = None) -> None:
        if experiment_id is not None and (
            not isinstance(experiment_id, str) or not experiment_id.strip()
        ):
            raise ValueError("experiment_id deve ser texto não vazio ou None.")
        self.experiment_id = experiment_id
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.individual_root = self.root / "individuals"
        self.individual_root.mkdir(parents=True, exist_ok=True)
        self.heritage_path = self.root / "heritage.sqlite3"
        self.chat_path = self.root / "chat.sqlite3"
        # WorldKnowledgeMemory conecta o arquivo de chat e cria a tabela de mensagens usada pelo runner.
        self._active: dict[str, IndividualMemory] = {}
        self._slot_by_id: dict[str, str] = {}
        self._free_slots: list[str] = []
        self._next_slot = 1
        self._initialize_heritage()
        self.recover_committed_consolidations()
        self._restore_slot_allocator()

    def _initialize_heritage(self) -> None:
        with _transaction(self.heritage_path) as db:
            _execute_script(db, """
                CREATE TABLE IF NOT EXISTS heritage_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS knowledge_records (
                    record_id TEXT PRIMARY KEY,
                    knowledge_key TEXT NOT NULL UNIQUE,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS knowledge_evidence (
                    evidence_hash TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL
                        REFERENCES knowledge_records(record_id),
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    outcome TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_heritage_evidence_record
                    ON knowledge_evidence(record_id, generation, individual_id);
                CREATE TABLE IF NOT EXISTS individual_knowledge_refs (
                    individual_id TEXT NOT NULL,
                    record_id TEXT NOT NULL REFERENCES knowledge_records(record_id),
                    original_source_id TEXT NOT NULL,
                    linked_at REAL NOT NULL,
                    PRIMARY KEY(individual_id, record_id)
                );
                CREATE INDEX IF NOT EXISTS idx_heritage_refs_individual
                    ON individual_knowledge_refs(individual_id, record_id);
                CREATE TABLE IF NOT EXISTS consolidation_batches (
                    consolidation_id TEXT PRIMARY KEY,
                    individual_id TEXT NOT NULL,
                    slot_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    knowledge_count INTEGER NOT NULL,
                    evidence_count INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    completed_at REAL
                );
            """)
            row = db.execute(
                "SELECT value FROM heritage_metadata WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                db.execute(
                    "INSERT INTO heritage_metadata(key,value) VALUES('schema_version',?)",
                    (str(_SCHEMA_VERSION),),
                )
            elif int(row["value"]) != _SCHEMA_VERSION:
                raise ValueError("Versão do banco de herança não suportada.")
            namespace = db.execute(
                "SELECT value FROM heritage_metadata WHERE key='experiment_id'"
            ).fetchone()
            stored_experiment = None if namespace is None else str(namespace["value"])
            if stored_experiment is not None and stored_experiment != self.experiment_id:
                raise ValueError(
                    "Banco de memória já pertence a outro experimento; "
                    "não é permitido reutilizá-lo sem o namespace correto."
                )
            if stored_experiment is None and self.experiment_id is not None:
                has_history = any(
                    db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None
                    for table in ("knowledge_records", "knowledge_evidence", "consolidation_batches")
                ) or any(self.individual_root.glob("individual-*.sqlite3"))
                if has_history:
                    raise ValueError(
                        "Banco legado com histórico não pode receber experiment_id "
                        "retroativamente; use um diretório isolado."
                    )
                db.execute(
                    "INSERT INTO heritage_metadata(key,value) VALUES('experiment_id',?)",
                    (self.experiment_id,),
                )

    def _restore_slot_allocator(self) -> None:
        """Reutiliza somente slots comprovadamente limpos; preserva vidas órfãs após crash."""
        existing_slots: list[str] = []
        for path in self.individual_root.glob("individual-*.sqlite3"):
            slot_id = path.stem
            try:
                existing_slots.append((int(slot_id.split("-")[-1]), slot_id))
            except ValueError:
                continue
        self._next_slot = max((number for number, _ in existing_slots), default=0) + 1

        with sqlite3.connect(self.heritage_path) as db:
            cleared = db.execute(
                "SELECT DISTINCT slot_id FROM consolidation_batches WHERE status='cleared'"
            ).fetchall()
        reusable = []
        for (slot_id,) in cleared:
            path = self.individual_root / f"{slot_id}.sqlite3"
            if not path.exists():
                continue
            with sqlite3.connect(path) as db:
                counts = db.execute(
                    "SELECT (SELECT COUNT(*) FROM local_knowledge) + "
                    "(SELECT COUNT(*) FROM local_evidence) + "
                    "(SELECT COUNT(*) FROM inherited_refs) + "
                    "(SELECT COUNT(*) FROM inherited_snapshots)"
                ).fetchone()[0]
            if int(counts) == 0:
                reusable.append(str(slot_id))
        self._free_slots = sorted(set(reusable))

    @property
    def active_count(self) -> int:
        return len(self._active)

    @property
    def database_count(self) -> int:
        """Quantidade real de arquivos SQLite: dois compartilhados mais slots existentes."""
        return 2 + len(tuple(self.individual_root.glob("individual-*.sqlite3")))

    @property
    def orphaned_slots(self) -> tuple[str, ...]:
        """Slots não reutilizados por não haver confirmação de consolidação."""
        known = set(self._free_slots) | set(self._slot_by_id.values())
        return tuple(sorted(
            path.stem for path in self.individual_root.glob("individual-*.sqlite3")
            if path.stem not in known
        ))

    def acquire(self, individual_id: str) -> IndividualMemory:
        if not isinstance(individual_id, str) or not individual_id.strip():
            raise ValueError("individual_id deve ser texto não vazio.")
        if individual_id in self._active:
            raise ValueError(f"Indivíduo já possui memória ativa: {individual_id}")
        reused_slot = bool(self._free_slots)
        if reused_slot:
            slot_id = self._free_slots.pop(0)
        else:
            slot_id = f"individual-{self._next_slot:04d}"
            self._next_slot += 1
        database_path = self.individual_root / f"{slot_id}.sqlite3"
        if database_path.exists() and not reused_slot:
            raise RuntimeError(
                f"Slot individual existente sem confirmação de limpeza: {slot_id}"
            )
        try:
            memory = IndividualMemory(database_path, slot_id=slot_id)
        except Exception:
            if reused_slot:
                self._free_slots.append(slot_id)
                self._free_slots.sort()
            raise
        self._active[individual_id] = memory
        self._slot_by_id[individual_id] = slot_id
        return memory

    @staticmethod
    def _merge_inherited_payload(
        kind: str, current: dict[str, Any], incoming: dict[str, Any]
    ) -> dict[str, Any]:
        merged = dict(current)
        fields = {
            "semantic-context": (
                "evidence_count", "reward_sum", "positive_count", "negative_count",
            ),
            "learned-skill": (
                "evidence_count", "success_count", "failure_count", "reward_sum",
            ),
            "semantic-relation": (
                "evidence_count", "success_count", "failure_count",
                "partial_count", "confidence_sum",
            ),
            "transition-evidence": ("count", "reward_sum"),
        }.get(kind, ())
        for field in fields:
            merged[field] = merged.get(field, 0) + incoming.get(field, 0)
        if kind == "semantic-context":
            merged["last_seen"] = max(
                merged.get("last_seen", 0), incoming.get("last_seen", 0)
            )
        elif kind == "learned-skill":
            contributors = set(json.loads(merged.get("contributors_json", "[]")))
            contributors.update(json.loads(incoming.get("contributors_json", "[]")))
            merged["contributors_json"] = _json(sorted(contributors))
            successes = int(merged.get("success_count", 0))
            failures = int(merged.get("failure_count", 0))
            merged["status"] = (
                "validated" if successes >= 3 and successes > failures
                else "refuted" if failures >= 3 and failures >= successes
                else "candidate"
            )
            merged["last_seen"] = max(
                merged.get("last_seen", 0), incoming.get("last_seen", 0)
            )
        elif kind == "transition-evidence":
            def consequence_counts(value: Any) -> dict[str, int]:
                if isinstance(value, dict):
                    return {str(name): int(count) for name, count in value.items()}
                if isinstance(value, (list, tuple)):
                    counts: dict[str, int] = {}
                    for name in value:
                        normalized = str(name)
                        counts[normalized] = counts.get(normalized, 0) + 1
                    return counts
                return {}

            consequences = consequence_counts(merged.get("consequences", {}))
            for name, count in consequence_counts(incoming.get("consequences", {})).items():
                consequences[name] = consequences.get(name, 0) + count
            merged["consequences"] = consequences
        return merged

    def query_inherited_evidence(
        self, record_id: str, *, limit: int = 100, offset: int = 0
    ) -> tuple[dict[str, Any], ...]:
        """Consulta evidências canônicas paginadas, sem carregá-las no nascimento."""
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("record_id deve ser texto não vazio.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit deve ser inteiro entre 1 e 1000.")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset deve ser inteiro não negativo.")
        with sqlite3.connect(self.heritage_path) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """SELECT evidence_hash, individual_id, generation, episode_id,
                          tick, outcome, evidence_json, recorded_at
                   FROM knowledge_evidence
                   WHERE record_id=?
                   ORDER BY generation, episode_id, tick, evidence_hash
                   LIMIT ? OFFSET ?""",
                (record_id, limit, offset),
            ).fetchall()
        return tuple({
            "evidence_hash": row["evidence_hash"],
            "individual_id": row["individual_id"],
            "generation": int(row["generation"]),
            "episode_id": row["episode_id"],
            "tick": int(row["tick"]),
            "outcome": row["outcome"],
            "evidence": json.loads(row["evidence_json"]),
            "recorded_at": float(row["recorded_at"]),
        } for row in rows)

    def load_inheritance(
        self, *, parent_id: str | None, child_id: str,
        child_memory: IndividualMemory, parent_generation: int = 0,
        parent_episode_id: str = "live-inheritance-snapshot",
    ) -> tuple[InheritedKnowledge, ...]:
        """Carrega uma vez a herança consolidada e o snapshot local do pai vivo."""
        if child_id not in self._active or self._active[child_id] is not child_memory:
            raise ValueError("child_memory não pertence ao indivíduo ativo informado.")
        if parent_id is None:
            return ()

        inherited_by_key: dict[str, InheritedKnowledge] = {}
        parent_memory = self._active.get(parent_id)
        parent_snapshots = (
            parent_memory.inherited_snapshot_records()
            if parent_memory is not None else ()
        )
        candidate_hashes = [
            evidence_item["evidence_hash"]
            for snapshot in parent_snapshots
            for evidence_item in snapshot["evidence"]
        ]
        published_at: dict[str, float] = {}

        def evidence_is_published(kind: str, evidence_item: dict[str, Any]) -> bool:
            stored_at = published_at.get(str(evidence_item["evidence_hash"]))
            if stored_at is None:
                return False
            # learned-skill usa um hash estável por indivíduo/habilidade e pode
            # atualizar o mesmo registro; os demais hashes representam evidência imutável.
            return kind != "learned-skill" or stored_at >= float(evidence_item["recorded_at"])


        def unpublished_delta(kind: str, evidence_items: list[dict[str, Any]], fallback: dict[str, Any]) -> dict[str, Any]:
            """Reconstrói somente os agregados da evidência que ainda não foi publicada."""
            entries = [json.loads(item["evidence_json"]) for item in evidence_items]
            if not entries:
                return fallback
            if kind == "semantic-context":
                rewards = [float(entry["reward"]) for entry in entries if entry.get("reward") is not None]
                return {
                    "evidence_count": len(rewards),
                    "reward_sum": sum(rewards),
                    "positive_count": sum(value > 0 for value in rewards),
                    "negative_count": sum(value < 0 for value in rewards),
                    "last_seen": max(float(item["recorded_at"]) for item in evidence_items),
                }
            if kind == "semantic-relation":
                outcomes = [str(entry.get("outcome") or "").lower() for entry in entries]
                return {
                    "evidence_count": len(entries),
                    "success_count": sum(value in {"success", "successful", "opened", "destroyed", "killed", "true"} for value in outcomes),
                    "failure_count": sum(value in {"failure", "failed", "no_effect", "false"} for value in outcomes),
                    "partial_count": sum(value in {"partial", "wounded", "partially_successful"} for value in outcomes),
                    "confidence_sum": sum(float(entry.get("confidence") or 0.0) for entry in entries),
                }
            if kind == "learned-skill":
                contributors: set[str] = set()
                for entry in entries:
                    raw = entry.get("contributors_json", "[]")
                    contributors.update(json.loads(raw) if isinstance(raw, str) else raw)
                successes = sum(int(entry.get("success_count", 0)) for entry in entries)
                failures = sum(int(entry.get("failure_count", 0)) for entry in entries)
                return {
                    "evidence_count": sum(int(entry.get("evidence_count", 0)) for entry in entries),
                    "success_count": successes,
                    "failure_count": failures,
                    "reward_sum": sum(float(entry.get("reward_sum", 0.0)) for entry in entries),
                    "contributors_json": _json(sorted(contributors)),
                    "status": "validated" if successes >= 3 and successes > failures
                              else "refuted" if failures >= 3 and failures >= successes
                              else "candidate",
                    "last_seen": max(float(entry.get("last_seen", item["recorded_at"]))
                                      for entry, item in zip(entries, evidence_items)),
                }
            if kind == "transition-evidence":
                consequences: dict[str, int] = {}
                for entry in entries:
                    for consequence in entry.get("consequences", []):
                        consequences[consequence] = consequences.get(consequence, 0) + 1
                return {
                    "count": len(entries),
                    "reward_sum": sum(float(entry.get("reward") or 0.0) for entry in entries),
                    "consequences": consequences,
                }
            return fallback
        reconciled_parent_refs: list[tuple[str, str]] = []
        with _transaction(self.heritage_path) as db:
            for offset in range(0, len(candidate_hashes), 900):
                chunk = candidate_hashes[offset:offset + 900]
                if not chunk:
                    continue
                placeholders = ",".join("?" for _ in chunk)
                published_at.update({
                    str(row[0]): float(row[1]) for row in db.execute(
                        f"SELECT evidence_hash, recorded_at FROM knowledge_evidence WHERE evidence_hash IN ({placeholders})",
                        chunk,
                    ).fetchall()
                })

            # Um ancestral pode consolidar depois de o filho ter nascido.
            # Nesse caso, o snapshot live-* do filho passa a apontar para uma
            # evidência canônica, mas ainda não existe uma referência canônica
            # em nome do filho. Reconciliamos essa referência antes de filtrar
            # snapshots já publicados, para que a geração seguinte não perca o fato.
            for snapshot in parent_snapshots:
                if not any(
                    evidence_is_published(snapshot["kind"], evidence_item)
                    for evidence_item in snapshot["evidence"]
                ):
                    continue
                record_id = _digest(snapshot["knowledge_key"])
                record = db.execute(
                    "SELECT record_id FROM knowledge_records WHERE record_id=?",
                    (record_id,),
                ).fetchone()
                if record is None:
                    continue
                source_id = snapshot.get("original_source_id") or parent_id
                db.execute(
                    """INSERT OR IGNORE INTO individual_knowledge_refs(
                        individual_id, record_id, original_source_id, linked_at
                    ) VALUES(?,?,?,?)""",
                    (parent_id, record_id, source_id, time.time()),
                )
                reconciled_parent_refs.append((record_id, source_id))

            rows = db.execute(
                """SELECT r.record_id, r.knowledge_key, r.kind, r.payload_json,
                          refs.original_source_id
                   FROM individual_knowledge_refs refs
                   JOIN knowledge_records r ON r.record_id=refs.record_id
                   WHERE refs.individual_id=?
                   ORDER BY r.knowledge_key""",
                (parent_id,),
            ).fetchall()
            now = time.time()
            db.executemany(
                """INSERT OR IGNORE INTO individual_knowledge_refs(
                    individual_id, record_id, original_source_id, linked_at
                ) VALUES(?,?,?,?)""",
                [
                    (child_id, row["record_id"], row["original_source_id"], now)
                    for row in rows
                ],
            )
        if parent_memory is not None:
            for record_id, source_id in reconciled_parent_refs:
                parent_memory.add_inherited_reference(
                    record_id, original_source_id=source_id
                )
        for row in rows:
            inherited_by_key[row["knowledge_key"]] = InheritedKnowledge(
                record_id=row["record_id"],
                knowledge_key=row["knowledge_key"],
                kind=row["kind"],
                payload=json.loads(row["payload_json"]),
                original_source_id=row["original_source_id"],
                evidence=LazyEvidence(self, str(row["record_id"])),
            )
            child_memory.add_inherited_reference(
                row["record_id"], original_source_id=row["original_source_id"]
            )

        # Um pai ainda vivo pode ter aprendido desde a última consolidação.
        # O filho recebe um snapshot desses fatos uma única vez, sem gravá-los
        # prematuramente na herança global nem copiar o histórico bruto.
        if parent_memory is not None:
            published_hashes = {
                evidence_item["evidence_hash"]
                for snapshot in parent_snapshots
                for evidence_item in snapshot["evidence"]
                if evidence_is_published(snapshot["kind"], evidence_item)
            }
            live_knowledge, live_evidence = parent_memory._export_for_consolidation(
                individual_id=parent_id,
                generation=parent_generation,
                episode_id=parent_episode_id,
                exclude_inherited_evidence_hashes=published_hashes,
            )
            evidence_by_key: dict[str, list[dict[str, Any]]] = {}
            for evidence_item in live_evidence:
                evidence_by_key.setdefault(evidence_item["knowledge_key"], []).append(evidence_item)
            candidate_hashes = [item["evidence_hash"] for item in live_evidence]
            with sqlite3.connect(self.heritage_path) as db:
                for offset in range(0, len(candidate_hashes), 900):
                    chunk = candidate_hashes[offset:offset + 900]
                    if not chunk:
                        continue
                    placeholders = ",".join("?" for _ in chunk)
                    published_at.update({
                        str(row[0]): float(row[1]) for row in db.execute(
                            f"SELECT evidence_hash, recorded_at FROM knowledge_evidence WHERE evidence_hash IN ({placeholders})",
                            chunk,
                        ).fetchall()
                    })
            for item in live_knowledge:
                key = item["knowledge_key"]
                source_evidence = evidence_by_key.get(key, [])
                published_evidence = [
                    evidence_item for evidence_item in source_evidence
                    if evidence_is_published(item["kind"], evidence_item)
                ]
                unpublished_evidence = [
                    evidence_item for evidence_item in source_evidence
                    if not evidence_is_published(item["kind"], evidence_item)
                ]
                local_payload = json.loads(item["payload_json"])
                current = inherited_by_key.get(key)
                if published_evidence and current is None:
                    # Evidência local do pai pode ter sido publicada por um filho
                    # antes de o próprio pai consolidar. Reata a referência canônica.
                    record_id = _digest(key)
                    with _transaction(self.heritage_path) as db:
                        canonical = db.execute(
                            "SELECT record_id, kind, payload_json FROM knowledge_records WHERE record_id=?",
                            (record_id,),
                        ).fetchone()
                        if canonical is not None:
                            source_id = next(
                                (snapshot.get("original_source_id") for snapshot in parent_snapshots
                                 if snapshot["knowledge_key"] == key),
                                parent_id,
                            ) or parent_id
                            now = time.time()
                            db.executemany(
                                """INSERT OR IGNORE INTO individual_knowledge_refs(
                                    individual_id, record_id, original_source_id, linked_at
                                ) VALUES(?,?,?,?)""",
                                [(owner_id, record_id, source_id, now)
                                 for owner_id in (parent_id, child_id)],
                            )
                    if canonical is not None:
                        parent_memory.add_inherited_reference(record_id, original_source_id=source_id)
                        child_memory.add_inherited_reference(record_id, original_source_id=source_id)
                        current = InheritedKnowledge(
                            record_id=record_id, knowledge_key=key, kind=canonical["kind"],
                            payload=json.loads(canonical["payload_json"]),
                            original_source_id=source_id, evidence=LazyEvidence(self, record_id),
                        )
                        inherited_by_key[key] = current
                if source_evidence and not unpublished_evidence and current is not None:
                    continue
                if published_evidence and unpublished_evidence and current is not None:
                    # Não somar novamente a parcela já canônica: o snapshot do filho
                    # guarda somente a evidência nova e os agregados correspondentes.
                    source_evidence = unpublished_evidence
                    local_payload = unpublished_delta(item["kind"], source_evidence, local_payload)
                payload = local_payload
                if current is not None and current.kind == item["kind"]:
                    payload = self._merge_inherited_payload(
                        current.kind, current.payload, local_payload
                    )
                    record_id = current.record_id
                    source_id = current.original_source_id
                else:
                    record_id = "live-" + _digest(f"{parent_id}:{key}")
                    source_id = parent_id
                inherited_by_key[key] = InheritedKnowledge(
                    record_id=record_id,
                    knowledge_key=key,
                    kind=item["kind"],
                    payload=payload,
                    original_source_id=source_id,
                    evidence=tuple(source_evidence),
                )
                child_memory.add_inherited_reference(
                    record_id, original_source_id=source_id
                )
                child_memory.add_inherited_snapshot(
                    record_id=record_id,
                    knowledge_key=key,
                    kind=item["kind"],
                    payload=local_payload,
                    original_source_id=source_id,
                    evidence=source_evidence,
                )

        return tuple(inherited_by_key[key] for key in sorted(inherited_by_key))

    def consolidate_and_release(
        self, *, individual_id: str, generation: int, episode_id: str
    ) -> ConsolidationResult:
        """Consolida de forma idempotente; só então limpa e libera o slot individual."""
        memory = self._active.get(individual_id)
        if memory is None:
            raise KeyError(f"Indivíduo não possui memória ativa: {individual_id}")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if not isinstance(episode_id, str) or not episode_id.strip():
            raise ValueError("episode_id deve ser texto não vazio.")
        slot_id = self._slot_by_id[individual_id]
        consolidation_id = _digest(f"{individual_id}:{episode_id}")
        knowledge, evidence = memory._export_for_consolidation(
            individual_id=individual_id, generation=generation, episode_id=episode_id
        )
        now = time.time()
        already_consolidated = False
        with _transaction(self.heritage_path) as db:
            batch = db.execute(
                "SELECT status, knowledge_count, evidence_count FROM consolidation_batches WHERE consolidation_id=?",
                (consolidation_id,),
            ).fetchone()
            if batch is not None:
                already_consolidated = True
            else:
                for item in knowledge:
                    record_id = _digest(item["knowledge_key"])
                    db.execute(
                        """INSERT OR IGNORE INTO knowledge_records(
                            record_id, knowledge_key, kind, payload_json, created_at, updated_at
                        ) VALUES(?,?,?,?,?,?)""",
                        (
                            record_id, item["knowledge_key"], item["kind"],
                            item["payload_json"], item["updated_at"], now,
                        ),
                    )
                    db.execute(
                        """INSERT OR IGNORE INTO individual_knowledge_refs(
                            individual_id, record_id, original_source_id, linked_at
                        ) VALUES(?,?,?,?)""",
                        (individual_id, record_id, individual_id, now),
                    )
                kind_by_key = {item["knowledge_key"]: item["kind"] for item in knowledge}
                for item in evidence:
                    record_id = _digest(item["knowledge_key"])
                    values = (
                        item["evidence_hash"], record_id, item["individual_id"],
                        item["generation"], item["episode_id"], item["tick"],
                        item["outcome"], item["evidence_json"], item["recorded_at"],
                    )
                    if kind_by_key.get(item["knowledge_key"]) == "learned-skill":
                        db.execute(
                            """INSERT INTO knowledge_evidence(
                                evidence_hash, record_id, individual_id, generation,
                                episode_id, tick, outcome, evidence_json, recorded_at
                            ) VALUES(?,?,?,?,?,?,?,?,?)
                            ON CONFLICT(evidence_hash) DO UPDATE SET
                                evidence_json=excluded.evidence_json,
                                recorded_at=excluded.recorded_at
                            WHERE excluded.recorded_at > knowledge_evidence.recorded_at""",
                            values,
                        )
                    else:
                        db.execute(
                            """INSERT OR IGNORE INTO knowledge_evidence(
                                evidence_hash, record_id, individual_id, generation,
                                episode_id, tick, outcome, evidence_json, recorded_at
                            ) VALUES(?,?,?,?,?,?,?,?,?)""",
                            values,
                        )
                # Rebuild aggregates from unique evidence, never by adding snapshots twice.
                for item in knowledge:
                    key = item["knowledge_key"]
                    kind = item["kind"]
                    record_id = _digest(key)
                    row = db.execute(
                        "SELECT payload_json FROM knowledge_records WHERE record_id=?",
                        (record_id,),
                    ).fetchone()
                    payload = json.loads(row["payload_json"])
                    evidence_cursor = db.execute(
                        "SELECT evidence_json, recorded_at FROM knowledge_evidence WHERE record_id=?",
                        (record_id,),
                    )
                    # Agrega em fluxo: o histórico permanece append-only, mas a
                    # consolidação mantém apenas contadores e somas em memória.
                    evidence_count = 0
                    last_seen: float | None = None
                    reward_count = 0
                    reward_sum = 0.0
                    positive_count = 0
                    negative_count = 0
                    success_count = 0
                    failure_count = 0
                    partial_count = 0
                    confidence_sum = 0.0
                    skill_evidence_count = 0
                    skill_success_count = 0
                    skill_failure_count = 0
                    skill_reward_sum = 0.0
                    contributors: set[str] = set()
                    consequences: dict[str, int] = {}
                    for evidence_row in evidence_cursor:
                        evidence_count += 1
                        recorded_at = float(evidence_row["recorded_at"])
                        last_seen = recorded_at if last_seen is None else max(last_seen, recorded_at)
                        entry = json.loads(evidence_row["evidence_json"])
                        if kind == "semantic-context":
                            reward = entry.get("reward")
                            if reward is not None:
                                value = float(reward)
                                reward_count += 1
                                reward_sum += value
                                positive_count += value > 0
                                negative_count += value < 0
                        elif kind == "learned-skill":
                            skill_evidence_count += int(entry.get("evidence_count", 0))
                            skill_success_count += int(entry.get("success_count", 0))
                            skill_failure_count += int(entry.get("failure_count", 0))
                            skill_reward_sum += float(entry.get("reward_sum", 0.0))
                            raw = entry.get("contributors_json", "[]")
                            contributors.update(json.loads(raw) if isinstance(raw, str) else raw)
                        elif kind == "semantic-relation":
                            outcome = str(entry.get("outcome") or "").lower()
                            success_count += outcome in {"success", "successful", "opened", "destroyed", "killed", "true"}
                            failure_count += outcome in {"failure", "failed", "no_effect", "false"}
                            partial_count += outcome in {"partial", "wounded", "partially_successful"}
                            confidence_sum += float(entry.get("confidence") or 0.0)
                        elif kind == "transition-evidence":
                            reward = entry.get("reward")
                            if reward is not None:
                                reward_sum += float(reward)
                            for consequence in entry.get("consequences", []):
                                consequences[consequence] = consequences.get(consequence, 0) + 1
                    if kind == "semantic-context":
                        if reward_count:
                            payload.update({
                                "evidence_count": reward_count,
                                "reward_sum": reward_sum,
                                "positive_count": positive_count,
                                "negative_count": negative_count,
                                "last_seen": last_seen,
                            })
                    elif kind == "learned-skill":
                        payload.update({
                            "evidence_count": skill_evidence_count,
                            "success_count": skill_success_count,
                            "failure_count": skill_failure_count,
                            "reward_sum": skill_reward_sum,
                        })
                        payload["contributors_json"] = _json(sorted(contributors))
                        successes = payload["success_count"]
                        failures = payload["failure_count"]
                        payload["status"] = (
                            "validated" if successes >= 3 and successes > failures
                            else "refuted" if failures >= 3 and failures >= successes
                            else "candidate"
                        )
                        if evidence_count:
                            payload["last_seen"] = last_seen
                    elif kind == "semantic-relation":
                        payload.update({
                            "evidence_count": evidence_count,
                            "success_count": success_count,
                            "failure_count": failure_count,
                            "partial_count": partial_count,
                            "confidence_sum": confidence_sum,
                        })
                    elif kind == "transition-evidence":
                        payload.update({
                            "count": evidence_count,
                            "reward_sum": reward_sum,
                            "consequences": consequences,
                        })
                    db.execute(
                        "UPDATE knowledge_records SET payload_json=?, updated_at=? WHERE record_id=?",
                        (_json(payload), now, record_id),
                    )
                db.execute(
                    """INSERT INTO consolidation_batches(
                        consolidation_id, individual_id, slot_id, generation, status,
                        knowledge_count, evidence_count, created_at, completed_at
                    ) VALUES(?,?,?,?,'committed',?,?,?,?)""",
                    (
                        consolidation_id, individual_id, slot_id, generation,
                        len(knowledge), len(evidence), now, now,
                    ),
                )
                batch = {
                    "status": "committed",
                    "knowledge_count": len(knowledge),
                    "evidence_count": len(evidence),
                }

        # A consolidação já está persistida. Uma queda antes daqui pode ser
        # recuperada repetindo a chamada: hashes e consolidation_id são únicos.
        memory.clear_after_consolidation()
        with _transaction(self.heritage_path) as db:
            db.execute(
                "UPDATE consolidation_batches SET status='cleared' WHERE consolidation_id=?",
                (consolidation_id,),
            )
        self._active.pop(individual_id)
        self._slot_by_id.pop(individual_id)
        self._free_slots.append(slot_id)
        self._free_slots.sort()
        return ConsolidationResult(
            consolidation_id=consolidation_id,
            knowledge_records=int(batch["knowledge_count"]),
            evidence_records=int(batch["evidence_count"]),
            already_consolidated=already_consolidated,
        )

    def recover_committed_consolidations(self) -> int:
        """Limpa slots cuja consolidação foi confirmada antes de uma interrupção."""
        with sqlite3.connect(self.heritage_path) as db:
            rows = db.execute(
                """SELECT consolidation_id, individual_id, slot_id
                   FROM consolidation_batches WHERE status='committed'"""
            ).fetchall()
        recovered = 0
        for consolidation_id, individual_id, slot_id in rows:
            path = self.individual_root / f"{slot_id}.sqlite3"
            if path.exists():
                IndividualMemory(path, slot_id=slot_id).clear_after_consolidation()
            with _transaction(self.heritage_path) as db:
                db.execute(
                    "UPDATE consolidation_batches SET status='cleared' WHERE consolidation_id=?",
                    (consolidation_id,),
                )
            recovered += 1
        return recovered

    def close(self) -> None:
        """Verifica que nenhum indivíduo continua ativo antes do encerramento."""
        if self._active:
            raise RuntimeError(
                "Não é possível fechar o gerenciador com indivíduos ativos: "
                + ", ".join(sorted(self._active))
            )
