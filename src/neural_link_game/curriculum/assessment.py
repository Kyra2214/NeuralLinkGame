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
    source_member_id: str | None = None

    def __post_init__(self) -> None:
        if any(not isinstance(value, str) or not value.strip() for value in (
            self.member_id, self.skill_id, self.source_phase_id
        )):
            raise ValueError("Identidades de retenção devem ser textos não vazios.")
        if self.source_member_id is not None and (
            not isinstance(self.source_member_id, str) or not self.source_member_id.strip()
        ):
            raise ValueError("source_member_id deve ser texto não vazio quando informado.")
        for name, value in (
            ("demonstrated_generation", self.demonstrated_generation),
            ("due_generation", self.due_generation),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} deve ser inteiro não negativo.")
        if self.due_generation < self.demonstrated_generation:
            raise ValueError("due_generation não pode anteceder a demonstração.")


@dataclass(frozen=True, slots=True)
class RetentionObservation:
    member_id: str
    skill_id: str
    source_phase_id: str
    assessment_phase_id: str
    demonstrated_generation: int
    assessment_generation: int
    retained: bool
    source_member_id: str | None = None

    def __post_init__(self) -> None:
        if any(not isinstance(value, str) or not value.strip() for value in (
            self.member_id, self.skill_id, self.source_phase_id, self.assessment_phase_id
        )):
            raise ValueError("Identidades de avaliação de retenção devem ser textos não vazios.")
        if self.source_member_id is not None and (
            not isinstance(self.source_member_id, str) or not self.source_member_id.strip()
        ):
            raise ValueError("source_member_id deve ser texto não vazio quando informado.")
        for name, value in (
            ("demonstrated_generation", self.demonstrated_generation),
            ("assessment_generation", self.assessment_generation),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} deve ser inteiro não negativo.")
        if self.assessment_generation < self.demonstrated_generation:
            raise ValueError("assessment_generation não pode anteceder a demonstração.")
        if not isinstance(self.retained, bool):
            raise TypeError("retained deve ser booleano.")

    @property
    def interval_generations(self) -> int:
        return self.assessment_generation - self.demonstrated_generation

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "source_member_id": self.source_member_id or self.member_id,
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
            (
                item.source_member_id or item.member_id, item.skill_id,
                item.source_phase_id, item.demonstrated_generation,
            )
            for item in self.observations
        }
        due = []
        for evidence in latest.values():
            due_generation = evidence.generation + self.interval_generations
            key = (
                evidence.member_id, evidence.skill_id, evidence.phase_id,
                evidence.generation,
            )
            if due_generation <= generation and key not in completed_keys:
                due.append(RetentionDue(
                    member_id=evidence.member_id,
                    skill_id=evidence.skill_id,
                    source_phase_id=evidence.phase_id,
                    demonstrated_generation=evidence.generation,
                    due_generation=due_generation,
                    source_member_id=evidence.member_id,
                ))
        return tuple(sorted(due, key=lambda item: (
            item.due_generation, item.skill_id, item.member_id, item.source_phase_id
        )))

    def record(self, due: RetentionDue, *, assessment_phase_id: str,
               assessment_generation: int, retained: bool) -> RetentionObservation:
        if not isinstance(retained, bool):
            raise TypeError("retained deve ser booleano.")
        if (
            isinstance(assessment_generation, bool)
            or not isinstance(assessment_generation, int)
            or assessment_generation < 0
        ):
            raise ValueError("assessment_generation deve ser inteiro não negativo.")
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
            source_member_id=due.source_member_id or due.member_id,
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
            if not isinstance(item.get("retained"), bool):
                raise ValueError("retained serializado deve ser booleano.")
            for key in ("demonstrated_generation", "assessment_generation"):
                value = item.get(key)
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f"{key} serializado deve ser inteiro não negativo.")
            due = RetentionDue(
                member_id=item["member_id"],
                skill_id=item["skill_id"],
                source_phase_id=item["source_phase_id"],
                demonstrated_generation=int(item["demonstrated_generation"]),
                due_generation=int(item["demonstrated_generation"]) + tracker.interval_generations,
                source_member_id=item.get("source_member_id", item["member_id"]),
            )
            tracker.record(
                due,
                assessment_phase_id=item["assessment_phase_id"],
                assessment_generation=int(item["assessment_generation"]),
                retained=item["retained"],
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

    def __post_init__(self) -> None:
        if any(not isinstance(value, str) or not value.strip() for value in (
            self.member_id, self.skill_id, self.source_phase_id, self.target_phase_id
        )):
            raise ValueError("Identidades da transferência devem ser textos não vazios.")
        if isinstance(self.generation, bool) or not isinstance(self.generation, int) or self.generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if not isinstance(self.source_demonstrated, bool) or not isinstance(self.transferred, bool):
            raise TypeError("Estados da transferência devem ser booleanos.")
        if self.transferred and not self.source_demonstrated:
            raise ValueError("Transferência exige demonstração prévia na fase-fonte.")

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

    def record_from_ledger(
        self,
        ledger: SkillLedger,
        *,
        member_id: str,
        definition: Any,
        source_phase_id: str,
        target_phase_id: str,
        generation: int,
        objective_statuses: dict[str, Any],
        source_member_ids: tuple[str, ...] = (),
    ) -> TransferObservation:
        if not source_phase_id or source_phase_id == target_phase_id:
            raise ValueError("A fase-fonte deve ser diferente da fase-alvo.")
        eligible_members = {member_id, *source_member_ids}
        source_demonstrated = any(
            item.member_id in eligible_members
            and item.skill_id == definition.skill_id
            and item.phase_id == source_phase_id
            and item.demonstrated
            for item in ledger.demonstrations
        )
        missing = set(definition.objective_ids) - set(objective_statuses)
        if missing:
            raise ValueError(f"Objetivos de transferência ausentes: {sorted(missing)}.")
        target_completed = all(
            getattr(objective_statuses[objective_id], "value", objective_statuses[objective_id]) == "completed"
            for objective_id in definition.objective_ids
        )
        observation = TransferObservation(
            member_id=member_id,
            skill_id=definition.skill_id,
            source_phase_id=source_phase_id,
            target_phase_id=target_phase_id,
            generation=generation,
            source_demonstrated=source_demonstrated,
            transferred=source_demonstrated and target_completed,
        )
        self.record(observation)
        return observation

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
            if not isinstance(item.get("source_demonstrated"), bool) or not isinstance(
                item.get("transferred"), bool
            ):
                raise ValueError("Estados de transferência serializados devem ser booleanos.")
            tracker.record(TransferObservation(
                member_id=item["member_id"],
                skill_id=item["skill_id"],
                source_phase_id=item["source_phase_id"],
                target_phase_id=item["target_phase_id"],
                generation=int(item["generation"]),
                source_demonstrated=item["source_demonstrated"],
                transferred=item["transferred"],
            ))
        return tracker



@dataclass(frozen=True, slots=True)
class ReintroductionSelection:
    phase_id: str
    skill_ids: tuple[str, ...]
    generation: int


@dataclass(slots=True)
class PhaseReintroductionScheduler:
    """Seleciona fases antigas quando habilidades vencem a janela de retenção."""

    phase_archive: dict[str, Any]
    maximum_per_generation: int = 1
    _last_selected: dict[str, int] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.phase_archive, dict) or not self.phase_archive:
            raise ValueError("phase_archive deve conter ao menos uma fase.")
        if isinstance(self.maximum_per_generation, bool) or not isinstance(
            self.maximum_per_generation, int
        ) or self.maximum_per_generation < 1:
            raise ValueError("maximum_per_generation deve ser inteiro positivo.")
        for phase_id, phase in self.phase_archive.items():
            if not phase_id or getattr(phase, "phase_id", None) != phase_id:
                raise ValueError("As chaves do arquivo devem corresponder aos phase_id.")

    def select_due(
        self,
        due: tuple[RetentionDue, ...],
        *,
        generation: int,
        seed: int,
    ) -> tuple[ReintroductionSelection, ...]:
        import random

        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        grouped: dict[str, set[str]] = {}
        for item in due:
            if not isinstance(item, RetentionDue):
                raise TypeError("due deve conter somente RetentionDue.")
            if item.due_generation > generation:
                raise ValueError("Não é possível reintroduzir uma retenção ainda não vencida.")
            if item.source_phase_id in self.phase_archive:
                if self._last_selected.get(item.source_phase_id, -1) < generation:
                    grouped.setdefault(item.source_phase_id, set()).add(item.skill_id)
        candidates = sorted(grouped)
        random.Random(seed).shuffle(candidates)
        selected: list[ReintroductionSelection] = []
        for phase_id in candidates[:self.maximum_per_generation]:
            self._last_selected[phase_id] = generation
            selected.append(ReintroductionSelection(
                phase_id=phase_id,
                skill_ids=tuple(sorted(grouped[phase_id])),
                generation=generation,
            ))
        return tuple(selected)

    def restore_state(self, data: dict[str, Any]) -> None:
        if not isinstance(data, dict):
            raise TypeError("Estado do reintroduction scheduler deve ser um objeto.")
        last_selected = data.get("last_selected", {})
        if not isinstance(last_selected, dict):
            raise ValueError("last_selected deve ser um objeto.")
        restored: dict[str, int] = {}
        for phase_id, generation in last_selected.items():
            if phase_id not in self.phase_archive:
                continue
            if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
                raise ValueError("Geração de reintrodução inválida.")
            restored[phase_id] = generation
        self._last_selected = restored

    def phase_for(self, selection: ReintroductionSelection):
        try:
            return self.phase_archive[selection.phase_id]
        except KeyError as error:
            raise KeyError(f"Fase {selection.phase_id!r} não está arquivada.") from error

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase_ids": sorted(self.phase_archive),
            "maximum_per_generation": self.maximum_per_generation,
            "last_selected": dict(self._last_selected),
        }
