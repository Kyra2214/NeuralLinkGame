"""Validação semântica de documentos de fase."""

from dataclasses import dataclass
from enum import Enum
from math import cos, isfinite, sin
import re
from typing import Any, Iterator

from neural_link_game.domain.objectives import ObjectiveKind
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity
from neural_link_game.domain.elements import ElementCatalog, ElementDefinition


class IssueSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class PhaseValidationIssue:
    code: str
    severity: IssueSeverity
    message: str
    entity_id: str | None = None


@dataclass(frozen=True, slots=True)
class PhaseValidationResult:
    issues: tuple[PhaseValidationIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity == IssueSeverity.ERROR for issue in self.issues)

    @property
    def errors(self) -> tuple[PhaseValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == IssueSeverity.ERROR)


def _iter_rule_conditions(condition: Any) -> Iterator[dict[str, Any]]:
    """Condição e subcondições aninhadas (``all``), para validação."""
    if not isinstance(condition, dict):
        return
    yield condition
    if condition.get("type") == "all":
        for subcondition in condition.get("conditions") or []:
            yield from _iter_rule_conditions(subcondition)


class PhaseValidator:
    def __init__(self, catalog: ElementCatalog | None = None) -> None:
        self.catalog = catalog or ElementCatalog()

    def validate(self, phase: PhaseDocument) -> PhaseValidationResult:
        issues: list[PhaseValidationIssue] = []
        try:
            phase.validate()
        except (TypeError, ValueError) as exc:
            issues.append(PhaseValidationIssue("phase.structure", IssueSeverity.ERROR, str(exc)))
            return PhaseValidationResult(tuple(issues))

        by_id = {entity.entity_id: entity for entity in phase.entities}
        issues.extend(self._validate_objectives(phase, by_id))
        counts: dict[str, int] = {}
        for entity in phase.entities:
            counts[entity.entity_type] = counts.get(entity.entity_type, 0) + 1
            try:
                definition = self.catalog.get(entity.entity_type)
            except KeyError:
                issues.append(
                    PhaseValidationIssue(
                        "element.unknown_type",
                        IssueSeverity.ERROR,
                        f"Tipo de elemento desconhecido: {entity.entity_type}",
                        entity.entity_id,
                    )
                )
                continue
            issues.extend(self._validate_properties(entity, definition, phase))
            issues.extend(self._validate_references(entity, by_id))
            issues.extend(self._validate_rules(entity, by_id))

        issues.extend(self._validate_key_door_links(phase, by_id))

        if counts.get("start", 0) == 0:
            issues.append(PhaseValidationIssue("phase.no_start", IssueSeverity.WARNING, "A fase não possui ponto inicial."))
        elif counts.get("start", 0) > 1:
            issues.append(PhaseValidationIssue("phase.multiple_starts", IssueSeverity.WARNING, "A fase possui mais de um ponto inicial."))
        if counts.get("goal", 0) == 0:
            issues.append(PhaseValidationIssue("phase.no_goal", IssueSeverity.WARNING, "A fase ainda não possui uma chegada."))
        return PhaseValidationResult(tuple(issues))

    def _validate_properties(
        self,
        entity: PhaseEntity,
        definition: ElementDefinition,
        phase: PhaseDocument,
    ) -> list[PhaseValidationIssue]:
        issues: list[PhaseValidationIssue] = []
        for spec in definition.properties:
            if spec.required and spec.key not in entity.properties:
                issues.append(
                    PhaseValidationIssue(
                        "property.required",
                        IssueSeverity.ERROR,
                        f"Propriedade obrigatória ausente: {spec.key}",
                        entity.entity_id,
                    )
                )
                continue
            if spec.key not in entity.properties:
                continue
            value = entity.properties[spec.key]
            if not self._matches_type(value, spec.value_type):
                issues.append(
                    PhaseValidationIssue(
                        "property.type",
                        IssueSeverity.ERROR,
                        f"{spec.key} deve ser do tipo {spec.value_type}.",
                        entity.entity_id,
                    )
                )
                continue
            if spec.minimum is not None and isinstance(value, (int, float)) and value < spec.minimum:
                issues.append(
                    PhaseValidationIssue(
                        "property.minimum",
                        IssueSeverity.ERROR,
                        f"{spec.key} deve ser maior ou igual a {spec.minimum}.",
                        entity.entity_id,
                    )
                )
            if spec.choices and value not in spec.choices:
                issues.append(
                    PhaseValidationIssue(
                        "property.choice",
                        IssueSeverity.ERROR,
                        f"{spec.key} possui valor não permitido.",
                        entity.entity_id,
                    )
                )
            if spec.key == "color" and isinstance(value, str) and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                issues.append(
                    PhaseValidationIssue(
                        "property.color",
                        IssueSeverity.ERROR,
                        "color deve usar o formato hexadecimal #RRGGBB.",
                        entity.entity_id,
                    )
                )
            if spec.value_type == "array" and spec.key == "route":
                route_required = (
                    entity.entity_type == "moving_obstacle"
                    or (
                        entity.entity_type == "enemy"
                        and entity.properties.get("behavior", "patrol") == "patrol"
                    )
                )
                if route_required and len(value) < 2:
                    issues.append(
                        PhaseValidationIssue(
                            "route.too_short",
                            IssueSeverity.ERROR,
                            "A rota do obstáculo móvel precisa de pelo menos dois pontos.",
                            entity.entity_id,
                        )
                    )
                if route_required and len(value) >= 2:
                    valid_route_points = {
                        (float(point["x"]), float(point["y"]))
                        for point in value
                        if isinstance(point, dict)
                        and isinstance(point.get("x"), (int, float)) and not isinstance(point.get("x"), bool)
                        and isinstance(point.get("y"), (int, float)) and not isinstance(point.get("y"), bool)
                        and isfinite(point.get("x")) and isfinite(point.get("y"))
                    }
                    if len(valid_route_points) < 2:
                        issues.append(
                            PhaseValidationIssue(
                                "route.points_not_distinct",
                                IssueSeverity.ERROR,
                                "A rota precisa conter pelo menos dois pontos diferentes.",
                                entity.entity_id,
                            )
                        )
                for index, point in enumerate(value):
                    if (
                        not isinstance(point, dict)
                        or not isinstance(point.get("x"), (int, float))
                        or isinstance(point.get("x"), bool)
                        or not isinstance(point.get("y"), (int, float))
                        or isinstance(point.get("y"), bool)
                        or not isfinite(point.get("x"))
                        or not isfinite(point.get("y"))
                    ):
                        issues.append(
                            PhaseValidationIssue(
                                "route.invalid_point",
                                IssueSeverity.ERROR,
                                f"Ponto {index} da rota precisa conter coordenadas x/y finitas.",
                                entity.entity_id,
                            )
                        )
                        continue
                    if entity.entity_type in {"moving_obstacle", "enemy"}:
                        if entity.entity_type == "enemy":
                            raw_radius = entity.properties.get("radius", 0.4)
                            if (
                                isinstance(raw_radius, bool) or not isinstance(raw_radius, (int, float))
                                or not isfinite(raw_radius) or raw_radius <= 0
                            ):
                                continue
                            half_x = half_y = float(raw_radius)
                        else:
                            width = float(entity.properties.get("width", 1.0))
                            height = float(entity.properties.get("height", 1.0))
                            angle = entity.transform.rotation_radians
                            half_x = (width * abs(cos(angle)) + height * abs(sin(angle))) / 2.0
                            half_y = (width * abs(sin(angle)) + height * abs(cos(angle))) / 2.0
                        x, y = float(point["x"]), float(point["y"])
                        if (
                            x < half_x - 1e-9 or y < half_y - 1e-9
                            or x > phase.world_width - half_x + 1e-9
                            or y > phase.world_height - half_y + 1e-9
                        ):
                            issues.append(
                                PhaseValidationIssue(
                                    "route.out_of_bounds",
                                    IssueSeverity.ERROR,
                                    f"Ponto {index} da rota ultrapassa os limites seguros do obstáculo móvel.",
                                    entity.entity_id,
                                )
                            )
        if entity.entity_type == "enemy":
            fov = entity.properties.get("fov_degrees", 360.0)
            if isinstance(fov, bool) or not isinstance(fov, (int, float)) or not isfinite(fov) or not 0 <= fov <= 360:
                issues.append(
                    PhaseValidationIssue(
                        "enemy.fov_range",
                        IssueSeverity.ERROR,
                        "fov_degrees deve estar entre 0 e 360.",
                        entity.entity_id,
                    )
                )
        return issues

    def _validate_references(
        self,
        entity: PhaseEntity,
        by_id: dict[str, PhaseEntity],
    ) -> list[PhaseValidationIssue]:
        issues: list[PhaseValidationIssue] = []
        if entity.entity_type == "door":
            required_key = entity.properties.get("key_id", "")
            if required_key and not any(
                item.entity_type == "key"
                and item.properties.get("key_id", "main-key") == required_key
                for item in by_id.values()
            ):
                issues.append(
                    PhaseValidationIssue(
                        "reference.door_key",
                        IssueSeverity.ERROR,
                        f"A porta exige a chave {required_key!r}, mas nenhuma chave correspondente existe.",
                        entity.entity_id,
                    )
                )
        if entity.entity_type == "teleporter":
            target_id = entity.properties.get("target_entity_id")
            target = by_id.get(target_id) if isinstance(target_id, str) else None
            if target is None or target.entity_type != "teleporter" or target.entity_id == entity.entity_id:
                issues.append(
                    PhaseValidationIssue(
                        "reference.teleporter_target",
                        IssueSeverity.ERROR,
                        "Teletransportador precisa apontar para outro teletransportador existente.",
                        entity.entity_id,
                    )
                )
        if entity.entity_type == "enemy":
            behavior = entity.properties.get("behavior", "patrol")
            required_references = []
            if behavior == "pursue":
                required_references.append(("target_entity_id", "alvo"))
            elif behavior == "guard":
                required_references.extend((
                    ("target_entity_id", "alvo"),
                    ("guard_target_id", "objeto protegido"),
                ))
            for property_name, label in required_references:
                target_id = entity.properties.get(property_name)
                if not isinstance(target_id, str) or (target_id != "$agent" and target_id not in by_id):
                    issues.append(
                        PhaseValidationIssue(
                            "reference.enemy_target",
                            IssueSeverity.ERROR,
                            f"O inimigo precisa referenciar {label} existente.",
                            entity.entity_id,
                        )
                    )
        return issues

    def _validate_key_door_links(
        self,
        phase: PhaseDocument,
        by_id: dict[str, PhaseEntity],
    ) -> list[PhaseValidationIssue]:
        """Consistência chave/porta no documento salvo (D1/D2) — as mesmas
        checagens do caminho do editor (``service/grid_phase.py``),
        aplicadas aqui para fases salvas via ``_phases_save``.

        - chave sem COLLECT: sem ele a chave nunca entra no inventário
          (a coleta só existe dentro do ObjectiveSystem COLLECT) e nenhuma
          porta abre;
        - porta fechada sem ``key_id``: nasceria destrancada mas fechada e
          sem regra para abrir — parede permanente validada como fase OK;
        - porta fechada sem regra ``unlock_door``/``open_door`` mirando a
          si mesma: sem como abrir;
        - porta fechada sem ACTIVATE: a cadeia de vitória não inclui a
          abertura;
        - regra da própria porta citando outra chave ou mirando outra
          porta: inconsistência de par.

        Fora da cadeia: chave avulsa COM COLLECT é coletável legítimo
        (ex.: fragmento de mapa) e porta JÁ ABERTA não precisa de chave,
        regra nem ACTIVATE — ela não pode bloquear a vitória.
        """
        issues: list[PhaseValidationIssue] = []
        collect_targets = {
            objective.target_entity_id
            for objective in phase.objectives.objectives
            if objective.kind == ObjectiveKind.COLLECT
        }
        activate_targets = {
            objective.target_entity_id
            for objective in phase.objectives.objectives
            if objective.kind == ObjectiveKind.ACTIVATE
        }
        for entity in by_id.values():
            if entity.entity_type != "key":
                continue
            key_id = str(entity.properties.get("key_id", "main-key"))
            if entity.entity_id not in collect_targets:
                issues.append(PhaseValidationIssue(
                    "key.without_collect_objective",
                    IssueSeverity.ERROR,
                    f"A chave {key_id!r} não é alvo de nenhum objetivo COLLECT: "
                    "sem ele a chave nunca entra no inventário e nenhuma porta abre.",
                    entity.entity_id,
                ))
        for door in by_id.values():
            if door.entity_type != "door":
                continue
            key_id = str(door.properties.get("key_id", ""))
            is_open = bool(door.properties.get("is_open", False))
            if not key_id:
                if not is_open:
                    issues.append(PhaseValidationIssue(
                        "door.missing_key",
                        IssueSeverity.ERROR,
                        "A porta precisa declarar key_id: uma porta fechada sem "
                        "chave nasce destrancada mas fechada e sem como abrir.",
                        door.entity_id,
                    ))
                continue
            rules = door.properties.get("rules", [])
            has_door_action = False
            if isinstance(rules, list):
                for rule in rules:
                    if not isinstance(rule, dict):
                        continue
                    for condition in _iter_rule_conditions(rule.get("condition")):
                        if (
                            condition.get("type") == "has_item"
                            and condition.get("item_id") != key_id
                        ):
                            issues.append(PhaseValidationIssue(
                                "rule.door_key_mismatch",
                                IssueSeverity.ERROR,
                                f"Regra da porta cita a chave {condition.get('item_id')!r}, "
                                f"mas a porta exige {key_id!r}.",
                                door.entity_id,
                            ))
                    actions = rule.get("actions")
                    if not isinstance(actions, list):
                        continue
                    for action in actions:
                        if not isinstance(action, dict):
                            continue
                        if action.get("type") in {"open_door", "unlock_door"}:
                            if action.get("door_entity_id") != door.entity_id:
                                issues.append(PhaseValidationIssue(
                                    "rule.door_target",
                                    IssueSeverity.ERROR,
                                    "Regra da porta mira a porta "
                                    f"{action.get('door_entity_id')!r}, não a si mesma.",
                                    door.entity_id,
                                ))
                            else:
                                has_door_action = True
            if is_open:
                continue
            if not has_door_action:
                issues.append(PhaseValidationIssue(
                    "door.without_door_rule",
                    IssueSeverity.ERROR,
                    "A porta não tem nenhuma regra unlock_door/open_door: "
                    "não há como abri-la.",
                    door.entity_id,
                ))
            if door.entity_id not in activate_targets:
                issues.append(PhaseValidationIssue(
                    "door.without_activate_objective",
                    IssueSeverity.ERROR,
                    "A porta não é alvo de nenhum objetivo ACTIVATE: "
                    "a abertura não faz parte da cadeia de vitória.",
                    door.entity_id,
                ))
        return issues

    def _validate_objectives(
        self,
        phase: PhaseDocument,
        entities: dict[str, PhaseEntity],
    ) -> list[PhaseValidationIssue]:
        issues: list[PhaseValidationIssue] = []
        graph = phase.objectives
        objectives = {item.objective_id: item for item in graph.objectives}

        for objective in graph.objectives:
            if (
                isinstance(objective.duration_seconds, bool)
                or not isinstance(objective.duration_seconds, (int, float))
                or objective.duration_seconds < 0
                or not isfinite(objective.duration_seconds)
            ):
                issues.append(PhaseValidationIssue(
                    "objective.duration",
                    IssueSeverity.ERROR,
                    f"Objetivo {objective.objective_id}: duração inválida.",
                ))
            if objective.kind.value in {"reach", "collect", "activate", "eliminate", "avoid"}:
                target = entities.get(objective.target_entity_id or "")
                if target is None:
                    issues.append(PhaseValidationIssue(
                        "objective.target",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: alvo inexistente.",
                    ))
                elif objective.kind.value == "collect" and target.entity_type != "key":
                    issues.append(PhaseValidationIssue(
                        "objective.collect_target",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: alvo não é coletável.",
                    ))
            if objective.kind.value == "transport":
                if objective.target_entity_id not in entities:
                    issues.append(PhaseValidationIssue(
                        "objective.transport_item",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: item a transportar inexistente.",
                    ))
                if objective.destination_entity_id not in entities:
                    issues.append(PhaseValidationIssue(
                        "objective.transport_destination",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: destino inexistente.",
                    ))
            if objective.kind.value == "survive" and objective.duration_seconds <= 0:
                issues.append(PhaseValidationIssue(
                    "objective.survive_duration",
                    IssueSeverity.ERROR,
                    f"Objetivo {objective.objective_id}: duração de sobrevivência precisa ser positiva.",
                ))
            for condition in (*objective.preconditions, *objective.postconditions):
                if condition.condition_type not in {
                    "proximity", "event", "entity_state", "item_collected",
                    "door_open", "elapsed_time", "collision", "entity_dead",
                }:
                    issues.append(PhaseValidationIssue(
                        "objective.condition_type",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: condição desconhecida {condition.condition_type!r}.",
                    ))
                if condition.target_entity_id is not None and condition.target_entity_id not in entities:
                    issues.append(PhaseValidationIssue(
                        "objective.condition_target",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: referência de condição inexistente.",
                    ))
                if condition.condition_type == "elapsed_time" and (
                    condition.duration_seconds is None
                    or isinstance(condition.duration_seconds, bool)
                    or not isinstance(condition.duration_seconds, (int, float))
                    or not isfinite(condition.duration_seconds)
                    or condition.duration_seconds < 0
                ):
                    issues.append(PhaseValidationIssue(
                        "objective.condition_duration",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: duração da condição inválida.",
                    ))
                if condition.condition_type == "event" and not condition.event_name:
                    issues.append(PhaseValidationIssue(
                        "objective.condition_event",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: event_name obrigatório.",
                    ))
                if condition.condition_type == "proximity" and (
                    condition.radius is None
                    or isinstance(condition.radius, bool)
                    or not isinstance(condition.radius, (int, float))
                    or not isfinite(condition.radius)
                    or condition.radius <= 0
                ):
                    issues.append(PhaseValidationIssue(
                        "objective.condition_radius",
                        IssueSeverity.ERROR,
                        f"Objetivo {objective.objective_id}: raio de condição inválido.",
                    ))

        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(objective_id: str) -> None:
            if objective_id in visiting:
                raise ValueError(f"Ciclo de dependências detectado em {objective_id}.")
            if objective_id in visited:
                return
            visiting.add(objective_id)
            for prerequisite in objectives[objective_id].prerequisites:
                visit(prerequisite)
            visiting.remove(objective_id)
            visited.add(objective_id)

        try:
            for objective_id in objectives:
                visit(objective_id)
        except ValueError as exc:
            issues.append(PhaseValidationIssue(
                "objective.dependency_cycle",
                IssueSeverity.ERROR,
                str(exc),
            ))
        return issues

    def _validate_rules(
        self,
        entity: PhaseEntity,
        by_id: dict[str, PhaseEntity],
    ) -> list[PhaseValidationIssue]:
        issues: list[PhaseValidationIssue] = []
        rules = entity.properties.get("rules", [])
        if not isinstance(rules, list):
            return [PhaseValidationIssue(
                "rules.invalid",
                IssueSeverity.ERROR,
                "rules deve ser uma lista.",
                entity.entity_id,
            )]

        for index, rule in enumerate(rules):
            if not isinstance(rule, dict):
                issues.append(PhaseValidationIssue(
                    "rule.invalid",
                    IssueSeverity.ERROR,
                    f"Regra {index} precisa ser um objeto.",
                    entity.entity_id,
                ))
                continue
            condition = rule.get("condition")
            actions = rule.get("actions")
            if not isinstance(condition, dict) or not isinstance(actions, list) or not actions:
                issues.append(PhaseValidationIssue(
                    "rule.structure",
                    IssueSeverity.ERROR,
                    f"Regra {index} precisa de condition e uma lista actions não vazia.",
                    entity.entity_id,
                ))
                continue

            if "once" in rule and not isinstance(rule["once"], bool):
                issues.append(PhaseValidationIssue(
                    "rule.once",
                    IssueSeverity.ERROR,
                    f"Regra {index}: once precisa ser booleano.",
                    entity.entity_id,
                ))
            issues.extend(
                self._validate_rule_condition(
                    condition, index, entity.entity_id, by_id
                )
            )

            for action_index, action in enumerate(actions):
                if not isinstance(action, dict):
                    issues.append(PhaseValidationIssue(
                        "rule.action_invalid",
                        IssueSeverity.ERROR,
                        f"Ação {action_index} da regra {index} precisa ser um objeto.",
                        entity.entity_id,
                    ))
                    continue
                action_type = action.get("type")
                if action_type == "set_state":
                    if action.get("state") not in {"inactive", "active", "alert", "defeated", "completed"}:
                        issues.append(PhaseValidationIssue(
                            "rule.state",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: estado inválido.",
                            entity.entity_id,
                        ))
                elif action_type == "emit_event":
                    if not isinstance(action.get("event_name"), str) or not action.get("event_name"):
                        issues.append(PhaseValidationIssue(
                            "rule.event_action",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: event_name obrigatório.",
                            entity.entity_id,
                        ))
                    if not isinstance(action.get("payload", {}), dict):
                        issues.append(PhaseValidationIssue(
                            "rule.payload",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: payload precisa ser um objeto.",
                            entity.entity_id,
                        ))
                elif action_type == "open_door":
                    if "is_open" in action and not isinstance(action["is_open"], bool):
                        issues.append(PhaseValidationIssue(
                            "rule.door_state",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: is_open precisa ser booleano.",
                            entity.entity_id,
                        ))
                    if "proximity_radius" in action and (
                        isinstance(action["proximity_radius"], bool)
                        or not isinstance(action["proximity_radius"], (int, float))
                        or not isfinite(action["proximity_radius"])
                        or action["proximity_radius"] <= 0
                    ):
                        issues.append(PhaseValidationIssue(
                            "rule.door_proximity",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: proximity_radius precisa ser positivo e finito.",
                            entity.entity_id,
                        ))
                    door_id = action.get("door_entity_id")
                    if not isinstance(door_id, str) or door_id not in by_id or by_id[door_id].entity_type != "door":
                        issues.append(PhaseValidationIssue(
                            "rule.door_reference",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: porta referenciada inexistente.",
                            entity.entity_id,
                        ))
                elif action_type == "unlock_door":
                    # Fase E: destrancar sem abrir — mesma referência de porta.
                    door_id = action.get("door_entity_id")
                    if not isinstance(door_id, str) or door_id not in by_id or by_id[door_id].entity_type != "door":
                        issues.append(PhaseValidationIssue(
                            "rule.door_reference",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: porta referenciada inexistente.",
                            entity.entity_id,
                        ))
                elif action_type == "activate_entity":
                    if "enabled" in action and not isinstance(action["enabled"], bool):
                        issues.append(PhaseValidationIssue(
                            "rule.enabled",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: enabled precisa ser booleano.",
                            entity.entity_id,
                        ))
                    target_id = action.get("target_entity_id")
                    if not isinstance(target_id, str) or target_id not in by_id:
                        issues.append(PhaseValidationIssue(
                            "rule.entity_reference",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: entidade referenciada inexistente.",
                            entity.entity_id,
                        ))
                    # D10.2: desativar uma porta por regra autorada remove a
                    # porta (e o colisor) sem chave — atalho que furaria a
                    # cadeia chave/porta. Reativar (enabled=True) não furaria
                    # nada: a porta volta fechada e trancada.
                    elif (
                        action.get("enabled", True) is False
                        and by_id[target_id].entity_type == "door"
                    ):
                        issues.append(PhaseValidationIssue(
                            "rule.door_bypass",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: desativar uma porta por regra "
                            "remove a porta sem a chave.",
                            entity.entity_id,
                        ))
                elif action_type in {"pickup", "drop_carried"}:
                    pass
                elif action_type in {"push", "neutralize"}:
                    target_id = action.get("target_entity_id")
                    if not isinstance(target_id, str) or target_id not in by_id:
                        issues.append(PhaseValidationIssue(
                            "rule.interaction_reference",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: alvo de interação inexistente.",
                            entity.entity_id,
                        ))
                    # D10.2: neutralizar uma porta remove a porta (e o
                    # colisor) sem chave — mesmo atalho do activate_entity.
                    elif (
                        action_type == "neutralize"
                        and by_id[target_id].entity_type == "door"
                    ):
                        issues.append(PhaseValidationIssue(
                            "rule.door_bypass",
                            IssueSeverity.ERROR,
                            f"Ação {action_index}: neutralizar uma porta "
                            "remove a porta sem a chave.",
                            entity.entity_id,
                        ))
                    if action_type == "push":
                        impulse = action.get("impulse", 1.0)
                        if (
                            isinstance(impulse, bool)
                            or not isinstance(impulse, (int, float))
                            or not isfinite(impulse)
                            or impulse < 0
                        ):
                            issues.append(PhaseValidationIssue(
                                "rule.push_impulse",
                                IssueSeverity.ERROR,
                                f"Ação {action_index}: impulse deve ser finito e não negativo.",
                                entity.entity_id,
                            ))
                else:
                    issues.append(PhaseValidationIssue(
                        "rule.action_type",
                        IssueSeverity.ERROR,
                        f"Ação {action_index}: tipo de ação desconhecido.",
                        entity.entity_id,
                    ))
        return issues

    @staticmethod
    def _validate_rule_condition(
        condition: dict[str, Any],
        index: int,
        entity_id: str,
        by_id: dict[str, Any],
    ) -> list[PhaseValidationIssue]:
        """Valida uma condição de regra, recursivamente para ``all`` (Fase E)."""
        issues: list[PhaseValidationIssue] = []
        condition_type = condition.get("type")
        if condition_type == "proximity":
            target_id = condition.get("target_entity_id")
            radius = condition.get("radius")
            if (
                not isinstance(target_id, str)
                or (target_id != "$agent" and target_id not in by_id)
            ):
                issues.append(PhaseValidationIssue(
                    "rule.target",
                    IssueSeverity.ERROR,
                    f"Regra {index}: alvo de proximidade inexistente.",
                    entity_id,
                ))
            if (
                not isinstance(radius, (int, float))
                or isinstance(radius, bool)
                or not isfinite(radius)
                or radius <= 0
            ):
                issues.append(PhaseValidationIssue(
                    "rule.radius",
                    IssueSeverity.ERROR,
                    f"Regra {index}: raio de proximidade inválido.",
                    entity_id,
                ))
        elif condition_type == "has_item":
            if not isinstance(condition.get("item_id"), str) or not condition.get("item_id"):
                issues.append(PhaseValidationIssue(
                    "rule.inventory_item",
                    IssueSeverity.ERROR,
                    f"Regra {index}: item_id obrigatório para has_item.",
                    entity_id,
                ))
        elif condition_type == "event":
            source_id = condition.get("source_entity_id")
            if source_id is not None and (
                not isinstance(source_id, str) or source_id not in by_id
            ):
                issues.append(PhaseValidationIssue(
                    "rule.event_source",
                    IssueSeverity.ERROR,
                    f"Regra {index}: origem do evento inexistente.",
                    entity_id,
                ))
            if not isinstance(condition.get("event_name"), str) or not condition.get("event_name"):
                issues.append(PhaseValidationIssue(
                    "rule.event",
                    IssueSeverity.ERROR,
                    f"Regra {index}: event_name obrigatório.",
                    entity_id,
                ))
        elif condition_type == "all":
            subconditions = condition.get("conditions")
            if not isinstance(subconditions, list) or not subconditions:
                issues.append(PhaseValidationIssue(
                    "rule.condition_all",
                    IssueSeverity.ERROR,
                    f"Regra {index}: all exige uma lista não vazia de conditions.",
                    entity_id,
                ))
            else:
                for subcondition in subconditions:
                    if not isinstance(subcondition, dict):
                        issues.append(PhaseValidationIssue(
                            "rule.condition_all",
                            IssueSeverity.ERROR,
                            f"Regra {index}: subcondição de all precisa ser um objeto.",
                            entity_id,
                        ))
                        continue
                    issues.extend(
                        PhaseValidator._validate_rule_condition(
                            subcondition, index, entity_id, by_id
                        )
                    )
        else:
            issues.append(PhaseValidationIssue(
                "rule.condition_type",
                IssueSeverity.ERROR,
                f"Regra {index}: condição desconhecida.",
                entity_id,
            ))
        return issues

    @staticmethod
    def _matches_type(value: Any, value_type: str) -> bool:
        if value_type == "number":
            return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)
        if value_type == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if value_type == "boolean":
            return isinstance(value, bool)
        if value_type == "string":
            return isinstance(value, str)
        if value_type == "array":
            return isinstance(value, list)
        if value_type == "object":
            return isinstance(value, dict)
        return False
