"""Barramento determinístico de eventos do mundo."""

from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Mapping


class AccessClass(str, Enum):
    """Política de exposição de um evento fora do produtor original."""

    PUBLIC = "public"
    INDIVIDUAL = "individual"
    RESTRICTED = "restricted"
    MISSION_SECRET = "mission_secret"
    DEBUG = "debug"


@dataclass(frozen=True, slots=True)
class WorldEvent:
    sequence: int
    tick: int
    name: str
    payload: Mapping[str, Any]
    experiment_id: str | None = None
    episode_id: str | None = None
    actor_id: str | None = None
    target_id: str | None = None
    decision_id: str | None = None
    action_id: str | None = None
    consequence: Mapping[str, Any] | None = None
    access_class: AccessClass = AccessClass.PUBLIC
    schema_version: int = 1
    provenance: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.sequence < 1:
            raise ValueError("sequence do evento deve ser positivo.")
        if self.tick < 0:
            raise ValueError("tick não pode ser negativo.")
        if not self.name or not self.name.strip():
            raise ValueError("name do evento não pode ser vazio.")
        if not isinstance(self.access_class, AccessClass):
            raise ValueError("access_class deve ser uma classificação explícita.")
        if isinstance(self.schema_version, bool) or self.schema_version < 1:
            raise ValueError("schema_version do evento deve ser positivo.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa o envelope sem descartar campos desconhecidos do payload."""
        return {
            "sequence": self.sequence,
            "tick": self.tick,
            "name": self.name,
            "payload": dict(self.payload),
            "experiment_id": self.experiment_id,
            "episode_id": self.episode_id,
            "actor_id": self.actor_id,
            "target_id": self.target_id,
            "decision_id": self.decision_id,
            "action_id": self.action_id,
            "consequence": None if self.consequence is None else dict(self.consequence),
            "access_class": self.access_class.value,
            "schema_version": self.schema_version,
            "provenance": list(self.provenance),
        }


EventHandler = Callable[[WorldEvent], None]


@dataclass(frozen=True, slots=True)
class DispatchFailure:
    """Falha recuperável de um destinatário específico de um evento."""

    event: WorldEvent
    event_name: str
    handler_name: str
    error_type: str
    error_message: str


class EventBus:
    """Fila FIFO de eventos com ordem de publicação estável."""

    def __init__(self, *, require_context: bool = False) -> None:
        if type(require_context) is not bool:
            raise ValueError("require_context deve ser booleano.")
        self._queue: deque[WorldEvent] = deque()
        self._handlers: dict[str, list[EventHandler]] = {}
        self._failures: list[DispatchFailure] = []
        self._sequence = 0
        self.require_context = require_context

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        handlers = self._handlers.setdefault(event_name, [])
        if handler not in handlers:
            handlers.append(handler)

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        handlers = self._handlers.get(event_name)
        if handlers and handler in handlers:
            handlers.remove(handler)

    def publish(
        self, tick: int, event_name: str, payload: Mapping[str, Any], **metadata: Any
    ) -> WorldEvent:
        if tick < 0:
            raise ValueError("tick não pode ser negativo.")
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        allowed = {
            "experiment_id", "episode_id", "actor_id", "target_id", "decision_id",
            "action_id", "consequence", "access_class", "schema_version", "provenance",
        }
        unknown = set(metadata) - allowed
        if unknown:
            raise ValueError(f"Metadados de evento desconhecidos: {sorted(unknown)}")
        if self.require_context:
            missing = tuple(
                name for name in ("experiment_id", "episode_id", "access_class")
                if name not in metadata or metadata[name] is None
            )
            if missing:
                raise ValueError(
                    "Publicação normativa exige contexto e classificação explícitos: "
                    + ", ".join(missing)
                )
            for name in ("experiment_id", "episode_id"):
                value = metadata[name]
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{name} deve ser texto não vazio em publicação normativa.")
            if not isinstance(metadata["access_class"], AccessClass):
                raise ValueError("access_class deve ser AccessClass em publicação normativa.")
        self._sequence += 1
        event = WorldEvent(self._sequence, tick, event_name, dict(payload), **metadata)
        self._queue.append(event)
        return event

    def dispatch_pending(self) -> tuple[WorldEvent, ...]:
        dispatched: list[WorldEvent] = []
        while self._queue:
            event = self._queue.popleft()
            dispatched.append(event)
            for handler in tuple(self._handlers.get(event.name, ())):
                self._deliver(event, handler)
            for handler in tuple(self._handlers.get("*", ())):
                self._deliver(event, handler)
        return tuple(dispatched)

    def _deliver(self, event: WorldEvent, handler: EventHandler) -> None:
        try:
            handler(event)
        except Exception as exc:  # noqa: BLE001 - falha é registrada para retry explícito
            self._failures.append(DispatchFailure(
                event=event,
                event_name=event.name,
                handler_name=getattr(handler, "__qualname__", repr(handler)),
                error_type=type(exc).__name__,
                error_message=str(exc),
            ))

    @property
    def failures(self) -> tuple[DispatchFailure, ...]:
        return tuple(self._failures)

    def retry_failed(self) -> tuple[DispatchFailure, ...]:
        """Retrya apenas entregas que falharam; sucessos não são repetidos."""
        pending = tuple(self._failures)
        self._failures.clear()
        remaining: list[DispatchFailure] = []
        for failure in pending:
            handlers = tuple(self._handlers.get(failure.event_name, ())) + tuple(self._handlers.get("*", ()))
            handler = next((item for item in handlers
                            if getattr(item, "__qualname__", repr(item)) == failure.handler_name), None)
            if handler is None:
                remaining.append(failure)
                continue
            self._deliver(failure.event, handler)
        return tuple(remaining) + tuple(self._failures)

    def clear_pending(self) -> None:
        self._queue.clear()

    @property
    def sequence(self) -> int:
        return self._sequence

    def restore_sequence(self, sequence: int) -> None:
        if sequence < 0 or self._queue:
            raise ValueError("Não é possível restaurar a sequência com fila pendente.")
        self._sequence = sequence

    @property
    def pending_count(self) -> int:
        return len(self._queue)
