"""Interpretação semântica de experiências coletivas com evidência e contexto.

Não transforma relatos em ordens. Normaliza entidades, relações, resultados e
proveniência; mantém tentativas parciais/falhas e permite consultas contextuais.
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class SemanticKnowledgeMemory:
    """Memória semântica append-only. Cada mensagem recebida é evidência rastreável."""

    def __init__(
        self, database_path: str | Path, *,
        table_name: str = "semantic_evidence",
        inherited_records: Iterable[Any] = (),
    ) -> None:
        if not table_name.replace("_", "").isalnum() or not table_name[0].isalpha():
            raise ValueError("table_name deve ser um identificador SQL simples.")
        self.table_name = table_name
        self._inherited_relations = []
        for record in inherited_records:
            kind = record.kind if hasattr(record, "kind") else record.get("kind")
            payload = record.payload if hasattr(record, "payload") else record.get("payload", {})
            if kind == "semantic-relation" and isinstance(payload, dict):
                self._inherited_relations.append(dict(payload))
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.executescript(f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id INTEGER NOT NULL UNIQUE,
                    sender_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    message_type TEXT NOT NULL,
                    subject TEXT,
                    relation TEXT NOT NULL,
                    object TEXT,
                    outcome TEXT,
                    context_json TEXT NOT NULL,
                    consequence_json TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_relation
                    ON {self.table_name}(subject, relation, object);
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_context
                    ON {self.table_name}(message_type, outcome);
            """)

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

    @staticmethod
    def _first(payload: dict[str, Any], *keys: str) -> Any:
        for key in keys:
            value = payload.get(key)
            if value is not None and value != "":
                return value
        return None

    def interpret(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Converte uma mensagem estruturada em uma relação semântica normalizada."""
        message_id = message.get("message_id")
        payload = message.get("payload")
        if isinstance(message_id, bool) or not isinstance(message_id, int):
            raise ValueError("Mensagem sem identificador válido.")
        if not isinstance(payload, dict):
            raise ValueError("Payload semântico deve ser um objeto.")

        message_type = str(message.get("message_type", ""))
        subject = self._first(payload, "tool", "item", "object", "subject", "action")
        target = self._first(payload, "target_kind", "target_type", "object_kind", "target_id")
        outcome = self._first(payload, "result", "outcome", "status")
        effect = self._first(payload, "effect", "consequence", "property", "lesson")
        result_text = None if outcome is None else str(outcome).lower()
        context = {
            key: payload[key] for key in (
                "target_id", "target_material", "material", "target_kind",
                "target_type", "object_kind", "area", "classification", "npc_id",
                "topic", "action", "tool", "item", "object", "subject",
            ) if key in payload
        }
        consequences = {
            key: payload[key] for key in (
                "effect", "consequence", "damage", "agent_died", "death",
                "partial", "attempts", "lesson",
            ) if key in payload
        }

        if message_type == "area-discovery":
            subject = "area"
            relation = "classified_as"
            target = str(self._first(payload, "classification") or "unknown")
        elif message_type == "object-property":
            subject = self._first(payload, "subject", "object", "item")
            relation = str(self._first(payload, "property", "relation") or "has_property")
            target = self._first(payload, "value", "object_value", "target_material")
        elif message_type == "interaction-result":
            relation = "used_on"
            material = self._first(payload, "target_material", "material")
            effect_text = str(effect or "").lower()
            # Só generaliza para material quando a evidência descreve destruição
            # bem-sucedida. Abrir uma fechadura não significa que a chave atua
            # sobre madeira como material.
            if (
                material is not None
                and result_text in {"success", "successful", "destroyed"}
                and any(token in effect_text for token in ("destroy", "smash", "break"))
            ):
                relation = "can_destroy"
                target = material
        elif message_type == "npc-dialogue":
            subject = self._first(payload, "npc_id", "subject") or "npc"
            relation = "communicated"
            target = self._first(payload, "topic", "response")
        elif message_type == "experience-note":
            relation = "experienced"
        elif message_type == "green-discovery":
            subject, relation = "area", "discovered"
            target = "green"
        else:
            return None

        if not isinstance(subject, (str, int, float)) or not str(subject).strip():
            subject = message_type
        if not isinstance(relation, str) or not relation.strip():
            relation = "experienced"
        subject, relation = str(subject), relation.strip()
        target_text = None if target is None else str(target)

        result_text = None if outcome is None else str(outcome).lower()
        normalized = {
            "subject": subject,
            "relation": relation,
            "object": target_text,
            "outcome": result_text,
            "effect": effect,
            "context": context,
            "consequences": consequences,
            "message_type": message_type,
        }
        row = {
            "message_id": message_id,
            "sender_id": str(message.get("sender_id", "unknown")),
            "generation": int(message.get("generation", 0)),
            "episode_id": str(message.get("episode_id", "unknown")),
            "tick": int(message.get("tick", 0)),
            "message_type": message_type,
            "subject": subject,
            "relation": relation,
            "object": target_text,
            "outcome": result_text,
            "context_json": _json(context),
            "consequence_json": _json(consequences),
            "confidence": 0.5 if result_text in {"partial", "unknown", "uncertain"} else 1.0,
            "created_at": time.time(),
        }
        with self._connection() as db:
            db.execute(f"""
                INSERT OR IGNORE INTO {self.table_name}(
                    message_id, sender_id, generation, episode_id, tick,
                    message_type, subject, relation, object, outcome,
                    context_json, consequence_json, confidence, created_at
                ) VALUES(
                    :message_id, :sender_id, :generation, :episode_id, :tick,
                    :message_type, :subject, :relation, :object, :outcome,
                    :context_json, :consequence_json, :confidence, :created_at
                )
            """, row)
            existing = db.execute(
                f"SELECT sender_id, generation, episode_id, tick, message_type, "
                f"subject, relation, object, outcome, context_json, "
                f"consequence_json, confidence FROM {self.table_name} "
                "WHERE message_id=?",
                (message_id,),
            ).fetchone()
            expected = (
                row["sender_id"], row["generation"], row["episode_id"],
                row["tick"], row["message_type"], row["subject"],
                row["relation"], row["object"], row["outcome"],
                row["context_json"], row["consequence_json"], row["confidence"],
            )
            actual = tuple(existing) if existing is not None else None
            if actual != expected:
                raise ValueError(
                    "message_id já registrado com outra origem ou conteúdo semântico: "
                    f"{message_id}"
                )
        return normalized

    def query_relation(
        self, *, subject: str, relation: str = "used_on",
        object: str | None = None, limit: int = 100,
    ) -> dict[str, Any]:
        """Consulta evidências com escopo exato; não generaliza para materiais diferentes."""
        query = f"SELECT * FROM {self.table_name} WHERE subject=? AND relation=?"
        params: list[Any] = [subject, relation]
        if object is not None:
            query += " AND object=?"
            params.append(object)
        query += " ORDER BY evidence_id ASC LIMIT ?"
        params.append(max(1, min(int(limit), 1000)))
        with self._connection() as db:
            rows = db.execute(query, params).fetchall()
        outcomes = [str(row["outcome"] or "").lower() for row in rows]
        successes = sum(value in {"success", "successful", "opened", "destroyed", "killed", "true"} for value in outcomes)
        failures = sum(value in {"failure", "failed", "no_effect", "false"} for value in outcomes)
        partial = sum(value in {"partial", "wounded", "partially_successful"} for value in outcomes)
        return {
            "subject": subject, "relation": relation, "object": object,
            "evidence_count": len(rows), "successes": successes,
            "failures": failures, "partial": partial,
            "confidence": successes / max(1, successes + failures + partial),
            "evidence": tuple({
                "message_id": row["message_id"], "sender_id": row["sender_id"],
                "generation": row["generation"], "episode_id": row["episode_id"],
                "tick": row["tick"], "outcome": row["outcome"],
                "context": json.loads(row["context_json"]),
                "consequences": json.loads(row["consequence_json"]),
            } for row in rows),
        }

    def hypothesize_tool_material(
        self, *, tool: str, material: str
    ) -> dict[str, Any]:
        """Forma hipótese contextual; evidência não vira regra universal."""
        evidence = self.query_relation(
            subject=tool, relation="can_destroy", object=material
        )
        count = evidence["evidence_count"]
        return {
            "hypothesis": f"{tool} pode destruir {material}",
            "scope": {"tool": tool, "material": material},
            "supported": evidence["successes"] > 0,
            "confidence": evidence["confidence"],
            "successes": evidence["successes"],
            "failures": evidence["failures"],
            "partial": evidence["partial"],
            "evidence_count": count,
            "provenance": evidence["evidence"],
        }

    def features(self) -> tuple[float, float, float, float]:
        """Resumo numérico limitado para a rede; não contém posição, rota ou alvo."""
        with self._connection() as db:
            row = db.execute(f"""
                SELECT COUNT(*) AS total,
                    SUM(CASE WHEN lower(COALESCE(outcome,'')) IN
                        ('success','successful','opened','destroyed','killed','true') THEN 1 ELSE 0 END) AS successes,
                    SUM(CASE WHEN lower(COALESCE(outcome,'')) IN
                        ('failure','failed','no_effect','false') THEN 1 ELSE 0 END) AS failures,
                    AVG(confidence) AS confidence
                FROM {self.table_name}
            """).fetchone()
        total = int(row["total"] or 0)
        successes, failures = int(row["successes"] or 0), int(row["failures"] or 0)
        confidence_sum = float(row["confidence"] or 0.0) * total
        for item in self._inherited_relations:
            total += int(item.get("evidence_count", 1))
            successes += int(item.get("success_count", 0))
            failures += int(item.get("failure_count", 0))
            confidence_sum += float(item.get("confidence_sum", item.get("confidence", 0.0)))
        return (
            min(1.0, total / 20.0),
            successes / max(1, successes + failures),
            failures / max(1, successes + failures),
            confidence_sum / max(1, total),
        )

    def stats(self) -> dict[str, int]:
        with self._connection() as db:
            row = db.execute(f"SELECT COUNT(*) AS total FROM {self.table_name}").fetchone()
        return {"evidence": int(row["total"] or 0)}
