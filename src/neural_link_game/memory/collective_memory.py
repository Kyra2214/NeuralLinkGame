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
    quem a encontrou.
    """
    identity_context = (
        "spatial-global"
        if discovery_id.startswith(("spatial-cell:", "final-point-found:"))
        else context_id
    )
    context_key = _digest(_json({
        "phase_id": phase_id,
        "phase_revision": str(phase_revision),
        "context_id": identity_context,
    }))
    return context_key, _digest(f"{context_key}:{discovery_id}")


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
        """
        if not isinstance(allow_unscoped, bool):
            raise TypeError("allow_unscoped deve ser booleano.")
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
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        # A instância é compartilhada pelos workers da população; serializar a
        # transação completa evita BEGIN IMMEDIATE concorrente no mesmo SQLite.
        self._lock = threading.RLock()
        # Fase E: cache em memória do ponto final validado, por
        # (fase, revisão) — guarda (record_id, célula); a cada leitura o
        # status do registro é re-verificado (uma disputa posterior
        # invalida o cache), então o cache nunca serve uma célula cuja
        # validação foi retirada.
        self._validated_final_point_cache: dict[tuple[str, str], tuple[str, tuple[int, int]]] = {}
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30.0,
            isolation_level="IMMEDIATE",
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    @contextmanager
    def _connection(self):
        with self._lock:
            connection = self._connect()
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
                    connection.execute(
                        "UPDATE memory_metadata SET value = '3' WHERE key = 'schema_version'"
                    )
                if version != _SCHEMA_VERSION:
                    raise ValueError("Versão do banco de memória não suportada.")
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
    ) -> bool:
        """Registra evidência; a promoção exige duas fontes individuais distintas.

        validated=True indica que esta observação está elegível para confirmação.
        Repetições do mesmo indivíduo não contam como uma segunda fonte.

        spatial_cell (Fase E): célula semântica de B, só para registros
        ``final-point-found``. Viaja FORA do payload — nunca em
        ``state``/``action``/``consequence``/``metadata`` — e vive numa
        coluna dedicada, lida só por :meth:`validated_final_point`. O
        payload da descoberta (o que ``search()``/``export_json()``/
        ``query_for_agent`` devolvem) continua sem coordenadas, como a
        Fase B exigiu; a primeira célula relatada vence e as seguintes
        só preenchem quando ainda não há nenhuma.
        """
        if spatial_cell is not None and (
            not isinstance(spatial_cell, tuple)
            or len(spatial_cell) != 2
            or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in spatial_cell
            )
        ):
            raise ValueError("spatial_cell deve ser (x, y) com inteiros não negativos.")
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
        metadata_json = _json(details)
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
            "metadata": details,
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

        spatial_cell_json = (
            None if spatial_cell is None else _json({"x": spatial_cell[0], "y": spatial_cell[1]})
        )
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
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
                        spatial_cell_json = COALESCE(spatial_cell_json, ?)
                    WHERE record_id = ?
                    """,
                    (now, spatial_cell_json, record_id),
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
        lida aqui, depois da validação. O cache em memória guarda
        (record_id, célula); a cada chamada o status do registro é
        re-verificado, então uma disputa posterior invalida o retorno.
        """
        _require_evaluator_authorization(authorization, "validated_final_point")
        if not isinstance(phase_id, str) or not phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        phase_version = str(phase_revision)
        cache_key = (phase_id, phase_version)
        discovery_id = f"final-point-found:{phase_id}:{phase_version}"
        _context_key, record_id = _record_identity(
            discovery_id,
            phase_id=phase_id,
            phase_revision=phase_version,
            context_id="spatial-global",
        )
        cached = self._validated_final_point_cache.get(cache_key)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT status, spatial_cell_json FROM discoveries WHERE record_id=?",
                (record_id,),
            ).fetchone()
            if row is None or row["status"] != "validated":
                self._validated_final_point_cache.pop(cache_key, None)
                return None
            if cached is not None and cached[0] == record_id:
                return cached[1]
            raw_cell = row["spatial_cell_json"]
        if not isinstance(raw_cell, str):
            return None
        try:
            cell = json.loads(raw_cell)
        except (ValueError, TypeError):
            return None
        if (
            not isinstance(cell, dict)
            or not isinstance(cell.get("x"), int)
            or not isinstance(cell.get("y"), int)
            or isinstance(cell.get("x"), bool)
            or isinstance(cell.get("y"), bool)
        ):
            return None
        point = (int(cell["x"]), int(cell["y"]))
        self._validated_final_point_cache[cache_key] = (record_id, point)
        return point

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

    def mark_reward_applied(self, record_id: str) -> bool:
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
            return cursor.rowcount == 1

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
        """Fingerprint estável do conteúdo atual da memória coletiva.

        Só o hash (20 hex) viaja — nenhum conteúdo — por isso a propriedade
        continua aberta: o coordenador a grava como metadado do episódio e
        o laboratório a lê sem capability. O acervo bruto por trás do hash
        continua fechado por :meth:`export_json` (módulo 33).
        """
        return hashlib.sha256(self._export_json_raw().encode("utf-8")).hexdigest()[:20]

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
        with self._connection() as connection:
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
                for evidence in item.get("evidence", []):
                    connection.execute(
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
                    )
                for validation in item.get("validation_history", []):
                    connection.execute(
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
                    )
                reward = item.get("reward_claim")
                if reward is not None:
                    if (
                        reward.get("record_id") != item["record_id"]
                        or int(reward.get("amount", 0)) <= 0
                        or int(reward.get("tick", -1)) < 0
                    ):
                        raise ValueError("Reivindicação de recompensa inválida na exportação.")
                    connection.execute(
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
                    )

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
                    connection.execute(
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
                    )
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
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO discovery_reward_claims(
                                record_id, individual_id, episode_id, tick, amount, created_at
                            ) VALUES(?, ?, ?, ?, 2, ?)
                            """,
                            (
                                item["record_id"], first["individual_id"],
                                first["episode_id"], int(first["tick"]), time.time(),
                            ),
                        )
                else:
                    connection.execute(
                        """
                        UPDATE discoveries SET
                            last_seen_at=MAX(last_seen_at, ?),
                            observation_count=MAX(observation_count, ?)
                        WHERE record_id=?
                        """,
                        (
                            float(item["last_seen_at"]), len(evidence_items),
                            item["record_id"],
                        ),
                    )
        return imported
