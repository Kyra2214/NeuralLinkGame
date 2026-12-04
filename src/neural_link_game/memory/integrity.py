"""Auditoria lógica somente leitura do banco de memória coletiva."""
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class KnowledgeIntegrityIssue:
    code: str
    record_id: str | None
    message: str


@dataclass(frozen=True, slots=True)
class KnowledgeIntegrityReport:
    discoveries_checked: int
    evidence_checked: int
    issues: tuple[KnowledgeIntegrityIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not self.issues


class CollectiveMemoryIntegrityAuditor:
    """Verifica hashes e referências do banco sem inicializar nem migrar o SQLite."""

    def __init__(self, database_path: str | Path) -> None:
        self.path = Path(database_path).expanduser().resolve()

    @staticmethod
    def _canonical(value: Any) -> str:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )

    @classmethod
    def _digest(cls, value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def audit(self) -> KnowledgeIntegrityReport:
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        connection = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        issues: list[KnowledgeIntegrityIssue] = []
        discoveries_checked = 0
        evidence_checked = 0
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                issues.append(KnowledgeIntegrityIssue(
                    "sqlite.integrity", None,
                    str(integrity[0] if integrity else "sem resultado"),
                ))
            for row in connection.execute("PRAGMA foreign_key_check").fetchall():
                issues.append(KnowledgeIntegrityIssue(
                    "sqlite.foreign_key", None, self._canonical(tuple(row))
                ))
            tables = {
                row["name"] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            required = {
                "memory_metadata", "discoveries", "discovery_evidence",
                "validation_history", "discovery_reward_claims",
            }
            missing = required - tables
            if missing:
                issues.append(KnowledgeIntegrityIssue(
                    "schema.missing_tables", None, ", ".join(sorted(missing))
                ))
                return KnowledgeIntegrityReport(0, 0, tuple(issues))
            version = connection.execute(
                "SELECT value FROM memory_metadata WHERE key='schema_version'"
            ).fetchone()
            if version is None or str(version["value"]) != "3":
                issues.append(KnowledgeIntegrityIssue(
                    "schema.version", None,
                    f"Esperado schema 3, encontrado {version['value'] if version else 'ausente'}.",
                ))
            for row in connection.execute("SELECT * FROM discoveries"):
                discoveries_checked += 1
                context = {
                    "phase_id": row["phase_id"],
                    "phase_revision": row["phase_revision"],
                    "context_id": row["context_id"],
                }
                expected_context = self._digest(self._canonical(context))
                if row["context_key"] != expected_context:
                    issues.append(KnowledgeIntegrityIssue(
                        "discovery.context_hash", row["record_id"],
                        "context_key não corresponde aos campos de contexto.",
                    ))
                if row["record_id"] != self._digest(f"{row['context_key']}:{row['discovery_id']}"):
                    issues.append(KnowledgeIntegrityIssue(
                        "discovery.record_hash", row["record_id"],
                        "record_id não corresponde ao contexto e discovery_id.",
                    ))
                try:
                    payload = json.loads(row["payload_json"])
                    if not isinstance(payload, dict) or not {"state", "action", "consequence", "metadata"}.issubset(payload):
                        raise ValueError("payload incompleto.")
                    if row["status"] not in {"candidate", "validated", "refuted", "disputed"}:
                        raise ValueError("status desconhecido.")
                except (json.JSONDecodeError, ValueError) as exc:
                    issues.append(KnowledgeIntegrityIssue(
                        "discovery.payload", row["record_id"], str(exc)
                    ))
            for row in connection.execute("SELECT * FROM discovery_evidence"):
                evidence_checked += 1
                try:
                    state = None if row["state_json"] is None else json.loads(row["state_json"])
                    action = None if row["action_json"] is None else json.loads(row["action_json"])
                    consequence = None if row["consequence_json"] is None else json.loads(row["consequence_json"])
                    metadata = json.loads(row["metadata_json"])
                    evidence = {
                        "record_id": row["record_id"],
                        "individual_id": row["individual_id"],
                        "generation": row["generation"],
                        "episode_id": row["episode_id"],
                        "tick": row["tick"],
                        "state": state,
                        "action": action,
                        "consequence": consequence,
                        "metadata": metadata,
                    }
                    if self._digest(self._canonical(evidence)) != row["evidence_id"]:
                        raise ValueError("evidence_id SHA-256 divergente.")
                except (json.JSONDecodeError, ValueError, TypeError) as exc:
                    issues.append(KnowledgeIntegrityIssue(
                        "evidence.integrity", row["record_id"], str(exc)
                    ))
            for row in connection.execute("SELECT * FROM discovery_reward_claims"):
                if row["amount"] <= 0 or row["tick"] < 0 or row["applied"] not in (0, 1):
                    issues.append(KnowledgeIntegrityIssue(
                        "reward.invalid", row["record_id"],
                        "Recompensa contém amount/tick/applied inválido.",
                    ))
        finally:
            connection.close()
        return KnowledgeIntegrityReport(discoveries_checked, evidence_checked, tuple(issues))
