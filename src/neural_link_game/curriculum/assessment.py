"""Protocolos reproduzíveis para retenção e transferência de habilidades."""

from dataclasses import dataclass, field
from typing import Any

from neural_link_game.curriculum.skills import SkillDemonstration, SkillLedger


@dataclass(frozen=True, slots=True)
class RetentionDue:
    member_id: str
    skill_id: str
    source_phase_id: str
    demonstrated_generation: int
    due_generation: int


@dataclass(frozen=True, slots=True)
class RetentionObservation:
    member_id: str
    skill_id: str
    source_phase_id: str
    assessment_phase_id: str
    demonstrated_generation: int
    assessment_generation: int
    retained: bool

    @property
    def interval_generations(self) -> int:
        return self.assessment_generation - self.demonstrated_generation

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "skill_id": self.skill_id,
            "source_phase_id": self.source_phase_id,
            "assessment_phase_id": self.assessment_phase_id,
            "demonstrated_generation": self.demonstrated_generation,
            "assessment_generation": self.assessment_generation,
            "interval_generations": self.interval_generations,
            "retained": self.retained,
        }


@dataclass(slots=True)
class RetentionTracker:
    interval_generations: int = 5
    observations: list[RetentionObservation] = field(default_factory=list)

    def __post_init__(self) -> None:
        if (
            isinstance(self.interval_generations, bool)
            or not isinstance(self.interval_generations, int)
            or self.interval_generations < 1
        ):
            raise ValueError("interval_generations deve ser inteiro positivo.")

    def due_from_ledger(self, ledger: SkillLedger, generation: int) -> tuple[RetentionDue, ...]:
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        latest: dict[tuple[str, str, str], SkillDemonstration] = {}
        for evidence in ledger.demonstrations:
            if not evidence.demonstrated:
                continue
            key = (evidence.member_id, evidence.skill_id, evidence.phase_id)
            current = latest.get(key)
            if current is None or evidence.generation > current.generation:
                latest[key] = evidence
        completed_keys = {
            (item.member_id, item.skill_id, item.source_phase_id, item.demonstrated_generation)
            for item in self.observations
        }
        due = []
        for evidence in latest.values():
            due_generation = evidence.generation + self.interval_generations
            key = (evidence.member_id, evidence.skill_id, evidence.phase_id, evidence.generation)
            if due_generation <= generation and key not in completed_keys:
                due.append(RetentionDue(
                    member_id=evidence.member_id,
                    skill_id=evidence.skill_id,
                    source_phase_id=evidence.phase_id,
                    demonstrated_generation=evidence.generation,
                    due_generation=due_generation,
                ))
        return tuple(sorted(due, key=lambda item: (
            item.due_generation, item.skill_id, item.member_id, item.source_phase_id
        )))

    def record(self, due: RetentionDue, *, assessment_phase_id: str,
               assessment_generation: int, retained: bool) -> RetentionObservation:
        if not isinstance(retained, bool):
            raise TypeError("retained deve ser booleano.")
        if assessment_generation < due.due_generation:
            raise ValueError("A retenção não pode ser avaliada antes do intervalo programado.")
        if not assessment_phase_id:
            raise ValueError("assessment_phase_id não pode ser vazio.")
        observation = RetentionObservation(
            member_id=due.member_id,
            skill_id=due.skill_id,
            source_phase_id=due.source_phase_id,
            assessment_phase_id=assessment_phase_id,
            demonstrated_generation=due.demonstrated_generation,
            assessment_generation=assessment_generation,
            retained=retained,
        )
        identity = (
            observation.member_id, observation.skill_id,
            observation.source_phase_id, observation.demonstrated_generation,
        )
        if any((
            item.member_id, item.skill_id, item.source_phase_id,
            item.demonstrated_generation
        ) == identity for item in self.observations):
            raise ValueError("Esta demonstração já possui uma avaliação de retenção.")
        self.observations.append(observation)
        return observation

    @property
    def retention_rate(self) -> float | None:
        if not self.observations:
            return None
        return sum(item.retained for item in self.observations) / len(self.observations)

    def to_dict(self) -> dict[str, Any]:
        return {
            "interval_generations": self.interval_generations,
            "observations": [item.to_dict() for item in self.observations],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RetentionTracker":
        tracker = cls(interval_generations=int(data["interval_generations"]))
        for item in data.get("observations", []):
            due = RetentionDue(
                member_id=item["member_id"],
                skill_id=item["skill_id"],
                source_phase_id=item["source_phase_id"],
                demonstrated_generation=int(item["demonstrated_generation"]),
                due_generation=int(item["demonstrated_generation"]) + tracker.interval_generations,
            )
            tracker.record(
                due,
                assessment_phase_id=item["assessment_phase_id"],
                assessment_generation=int(item["assessment_generation"]),
                retained=bool(item["retained"]),
            )
        return tracker


@dataclass(frozen=True, slots=True)
class TransferObservation:
    member_id: str
    skill_id: str
    source_phase_id: str
    target_phase_id: str
    generation: int
    source_demonstrated: bool
    transferred: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "skill_id": self.skill_id,
            "source_phase_id": self.source_phase_id,
            "target_phase_id": self.target_phase_id,
            "generation": self.generation,
            "source_demonstrated": self.source_demonstrated,
            "transferred": self.transferred,
        }


@dataclass(slots=True)
class TransferTracker:
    observations: list[TransferObservation] = field(default_factory=list)

    def record(self, observation: TransferObservation) -> None:
        if not isinstance(observation, TransferObservation):
            raise TypeError("observation deve ser TransferObservation.")
        if observation.transferred and not observation.source_demonstrated:
            raise ValueError("Transferência exige evidência prévia da habilidade na fase-fonte.")
        key = (
            observation.member_id, observation.skill_id,
            observation.source_phase_id, observation.target_phase_id,
            observation.generation,
        )
        if any((
            item.member_id, item.skill_id, item.source_phase_id,
            item.target_phase_id, item.generation
        ) == key for item in self.observations):
            raise ValueError("Tentativa de transferência duplicada.")
        self.observations.append(observation)

    @property
    def transfer_rate(self) -> float | None:
        eligible = [item for item in self.observations if item.source_demonstrated]
        if not eligible:
            return None
        return sum(item.transferred for item in eligible) / len(eligible)

    def to_dict(self) -> dict[str, Any]:
        return {
            "observations": [item.to_dict() for item in self.observations],
            "transfer_rate": self.transfer_rate,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TransferTracker":
        tracker = cls()
        for item in data.get("observations", []):
            tracker.record(TransferObservation(
                member_id=item["member_id"],
                skill_id=item["skill_id"],
                source_phase_id=item["source_phase_id"],
                target_phase_id=item["target_phase_id"],
                generation=int(item["generation"]),
                source_demonstrated=bool(item["source_demonstrated"]),
                transferred=bool(item["transferred"]),
            ))
        return tracker
