"""Memória compacta de habilidades aprendidas, sem arquivar execuções completas.

Só consolida padrões que produzem consequências relevantes. Evidência positiva
repetida valida uma habilidade; falhas isoladas não viram conhecimento permanente.

Consequência positiva inclui entrar numa célula nova *para o indivíduo*
(``cell.new_for_individual``, Fase C): a exploração é a atividade central do
projeto e o progresso de exploração é a consequência cotidiana que torna a
aprendizagem durante a vida funcional — eventos de missão (item, porta,
objetivo, descoberta global nova) são raros demais para alimentar o ciclo
sozinhos. Entrar numa célula nova para o indivíduo NÃO é recompensa de score
(a descoberta global continua valendo só para o primeiro observador, REGRAS
§3.1/§3.2): é consequência de aprendizagem, não pontuação.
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


class LearningMemoryRepository:
    """Biblioteca coletiva de padrões contexto-ação com evidência acumulada."""

    VALIDATION_SUCCESSES = 3

    def __init__(
        self, database_path: str | Path, *,
        inherited_records: Iterable[Any] = (),
    ) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._inherited_skills = []
        for record in inherited_records:
            kind = record.kind if hasattr(record, "kind") else record.get("kind")
            payload = record.payload if hasattr(record, "payload") else record.get("payload", {})
            if kind == "learned-skill" and isinstance(payload, dict):
                self._inherited_skills.append(dict(payload))
        self._initialize()

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.database_path, timeout=30.0)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout = 30000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _initialize(self) -> None:
        with self._connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS learned_skills (
                    skill_key TEXT PRIMARY KEY,
                    context_hash TEXT NOT NULL,
                    action_json TEXT NOT NULL,
                    evidence_count INTEGER NOT NULL DEFAULT 0,
                    success_count INTEGER NOT NULL DEFAULT 0,
                    failure_count INTEGER NOT NULL DEFAULT 0,
                    reward_sum REAL NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'candidate',
                    first_seen REAL NOT NULL,
                    last_seen REAL NOT NULL,
                    contributors_json TEXT NOT NULL DEFAULT '[]'
                );
                CREATE INDEX IF NOT EXISTS idx_learned_skills_context
                    ON learned_skills(context_hash, status);
            """)

    @staticmethod
    def _signature(values: Iterable[float]) -> str:
        data = [round(float(v), 1) for v in values]
        if not data or any(not math.isfinite(v) for v in data):
            raise ValueError("A experiência precisa conter valores sensoriais finitos.")
        raw = json.dumps(data, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def record_outcome(
        self, *, observation: Iterable[float], action: Iterable[float],
        reward: float, individual_id: str, consequences: Iterable[str] = (),
    ) -> bool:
        """Registra somente resultado significativo; retorna True se validou habilidade."""
        reward = float(reward)
        if not math.isfinite(reward) or not individual_id:
            raise ValueError("Resultado e indivíduo inválidos.")
        effects = sorted({str(x) for x in consequences if str(x)})
        # Movimento comum, sem consequência ou recompensa, não é aprendizado.
        if reward == 0.0 and not effects:
            return False
        context_hash = self._signature(observation)
        action_values = [round(float(v), 2) for v in action]
        if not action_values or any(not math.isfinite(v) for v in action_values):
            raise ValueError("Ação inválida.")
        action_json = json.dumps(action_values, separators=(",", ":"))
        key = hashlib.sha256(f"{context_hash}:{action_json}".encode()).hexdigest()
        now = time.time()
        positive = reward > 0 or any(x in effects for x in (
            "discovery.new", "item.collected", "door.opened",
            "entity.activated", "objective.completed",
            # Fase C: entrar numa célula nova para o indivíduo é a
            # consequência positiva cotidiana da exploração — sem ela, só
            # eventos de missão (raros) alimentariam a memória e nenhuma
            # habilidade validaria dentro de uma vida comum.
            "cell.new_for_individual",
            # Fase E: o teleporte é consequência positiva da ação que o
            # produziu (a ação deslocou o agente); a armadilha, negativa.
            "entity.teleported",
        ))
        negative = reward < 0 or any(x in effects for x in (
            "collision.resolved", "inactivity.penalty", "exploration.pressure",
            "trap.triggered",
        ))
        # Resultado neutro não vira habilidade.
        if not positive and not negative:
            return False
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            # Uma falha isolada não cria memória permanente. Ela só corrige
            # uma habilidade que já tinha evidência positiva anterior.
            if negative and not positive:
                known = db.execute(
                    "SELECT 1 FROM learned_skills WHERE skill_key=?",
                    (key,),
                ).fetchone()
                if known is None:
                    return False
            db.execute("""
                INSERT OR IGNORE INTO learned_skills(
                    skill_key, context_hash, action_json, first_seen, last_seen
                ) VALUES(?,?,?,?,?)
            """, (key, context_hash, action_json, now, now))
            row = db.execute(
                "SELECT * FROM learned_skills WHERE skill_key=?", (key,)
            ).fetchone()
            old_status = row["status"]
            success_count = int(row["success_count"]) + int(positive)
            failure_count = int(row["failure_count"]) + int(negative)
            evidence_count = int(row["evidence_count"]) + 1
            status = "validated" if success_count >= self.VALIDATION_SUCCESSES and success_count > failure_count else (
                "refuted" if failure_count >= 3 and failure_count >= success_count else old_status
            )
            contributors = set(json.loads(row["contributors_json"]))
            contributors.add(individual_id)
            db.execute("""
                UPDATE learned_skills SET evidence_count=?, success_count=?,
                    failure_count=?, reward_sum=?, status=?, last_seen=?,
                    contributors_json=? WHERE skill_key=?
            """, (
                evidence_count, success_count, failure_count,
                float(row["reward_sum"]) + reward, status, now,
                json.dumps(sorted(contributors)), key,
            ))
            return status == "validated" and old_status != "validated"

    def validated_skill_count(self, individual_id: str) -> int:
        """Habilidades validadas às quais o indivíduo contribuiu (Fase B).

        O contrato de validação não muda: uma habilidade só é
        ``validated`` após ``VALIDATION_SUCCESSES`` (3) sucessos e com
        mais sucessos que falhas (ver ``record_outcome``). Aqui só se
        conta quantas dessas habilidades validadas listam o indivíduo
        entre os contribuidores — é o sinal de competência comprovada
        que a seleção usa (tentativa ≠ competência: um candidato sem
        sucesso comprovado não soma nada aqui). Habilidades herdadas
        não são contadas: a competência medida é a do próprio indivíduo
        neste repositório, não a dos ancestrais.
        """
        if not individual_id:
            raise ValueError("individual_id é obrigatório.")
        with self._connection() as db:
            rows = db.execute(
                "SELECT contributors_json FROM learned_skills WHERE status='validated'"
            ).fetchall()
        count = 0
        for row in rows:
            try:
                contributors = json.loads(row["contributors_json"])
            except (ValueError, TypeError):
                continue
            if isinstance(contributors, list) and individual_id in contributors:
                count += 1
        return count

    def query(self, observation: Iterable[float], *, limit: int = 20) -> tuple[dict, ...]:
        key = self._signature(observation)
        with self._connection() as db:
            rows = db.execute("""
                SELECT * FROM learned_skills
                WHERE context_hash=? AND status='validated'
                ORDER BY success_count DESC, reward_sum DESC LIMIT ?
            """, (key, max(1, min(int(limit), 100)))).fetchall()
        candidates = [{
            "action": json.loads(row["action_json"]),
            "successes": int(row["success_count"]),
            "failures": int(row["failure_count"]),
            "evidence_count": int(row["evidence_count"]),
            "reward_sum": float(row["reward_sum"]),
            "confidence": int(row["success_count"]) / max(1, int(row["evidence_count"])),
            "contributors": json.loads(row["contributors_json"]),
        } for row in rows]
        for item in self._inherited_skills:
            if item.get("context_hash") != key or item.get("status") != "validated":
                continue
            evidence_count = max(1, int(item.get("evidence_count", 1)))
            candidates.append({
                "action": json.loads(item["action_json"]) if isinstance(item.get("action_json"), str) else item.get("action", []),
                "successes": int(item.get("success_count", 0)),
                "failures": int(item.get("failure_count", 0)),
                "evidence_count": evidence_count,
                "reward_sum": float(item.get("reward_sum", 0.0)),
                "confidence": int(item.get("success_count", 0)) / evidence_count,
                "contributors": (
                    json.loads(item.get("contributors_json", "[]"))
                    if isinstance(item.get("contributors_json", "[]"), str)
                    else item.get("contributors", [])
                ),
            })
        candidates.sort(
            key=lambda item: (item["successes"], item["reward_sum"]),
            reverse=True,
        )
        return tuple(candidates[:max(1, min(int(limit), 100))])

    def validated_skills(self) -> tuple[dict[str, Any], ...]:
        """Habilidades validadas desta vida, prontas para herdar (Fase D).

        Junta as linhas ``validated`` do banco (experiência própria) com
        as habilidades validadas já herdadas (``_inherited_skills``),
        agregadas por (contexto, ação): somam-se as evidências e unem-se
        os contribuidores — a linhagem acumula, sem duplicar a mesma
        habilidade. O payload é o mesmo formato que o construtor aceita
        em ``inherited_records`` (kind ``"learned-skill"``) e que
        :meth:`query` lê: só hash de contexto opaco + ação em [-1, 1] —
        nenhuma coordenada de mundo viaja na herança.
        """
        merged: dict[tuple[str, str], dict[str, Any]] = {}
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM learned_skills WHERE status='validated'"
            ).fetchall()
        for row in rows:
            merged[(str(row["context_hash"]), str(row["action_json"]))] = {
                "context_hash": str(row["context_hash"]),
                "action_json": str(row["action_json"]),
                "evidence_count": int(row["evidence_count"]),
                "success_count": int(row["success_count"]),
                "failure_count": int(row["failure_count"]),
                "reward_sum": float(row["reward_sum"]),
                "contributors_json": str(row["contributors_json"]),
                "status": "validated",
            }
        for item in self._inherited_skills:
            key = (str(item.get("context_hash")), str(item.get("action_json")))
            contributors = set(json.loads(merged[key]["contributors_json"])) if key in merged else set()
            contributors.update(
                json.loads(item.get("contributors_json", "[]"))
                if isinstance(item.get("contributors_json", "[]"), str)
                else item.get("contributors", [])
            )
            if key in merged:
                current = merged[key]
                current["evidence_count"] += int(item.get("evidence_count", 0))
                current["success_count"] += int(item.get("success_count", 0))
                current["failure_count"] += int(item.get("failure_count", 0))
                current["reward_sum"] += float(item.get("reward_sum", 0.0))
                current["contributors_json"] = json.dumps(sorted(contributors))
            else:
                merged[key] = {
                    "context_hash": str(item.get("context_hash")),
                    "action_json": str(item.get("action_json")),
                    "evidence_count": int(item.get("evidence_count", 0)),
                    "success_count": int(item.get("success_count", 0)),
                    "failure_count": int(item.get("failure_count", 0)),
                    "reward_sum": float(item.get("reward_sum", 0.0)),
                    "contributors_json": json.dumps(sorted(contributors)),
                    "status": "validated",
                }
        return tuple(merged[key] for key in sorted(merged))

    def refuted_skills(self) -> tuple[dict[str, Any], ...]:
        """Habilidades refutadas desta vida, prontas para herdar (Fase D).

        Só linhas ``refuted`` do banco — que já incluem as refutadas
        herdadas no nascimento (semeadas no banco, ver
        :meth:`inherit_refuted_skills`), por isso a linhagem negativa
        acumula sem fonte extra. O filho recebe a evidência negativa
        como ponto de partida, não como experiência própria: os
        contribuidores continuam sendo os ancestrais até ele próprio
        contribuir.
        """
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM learned_skills WHERE status='refuted'"
            ).fetchall()
        return tuple({
            "context_hash": str(row["context_hash"]),
            "action_json": str(row["action_json"]),
            "evidence_count": int(row["evidence_count"]),
            "success_count": int(row["success_count"]),
            "failure_count": int(row["failure_count"]),
            "reward_sum": float(row["reward_sum"]),
            "contributors_json": str(row["contributors_json"]),
            "status": "refuted",
        } for row in rows)

    def inherited_skills(self) -> tuple[dict[str, Any], ...]:
        """Habilidades validadas recebidas por herança (só leitura).

        Vivem só em memória, fora do banco: informação recebida NÃO
        vira experiência pessoal — não entra em ``stats()`` nem em
        ``validated_skill_count`` do herdeiro. Os contribuidores são os
        ancestrais (proveniência preservada).
        """
        return tuple(dict(item) for item in self._inherited_skills)

    @staticmethod
    def _validate_inherited_payload(payload: Any, *, status: str) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError("Habilidade herdada deve ser um dicionário.")
        context_hash = payload.get("context_hash")
        action_json = payload.get("action_json")
        if not isinstance(context_hash, str) or len(context_hash) != 64 or any(
            char not in "0123456789abcdef" for char in context_hash
        ):
            raise ValueError("Habilidade herdada exige context_hash sha256.")
        if not isinstance(action_json, str):
            raise ValueError("Habilidade herdada exige action_json.")
        try:
            action = json.loads(action_json)
        except ValueError as exc:
            raise ValueError("action_json inválida.") from exc
        if (
            not isinstance(action, list) or not action
            or any(not isinstance(value, (int, float)) or not math.isfinite(value)
                   for value in action)
        ):
            raise ValueError("action_json deve ser lista de números finitos.")
        if payload.get("status") != status:
            raise ValueError(f"Habilidade herdada deve ter status {status!r}.")
        contributors = payload.get("contributors_json", "[]")
        if isinstance(contributors, str):
            try:
                contributors = json.loads(contributors)
            except ValueError as exc:
                raise ValueError("contributors_json inválido.") from exc
        if not isinstance(contributors, list) or not all(
            isinstance(item, str) and item for item in contributors
        ):
            raise ValueError("contributors_json deve ser lista de ids.")
        return {
            "context_hash": context_hash,
            "action_json": action_json,
            "evidence_count": max(0, int(payload.get("evidence_count", 0))),
            "success_count": max(0, int(payload.get("success_count", 0))),
            "failure_count": max(0, int(payload.get("failure_count", 0))),
            "reward_sum": float(payload.get("reward_sum", 0.0)),
            "contributors_json": json.dumps(sorted(contributors)),
            "status": status,
        }

    def inherit_validated_skills(self, records: Iterable[dict[str, Any]]) -> int:
        """Recebe habilidades validadas do ancestral (Fase D).

        Vão para ``_inherited_skills`` (só memória, fora do banco):
        o sensor passa a sugeri-las como contexto, mas o herdeiro não
        as conta como competência própria (``validated_skill_count``) nem
        as registra como experiência pessoal — os contribuidores
        continuam sendo os ancestrais. Devolve quantas foram recebidas.
        """
        added = 0
        known = {
            (str(item.get("context_hash")), str(item.get("action_json")))
            for item in self._inherited_skills
        }
        for record in records:
            payload = self._validate_inherited_payload(record, status="validated")
            key = (payload["context_hash"], payload["action_json"])
            if key in known:
                continue
            known.add(key)
            self._inherited_skills.append(payload)
            added += 1
        return added

    def inherit_refuted_skills(self, records: Iterable[dict[str, Any]]) -> int:
        """Recebe habilidades refutadas do ancestral como evidência negativa (Fase D).

        São semeadas no banco com status ``refuted`` e os contribuidores
        do ancestral: o sensor nunca as sugere, e o herdeiro precisa
        superar o saldo herdado (sucessos > falhas) para validar a
        mesma (contexto, ação) — a estratégia refutada continua
        testável, mas não é esquecida. Uma falha isolada do herdeiro
        sobre a mesma chave acumula sobre a linha herdada (ela já
        existe); sem a semente, a falha isolada não criaria memória.
        Devolve quantas foram semeadas.
        """
        normalized = [
            self._validate_inherited_payload(record, status="refuted")
            for record in records
        ]
        if not normalized:
            return 0
        now = time.time()
        added = 0
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            for payload in normalized:
                key = hashlib.sha256(
                    f"{payload['context_hash']}:{payload['action_json']}".encode()
                ).hexdigest()
                cursor = db.execute("""
                    INSERT OR IGNORE INTO learned_skills(
                        skill_key, context_hash, action_json, evidence_count,
                        success_count, failure_count, reward_sum, status,
                        first_seen, last_seen, contributors_json
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """, (
                    key, payload["context_hash"], payload["action_json"],
                    payload["evidence_count"], payload["success_count"],
                    payload["failure_count"], payload["reward_sum"], "refuted",
                    now, now, payload["contributors_json"],
                ))
                added += cursor.rowcount
        return added

    def stats(self) -> dict[str, int]:
        with self._connection() as db:
            rows = db.execute("SELECT status, COUNT(*) n FROM learned_skills GROUP BY status").fetchall()
        result = {"validated": 0, "candidate": 0, "refuted": 0}
        result.update({str(row["status"]): int(row["n"]) for row in rows})
        return result
