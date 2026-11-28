"""Registro explícito de habilidades demonstradas em objetivos de fases."""

from dataclasses import dataclass, field
from typing import Any, Iterable


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    skill_id: str
    objective_ids: tuple[str, ...]
    description: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.skill_id, str) or not self.skill_id.strip():
            raise ValueError("skill_id não pode ser vazio.")
        if not self.objective_ids or any(
            not isinstance(value, str) or not value.strip()
            for value in self.objective_ids
        ):
            raise ValueError("Uma habilidade precisa referenciar objective_ids válidos.")
        if len(self.objective_ids) != len(set(self.objective_ids)):
            raise ValueError("objective_ids não podem conter duplicatas.")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SkillDefinition":
        if not isinstance(data, dict):
            raise TypeError("Definição de habilidade deve ser um objeto.")
        return cls(
            skill_id=data["skill_id"],
            objective_ids=tuple(data["objective_ids"]),
            description=str(data.get("description", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "objective_ids": list(self.objective_ids),
            "description": self.description,
        }


@dataclass(frozen=True, slots=True)
class SkillDemonstration:
    member_id: str
    skill_id: str
    phase_id: str
    phase_revision: int
    generation: int
    objective_ids: tuple[str, ...]
    completed_objective_ids: tuple[str, ...]
    episode_id: str

    @property
    def demonstrated(self) -> bool:
        return set(self.objective_ids).issubset(self.completed_objective_ids)

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "skill_id": self.skill_id,
            "phase_id": self.phase_id,
            "phase_revision": self.phase_revision,
            "generation": self.generation,
            "objective_ids": list(self.objective_ids),
            "completed_objective_ids": list(self.completed_objective_ids),
            "episode_id": self.episode_id,
            "demonstrated": self.demonstrated,
        }


@dataclass(slots=True)
class SkillLedger:
    """Acervo append-only de evidências explícitas, sem inferência pelo score."""

    demonstrations: list[SkillDemonstration] = field(default_factory=list)
    _keys: set[tuple[str, str, str, int]] = field(default_factory=set, repr=False)

    def record(self, evidence: SkillDemonstration) -> bool:
        if not isinstance(evidence, SkillDemonstration):
            raise TypeError("evidence deve ser SkillDemonstration.")
        key = (
            evidence.member_id,
            evidence.skill_id,
            evidence.phase_id,
            evidence.generation,
        )
        if key in self._keys:
            return False
        self._keys.add(key)
        self.demonstrations.append(evidence)
        return True

    def record_episode(
        self,
        *,
        member_id: str,
        phase_id: str,
        phase_revision: int,
        generation: int,
        episode_id: str,
        definitions: Iterable[SkillDefinition],
        objective_statuses: dict[str, Any],
    ) -> tuple[SkillDemonstration, ...]:
        completed = tuple(sorted(
            objective_id
            for objective_id, status in objective_statuses.items()
            if getattr(status, "value", status) == "completed"
        ))
        recorded: list[SkillDemonstration] = []
        for definition in definitions:
            missing = set(definition.objective_ids) - set(objective_statuses)
            if missing:
                raise ValueError(
                    f"A habilidade {definition.skill_id!r} referencia objetivos ausentes: "
                    f"{sorted(missing)}."
                )
            evidence = SkillDemonstration(
                member_id=member_id,
                skill_id=definition.skill_id,
                phase_id=phase_id,
                phase_revision=phase_revision,
                generation=generation,
                objective_ids=definition.objective_ids,
                completed_objective_ids=completed,
                episode_id=episode_id,
            )
            if self.record(evidence):
                recorded.append(evidence)
        return tuple(recorded)

    def demonstrated(self, skill_id: str) -> tuple[SkillDemonstration, ...]:
        return tuple(
            item for item in self.demonstrations
            if item.skill_id == skill_id and item.demonstrated
        )

    def to_dict(self) -> dict[str, Any]:
        return {"demonstrations": [item.to_dict() for item in self.demonstrations]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SkillLedger":
        if not isinstance(data, dict) or not isinstance(data.get("demonstrations", []), list):
            raise ValueError("Estado do SkillLedger inválido.")
        ledger = cls()
        for item in data.get("demonstrations", []):
            evidence = SkillDemonstration(
                member_id=item["member_id"],
                skill_id=item["skill_id"],
                phase_id=item["phase_id"],
                phase_revision=int(item["phase_revision"]),
                generation=int(item["generation"]),
                objective_ids=tuple(item["objective_ids"]),
                completed_objective_ids=tuple(item["completed_objective_ids"]),
                episode_id=item["episode_id"],
            )
            ledger.record(evidence)
        return ledger
