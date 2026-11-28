"""Estado, objetivos, comportamentos e regras de entidades do cenário."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from neural_link_game.contracts import EntityId


class ScenarioState(str, Enum):
    INACTIVE = "inactive"
    ACTIVE = "active"
    ALERT = "alert"
    DEFEATED = "defeated"
    COMPLETED = "completed"


@dataclass(slots=True)
class ScenarioStateComponent:
    state: ScenarioState = ScenarioState.ACTIVE
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class EntityObjective:
    objective_type: str
    target_entity_id: str | None = None
    completed: bool = False
    data: dict[str, Any] = field(default_factory=dict)


class Behavior(Protocol):
    def update(self, world, entity, delta_seconds: float) -> None: ...


@dataclass(slots=True)
class BehaviorComponent:
    behavior: Behavior
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


class Condition(Protocol):
    def evaluate(self, world, entity) -> bool: ...


class RuleAction(Protocol):
    def execute(self, world, entity) -> None: ...


@dataclass(slots=True)
class ScenarioRule:
    condition: Condition
    actions: tuple[RuleAction, ...]
    once: bool = True
    triggered: bool = False


@dataclass(slots=True)
class RuleSetComponent:
    rules: list[ScenarioRule] = field(default_factory=list)
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class ObjectiveComponent:
    objectives: list[EntityObjective] = field(default_factory=list)
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
