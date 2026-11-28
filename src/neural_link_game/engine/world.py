"""Mundo 2D mínimo e ciclo de vida de entidades."""

from dataclasses import dataclass

from neural_link_game.core.coordinates import Transform2D
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import EventBus, WorldEvent


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    entity_id: str
    entity_type: str
    transform: Transform2D
    enabled: bool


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
        self.events = event_bus or EventBus()

    @property
    def tick(self) -> int:
        return self._tick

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

    def step(self) -> tuple[WorldEvent, ...]:
        self._tick += 1
        self.emit_event("world.step", {"tick": self._tick})
        return self.events.dispatch_pending()

    def snapshot(self) -> WorldSnapshot:
        return WorldSnapshot(
            tick=self._tick,
            entities=tuple(
                EntitySnapshot(
                    entity_id=entity.entity_id,
                    entity_type=entity.entity_type,
                    transform=entity.transform,
                    enabled=entity.enabled,
                )
                for entity in self._entities.values()
            ),
            event_sequence=self.events.sequence,
        )

    def restore(self, snapshot: WorldSnapshot) -> None:
        restored: dict[str, WorldEntity] = {}
        for item in snapshot.entities:
            if item.entity_id in restored:
                raise ValueError(f"ID duplicado no snapshot: {item.entity_id}")
            restored[item.entity_id] = WorldEntity(
                entity_id=item.entity_id,
                entity_type=item.entity_type,
                transform=item.transform,
                enabled=item.enabled,
            )
        self._entities = restored
        self._tick = snapshot.tick
        self.events.clear_pending()
        self.events.restore_sequence(snapshot.event_sequence)
