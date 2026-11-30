"""Memória espacial coletiva do mundo, independente da vida de cada indivíduo.

Cada observação é append-only e preserva origem, geração, episódio e instante.
A visão atual de uma célula é derivada do histórico, nunca substitui o histórico.
"""

import json
import math
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any


_SCHEMA_VERSION = 2


def _encode(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )


class WorldKnowledgeMemory:
    """Armazena fatos observados sobre células e mantém histórico de contradições."""

    def __init__(
        self, database_path: str | Path, *,
        chat_database_path: str | Path | None = None,
    ) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        self.chat_database_path = (
            Path(chat_database_path).expanduser().resolve()
            if chat_database_path is not None else self.database_path
        )
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.chat_database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        if self.chat_database_path != self.database_path:
            self._initialize_chat_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path, timeout=30.0, isolation_level="IMMEDIATE"
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute("PRAGMA foreign_keys = ON")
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

    def _chat_connection(self):
        connection = sqlite3.connect(
            self.chat_database_path, timeout=30.0, isolation_level="IMMEDIATE"
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_chat_database(self) -> None:
        with self._chat_connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS world_knowledge_metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS collective_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    map_id TEXT NOT NULL, sender_id TEXT NOT NULL,
                    generation INTEGER NOT NULL, episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL, message_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL, recipient_id TEXT,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_collective_messages_timeline
                    ON collective_messages(map_id, message_id);
                CREATE INDEX IF NOT EXISTS idx_collective_messages_recipient
                    ON collective_messages(map_id, recipient_id, message_id);
            """)

    def latest_message_id(self, *, map_id: str) -> int:
        """Retorna o cursor atual para que recém-nascidos não recebam mensagens antigas."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        with self._chat_connection() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(message_id), 0) FROM collective_messages WHERE map_id=?",
                (map_id,),
            ).fetchone()
        return int(row[0])

    def read_all_messages(
        self, *, map_id: str, after_message_id: int = 0, limit: int = 100_000
    ) -> tuple[dict[str, Any], ...]:
        """Lê todas as mensagens do mapa (inclusive dirigidas), para arquivamento antes da limpeza."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        with self._chat_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM collective_messages WHERE map_id=? AND message_id>? "
                "ORDER BY message_id ASC LIMIT ?",
                (map_id, int(after_message_id), int(limit)),
            ).fetchall()
        return tuple({
            "message_id": row["message_id"], "map_id": row["map_id"],
            "sender_id": row["sender_id"], "generation": row["generation"],
            "episode_id": row["episode_id"], "tick": row["tick"],
            "message_type": row["message_type"], "payload": json.loads(row["payload_json"]),
            "recipient_id": row["recipient_id"], "created_at": row["created_at"],
        } for row in rows)

    def clear_messages(self, *, map_id: str) -> int:
        """Descarta mensagens do ciclo já processado; IDs nunca são reiniciados."""
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        with self._chat_connection() as connection:
            cursor = connection.execute(
                "DELETE FROM collective_messages WHERE map_id=?", (map_id,)
            )
            return int(cursor.rowcount)

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS world_knowledge_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cell_observations (
                    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    observation_group_id TEXT NOT NULL,
                    map_id TEXT NOT NULL,
                    layer_id TEXT NOT NULL,
                    cell_x INTEGER NOT NULL,
                    cell_y INTEGER NOT NULL,
                    attribute_key TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    individual_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    confidence REAL NOT NULL,
                    experience_delta INTEGER,
                    entry_direction TEXT,
                    experience_note TEXT,
                    observed_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_cell_observations_lookup
                    ON cell_observations(
                        map_id, layer_id, cell_x, cell_y, attribute_key,
                        observation_id
                    );
                CREATE INDEX IF NOT EXISTS idx_cell_observations_author
                    ON cell_observations(individual_id, generation, episode_id);
                CREATE TABLE IF NOT EXISTS collective_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    map_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    episode_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    message_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recipient_id TEXT,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_collective_messages_timeline
                    ON collective_messages(map_id, message_id);
                CREATE INDEX IF NOT EXISTS idx_collective_messages_recipient
                    ON collective_messages(map_id, recipient_id, message_id);
                """
            )
            row = connection.execute(
                "SELECT value FROM world_knowledge_metadata WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO world_knowledge_metadata(key,value) VALUES('schema_version',?)",
                    (str(_SCHEMA_VERSION),),
                )
            else:
                current_version = int(row["value"])
                if current_version == 1:
                    columns = {
                        item["name"] for item in connection.execute(
                            "PRAGMA table_info(cell_observations)"
                        ).fetchall()
                    }
                    if "experience_delta" not in columns:
                        connection.execute(
                            "ALTER TABLE cell_observations ADD COLUMN experience_delta INTEGER"
                        )
                    if "entry_direction" not in columns:
                        connection.execute(
                            "ALTER TABLE cell_observations ADD COLUMN entry_direction TEXT"
                        )
                    if "experience_note" not in columns:
                        connection.execute(
                            "ALTER TABLE cell_observations ADD COLUMN experience_note TEXT"
                        )
                    connection.execute(
                        "UPDATE world_knowledge_metadata SET value=? WHERE key='schema_version'",
                        (str(_SCHEMA_VERSION),),
                    )
                elif current_version != _SCHEMA_VERSION:
                    raise ValueError("Versão do banco de conhecimento espacial não suportada.")

    def record_cell_observation(
        self,
        *,
        map_id: str,
        cell_x: int,
        cell_y: int,
        attributes: dict[str, Any],
        individual_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        layer_id: str = "default",
        confidence: float = 1.0,
        experience_delta: int | None = None,
        entry_direction: str | None = None,
        experience_note: str | None = None,
    ) -> int:
        """Registra atributos observados; nunca apaga nem sobrescreve evidência anterior."""
        for name, value in (
            ("map_id", map_id), ("layer_id", layer_id),
            ("individual_id", individual_id), ("episode_id", episode_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} deve ser texto não vazio.")
        for name, value in (("cell_x", cell_x), ("cell_y", cell_y),
                            ("generation", generation), ("tick", tick)):
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} deve ser inteiro.")
        if generation < 0 or tick < 0:
            raise ValueError("generation e tick devem ser não negativos.")
        if not isinstance(attributes, dict) or not attributes:
            raise ValueError("attributes deve conter ao menos um atributo observado.")
        if any(not isinstance(key, str) or not key.strip() for key in attributes):
            raise ValueError("As chaves dos atributos devem ser textos não vazios.")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence deve ser numérico.")
        confidence = float(confidence)
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence deve estar entre 0 e 1.")
        if experience_delta is not None and (
            isinstance(experience_delta, bool) or not isinstance(experience_delta, int)
        ):
            raise ValueError("experience_delta deve ser inteiro ou None.")
        if entry_direction is not None and (
            not isinstance(entry_direction, str) or not entry_direction.strip()
        ):
            raise ValueError("entry_direction deve ser texto não vazio ou None.")
        if experience_note is not None and (
            not isinstance(experience_note, str) or not experience_note.strip()
        ):
            raise ValueError("experience_note deve ser texto não vazio ou None.")
        encoded = {key: _encode(value) for key, value in attributes.items()}
        now = time.time()
        group_id = (
            f"{map_id}:{layer_id}:{cell_x}:{cell_y}:"
            f"{individual_id}:{episode_id}:{tick}:{now:.9f}"
        )
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.executemany(
                """
                INSERT INTO cell_observations(
                    observation_group_id, map_id, layer_id, cell_x, cell_y,
                    attribute_key, value_json, individual_id, generation,
                    episode_id, tick, confidence, experience_delta,
                    entry_direction, experience_note, observed_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                [
                    (
                        group_id, map_id, layer_id, cell_x, cell_y, key, value,
                        individual_id, generation, episode_id, tick, confidence,
                        experience_delta, entry_direction, experience_note, now,
                    )
                    for key, value in encoded.items()
                ],
            )
            return len(encoded)

    def get_cell_knowledge(
        self,
        *,
        map_id: str,
        cell_x: int,
        cell_y: int,
        layer_id: str = "default",
        include_history: bool = True,
    ) -> dict[str, Any] | None:
        """Retorna o fato mais recente por atributo e, opcionalmente, todas as evidências."""
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM cell_observations
                WHERE map_id=? AND layer_id=? AND cell_x=? AND cell_y=?
                ORDER BY observation_id ASC
                """,
                (map_id, layer_id, cell_x, cell_y),
            ).fetchall()
        if not rows:
            return None
        latest: dict[str, dict[str, Any]] = {}
        history: list[dict[str, Any]] = []
        for row in rows:
            item = {
                "observation_group_id": row["observation_group_id"],
                "attribute": row["attribute_key"],
                "value": json.loads(row["value_json"]),
                "individual_id": row["individual_id"],
                "generation": row["generation"],
                "episode_id": row["episode_id"],
                "tick": row["tick"],
                "confidence": row["confidence"],
                "experience_delta": row["experience_delta"],
                "entry_direction": row["entry_direction"],
                "experience_note": row["experience_note"],
                "observed_at": row["observed_at"],
            }
            latest[row["attribute_key"]] = item
            if include_history:
                history.append(item)
        result: dict[str, Any] = {
            "map_id": map_id,
            "layer_id": layer_id,
            "cell": {"x": cell_x, "y": cell_y},
            "status": "observed",
            "attributes": {
                key: {k: v for k, v in value.items() if k != "attribute"}
                for key, value in latest.items()
            },
        }
        if include_history:
            result["history"] = history
            experience_groups: dict[str, dict[str, Any]] = {}
            for item in history:
                if item["experience_delta"] is not None:
                    experience_groups[item["observation_group_id"]] = {
                        key: value for key, value in item.items()
                        if key not in ("attribute", "value")
                    }
            result["experiences"] = list(experience_groups.values())
        return result

    def publish_message(
        self,
        *,
        map_id: str,
        sender_id: str,
        generation: int,
        episode_id: str,
        tick: int,
        message_type: str,
        payload: dict[str, Any],
        recipient_id: str | None = None,
    ) -> int:
        """Publica uma mensagem no mesmo histórico coletivo consultado por vivos e herdeiros.

        recipient_id=None significa mensagem para toda a população. Mensagens são
        append-only: a comunicação ao vivo e a herança histórica usam a mesma fonte.
        """
        for name, value in (
            ("map_id", map_id), ("sender_id", sender_id),
            ("episode_id", episode_id), ("message_type", message_type),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} deve ser texto não vazio.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick deve ser inteiro não negativo.")
        if recipient_id is not None and (
            not isinstance(recipient_id, str) or not recipient_id.strip()
        ):
            raise ValueError("recipient_id deve ser texto não vazio ou None.")
        if not isinstance(payload, dict) or not payload:
            raise ValueError("payload deve conter a informação da mensagem.")
        encoded = _encode(payload)
        with self._chat_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO collective_messages(
                    map_id, sender_id, generation, episode_id, tick,
                    message_type, payload_json, recipient_id, created_at
                ) VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (
                    map_id, sender_id, generation, episode_id, tick,
                    message_type, encoded, recipient_id, time.time(),
                ),
            )
            return int(cursor.lastrowid)

    def read_messages(
        self,
        *,
        map_id: str,
        reader_id: str,
        after_message_id: int = 0,
        limit: int = 100,
    ) -> tuple[dict[str, Any], ...]:
        """Lê mensagens dirigidas ao indivíduo e mensagens transmitidas à população.

        A mesma consulta serve para comunicação entre vidas ativas e para herdeiros.
        """
        if not isinstance(map_id, str) or not map_id.strip():
            raise ValueError("map_id deve ser texto não vazio.")
        if not isinstance(reader_id, str) or not reader_id.strip():
            raise ValueError("reader_id deve ser texto não vazio.")
        if isinstance(after_message_id, bool) or not isinstance(after_message_id, int) or after_message_id < 0:
            raise ValueError("after_message_id deve ser inteiro não negativo.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit deve ser inteiro positivo.")
        with self._chat_connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM collective_messages
                WHERE map_id=? AND message_id>?
                  AND (recipient_id IS NULL OR recipient_id=?)
                ORDER BY message_id ASC LIMIT ?
                """,
                (map_id, after_message_id, reader_id, limit),
            ).fetchall()
        return tuple({
            "message_id": row["message_id"],
            "map_id": row["map_id"],
            "sender_id": row["sender_id"],
            "generation": row["generation"],
            "episode_id": row["episode_id"],
            "tick": row["tick"],
            "message_type": row["message_type"],
            "payload": json.loads(row["payload_json"]),
            "recipient_id": row["recipient_id"],
            "created_at": row["created_at"],
        } for row in rows)

    def get_known_cells(
        self, *, map_id: str, layer_id: str = "default"
    ) -> tuple[dict[str, Any], ...]:
        """Lista células conhecidas com sua visão atual derivada do histórico."""
        with self._connection() as connection:
            coordinates = connection.execute(
                """
                SELECT DISTINCT cell_x, cell_y FROM cell_observations
                WHERE map_id=? AND layer_id=? ORDER BY cell_y, cell_x
                """,
                (map_id, layer_id),
            ).fetchall()
        cells = []
        for coordinate in coordinates:
            cell = self.get_cell_knowledge(
                map_id=map_id, layer_id=layer_id,
                cell_x=coordinate["cell_x"], cell_y=coordinate["cell_y"],
                include_history=False,
            )
            if cell is not None:
                cells.append(cell)
        return tuple(cells)
