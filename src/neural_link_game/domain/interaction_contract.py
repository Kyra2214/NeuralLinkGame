"""Contrato genérico para tentativas de interação entre entidades.

Novas mecânicas registram capacidades e handlers sem alterar uma lista central
de tipos de objeto ou nomes de eventos específicos.
"""
from dataclasses import dataclass, field
from math import isfinite
from typing import Any, Callable, Protocol

from neural_link_game.contracts import EntityId


@dataclass(frozen=True, slots=True)
class InteractionAttempt:
    """Intenção de experimentar uma ação sobre um alvo."""

    actor_entity_id: EntityId
    target_entity_id: EntityId
    action_id: str
    tool_entity_id: EntityId | None = None
    parameters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name, value in (
            ("actor_entity_id", self.actor_entity_id),
            ("target_entity_id", self.target_entity_id),
            ("action_id", self.action_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} não pode ser vazio.")
        if self.tool_entity_id is not None and (
            not isinstance(self.tool_entity_id, str) or not self.tool_entity_id.strip()
        ):
            raise ValueError("tool_entity_id deve ser omitido ou conter um ID.")
        if not isinstance(self.parameters, dict):
            raise TypeError("parameters deve ser um dicionário.")


@dataclass(frozen=True, slots=True)
class InteractionResult:
    """Resultado observado de uma tentativa, sem ensinar previamente a solução."""

    status: str
    consequence: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.status not in {"success", "failed", "unsupported"}:
            raise ValueError("status de interação inválido.")
        if not isinstance(self.consequence, dict) or not isinstance(self.evidence, dict):
            raise TypeError("consequence e evidence devem ser dicionários.")


class InteractionHandler(Protocol):
    def __call__(self, world, attempt: InteractionAttempt) -> InteractionResult: ...


@dataclass(slots=True)
class InteractionSurface:
    """Capacidades oferecidas por um alvo; capacidades são extensíveis por ID."""

    capabilities: set[str]
    reach: float = 1.0
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.capabilities, set) or any(
            not isinstance(item, str) or not item.strip() for item in self.capabilities
        ):
            raise ValueError("capabilities deve ser um conjunto de identificadores não vazios.")
        if isinstance(self.reach, bool) or not isinstance(self.reach, (int, float)) or not isfinite(self.reach) or self.reach < 0:
            raise ValueError("reach deve ser finito e não negativo.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None


@dataclass(slots=True)
class InteractionTool:
    """Ferramenta carregável com capacidades e potência declaradas pelo mundo."""

    capabilities: set[str]
    power: float = 1.0
    reach: float = 1.0
    entity_id: EntityId | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.capabilities, set) or any(
            not isinstance(item, str) or not item.strip() for item in self.capabilities
        ):
            raise ValueError("capabilities deve ser um conjunto de identificadores não vazios.")
        if isinstance(self.power, bool) or not isinstance(self.power, (int, float)) or not isfinite(self.power) or self.power < 0:
            raise ValueError("power deve ser finito e não negativo.")
        if isinstance(self.reach, bool) or not isinstance(self.reach, (int, float)) or not isfinite(self.reach) or self.reach < 0:
            raise ValueError("reach deve ser finito e não negativo.")

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None
