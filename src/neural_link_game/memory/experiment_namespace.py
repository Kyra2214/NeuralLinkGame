"""Validação do namespace de experimento em bancos de memória SQLite."""
from __future__ import annotations

import sqlite3


_HISTORY_TABLES = (
    "discoveries",
    "discovery_evidence",
    "validation_history",
    "discovery_reward_claims",
    "archive_cursor",
    "archive_operations",
    "context_aggregates",
    "context_aggregate_batches",
    "discrete_events",
)


def validate_experiment_id(experiment_id: str | None) -> None:
    if experiment_id is not None and (
        not isinstance(experiment_id, str) or not experiment_id.strip()
    ):
        raise ValueError("experiment_id deve ser texto não vazio ou None.")


def ensure_experiment_namespace(
    connection: sqlite3.Connection,
    experiment_id: str | None,
) -> None:
    """Persiste o namespace e rejeita divergência ou marcação retroativa de histórico."""
    connection.execute(
        """CREATE TABLE IF NOT EXISTS experiment_metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )"""
    )
    row = connection.execute(
        "SELECT value FROM experiment_metadata WHERE key='experiment_id'"
    ).fetchone()
    stored = None if row is None else str(row["value"])
    if stored is not None and stored != experiment_id:
        raise ValueError(
            "Banco de memória já pertence a outro experimento; "
            "não é permitido reutilizá-lo sem o namespace correto."
        )
    if stored is None and experiment_id is not None:
        has_history = False
        for table in _HISTORY_TABLES:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if exists is not None and connection.execute(
                f"SELECT 1 FROM {table} LIMIT 1"
            ).fetchone() is not None:
                has_history = True
                break
        if has_history:
            raise ValueError(
                "Banco legado com histórico não pode receber experiment_id "
                "retroativamente; use um banco isolado."
            )
        connection.execute(
            "INSERT INTO experiment_metadata(key,value) VALUES('experiment_id',?)",
            (experiment_id,),
        )
