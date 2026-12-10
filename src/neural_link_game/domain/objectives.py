"""Modelo declarativo de objetivos, dependências e condições."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ObjectiveKind(str, Enum):
    REACH = "reach"
    COLLECT = "collect"
    ACTIVATE = "activate"
    SURVIVE = "survive"
    ELIMINATE = "eliminate"
    AVOID = "avoid"
    TRANSPORT = "transport"


class ObjectiveStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(slots=True)
class ObjectiveCondition:
    condition_type: str
    target_entity_id: str | None = None
    radius: float | None = None
    event_name: str | None = None
    expected_state: str | None = None
    duration_seconds: float | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ObjectiveDefinition:
    objective_id: str
    kind: ObjectiveKind
    description: str = ""
    target_entity_id: str | None = None
    destination_entity_id: str | None = None
    duration_seconds: float = 0.0
    prerequisites: tuple[str, ...] = ()
    preconditions: tuple[ObjectiveCondition, ...] = ()
    postconditions: tuple[ObjectiveCondition, ...] = ()
    precondition_mode: str = "all"
    postcondition_mode: str = "all"
    # Fase E (decisão P2-3, REGRAS §3.3): como um objetivo REACH é
    # satisfeito. "radius" (padrão, legado) aceita o centro do agente
    # dentro de raio_do_alvo + raio_do_agente; "cell" exige o centro do
    # agente dentro da célula semântica 1×1 do alvo — concluir passa a
    # implicar entrar efetivamente na célula de B, sem colidir com a
    # métrica de cobertura. Só REACH usa este campo.
    reach_mode: str = "radius"


@dataclass(slots=True)
class ObjectiveGroup:
    group_id: str
    objective_ids: tuple[str, ...]
    mode: str = "all"


@dataclass(slots=True)
class ObjectiveGraph:
    objectives: list[ObjectiveDefinition] = field(default_factory=list)
    groups: list[ObjectiveGroup] = field(default_factory=list)
    completion_mode: str = "all"

    def validate_structure(self) -> None:
        if self.completion_mode not in {"all", "any"}:
            raise ValueError("completion_mode deve ser all ou any.")
        objective_ids = [item.objective_id for item in self.objectives]
        if any(not value for value in objective_ids):
            raise ValueError("Todo objetivo precisa de objective_id.")
        if len(objective_ids) != len(set(objective_ids)):
            raise ValueError("Existem IDs de objetivo duplicados.")
        known = set(objective_ids)
        for objective in self.objectives:
            if objective.precondition_mode not in {"all", "any"}:
                raise ValueError("precondition_mode deve ser all ou any.")
            if objective.postcondition_mode not in {"all", "any"}:
                raise ValueError("postcondition_mode deve ser all ou any.")
            if objective.reach_mode not in {"radius", "cell"}:
                raise ValueError("reach_mode deve ser radius ou cell.")
            if len(objective.prerequisites) != len(set(objective.prerequisites)):
                raise ValueError(f"Pré-requisitos duplicados no objetivo {objective.objective_id}.")
            missing = set(objective.prerequisites) - known
            if missing:
                raise ValueError(f"Pré-requisitos inexistentes: {sorted(missing)}.")
        group_ids = [group.group_id for group in self.groups]
        if any(not value for value in group_ids) or len(group_ids) != len(set(group_ids)):
            raise ValueError("IDs de grupo de objetivos vazios ou duplicados.")
        for group in self.groups:
            if group.mode not in {"all", "any"}:
                raise ValueError("Modo de grupo deve ser all ou any.")
            if len(group.objective_ids) != len(set(group.objective_ids)):
                raise ValueError("Grupo contém IDs de objetivo duplicados.")
            if not group.objective_ids:
                raise ValueError("Grupo de objetivos não pode ser vazio.")
            if set(group.objective_ids) - known:
                raise ValueError("Grupo referencia objetivo inexistente.")

    def to_dict(self) -> dict[str, Any]:
        self.validate_structure()
        return {
            "completion_mode": self.completion_mode,
            "objectives": [
                {
                    "objective_id": item.objective_id,
                    "kind": item.kind.value,
                    "description": item.description,
                    "target_entity_id": item.target_entity_id,
                    "destination_entity_id": item.destination_entity_id,
                    "duration_seconds": item.duration_seconds,
                    "prerequisites": list(item.prerequisites),
                    "precondition_mode": item.precondition_mode,
                    "postcondition_mode": item.postcondition_mode,
                    "reach_mode": item.reach_mode,
                    "preconditions": [condition_to_dict(c) for c in item.preconditions],
                    "postconditions": [condition_to_dict(c) for c in item.postconditions],
                }
                for item in self.objectives
            ],
            "groups": [
                {
                    "group_id": group.group_id,
                    "objective_ids": list(group.objective_ids),
                    "mode": group.mode,
                }
                for group in self.groups
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ObjectiveGraph":
        if data is None:
            return cls()
        objectives = [
            ObjectiveDefinition(
                objective_id=item["objective_id"],
                kind=ObjectiveKind(item["kind"]),
                description=item.get("description", ""),
                target_entity_id=item.get("target_entity_id"),
                destination_entity_id=item.get("destination_entity_id"),
                duration_seconds=float(item.get("duration_seconds", 0.0)),
                prerequisites=tuple(item.get("prerequisites", ())),
                preconditions=tuple(condition_from_dict(c) for c in item.get("preconditions", ())),
                postconditions=tuple(condition_from_dict(c) for c in item.get("postconditions", ())),
                precondition_mode=item.get("precondition_mode", "all"),
                postcondition_mode=item.get("postcondition_mode", "all"),
                reach_mode=item.get("reach_mode", "radius"),
            )
            for item in data.get("objectives", [])
        ]
        groups = [
            ObjectiveGroup(
                group_id=item["group_id"],
                objective_ids=tuple(item.get("objective_ids", ())),
                mode=item.get("mode", "all"),
            )
            for item in data.get("groups", [])
        ]
        graph = cls(
            objectives=objectives,
            groups=groups,
            completion_mode=data.get("completion_mode", "all"),
        )
        graph.validate_structure()
        return graph


def condition_to_dict(condition: ObjectiveCondition) -> dict[str, Any]:
    return {
        "condition_type": condition.condition_type,
        "target_entity_id": condition.target_entity_id,
        "radius": condition.radius,
        "event_name": condition.event_name,
        "expected_state": condition.expected_state,
        "duration_seconds": condition.duration_seconds,
        "data": condition.data,
    }


def condition_from_dict(data: dict[str, Any]) -> ObjectiveCondition:
    return ObjectiveCondition(
        condition_type=data["condition_type"],
        target_entity_id=data.get("target_entity_id"),
        radius=data.get("radius"),
        event_name=data.get("event_name"),
        expected_state=data.get("expected_state"),
        duration_seconds=data.get("duration_seconds"),
        data=dict(data.get("data", {})),
    )
