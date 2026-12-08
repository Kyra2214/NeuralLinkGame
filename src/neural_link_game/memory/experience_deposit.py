"""Depósito durável de experiências coletivas (2+X).

Recebe mensagens do chat antes de qualquer limpeza e as guarda de forma idempotente
(cursor persistido por mapa). Transições são agregadas por remetente, contexto e desfecho
(não cada movimento); eventos discretos são guardados um a um. Ofertas espaciais e avisos de
penalidade nunca entram. O caminho do SQLite é fornecido pelo executor; quando depósito
e chat compartilham o arquivo, archive_in_transaction permite arquivamento atômico.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

from neural_link_game.memory.experiment_namespace import (
    ensure_experiment_namespace,
    validate_experiment_id,
)
from neural_link_game.memory.world_knowledge import _sanitize_collective_payload

EXCLUDED_MESSAGE_TYPES = frozenset({
    "area-discovery", "repeated-cell-warning", "inactivity-warning",
})
AGGREGATED_MESSAGE_TYPE = "transition-evidence"


class CollectiveExperienceDeposit:
    def __init__(self, path: str | Path, *, experiment_id: str | None = None) -> None:
        validate_experiment_id(experiment_id)
        self.experiment_id = experiment_id
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS archive_cursor (
                    map_id TEXT PRIMARY KEY, last_message_id INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS archive_operations (
                    operation_id TEXT PRIMARY KEY, map_id TEXT NOT NULL,
                    cursor_before INTEGER NOT NULL, cursor_after INTEGER NOT NULL,
                    retained INTEGER NOT NULL, recorded_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS context_aggregates (
                    map_id TEXT NOT NULL, sender_id TEXT NOT NULL,
                    context_signature TEXT NOT NULL, outcome TEXT NOT NULL,
                    count INTEGER NOT NULL, reward_sum REAL NOT NULL,
                    PRIMARY KEY(map_id, sender_id, context_signature, outcome)
                );
                -- Lotes por arquivamento: permitem reconstruir o agregado "até o cursor X"
                -- (snapshot do nascimento) sem versionar cada mensagem. Linhas anteriores
                -- a esta tabela contam como lote 0 (sempre anteriores a qualquer cursor).
                CREATE TABLE IF NOT EXISTS context_aggregate_batches (
                    map_id TEXT NOT NULL, batch_cursor INTEGER NOT NULL,
                    sender_id TEXT NOT NULL, context_signature TEXT NOT NULL,
                    outcome TEXT NOT NULL, count INTEGER NOT NULL, reward_sum REAL NOT NULL,
                    PRIMARY KEY(map_id, batch_cursor, sender_id, context_signature, outcome)
                );
                CREATE INDEX IF NOT EXISTS idx_aggregate_batches_context
                    ON context_aggregate_batches(map_id, context_signature, batch_cursor);
                CREATE TABLE IF NOT EXISTS discrete_events (
                    map_id TEXT NOT NULL, message_id INTEGER NOT NULL,
                    sender_id TEXT NOT NULL, generation INTEGER NOT NULL,
                    tick INTEGER NOT NULL, message_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL, archived_at REAL NOT NULL,
                    PRIMARY KEY(map_id, message_id)
                );
            """)
            ensure_experiment_namespace(db, self.experiment_id)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30.0)
        db.row_factory = sqlite3.Row
        return db

    def last_archived_id(self, map_id: str) -> int:
        with self._connect() as db:
            row = db.execute(
                "SELECT last_message_id FROM archive_cursor WHERE map_id=?", (map_id,)
            ).fetchone()
        return int(row["last_message_id"]) if row else 0

    def archive(
        self, map_id: str, messages: Iterable[dict[str, Any]], *,
        operation_id: str | None = None,
    ) -> int:
        """Arquiva em conexão própria quando chamado fora da transação do chat."""
        with self._connect() as db:
            return self.archive_in_transaction(db, map_id, messages, operation_id=operation_id)

    def archive_in_transaction(
        self,
        db: sqlite3.Connection,
        map_id: str,
        messages: Iterable[dict[str, Any]],
        *,
        operation_id: str | None = None,
    ) -> int:
        """Arquiva na conexão do chat, atomicamente com a expiração das mensagens."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        if operation_id is not None and (
            not isinstance(operation_id, str) or not operation_id.strip()
        ):
            raise ValueError("operation_id deve ser texto não vazio ou None.")
        retained = 0
        batch: dict[tuple[str, str, str], list[float]] = {}
        row = db.execute(
            "SELECT last_message_id FROM archive_cursor WHERE map_id=?", (map_id,)
        ).fetchone()
        cursor = int(row["last_message_id"]) if row else 0
        if operation_id is not None:
            existing = db.execute(
                "SELECT map_id, retained FROM archive_operations WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            if existing is not None:
                if str(existing["map_id"]) != map_id:
                    raise ValueError("operation_id já foi usado por outro mapa.")
                return int(existing["retained"])
        highest = cursor
        for message in sorted(messages, key=lambda item: int(item["message_id"])):
            message_id = int(message["message_id"])
            if message_id <= cursor:
                continue
            highest = max(highest, message_id)
            message_type = message["message_type"]
            if message_type in EXCLUDED_MESSAGE_TYPES:
                continue
            if message.get("recipient_id") is not None:
                continue  # mensagens dirigidas não são experiência coletiva
            payload = (
                _sanitize_collective_payload(message["payload"])
                if isinstance(message["payload"], dict) else {}
            )
            if message_type == AGGREGATED_MESSAGE_TYPE:
                db.execute(
                    """INSERT INTO context_aggregates
                       (map_id, sender_id, context_signature, outcome, count, reward_sum)
                       VALUES (?,?,?,?,1,?)
                       ON CONFLICT(map_id, sender_id, context_signature, outcome)
                       DO UPDATE SET count=count+1, reward_sum=reward_sum+excluded.reward_sum""",
                    (map_id, message["sender_id"], str(payload.get("context_signature") or ""),
                     str(payload.get("outcome") or "neutral"), float(payload.get("reward", 0.0))),
                )
                key = (
                    message["sender_id"], str(payload.get("context_signature") or ""),
                    str(payload.get("outcome") or "neutral"),
                )
                entry = batch.setdefault(key, [0, 0.0])
                entry[0] += 1
                entry[1] += float(payload.get("reward", 0.0))
            else:
                db.execute(
                    """INSERT OR IGNORE INTO discrete_events
                       (map_id, message_id, sender_id, generation, tick, message_type,
                        payload_json, archived_at) VALUES (?,?,?,?,?,?,?,?)""",
                    (map_id, message_id, message["sender_id"], int(message["generation"]),
                     int(message["tick"]), message_type,
                     json.dumps(payload, ensure_ascii=False, sort_keys=True), time.time()),
                )
            retained += 1
        if highest > cursor:
            for (sender, signature, outcome), (count, reward_sum) in batch.items():
                db.execute(
                    """INSERT INTO context_aggregate_batches
                       (map_id, batch_cursor, sender_id, context_signature, outcome, count, reward_sum)
                       VALUES (?,?,?,?,?,?,?)
                       ON CONFLICT(map_id, batch_cursor, sender_id, context_signature, outcome)
                       DO UPDATE SET count=count+excluded.count,
                                     reward_sum=reward_sum+excluded.reward_sum""",
                    (map_id, highest, sender, signature, outcome, int(count), float(reward_sum)),
                )
            db.execute(
                """INSERT INTO archive_cursor(map_id, last_message_id) VALUES (?,?)
                   ON CONFLICT(map_id) DO UPDATE SET last_message_id=excluded.last_message_id""",
                (map_id, highest),
            )
        if operation_id is not None:
            db.execute(
                "INSERT INTO archive_operations(operation_id, map_id, cursor_before, "
                "cursor_after, retained, recorded_at) VALUES (?,?,?,?,?,?)",
                (operation_id, map_id, cursor, highest, retained, time.time()),
            )
        return retained

    def archive_operation_status(self, operation_id: str) -> dict[str, Any]:
        """Retorna o marcador durável de uma operação de arquivamento."""
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id deve ser texto não vazio.")
        with self._connect() as db:
            row = db.execute(
                "SELECT operation_id, map_id, cursor_before, cursor_after, retained, recorded_at "
                "FROM archive_operations WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
        if row is None:
            return {"operation_id": operation_id, "status": "not_found"}
        return {
            "operation_id": row["operation_id"], "status": "committed",
            "map_id": row["map_id"], "cursor_before": row["cursor_before"],
            "cursor_after": row["cursor_after"], "retained": row["retained"],
            "recorded_at": row["recorded_at"],
        }

    def baseline_context(
        self, map_id: str, context_signature: str, *, as_of: int,
        exclude_senders: Iterable[str] = (),
    ) -> tuple[dict[str, Any], ...]:
        """Agregado de UM contexto como o depósito estava no cursor ``as_of`` (inclusive).

        Consulta sob demanda equivalente a ``baseline()["contexts"]`` filtrado pelo contexto,
        calculada como total atual menos os lotes arquivados depois de ``as_of``; assim a vida
        não recebe em duplicidade o que depois chega pelo chat vivo.
        """
        excluded = tuple(sorted(set(exclude_senders)))
        clause = f" AND sender_id NOT IN ({','.join('?' for _ in excluded)})" if excluded else ""
        args = (map_id, context_signature, *excluded)
        with self._connect() as db:
            totals = db.execute(
                f"""SELECT outcome, SUM(count) AS count, SUM(reward_sum) AS reward_sum
                    FROM context_aggregates WHERE map_id=? AND context_signature=?{clause}
                    GROUP BY outcome""", args,
            ).fetchall()
            later = db.execute(
                f"""SELECT outcome, SUM(count) AS count, SUM(reward_sum) AS reward_sum
                    FROM context_aggregate_batches
                    WHERE map_id=? AND context_signature=? AND batch_cursor>?{clause}
                    GROUP BY outcome""",
                (map_id, context_signature, int(as_of), *excluded),
            ).fetchall()
        merged: dict[str, list[float]] = {}
        for row in totals:
            merged[row["outcome"]] = [int(row["count"]), float(row["reward_sum"])]
        for row in later:
            entry = merged.setdefault(row["outcome"], [0, 0.0])
            entry[0] -= int(row["count"])
            entry[1] -= float(row["reward_sum"])
        return tuple({
            "context_signature": context_signature, "outcome": outcome,
            "count": int(values[0]), "reward_sum": float(values[1]),
        } for outcome, values in sorted(merged.items()) if values[0] > 0)

    def baseline(
        self, map_id: str, *, exclude_senders: Iterable[str] = (),
        include_contexts: bool = True,
    ) -> dict[str, Any]:
        """Linha de base para um recém-nascido: agregados por contexto e eventos discretos,
        sem os remetentes excluídos (por exemplo, a própria linhagem)."""
        excluded = tuple(sorted(set(exclude_senders)))
        marks = ",".join("?" for _ in excluded)
        clause = f" AND sender_id NOT IN ({marks})" if excluded else ""
        with self._connect() as db:
            aggregates = () if not include_contexts else db.execute(
                f"""SELECT context_signature, outcome, SUM(count) AS count, SUM(reward_sum) AS reward_sum
                    FROM context_aggregates WHERE map_id=?{clause}
                    GROUP BY context_signature, outcome ORDER BY context_signature, outcome""",
                (map_id, *excluded),
            ).fetchall()
            events = db.execute(
                f"""SELECT message_id, sender_id, generation, tick, message_type, payload_json
                    FROM discrete_events WHERE map_id=?{clause} ORDER BY message_id""",
                (map_id, *excluded),
            ).fetchall()
        return {
            "as_of": self.last_archived_id(map_id),
            "lazy_contexts": not include_contexts,
            "contexts": tuple({
                "context_signature": row["context_signature"], "outcome": row["outcome"],
                "count": int(row["count"]), "reward_sum": float(row["reward_sum"]),
            } for row in aggregates),
            "events": tuple({
                "message_id": row["message_id"], "sender_id": row["sender_id"],
                "generation": row["generation"], "tick": row["tick"],
                "message_type": row["message_type"],
                "payload": _sanitize_collective_payload(json.loads(row["payload_json"])),
            } for row in events),
        }
