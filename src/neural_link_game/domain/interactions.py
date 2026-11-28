"""Componentes de estado para itens, portas, teletransportes e patrulhas."""

from dataclasses import dataclass, field
from math import isfinite

from neural_link_game.contracts import EntityId
from neural_link_game.core.coordinates import Vector2


@dataclass(slots=True)
class Collectible:
    item_id: str
    collected: bool = False
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class DoorState:
    is_open: bool = False
    required_key_id: str = ""
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class TeleporterLink:
    target_entity_id: str
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class PatrolPath:
    points: tuple[Vector2, ...]
    speed: float = 1.0
    current_target: int = 0
    direction: int = 1
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if len(self.points) < 2:
            raise ValueError("Uma patrulha precisa de pelo menos dois pontos.")
        if not isfinite(self.speed) or self.speed < 0:
            raise ValueError("A velocidade da patrulha deve ser finita e não negativa.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
