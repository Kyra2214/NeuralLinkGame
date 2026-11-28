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
    dangerous: bool = False
    cooldown_steps: int = 1
    last_trigger_tick: int = field(default=-2, init=False)
    armed: bool = field(default=True, init=False)
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not self.target_entity_id:
            raise ValueError("target_entity_id não pode ser vazio.")
        if not isinstance(self.dangerous, bool):
            raise TypeError("dangerous deve ser booleano.")
        if isinstance(self.cooldown_steps, bool) or not isinstance(
            self.cooldown_steps, int
        ) or self.cooldown_steps < 0:
            raise ValueError("cooldown_steps deve ser inteiro não negativo.")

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


@dataclass(slots=True)
class TrapState:
    damage: float = 1.0
    trigger_mode: str = "contact"
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isfinite(self.damage) or self.damage < 0:
            raise ValueError("O dano da armadilha deve ser finito e não negativo.")
        if self.trigger_mode not in {"contact", "proximity", "timed"}:
            raise ValueError("Modo de acionamento de armadilha inválido.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
