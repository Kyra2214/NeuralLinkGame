"""Armazenamento append-only da memória episódica individual."""

import json
import sqlite3
from contextlib import contextmanager
import time
from pathlib import Path
from typing import Any

from neural_link_game.engine.recording import (
    redact_snapshot_position,
    redacted_episode_document,
)


def _redacted_record_json(raw: Any) -> Any:
    """Visão legível de um ``record_json`` armazenado (módulo 25, F1).

    A mesma redação da leitura canónica (:func:`recording.load_episode_record`),
    sem segunda redação: o ``search()``/``export_json()`` devolviam o
    ``record_json`` v1 cru — bypass do módulo 16. O documento em disco (ou
    no SQLite) nunca é reescrito; só a visão devolvida é redigida. Um
    ``record_json`` que não é JSON válido ou não é objeto volta como está
    (não há o que redigir sem.parse-lo; a validação de armazenamento, quando
    existe, continua a ser feita sobre os bytes crus).
    """
    if not isinstance(raw, str):
        return raw
    try:
        document = json.loads(raw)
    except (json.JSONDecodeError, TypeError, UnicodeDecodeError):
        return raw
    if not isinstance(document, dict):
        return raw
    view = redacted_episode_document(document)
    if view == document:
        # Nada a redigir (nem marca de legado): o round-trip preserva os
        # bytes exatamente como armazenados.
        return raw
    return _encode(view)


def _redacted_final_state(state: Any, outcome: Any) -> Any:
    """Redige ``transform.position`` do estado final de uma linha episódica.

    A mesma regra da leitura canónica: o episódio venceu (``outcome ==
    "success"``) ou o resultado é desconhecido (ausente/vazio — falha
    fechada para legados). Outras formas de estado passam intactas.
    """
    if not isinstance(state, dict):
        return state
    if outcome == "success" or outcome is None or (
        isinstance(outcome, str) and not outcome.strip()
    ):
        return redact_snapshot_position(state)
    return state


def _redacted_experience(experience: Any, outcome: Any) -> Any:
    """Redige as observações da experiência de um episódio vencido (módulo 35, N2).

    A redação do módulo 25 cobriu a trajetória (último ponto removido) e a
    posição final — mas não a ``experience``: cada ``ExperienceStep`` guarda
    a observação (local, sem B em claro) e a ação. Como o mundo é
    determinístico, a sequência observação → ação do episódio vencido É a
    rota até B: o ``EpisodicReplayPolicy`` (distância exata 0,0) re-executa
    a ação gravada sempre que a observação do herdeiro é igual — e ela é,
    porque o herdeiro parte do mesmo início e segue as mesmas ações. A
    sonda do módulo 35 mediu 3/3 vitórias do herdeiro (cérebro fresco
    aleatório) com 2981/2981 decisões replayadas, contra 0/3 do controlo
    sem replay.

    Por isso a leitura devolve, para episódios vencidos (ou de resultado
    desconhecido — a mesma falha fechada de :func:`_redacted_final_state`),
    os passos sem ``observation``/``next_observation`` (marcador
    ``{"redacted": True}``) e a marca ``observations_redacted``: sem a
    observação o replay por igualdade exata não casa nenhum passo — a
    herança fica sem a trajetória vencedora — e o resto do passo (tick,
    ação, recompensa, contexto) continua legível para auditoria. Os bytes
    armazenados nunca mudam (o arquivo de auditoria e o replay do operador
    em ``lab/replay.py`` continuam com as ações); só a visão devolvida é
    redigida, como no módulo 25. Formas de experiência sem ``"steps"``
    (legados opacos) passam intactas, e a releitura de uma visão já
    redigida é idempotente.
    """
    if not isinstance(experience, dict):
        return experience
    steps = experience.get("steps")
    if not isinstance(steps, list):
        return experience
    if not (
        outcome == "success"
        or outcome is None
        or (isinstance(outcome, str) and not outcome.strip())
    ):
        return experience
    redacted_any = False
    new_steps: list[Any] = []
    for step in steps:
        if not isinstance(step, dict):
            new_steps.append(step)
            continue
        new_step = dict(step)
        for key in ("observation", "next_observation"):
            if key in new_step and new_step[key] != {"redacted": True}:
                new_step[key] = {"redacted": True}
                redacted_any = True
        new_steps.append(new_step)
    if not redacted_any:
        return experience
    view = dict(experience)
    view["steps"] = new_steps
    view["observations_redacted"] = True
    return view


_SCHEMA_VERSION = 3  # Módulo 28 (G-1): + coluna interface_signature
# Versões do formato de exportação aceites no import: 1 = legado, 2 = com
# experiment_id, 3 = com interface_signature (módulo 28). A versão do
# formato de exportação acompanha a do banco, mas a aceitação é explícita
# — um export v2 (sem assinatura) continua importável; os episódios
# importados ficam com interface_signature NULL (legado sem carimbo).
_EXPORT_SCHEMA_VERSIONS = frozenset({1, 2, 3})
# Versões de envelope episode_record aceitas na importação/exportação:
# 1 é o formato legado (eventos completos, sem redação); 2 (módulo 16)
# grava os eventos pela visão redigida. Ambas continuam válidas — a
# importação preserva os bytes (append-only, sem reescrever história) e
# a leitura redige os eventos legados (ver recording.load_episode_record).
_EPISODE_RECORD_SCHEMA_VERSIONS = {1, 2}


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Constante JSON não padronizada: {value}.")


def _validate_record_json(record_json: Any, row: dict[str, Any]) -> None:
    """Validate recognized episode envelopes while preserving opaque legacy objects."""
    if not isinstance(record_json, str):
        raise ValueError("record_json deve ser texto JSON.")
    try:
        document = json.loads(record_json, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, TypeError, UnicodeDecodeError) as exc:
        raise ValueError(f"record_json contém JSON inválido: {exc}") from exc
    if not isinstance(document, dict):
        raise ValueError("record_json deve conter um objeto JSON.")
    if "kind" not in document:
        # Pre-envelope/standalone records remain opaque, but must be valid JSON objects.
        return
    if document.get("kind") != "episode_record":
        raise ValueError("record_json possui tipo incompatível com episode_record.")
    version = document.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ValueError("schema_version do record_json ausente ou inválido.")
    if version not in _EPISODE_RECORD_SCHEMA_VERSIONS:
        raise ValueError(f"Versão {version} do record_json não suportada.")
    payload = document.get("payload")
    if not isinstance(payload, dict):
        raise ValueError("payload do record_json ausente ou inválido.")

    metadata = payload.get("metadata")
    if metadata is not None and not isinstance(metadata, dict):
        raise ValueError("metadata do record_json deve ser um objeto.")
    for key in ("events", "observations", "actions", "network_traces", "trajectory"):
        values = payload.get(key)
        if values is not None and (
            not isinstance(values, list)
            or any(not isinstance(value, dict) for value in values)
        ):
            raise ValueError(f"{key} do record_json deve ser uma lista de objetos.")
    individual_state = payload.get("individual_state")
    if individual_state is not None and not isinstance(individual_state, dict):
        raise ValueError("individual_state do record_json deve ser um objeto.")

    if metadata is None:
        return
    expected = {
        "episode_id": row.get("episode_id"),
        "individual_id": row.get("individual_id"),
        "phase_id": row.get("phase_id"),
        "phase_version": row.get("phase_revision"),
    }
    for key, outer_value in expected.items():
        if key not in metadata or metadata[key] is None:
            continue  # Older episode envelopes may omit these identity fields.
        value = metadata[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key} do record_json deve ser texto não vazio.")
        if str(outer_value) != value:
            raise ValueError(f"Identidade {key} do record_json diverge da linha episódica.")


def _encode(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


class EpisodeMemoryRepository:
    """Preserva episódios completos e transições sem depender da vida do indivíduo."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        experiment_id: str | None = None,
        allow_legacy: bool = False,
    ) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        if experiment_id is not None and (not isinstance(experiment_id, str) or not experiment_id.strip()):
            raise ValueError("experiment_id deve ser texto não vazio ou None.")
        self.experiment_id = experiment_id
        self.allow_legacy = allow_legacy
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30.0,
            isolation_level="IMMEDIATE",
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    @contextmanager
    def _connection(self):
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
                CREATE TABLE IF NOT EXISTS experience_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS individual_episodes (
                    episode_id TEXT PRIMARY KEY,
                    experiment_id TEXT,
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    phase_id TEXT NOT NULL,
                    phase_revision TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    interface_signature TEXT,
                    score INTEGER NOT NULL,
                    final_tick INTEGER NOT NULL,
                    metrics_json TEXT NOT NULL,
                    experience_json TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    initial_state_json TEXT NOT NULL,
                    final_state_json TEXT NOT NULL,
                    recorded_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_individual_episodes_owner
                    ON individual_episodes(individual_id, generation, recorded_at);
                """
            )
            row = connection.execute(
                "SELECT value FROM experience_metadata WHERE key = 'schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO experience_metadata(key, value) VALUES('schema_version', ?)",
                    (str(_SCHEMA_VERSION),),
                )
            elif int(row["value"]) in (1, 2):
                # Migração v1/v2 → v3 (módulo 28, G-1): a v1 também não
                # tinha experiment_id; nenhuma versão anterior tinha
                # interface_signature. Linhas antigas ficam com NULL —
                # episódios legados sem carimbo, que o portão do módulo
                # 07 nunca reutiliza para um episódio com assinatura.
                columns = {
                    item[1] for item in connection.execute(
                        "PRAGMA table_info(individual_episodes)"
                    ).fetchall()
                }
                if "experiment_id" not in columns:
                    connection.execute(
                        "ALTER TABLE individual_episodes ADD COLUMN experiment_id TEXT"
                    )
                if "interface_signature" not in columns:
                    connection.execute(
                        "ALTER TABLE individual_episodes ADD COLUMN interface_signature TEXT"
                    )
                connection.execute(
                    "UPDATE experience_metadata SET value = ? WHERE key = 'schema_version'",
                    (str(_SCHEMA_VERSION),),
                )
            elif int(row["value"]) != _SCHEMA_VERSION:
                raise ValueError("Versão do banco de experiências não suportada.")

    def save_episode(
        self,
        *,
        episode_id: str,
        individual_id: str,
        generation: int,
        phase_id: str,
        phase_revision: str | int,
        result: Any,
    ) -> None:
        if any(
            not isinstance(value, str) or not value.strip()
            for value in (episode_id, individual_id, phase_id)
        ):
            raise ValueError("IDs do episódio, indivíduo e fase são obrigatórios.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if result.status == "running":
            raise ValueError("Não é possível persistir um episódio ainda em execução.")
        # Módulo 28 (G-1): a assinatura da interface vive na coluna — é
        # ela que search() devolve no nível superior, onde
        # EpisodicReplayPolicy.select_action a lê. Resultados antigos sem
        # o campo gravam NULL (legado sem carimbo).
        interface_signature = getattr(result, "interface_signature", None)
        if interface_signature is not None and (
            not isinstance(interface_signature, str) or not interface_signature.strip()
        ):
            raise ValueError("interface_signature deve ser texto não vazio ou None.")
        now = time.time()
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO individual_episodes(
                    episode_id, experiment_id, individual_id, generation, phase_id, phase_revision,
                    outcome, interface_signature, score, final_tick, metrics_json, experience_json,
                    record_json, initial_state_json, final_state_json, recorded_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    episode_id,
                    self.experiment_id,
                    individual_id,
                    generation,
                    phase_id,
                    str(phase_revision),
                    result.status,
                    interface_signature,
                    int(result.score),
                    int(result.final_tick),
                    _encode(result.metrics),
                    _encode(result.experience),
                    result.record_json,
                    _encode(result.initial_state),
                    _encode(result.final_state),
                    now,
                ),
            )

    def apply_discovery_reward(
        self,
        *,
        episode_id: str,
        record_id: str,
        delta: int,
        tick: int,
    ) -> bool:
        """Aplica ajuste tardio idempotente ao score episódico persistido."""
        if not episode_id or not record_id:
            raise ValueError("episode_id e record_id são obrigatórios.")
        if isinstance(delta, bool) or not isinstance(delta, int) or delta <= 0:
            raise ValueError("delta deve ser inteiro positivo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT experiment_id, score, record_json FROM individual_episodes WHERE episode_id = ?",
                (episode_id,),
            ).fetchone()
            if row is None:
                return False
            self._validate_loaded_experiment(row["experiment_id"])
            document = json.loads(row["record_json"])
            if not isinstance(document, dict):
                raise ValueError("Registro episódico serializado inválido.")
            adjustments = document.setdefault("score_adjustments", [])
            if not isinstance(adjustments, list):
                raise ValueError("score_adjustments deve ser uma lista.")
            if any(
                isinstance(item, dict) and item.get("record_id") == record_id
                for item in adjustments
            ):
                return True
            adjustment = {
                "record_id": record_id,
                "delta": delta,
                "tick": tick,
                "reason": "late_discovery_validation",
            }
            adjustments.append(adjustment)
            connection.execute(
                """
                UPDATE individual_episodes
                SET score = ?, record_json = ?
                WHERE episode_id = ?
                """,
                (int(row["score"]) + delta, _encode(document), episode_id),
            )
            return True

    def search(
        self,
        *,
        individual_id: str | None = None,
        generation: int | None = None,
        phase_id: str | None = None,
        limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit deve ser inteiro entre 1 e 10000.")
        clauses: list[str] = []
        parameters: list[Any] = []
        for column, value in (
            ("individual_id", individual_id),
            ("generation", generation),
            ("phase_id", phase_id),
        ):
            if value is not None:
                clauses.append(f"{column} = ?")
                parameters.append(value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM individual_episodes{where}
                ORDER BY recorded_at DESC, episode_id DESC LIMIT ?
                """,
                (*parameters, limit),
            ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            self._validate_loaded_experiment(item.get("experiment_id"))
            for column in (
                "metrics_json", "experience_json", "initial_state_json", "final_state_json"
            ):
                raw = item.pop(column)
                item[column.removesuffix("_json")] = json.loads(raw)
            # Módulo 25 (F1): a leitura devolve a visão redigida — o
            # record_json cru (v1) e a posição final do estado final não
            # viajam para o leitor. O documento armazenado não muda.
            item["record_json"] = _redacted_record_json(item.get("record_json"))
            item["final_state"] = _redacted_final_state(
                item.get("final_state"), item.get("outcome")
            )
            # Módulo 35 (N2): a experiência de um episódio vencido é a
            # rota até B (observação → ação) — as observações não viajam.
            item["experience"] = _redacted_experience(
                item.get("experience"), item.get("outcome")
            )
            results.append(item)
        return tuple(results)

    def _validate_loaded_experiment(self, value: Any) -> None:
        # Módulo 27 (F5): um repositório sem experiment_id NÃO pode ler
        # linhas de um experimento — sem escopo próprio, ele não consegue
        # verificar o namespace, e ler seria herdar conhecimento de outro
        # experimento sem protesto. Só linhas sem experiment_id (legadas)
        # passam; quem precisa ler dados de um experimento constrói o
        # repositório COM esse experiment_id (explícito).
        if self.experiment_id is None:
            if value is not None:
                raise ValueError(
                    "Registro episódico pertence a um experimento e não "
                    "pode ser lido por um repositório sem experiment_id; "
                    "construa o repositório com o experiment_id do registro."
                )
            return
        if value is None:
            if self.allow_legacy:
                return
            raise ValueError(
                "Registro episódico legado sem experiment_id; use allow_legacy=True."
            )
        if value != self.experiment_id:
            raise ValueError("Registro episódico pertence a outro experiment_id.")

    def export_json(self, *, individual_id: str | None = None) -> str:
        with self._connection() as connection:
            if individual_id is None:
                rows = connection.execute(
                    "SELECT * FROM individual_episodes ORDER BY recorded_at, episode_id"
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT * FROM individual_episodes
                    WHERE individual_id = ? ORDER BY recorded_at, episode_id
                    """,
                    (individual_id,),
                ).fetchall()
        records: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            self._validate_loaded_experiment(item.get("experiment_id"))
            _validate_record_json(item.get("record_json"), item)
            for column in (
                "metrics_json", "experience_json", "initial_state_json", "final_state_json"
            ):
                raw = item.pop(column)
                item[column.removesuffix("_json")] = json.loads(raw)
            # Módulo 25 (F1): como em search() — a exportação devolve a
            # visão redigida, nunca os bytes v1 crus.
            item["record_json"] = _redacted_record_json(item.get("record_json"))
            item["final_state"] = _redacted_final_state(
                item.get("final_state"), item.get("outcome")
            )
            # Módulo 35 (N2): como em search() — a experiência do episódio
            # vencido viaja sem as observações (sem elas não há replay da
            # trajetória vencedora).
            item["experience"] = _redacted_experience(
                item.get("experience"), item.get("outcome")
            )
            records.append(item)
        return _encode(
            {
                "kind": "individual_episodic_memory",
                "schema_version": _SCHEMA_VERSION,
                "episodes": records,
            }
        )

    def import_json(self, document_json: str) -> int:
        try:
            document = json.loads(document_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Exportação de experiências inválida: {exc}") from exc
        if (
            not isinstance(document, dict)
            or document.get("kind") != "individual_episodic_memory"
            or document.get("schema_version") not in _EXPORT_SCHEMA_VERSIONS
            or not isinstance(document.get("episodes"), list)
        ):
            raise ValueError("Formato de exportação episódica incompatível.")
        imported = 0
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            for item in document["episodes"]:
                required = {
                    "episode_id", "individual_id", "generation", "phase_id",
                    "phase_revision", "outcome", "score", "final_tick", "metrics",
                    "experience", "record_json", "initial_state", "final_state", "recorded_at",
                }
                if not required.issubset(item):
                    raise ValueError("Registro episódico exportado incompleto.")
                _validate_record_json(item["record_json"], item)
                imported_experiment_id = item.get("experiment_id")
                if imported_experiment_id is None and self.experiment_id is not None and not self.allow_legacy:
                    raise ValueError(
                        "Registro episódico legado sem experiment_id; use allow_legacy=True."
                    )
                if (
                    imported_experiment_id is not None
                    and self.experiment_id is not None
                    and imported_experiment_id != self.experiment_id
                ):
                    raise ValueError("Registro episódico pertence a outro experiment_id.")
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO individual_episodes(
                        episode_id, experiment_id, individual_id, generation, phase_id, phase_revision,
                        outcome, interface_signature, score, final_tick, metrics_json, experience_json,
                        record_json, initial_state_json, final_state_json, recorded_at
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["episode_id"], imported_experiment_id, item["individual_id"], int(item["generation"]),
                        item["phase_id"], str(item["phase_revision"]), item["outcome"],
                        # Módulo 28 (G-1): o carimbo viaja no import; um
                        # export v2 (sem a chave) importa como NULL
                        # (legado sem carimbo).
                        item.get("interface_signature"),
                        int(item["score"]), int(item["final_tick"]), _encode(item["metrics"]),
                        _encode(item["experience"]), item["record_json"],
                        _encode(item["initial_state"]), _encode(item["final_state"]),
                        float(item["recorded_at"]),
                    ),
                )
                imported += cursor.rowcount
        return imported
