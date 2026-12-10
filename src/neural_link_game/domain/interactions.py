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
    # Fase E (semântica chave/porta): destrancar ≠ abrir. ``None`` deriva
    # no ``__post_init__`` — porta sem chave exigida nasce destrancada;
    # porta com chave nasce trancada (mesmo que fechada); porta aberta
    # nasce destrancada. Um valor explícito (p.ex. restaurado de um
    # snapshot) é respeitado: destrancada + fechada é um estado legítimo
    # (a chave já foi usada, a porta ainda não foi aberta).
    is_unlocked: bool | None = None
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.is_unlocked is None:
            self.is_unlocked = self.is_open or not self.required_key_id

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
    loop: bool = False
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if len(self.points) < 2:
            raise ValueError("Uma patrulha precisa de pelo menos dois pontos.")
        if not isfinite(self.speed) or self.speed < 0:
            raise ValueError("A velocidade da patrulha deve ser finita e não negativa.")
        if not isinstance(self.loop, bool):
            raise TypeError("loop deve ser booleano.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class TrapState:
    damage: float = 1.0
    trigger_mode: str = "contact"
    trigger_range: float = 1.0
    delay_seconds: float = 1.0
    elapsed_seconds: float = 0.0
    armed: bool = True
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        for name, value in (
            ("damage", self.damage),
            ("trigger_range", self.trigger_range),
            ("delay_seconds", self.delay_seconds),
            ("elapsed_seconds", self.elapsed_seconds),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                raise ValueError(f"{name} deve ser finito e não negativo.")
        if self.trigger_mode not in {"contact", "proximity", "timed"}:
            raise ValueError("Modo de acionamento de armadilha inválido.")
        if not isinstance(self.armed, bool):
            raise TypeError("armed deve ser booleano.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class Health:
    maximum: float = 3.0
    current: float = 3.0
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if (
            isinstance(self.maximum, bool) or not isinstance(self.maximum, (int, float))
            or not isfinite(self.maximum) or self.maximum <= 0
        ):
            raise ValueError("maximum health deve ser positivo e finito.")
        if (
            isinstance(self.current, bool) or not isinstance(self.current, (int, float))
            or not isfinite(self.current) or not 0 <= self.current <= self.maximum
        ):
            raise ValueError("current health deve estar entre zero e maximum.")

    def apply_damage(self, amount: float) -> bool:
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not isfinite(amount) or amount < 0:
            raise ValueError("Dano deve ser finito e não negativo.")
        self.current = max(0.0, self.current - amount)
        return self.current <= 0.0

    def restore(self) -> None:
        self.current = self.maximum

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None



@dataclass(slots=True)
class Inventory:
    item_ids: set[str] = field(default_factory=set)
    entity_id: EntityId | None = field(default=None, init=False)

    def add(self, item_id: str) -> None:
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError("item_id não pode ser vazio.")
        self.item_ids.add(item_id)

    def contains(self, item_id: str) -> bool:
        return item_id in self.item_ids

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class CarrySlot:
    carried_entity_id: str | None = None
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class Carryable:
    auto_pickup: bool = True
    holder_entity_id: str | None = None
    offset: Vector2 = Vector2(0.0, 0.8)
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.auto_pickup, bool):
            raise TypeError("auto_pickup deve ser booleano.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class Pushable:
    maximum_impulse: float = 5.0
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if (
            isinstance(self.maximum_impulse, bool)
            or not isinstance(self.maximum_impulse, (int, float))
            or not isfinite(self.maximum_impulse)
            or self.maximum_impulse < 0
        ):
            raise ValueError("maximum_impulse deve ser finito e não negativo.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
