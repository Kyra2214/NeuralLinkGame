"""Mundo 2D mínimo e ciclo de vida de entidades."""

from copy import deepcopy
from dataclasses import dataclass

from neural_link_game.core.coordinates import Transform2D
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import EventBus, WorldEvent


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    entity: WorldEntity


@dataclass(frozen=True, slots=True)
class WorldSnapshot:
    tick: int
    entities: tuple[EntitySnapshot, ...]
    event_sequence: int


class World:
    """Registro ordenado de entidades e estado lógico do mundo."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self._entities: dict[str, WorldEntity] = {}
        self._tick = 0
        self._recent_events: tuple[WorldEvent, ...] = ()
        self.events = event_bus or EventBus()

    @property
    def tick(self) -> int:
        return self._tick

    @property
    def recent_events(self) -> tuple[WorldEvent, ...]:
        return self._recent_events

    @property
    def entities(self) -> tuple[WorldEntity, ...]:
        return tuple(self._entities.values())

    def add_entity(self, entity: WorldEntity) -> None:
        if entity.entity_id in self._entities:
            raise ValueError(f"ID de entidade duplicado: {entity.entity_id}")
        self._entities[entity.entity_id] = entity
        self.emit_event("entity.created", {"entity_id": entity.entity_id, "entity_type": entity.entity_type})

    def remove_entity(self, entity_id: str) -> WorldEntity:
        try:
            entity = self._entities.pop(entity_id)
        except KeyError as exc:
            raise KeyError(f"Entidade inexistente: {entity_id}") from exc
        self.emit_event("entity.removed", {"entity_id": entity_id, "entity_type": entity.entity_type})
        return entity

    def get_entity(self, entity_id: str) -> WorldEntity:
        try:
            return self._entities[entity_id]
        except KeyError as exc:
            raise KeyError(f"Entidade inexistente: {entity_id}") from exc

    def get_transform(self, entity_id: str) -> Transform2D:
        return self.get_entity(entity_id).transform

    def set_transform(self, entity_id: str, transform: Transform2D) -> None:
        self.get_entity(entity_id).transform = transform
        self.emit_event("entity.transformed", {"entity_id": entity_id})

    def emit_event(self, event_name: str, payload: dict[str, object]) -> WorldEvent:
        return self.events.publish(self._tick, event_name, payload)

    def begin_step(self) -> None:
        self._tick += 1

    def finish_step(self) -> tuple[WorldEvent, ...]:
        self.emit_event("world.step", {"tick": self._tick})
        self._recent_events = self.events.dispatch_pending()
        return self._recent_events

    def dispatch_reported_events(self) -> tuple[WorldEvent, ...]:
        """Inclui eventos reportados após finish_step no conjunto recente do tick atual."""
        events = self.events.dispatch_pending()
        if events:
            self._recent_events += events
        return events

    def step(self) -> tuple[WorldEvent, ...]:
        self.begin_step()
        return self.finish_step()

    def snapshot(self) -> WorldSnapshot:
        return WorldSnapshot(
            tick=self._tick,
            entities=tuple(
                EntitySnapshot(entity=deepcopy(entity))
                for entity in self._entities.values()
            ),
            event_sequence=self.events.sequence,
        )

    def restore(self, snapshot: WorldSnapshot) -> None:
        restored: dict[str, WorldEntity] = {}
        for item in snapshot.entities:
            entity = deepcopy(item.entity)
            if entity.entity_id in restored:
                raise ValueError(f"ID duplicado no snapshot: {entity.entity_id}")
            restored[entity.entity_id] = entity
        self._entities = restored
        self._tick = snapshot.tick
        self.events.clear_pending()
        self.events.restore_sequence(snapshot.event_sequence)
        self._recent_events = ()
