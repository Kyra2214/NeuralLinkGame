"""Modelo de edição independente da interface gráfica."""

from copy import deepcopy
from math import ceil, cos, hypot, isfinite, sin, atan2
from typing import Any, Callable
from uuid import uuid4

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity, PhaseLayer
from neural_link_game.domain.objectives import ObjectiveGraph
from neural_link_game.editor.commands import PhaseSnapshotCommand, create_snapshot_command
from neural_link_game.persistence.phase_repository import FilePhaseRepository


IdFactory = Callable[[], str]


class PhaseEditorModel:
    def __init__(
        self,
        phase: PhaseDocument | None = None,
        *,
        id_factory: IdFactory | None = None,
    ) -> None:
        self.phase = phase or PhaseDocument(phase_id=uuid4().hex, name="Untitled")
        self.phase.validate()
        self._id_factory = id_factory or (lambda: uuid4().hex)
        self.selected_ids: set[str] = set()
        self.active_layer_id = self.phase.layers[0].layer_id
        self.snap_to_grid = True
        self._clipboard: list[PhaseEntity] = []
        self._undo_stack: list[PhaseSnapshotCommand] = []
        self._redo_stack: list[PhaseSnapshotCommand] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def select(self, entity_id: str, *, additive: bool = False) -> None:
        if not any(entity.entity_id == entity_id for entity in self.phase.entities):
            self.selected_ids.clear()
            return
        if not additive:
            self.selected_ids.clear()
        self.selected_ids.add(entity_id)

    def select_many(self, entity_ids: list[str] | tuple[str, ...]) -> None:
        known = {entity.entity_id for entity in self.phase.entities}
        self.selected_ids = set(entity_ids).intersection(known)

    def clear_selection(self) -> None:
        self.selected_ids.clear()

    def place_entity(
        self,
        entity_type: str,
        position: Vector2,
        *,
        properties: dict[str, Any] | None = None,
        layer_id: str | None = None,
    ) -> str:
        target = self._snap(position) if self.snap_to_grid else position
        entity_id = self._id_factory()
        target_layer_id = layer_id or self.active_layer_id
        if self._find_layer(self.phase, target_layer_id).locked:
            raise ValueError("A camada ativa está bloqueada.")
        entity = PhaseEntity(
            entity_id=entity_id,
            entity_type=entity_type,
            transform=Transform2D(position=target),
            layer_id=target_layer_id,
            properties=deepcopy(properties or {}),
        )
        self._edit(
            "Place entity",
            lambda phase: phase.entities.append(entity),
        )
        self.select(entity_id)
        return entity_id

    def move_selected(self, delta: Vector2) -> None:
        if not self._editable_selected_ids():
            return
        self._edit(
            "Move entities",
            lambda phase: self._mutate_selected(
                phase,
                lambda entity: self._set_transform(
                    entity,
                    position=entity.transform.position + delta,
                ),
            ),
        )

    def rotate_selected(self, radians: float) -> None:
        if not isfinite(radians):
            raise ValueError("O ângulo deve ser finito.")
        if not self._editable_selected_ids():
            return
        self._edit(
            "Rotate entities",
            lambda phase: self._mutate_selected(
                phase,
                lambda entity: self._set_transform(
                    entity,
                    rotation_radians=entity.transform.rotation_radians + radians,
                ),
            ),
        )

    def delete_selected(self) -> None:
        if not self.selected_ids:
            return
        deleted = self._editable_selected_ids()
        if not deleted:
            return
        self._edit(
            "Delete entities",
            lambda phase: setattr(
                phase,
                "entities",
                [entity for entity in phase.entities if entity.entity_id not in deleted],
            ),
        )
        self.selected_ids.difference_update(deleted)

    def duplicate_selected(self, offset: Vector2 = Vector2(1.0, 1.0)) -> tuple[str, ...]:
        originals = [
            deepcopy(entity)
            for entity in self.phase.entities
            if entity.entity_id in self._editable_selected_ids()
        ]
        if not originals:
            return ()
        duplicates: list[PhaseEntity] = []
        for original in originals:
            duplicate = deepcopy(original)
            duplicate.entity_id = self._id_factory()
            duplicate.transform = self._set_transform(
                duplicate,
                position=duplicate.transform.position + offset,
            )
            duplicates.append(duplicate)
        if len(duplicates) > 1 or any(original.group_id is not None for original in originals):
            duplicate_group_id = self._id_factory()
            for duplicate in duplicates:
                duplicate.group_id = duplicate_group_id
        self._edit(
            "Duplicate entities",
            lambda phase: phase.entities.extend(duplicates),
        )
        self.select_many([entity.entity_id for entity in duplicates])
        return tuple(entity.entity_id for entity in duplicates)

    def group_selected(self) -> str | None:
        selected = self._editable_selected_ids()
        if len(selected) < 2:
            return None
        group_id = self._id_factory()

        def mutate(phase: PhaseDocument) -> None:
            for entity in phase.entities:
                if entity.entity_id in selected:
                    entity.group_id = group_id

        self._edit("Group entities", mutate)
        return group_id

    def ungroup_selected(self) -> None:
        selected = self._editable_selected_ids()
        if not selected:
            return

        def mutate(phase: PhaseDocument) -> None:
            for entity in phase.entities:
                if entity.entity_id in selected:
                    entity.group_id = None

        self._edit("Ungroup entities", mutate)

    def select_group(self, group_id: str) -> None:
        self.select_many([
            entity.entity_id
            for entity in self.phase.entities
            if entity.group_id == group_id
        ])

    def copy_selected(self) -> int:
        self._clipboard = [
            deepcopy(entity)
            for entity in self.phase.entities
            if entity.entity_id in self.selected_ids
        ]
        return len(self._clipboard)

    def paste(self, offset: Vector2 = Vector2(1.0, 1.0)) -> tuple[str, ...]:
        if not self._clipboard:
            return ()
        pasted: list[PhaseEntity] = []
        active_layer = self._find_layer(self.phase, self.active_layer_id)
        if active_layer.locked:
            raise ValueError("A camada ativa está bloqueada.")
        for original in self._clipboard:
            entity = deepcopy(original)
            entity.entity_id = self._id_factory()
            entity.layer_id = self.active_layer_id
            self._set_transform(entity, position=entity.transform.position + offset)
            pasted.append(entity)
        if len(pasted) > 1 or any(entity.group_id is not None for entity in pasted):
            pasted_group_id = self._id_factory()
            for entity in pasted:
                entity.group_id = pasted_group_id
        self._edit("Paste entities", lambda phase: phase.entities.extend(pasted))
        self.select_many([entity.entity_id for entity in pasted])
        return tuple(entity.entity_id for entity in pasted)

    def draw_path(
        self,
        entity_type: str,
        start: Vector2,
        end: Vector2,
        *,
        spacing: float = 1.0,
        properties: dict[str, Any] | None = None,
    ) -> tuple[str, ...]:
        if entity_type not in {"path", "wall"}:
            raise ValueError("A ferramenta de desenho aceita somente path ou wall.")
        if (
            isinstance(spacing, bool) or not isinstance(spacing, (int, float))
            or not isfinite(spacing) or spacing <= 0
        ):
            raise ValueError("spacing deve ser positivo e finito.")
        delta = end - start
        distance = hypot(delta.x, delta.y)
        count = max(1, ceil(distance / float(spacing)))
        segment_length = distance / count if distance > 1e-9 else float(spacing)
        angle = atan2(delta.y, delta.x) if distance > 1e-9 else 0.0
        layer = self._find_layer(self.phase, self.active_layer_id)
        if layer.locked:
            raise ValueError("A camada ativa está bloqueada.")
        base_properties = deepcopy(properties or {})
        base_properties.setdefault("width", segment_length)
        base_properties.setdefault("height", 0.25)
        created: list[PhaseEntity] = []
        for index in range(count):
            ratio = (index + 0.5) / count
            position = Vector2(
                start.x + delta.x * ratio,
                start.y + delta.y * ratio,
            )
            if self.snap_to_grid:
                position = self._snap(position)
            created.append(PhaseEntity(
                entity_id=self._id_factory(),
                entity_type=entity_type,
                transform=Transform2D(position=position, rotation_radians=angle),
                layer_id=self.active_layer_id,
                properties=deepcopy(base_properties),
            ))
        self._edit(
            f"Draw {entity_type} path",
            lambda phase: phase.entities.extend(created),
        )
        self.select_many([item.entity_id for item in created])
        return tuple(item.entity_id for item in created)

    def set_patrol_route(
        self,
        entity_id: str,
        points: list[dict[str, float]],
    ) -> None:
        entity = self._find_entity(self.phase, entity_id)
        if entity.entity_type not in {"moving_obstacle", "enemy"}:
            raise ValueError("Somente obstáculos móveis e inimigos possuem rota de patrulha.")
        if len(points) < 2:
            raise ValueError("Uma rota precisa de pelo menos dois pontos.")
        normalized: list[dict[str, float]] = []
        for point in points:
            if not isinstance(point, dict):
                raise ValueError("Cada ponto da rota deve ser um objeto x/y.")
            x, y = point.get("x"), point.get("y")
            if (
                isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x)
                or isinstance(y, bool) or not isinstance(y, (int, float)) or not isfinite(y)
            ):
                raise ValueError("As coordenadas da rota devem ser finitas.")
            normalized.append({"x": float(x), "y": float(y)})
        self.set_property(entity_id, "route", normalized)

    def align_selected(self, alignment: str) -> None:
        selected_ids = self._editable_selected_ids()
        if len(selected_ids) < 2:
            return
        valid = {"left", "right", "top", "bottom", "center_x", "center_y"}
        if alignment not in valid:
            raise ValueError(f"Alinhamento inválido: {alignment}")
        entities = [item for item in self.phase.entities if item.entity_id in selected_ids]
        bounds = {item.entity_id: self._entity_bounds(item) for item in entities}
        if alignment == "left":
            target = min(value[0] for value in bounds.values())
            coordinate = lambda value: target + (value[2] - value[0]) / 2
            axis = "x"
        elif alignment == "right":
            target = max(value[2] for value in bounds.values())
            coordinate = lambda value: target - (value[2] - value[0]) / 2
            axis = "x"
        elif alignment == "top":
            target = min(value[1] for value in bounds.values())
            coordinate = lambda value: target + (value[3] - value[1]) / 2
            axis = "y"
        elif alignment == "bottom":
            target = max(value[3] for value in bounds.values())
            coordinate = lambda value: target - (value[3] - value[1]) / 2
            axis = "y"
        elif alignment == "center_x":
            target = (min(value[0] for value in bounds.values()) + max(value[2] for value in bounds.values())) / 2
            coordinate = lambda value: target
            axis = "x"
        else:
            target = (min(value[1] for value in bounds.values()) + max(value[3] for value in bounds.values())) / 2
            coordinate = lambda value: target
            axis = "y"

        def mutate(phase: PhaseDocument) -> None:
            for entity in phase.entities:
                if entity.entity_id not in selected_ids:
                    continue
                left, top, right, bottom = self._entity_bounds(entity)
                position = entity.transform.position
                next_value = coordinate((left, top, right, bottom))
                self._set_transform(
                    entity,
                    position=Vector2(next_value, position.y) if axis == "x"
                    else Vector2(position.x, next_value),
                )
        self._edit(f"Align entities: {alignment}", mutate)

    def distribute_selected(self, axis: str) -> None:
        selected_ids = self._editable_selected_ids()
        if len(selected_ids) < 3:
            return
        if axis not in {"x", "y"}:
            raise ValueError("axis deve ser 'x' ou 'y'.")
        entities = [item for item in self.phase.entities if item.entity_id in selected_ids]
        entities.sort(key=lambda item: item.transform.position.x if axis == "x" else item.transform.position.y)
        bounds = {item.entity_id: self._entity_bounds(item) for item in entities}
        start = bounds[entities[0].entity_id][0 if axis == "x" else 1]
        end = bounds[entities[-1].entity_id][2 if axis == "x" else 3]
        sizes = [
            (bounds[item.entity_id][2] - bounds[item.entity_id][0])
            if axis == "x" else
            (bounds[item.entity_id][3] - bounds[item.entity_id][1])
            for item in entities
        ]
        gap = (end - start - sum(sizes)) / (len(entities) - 1)
        positions: dict[str, float] = {}
        cursor = start
        for item, size in zip(entities, sizes):
            positions[item.entity_id] = cursor + size / 2
            cursor += size + gap

        def mutate(phase: PhaseDocument) -> None:
            for entity in phase.entities:
                if entity.entity_id not in positions:
                    continue
                value = positions[entity.entity_id]
                old = entity.transform.position
                self._set_transform(
                    entity,
                    position=Vector2(value, old.y) if axis == "x" else Vector2(old.x, value),
                )
        self._edit(f"Distribute entities: {axis}", mutate)

    @staticmethod
    def _entity_bounds(entity: PhaseEntity) -> tuple[float, float, float, float]:
        properties = entity.properties
        if "width" in properties or "height" in properties:
            half_width = float(properties.get("width", 1.0)) * abs(entity.transform.scale.x) / 2
            half_height = float(properties.get("height", 1.0)) * abs(entity.transform.scale.y) / 2
            angle = entity.transform.rotation_radians
            extent_x = abs(cos(angle)) * half_width + abs(sin(angle)) * half_height
            extent_y = abs(sin(angle)) * half_width + abs(cos(angle)) * half_height
        else:
            radius = float(properties.get("radius", 0.5)) * max(
                abs(entity.transform.scale.x), abs(entity.transform.scale.y)
            )
            extent_x = radius
            extent_y = radius
        x, y = entity.transform.position.x, entity.transform.position.y
        return x - extent_x, y - extent_y, x + extent_x, y + extent_y

    def instantiate_entities(
        self,
        source_entities: list[PhaseEntity] | tuple[PhaseEntity, ...],
        *,
        offset: Vector2 = Vector2(1.0, 1.0),
    ) -> tuple[str, ...]:
        if not source_entities:
            return ()
        if self._find_layer(self.phase, self.active_layer_id).locked:
            raise ValueError("A camada ativa está bloqueada.")
        id_map = {item.entity_id: self._id_factory() for item in source_entities}
        group_map: dict[str, str] = {}
        duplicates: list[PhaseEntity] = []

        def remap_references(value):
            if isinstance(value, dict):
                result = {}
                for key, item in value.items():
                    if isinstance(item, str) and key in {
                        "target_entity_id", "door_entity_id", "source_entity_id",
                        "guard_target_id", "protected_entity_id",
                    }:
                        result[key] = id_map.get(item, item)
                    else:
                        result[key] = remap_references(item)
                return result
            if isinstance(value, list):
                return [remap_references(item) for item in value]
            return deepcopy(value)

        for original in source_entities:
            duplicate = deepcopy(original)
            duplicate.entity_id = id_map[original.entity_id]
            duplicate.layer_id = self.active_layer_id
            duplicate.transform = self._set_transform(
                duplicate,
                position=duplicate.transform.position + offset,
            )
            if duplicate.group_id is not None:
                if duplicate.group_id not in group_map:
                    group_map[duplicate.group_id] = self._id_factory()
                duplicate.group_id = group_map[duplicate.group_id]
            duplicate.properties = remap_references(duplicate.properties)
            duplicates.append(duplicate)

        self._edit(
            "Instantiate prefab",
            lambda phase: phase.entities.extend(duplicates),
        )
        self.select_many([item.entity_id for item in duplicates])
        return tuple(item.entity_id for item in duplicates)

    def set_transform(self, entity_id: str, transform: Transform2D) -> None:
        def mutate(phase: PhaseDocument) -> None:
            entity = self._find_entity(phase, entity_id)
            if self._find_layer(phase, entity.layer_id).locked:
                raise ValueError("A camada da entidade está bloqueada.")
            entity.transform = transform

        self._edit("Set entity transform", mutate)

    def set_properties(self, entity_id: str, properties: dict[str, Any]) -> None:
        def mutate(phase: PhaseDocument) -> None:
            entity = self._find_entity(phase, entity_id)
            if self._find_layer(phase, entity.layer_id).locked:
                raise ValueError("A camada da entidade está bloqueada.")
            entity.properties = deepcopy(properties)

        self._edit("Set entity properties", mutate)

    def set_metadata(self, key: str, value: Any) -> None:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("A chave de metadata não pode ser vazia.")
        copied = deepcopy(value)
        self._edit(
            f"Set phase metadata: {key}",
            lambda phase: phase.metadata.__setitem__(key, copied),
        )

    def set_property(self, entity_id: str, key: str, value: Any) -> None:
        if not key:
            raise ValueError("A chave da propriedade não pode ser vazia.")

        def mutate(phase: PhaseDocument) -> None:
            entity = self._find_entity(phase, entity_id)
            if self._find_layer(phase, entity.layer_id).locked:
                raise ValueError("A camada da entidade está bloqueada.")
            entity.properties[key] = deepcopy(value)

        self._edit("Set entity property", mutate)

    def add_layer(self, name: str, *, layer_id: str | None = None) -> str:
        new_id = layer_id or self._id_factory()
        layer = PhaseLayer(new_id, name, order=len(self.phase.layers))
        self._edit("Add layer", lambda phase: phase.layers.append(layer))
        self.active_layer_id = new_id
        return new_id

    def set_layer_visibility(self, layer_id: str, visible: bool) -> None:
        self._edit(
            "Change layer visibility",
            lambda phase: setattr(
                self._find_layer(phase, layer_id),
                "visible",
                bool(visible),
            ),
        )

    def set_layer_locked(self, layer_id: str, locked: bool) -> None:
        self._edit(
            "Change layer lock",
            lambda phase: setattr(
                self._find_layer(phase, layer_id),
                "locked",
                bool(locked),
            ),
        )

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        command = self._undo_stack.pop()
        self.phase = command.undo()
        self._redo_stack.append(command)
        self.selected_ids.intersection_update(
            entity.entity_id for entity in self.phase.entities
        )
        self._normalize_active_layer()
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        command = self._redo_stack.pop()
        self.phase = command.redo()
        self._undo_stack.append(command)
        self.selected_ids.intersection_update(
            entity.entity_id for entity in self.phase.entities
        )
        self._normalize_active_layer()
        return True

    def set_objective_graph(self, graph: ObjectiveGraph) -> None:
        graph.validate_structure()
        self._edit("Edit objective graph", lambda phase: setattr(phase, "objectives", deepcopy(graph)))

    def save(self, repository: FilePhaseRepository):
        return repository.save(self.phase)

    @classmethod
    def open(
        cls,
        repository: FilePhaseRepository,
        phase_id: str,
        *,
        id_factory: IdFactory | None = None,
    ) -> "PhaseEditorModel":
        return cls(repository.load(phase_id), id_factory=id_factory)

    def _edit(self, description: str, operation: Callable[[PhaseDocument], None]) -> None:
        before = deepcopy(self.phase)
        try:
            operation(self.phase)
            self.phase.revision += 1
            self.phase.validate()
        except Exception:
            self.phase = before
            raise
        after = deepcopy(self.phase)
        self._undo_stack.append(create_snapshot_command(description, before, after))
        self._redo_stack.clear()

    def _snap(self, position: Vector2) -> Vector2:
        x = round(position.x / self.phase.cell_width) * self.phase.cell_width
        y = round(position.y / self.phase.cell_height) * self.phase.cell_height
        return Vector2(x, y)

    @staticmethod
    def _set_transform(
        entity: PhaseEntity,
        *,
        position: Vector2 | None = None,
        rotation_radians: float | None = None,
    ) -> Transform2D:
        entity.transform = Transform2D(
            position=position or entity.transform.position,
            rotation_radians=(
                entity.transform.rotation_radians
                if rotation_radians is None
                else rotation_radians
            ),
            scale=entity.transform.scale,
        )
        return entity.transform

    def _mutate_selected(self, phase: PhaseDocument, operation) -> None:
        for entity in phase.entities:
            if (
                entity.entity_id in self.selected_ids
                and not self._find_layer(phase, entity.layer_id).locked
            ):
                operation(entity)

    def _normalize_active_layer(self) -> None:
        if not any(layer.layer_id == self.active_layer_id for layer in self.phase.layers):
            self.active_layer_id = self.phase.layers[0].layer_id

    def _editable_selected_ids(self) -> set[str]:
        return {
            entity.entity_id
            for entity in self.phase.entities
            if entity.entity_id in self.selected_ids
            and not self._find_layer(self.phase, entity.layer_id).locked
        }

    @staticmethod
    def _find_entity(phase: PhaseDocument, entity_id: str) -> PhaseEntity:
        for entity in phase.entities:
            if entity.entity_id == entity_id:
                return entity
        raise KeyError(f"Entidade não encontrada: {entity_id}")

    @staticmethod
    def _find_layer(phase: PhaseDocument, layer_id: str) -> PhaseLayer:
        for layer in phase.layers:
            if layer.layer_id == layer_id:
                return layer
        raise KeyError(f"Camada não encontrada: {layer_id}")
