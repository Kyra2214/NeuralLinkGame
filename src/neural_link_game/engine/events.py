"""Barramento determinístico de eventos do mundo."""

from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Mapping


@dataclass(frozen=True, slots=True)
class WorldEvent:
    sequence: int
    tick: int
    name: str
    payload: Mapping[str, Any]


EventHandler = Callable[[WorldEvent], None]


class EventBus:
    """Fila FIFO de eventos com ordem de publicação estável."""

    def __init__(self) -> None:
        self._queue: deque[WorldEvent] = deque()
        self._handlers: dict[str, list[EventHandler]] = {}
        self._sequence = 0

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

    def publish(self, tick: int, event_name: str, payload: Mapping[str, Any]) -> WorldEvent:
        if tick < 0:
            raise ValueError("tick não pode ser negativo.")
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        self._sequence += 1
        event = WorldEvent(self._sequence, tick, event_name, dict(payload))
        self._queue.append(event)
        return event

    def dispatch_pending(self) -> tuple[WorldEvent, ...]:
        dispatched: list[WorldEvent] = []
        while self._queue:
            event = self._queue.popleft()
            dispatched.append(event)
            for handler in tuple(self._handlers.get(event.name, ())):
                handler(event)
            for handler in tuple(self._handlers.get("*", ())):
                handler(event)
        return tuple(dispatched)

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
