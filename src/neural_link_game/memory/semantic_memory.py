"""Memória semântica coletiva: consolida episódios em estatísticas de contexto.
A memória episódica preserva cada transição completa. Esta camada guarda apenas
resumos agregados de contextos sensoriais e resultados, sem coordenadas, objetivos
ou comandos de movimento.
"""
from __future__ import annotations
import hashlib
import json
import math
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable


class SemanticMemory:
    """Agrega resultados observados em contextos sensoriais semelhantes."""
    FEATURE_COUNT = 3

    def __init__(
        self, database_path: str | Path, *,
        inherited_records: Iterable[Any] = (),
    ) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, dict[str, float | int]] = {}
        self._inherited_contexts: dict[str, dict[str, float | int]] = {}
        # Sobreposição coletiva somente leitura (2+X): vive em memória, nunca é gravada neste banco.
        self._collective_overlay: dict[str, dict[str, float | int]] = {}
        # Linha de base coletiva sob demanda: em vez de copiar o catálogo inteiro no nascimento,
        # cada contexto é buscado no depósito na primeira consulta e somado uma única vez.
        self._baseline_provider: Any = None
        self._baseline_fetched: set[str] = set()
        for record in inherited_records:
            kind = record.kind if hasattr(record, "kind") else record.get("kind")
            payload = record.payload if hasattr(record, "payload") else record.get("payload", {})
            if kind == "semantic-context" and isinstance(payload, dict):
                context_hash = payload.get("context_hash")
                if isinstance(context_hash, str):
                    self._inherited_contexts[context_hash] = {
                        key: payload.get(key, 0)
                        for key in ("evidence_count", "reward_sum", "positive_count", "negative_count")
                    }
        self._initialize()

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(self.database_path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS semantic_contexts (
                    context_hash TEXT PRIMARY KEY,
                    evidence_count INTEGER NOT NULL,
                    reward_sum REAL NOT NULL,
                    positive_count INTEGER NOT NULL,
                    negative_count INTEGER NOT NULL,
                    last_seen REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS semantic_evidence (
                    evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    context_hash TEXT NOT NULL,
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    reward REAL NOT NULL,
                    recorded_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_semantic_evidence_context
                    ON semantic_evidence(context_hash, evidence_id);
            """)

    @staticmethod
    def signature(observation: Iterable[float]) -> str:
        values = [round(float(value), 1) for value in observation]
        if not values or any(not math.isfinite(value) for value in values):
            raise ValueError("Contexto semântico precisa conter valores finitos.")
        payload = json.dumps(values, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def set_collective_baseline_provider(self, provider: Any) -> None:
        """Define ``provider(context_hash) -> linhas`` (ou ``None`` para desativar).

        As linhas têm o formato de ``load_collective_baseline``. O resultado de cada contexto
        é somado à sobreposição uma única vez por provider.
        """
        self._baseline_provider = provider
        self._baseline_fetched = set()

    def _fetch_baseline_context(self, key: str) -> None:
        if self._baseline_provider is None or key in self._baseline_fetched:
            return
        self._baseline_fetched.add(key)
        rows = tuple(self._baseline_provider(key))
        if rows:
            self.load_collective_baseline(rows)

    def query(self, observation: Iterable[float]) -> dict[str, float | int]:
        key = self.signature(observation)
        cached = self._cache.get(key)
        if cached is not None:
            return dict(cached)
        self._fetch_baseline_context(key)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM semantic_contexts WHERE context_hash = ?", (key,)
            ).fetchone()
        inherited = self._inherited_contexts.get(key, {})
        count = int(inherited.get("evidence_count", 0))
        reward_sum = float(inherited.get("reward_sum", 0.0))
        positive_count = int(inherited.get("positive_count", 0))
        negative_count = int(inherited.get("negative_count", 0))
        if row is not None:
            count += int(row["evidence_count"])
            reward_sum += float(row["reward_sum"])
            positive_count += int(row["positive_count"])
            negative_count += int(row["negative_count"])
        overlay = self._collective_overlay.get(key)
        if overlay is not None:
            count += int(overlay["evidence_count"])
            reward_sum += float(overlay["reward_sum"])
            positive_count += int(overlay["positive_count"])
            negative_count += int(overlay["negative_count"])
        mean_reward = reward_sum / max(1, count)
        positive_rate = (positive_count - negative_count) / max(1, count)
        confidence = min(1.0, math.log1p(count) / math.log1p(25))
        summary: dict[str, float | int] = {
            "evidence_count": count, "mean_reward": mean_reward,
            "positive_rate": positive_rate, "confidence": confidence,
        }
        self._cache[key] = summary
        return dict(summary)

    def add_collective_overlay(
        self, context_hash: str, *, count: int, reward_sum: float,
        positive_count: int, negative_count: int,
    ) -> None:
        """Soma evidência coletiva recebida, somente leitura: não grava no banco individual,
        portanto não é herdada nem consolidada como se fosse experiência própria."""
        if not isinstance(context_hash, str) or not context_hash:
            raise ValueError("context_hash deve ser texto não vazio.")
        entry = self._collective_overlay.setdefault(context_hash, {
            "evidence_count": 0, "reward_sum": 0.0, "positive_count": 0, "negative_count": 0,
        })
        entry["evidence_count"] += int(count)
        entry["reward_sum"] += float(reward_sum)
        entry["positive_count"] += int(positive_count)
        entry["negative_count"] += int(negative_count)
        self._cache.pop(context_hash, None)

    def load_collective_baseline(self, contexts: Iterable[dict[str, Any]]) -> int:
        """Carrega a linha de base do depósito (agregados por contexto e desfecho)."""
        loaded = 0
        for row in contexts:
            signature = row.get("context_signature")
            if not isinstance(signature, str) or not signature:
                continue
            outcome = row.get("outcome")
            count = int(row.get("count", 0))
            self.add_collective_overlay(
                signature, count=count, reward_sum=float(row.get("reward_sum", 0.0)),
                positive_count=count if outcome == "positive" else 0,
                negative_count=count if outcome == "negative" else 0,
            )
            loaded += count
        return loaded

    def features(self, observation: Iterable[float]) -> tuple[float, float, float]:
        """Retorna três sinais normalizados para a entrada neural."""
        summary = self.query(observation)
        mean_reward = max(-1.0, min(1.0, float(summary["mean_reward"]) / 10.0))
        return (float(summary["confidence"]), mean_reward, float(summary["positive_rate"]))

    def record_outcome(
        self, *, observation: Iterable[float], reward: float, individual_id: str,
        generation: int, episode_id: str, tick: int,
    ) -> None:
        if float(reward) == 0.0:
            return
        if not math.isfinite(float(reward)):
            raise ValueError("reward precisa ser finito.")
        if not individual_id or not episode_id:
            raise ValueError("Identificadores do indivíduo e episódio são obrigatórios.")
        if generation < 0 or tick < 1:
            raise ValueError("generation e tick devem ser válidos.")
        key = self.signature(observation)
        reward_value = float(reward)
        now = time.time()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """INSERT INTO semantic_evidence(
                    context_hash, individual_id, generation, episode_id, tick, reward, recorded_at
                ) VALUES(?,?,?,?,?,?,?)""",
                (key, individual_id, generation, episode_id, tick, reward_value, now),
            )
            connection.execute(
                """INSERT INTO semantic_contexts(
                    context_hash, evidence_count, reward_sum, positive_count, negative_count, last_seen
                ) VALUES(?,1,?,?,?,?)
                ON CONFLICT(context_hash) DO UPDATE SET
                    evidence_count = evidence_count + 1,
                    reward_sum = reward_sum + excluded.reward_sum,
                    positive_count = positive_count + excluded.positive_count,
                    negative_count = negative_count + excluded.negative_count,
                    last_seen = excluded.last_seen""",
                (key, reward_value, int(reward_value > 0), int(reward_value < 0), now),
            )
        cached = self._cache.get(key)
        if cached is not None:
            old_count = int(cached["evidence_count"])
            new_count = old_count + 1
            cached["mean_reward"] = (
                float(cached["mean_reward"]) * old_count + reward_value
            ) / new_count
            cached["positive_rate"] = (
                float(cached["positive_rate"]) * old_count
                + (1.0 if reward_value > 0 else -1.0 if reward_value < 0 else 0.0)
            ) / new_count
            cached["evidence_count"] = new_count
            cached["confidence"] = min(1.0, math.log1p(new_count) / math.log1p(25))

    def stats(self) -> dict[str, int]:
        with self._connection() as connection:
            contexts = connection.execute("SELECT COUNT(*) FROM semantic_contexts").fetchone()[0]
            evidence = connection.execute("SELECT COUNT(*) FROM semantic_evidence").fetchone()[0]
        return {"known_contexts": int(contexts), "consolidated_evidence": int(evidence)}
