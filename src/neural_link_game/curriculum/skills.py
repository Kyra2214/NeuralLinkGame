"""Registro explícito de habilidades demonstradas em objetivos de fases."""

from dataclasses import dataclass, field
from typing import Any, Iterable

from neural_link_game.domain.interface_contract import InterfaceContract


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
    body_id: str = "unknown"
    action_schema: str = "unknown"
    sensor_schema: tuple[tuple[str, int], ...] = ()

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
            "body_id": self.body_id,
            "action_schema": self.action_schema,
            "sensor_schema": [{"name": name, "size": size} for name, size in self.sensor_schema],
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
        body_profile: dict[str, Any] | None = None,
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
                body_id=str((body_profile or {}).get("body_id", "unknown")),
                action_schema=str((body_profile or {}).get("action_schema", "unknown")),
                sensor_schema=tuple(
                    (str(item["name"]), int(item["size"]))
                    for item in (body_profile or {}).get("sensor_schema", [])
                ),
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
                body_id=str(item.get("body_id", "unknown")),
                action_schema=str(item.get("action_schema", "unknown")),
                sensor_schema=tuple(
                    (str(sensor["name"]), int(sensor["size"]))
                    for sensor in item.get("sensor_schema", [])
                ),
            )
            ledger.record(evidence)
        return ledger



@dataclass(frozen=True, slots=True)
class SkillTransferRule:
    """Requisitos sensório-motores mínimos para uma habilidade transferível."""
    skill_id: str
    required_sensors: tuple[str, ...]
    allowed_action_schemas: tuple[str, ...]
    description: str = ""

    def __post_init__(self) -> None:
        if not self.skill_id or not self.required_sensors or not self.allowed_action_schemas:
            raise ValueError("Regra de transferência precisa de ID, sensores e ações.")
        if len(set(self.required_sensors)) != len(self.required_sensors):
            raise ValueError("Sensores requeridos não podem se repetir.")


@dataclass(frozen=True, slots=True)
class SkillTransferAssessment:
    skill_id: str
    source_body_id: str
    target_body_id: str
    transferable: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "source_body_id": self.source_body_id,
            "target_body_id": self.target_body_id,
            "transferable": self.transferable,
            "reason": self.reason,
        }


@dataclass(slots=True)
class SkillTransferRegistry:
    """Avalia compatibilidade semântica; não copia pesos neurais automaticamente."""
    rules: dict[str, SkillTransferRule] = field(default_factory=dict)

    @classmethod
    def defaults(cls) -> "SkillTransferRegistry":
        schemas = ("direction_xy_v1", "differential_drive_v1")
        rules = (
            SkillTransferRule("goal_navigation", ("rays",), schemas,
                              "Navegação exploratória com percepção de obstáculos, sem vetor de chegada."),
            SkillTransferRule("hazard_avoidance", ("rays", "contact"), schemas,
                              "Evitar colisões e zonas perigosas."),
            SkillTransferRule("item_approach", ("proximity", "rays"), schemas,
                              "Aproximação de itens e entidades percebidas."),
        )
        return cls({rule.skill_id: rule for rule in rules})

    def register(self, rule: SkillTransferRule) -> None:
        if rule.skill_id in self.rules:
            raise ValueError(f"Regra de transferência duplicada: {rule.skill_id}")
        self.rules[rule.skill_id] = rule

    @staticmethod
    def _sensor_names(profile: dict[str, Any]) -> tuple[str, ...]:
        return tuple(str(item.get("name", "")) for item in profile.get("sensor_schema", []))

    @staticmethod
    def _sensor_contracts(profile: dict[str, Any]) -> tuple[InterfaceContract, ...] | None:
        raw = profile.get("sensor_contracts")
        if raw is None:
            return None
        if not isinstance(raw, list):
            raise ValueError("sensor_contracts do perfil deve ser uma lista.")
        return tuple(InterfaceContract.from_dict(item) for item in raw)

    @staticmethod
    def _has_sensor(names: tuple[str, ...], required: str) -> bool:
        return any(name == required or name.startswith(required + "_") for name in names)

    def evaluate(
        self,
        skill_id: str,
        source_profile: dict[str, Any],
        target_profile: dict[str, Any],
    ) -> SkillTransferAssessment:
        source_body = str(source_profile.get("body_id", "unknown"))
        target_body = str(target_profile.get("body_id", "unknown"))
        rule = self.rules.get(skill_id)
        if rule is None:
            return SkillTransferAssessment(skill_id, source_body, target_body, False,
                                           "Habilidade sem regra explícita de transferência.")
        source_contracts = self._sensor_contracts(source_profile)
        target_contracts = self._sensor_contracts(target_profile)
        for label, profile, contracts in (("origem", source_profile, source_contracts),
                                           ("destino", target_profile, target_contracts)):
            action = str(profile.get("action_schema", "unknown"))
            if action not in rule.allowed_action_schemas:
                return SkillTransferAssessment(skill_id, source_body, target_body, False,
                                               f"Ação incompatível no perfil de {label}: {action}.")
            if contracts is not None:
                missing = [required for required in rule.required_sensors
                           if not any(contract.contract_id == required for contract in contracts)]
                if missing:
                    return SkillTransferAssessment(skill_id, source_body, target_body, False,
                                                   f"Sensores ausentes no perfil de {label}: {', '.join(missing)}.")
            else:
                names = self._sensor_names(profile)
                missing = [required for required in rule.required_sensors
                           if not self._has_sensor(names, required)]
            if missing:
                return SkillTransferAssessment(skill_id, source_body, target_body, False,
                                               f"Sensores ausentes no perfil de {label}: {', '.join(missing)}.")
        if source_contracts is not None and target_contracts is not None:
            source_by_id = {contract.contract_id: contract for contract in source_contracts}
            target_by_id = {contract.contract_id: contract for contract in target_contracts}
            incompatible = [required for required in rule.required_sensors
                            if source_by_id[required].signature() != target_by_id[required].signature()]
            if incompatible:
                return SkillTransferAssessment(
                    skill_id, source_body, target_body, False,
                    f"Contratos semânticos incompatíveis: {', '.join(incompatible)}."
                )
        return SkillTransferAssessment(skill_id, source_body, target_body, True,
                                       "Interfaces sensório-motoras atendem aos requisitos; transferência de pesos não é automática.")

    def assess_demonstration(
        self, evidence: SkillDemonstration, target_profile: dict[str, Any]
    ) -> SkillTransferAssessment:
        if not evidence.demonstrated:
            return SkillTransferAssessment(
                evidence.skill_id, evidence.body_id, str(target_profile.get("body_id", "unknown")),
                False, "A habilidade ainda não possui evidência de demonstração concluída."
            )
        source_profile = {
            "body_id": evidence.body_id,
            "action_schema": evidence.action_schema,
            "sensor_schema": [
                {"name": name, "size": size} for name, size in evidence.sensor_schema
            ],
        }
        return self.evaluate(evidence.skill_id, source_profile, target_profile)



@dataclass(frozen=True, slots=True)
class SkillTransferMatrixEntry:
    member_id: str
    skill_id: str
    source_family: str
    target_family: str
    transferable: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "skill_id": self.skill_id,
            "source_family": self.source_family,
            "target_family": self.target_family,
            "transferable": self.transferable,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class SkillTransferMatrixReport:
    entries: tuple[SkillTransferMatrixEntry, ...]
    transferable_count: int
    blocked_count: int
    rates_by_family_pair: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "entries": [item.to_dict() for item in self.entries],
            "transferable_count": self.transferable_count,
            "blocked_count": self.blocked_count,
            "rates_by_family_pair": dict(self.rates_by_family_pair),
            "warning": "Compatibilidade de interfaces não demonstra transferência efetiva de pesos ou desempenho.",
        }


class SkillTransferMatrixEvaluator:
    """Avalia compatibilidade de evidências entre famílias de desafios."""

    def __init__(self, registry: SkillTransferRegistry | None = None) -> None:
        self.registry = registry or SkillTransferRegistry.defaults()

    def evaluate(
        self,
        ledger: SkillLedger,
        *,
        phase_family_by_id: dict[str, str],
        target_profiles_by_family: dict[str, dict[str, Any]],
    ) -> SkillTransferMatrixReport:
        if not isinstance(ledger, SkillLedger):
            raise TypeError("ledger deve ser SkillLedger.")
        if any(not family.strip() for family in phase_family_by_id.values()):
            raise ValueError("Família de fase vazia.")
        entries: list[SkillTransferMatrixEntry] = []
        for evidence in ledger.demonstrations:
            source_family = phase_family_by_id.get(evidence.phase_id, "unknown")
            for target_family, profile in sorted(target_profiles_by_family.items()):
                if target_family == source_family:
                    continue
                assessment = self.registry.assess_demonstration(evidence, profile)
                entries.append(SkillTransferMatrixEntry(
                    evidence.member_id, evidence.skill_id,
                    source_family, target_family,
                    assessment.transferable, assessment.reason,
                ))
        counts: dict[str, list[bool]] = {}
        for item in entries:
            key = f"{item.source_family}->{item.target_family}"
            counts.setdefault(key, []).append(item.transferable)
        rates = {
            key: sum(values) / len(values)
            for key, values in sorted(counts.items())
        }
        transferable = sum(item.transferable for item in entries)
        return SkillTransferMatrixReport(
            tuple(entries), transferable, len(entries) - transferable, rates,
        )
