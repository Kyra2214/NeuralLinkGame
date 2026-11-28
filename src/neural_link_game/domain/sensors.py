"""Sensores e composição de observações do indivíduo."""

from dataclasses import dataclass, field
from typing import Protocol

from neural_link_game.contracts import EntityId, WorldPort


class Sensor(Protocol):
    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]: ...


@dataclass(slots=True)
class SensorSuite:
    sensors: tuple[Sensor, ...] = ()
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None

    def observe(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        values: list[float] = []
        for sensor in self.sensors:
            values.extend(sensor.read(world, observer_id))
        return tuple(values)
