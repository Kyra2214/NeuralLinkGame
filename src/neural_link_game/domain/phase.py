"""Modelo de dados versionado para fases editáveis."""

from dataclasses import dataclass, field
from json import dumps
from math import isfinite
from typing import Any

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import ObjectiveGraph


@dataclass(slots=True)
class PhaseLayer:
    layer_id: str
    name: str
    order: int = 0
    visible: bool = True
    locked: bool = False

    def __post_init__(self) -> None:
        if not self.layer_id or not self.layer_id.strip():
            raise ValueError("layer_id não pode ser vazio.")
        if self.group_id is not None and (
            not isinstance(self.group_id, str) or not self.group_id.strip()
        ):
            raise ValueError("group_id deve ser nulo ou um texto não vazio.")
        if not self.name or not self.name.strip():
            raise ValueError("O nome da camada não pode ser vazio.")


@dataclass(slots=True)
class PhaseEntity:
    entity_id: str
    entity_type: str
    transform: Transform2D = Transform2D()
    layer_id: str = "default"
    properties: dict[str, Any] = field(default_factory=dict)
    group_id: str | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not self.entity_id or not self.entity_id.strip():
            raise ValueError("entity_id não pode ser vazio.")
        if not self.entity_type or not self.entity_type.strip():
            raise ValueError("entity_type não pode ser vazio.")
        if not self.layer_id or not self.layer_id.strip():
            raise ValueError("layer_id não pode ser vazio.")
        if not isinstance(self.properties, dict):
            raise ValueError("properties deve ser um objeto.")
        for key in ("radius", "width", "height"):
            if key in self.properties:
                value = self.properties[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(f"{key} deve ser numérico.")
                if not isfinite(value) or value <= 0:
                    raise ValueError(f"{key} deve ser positivo e finito.")
        if "color" in self.properties and (
            not isinstance(self.properties["color"], str) or not self.properties["color"]
        ):
            raise ValueError("color deve ser um texto não vazio.")
        try:
            dumps(self.properties, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Propriedades não serializáveis em JSON: {exc}") from exc


@dataclass(slots=True)
class PhaseDocument:
    phase_id: str
    name: str
    width_cells: int = 40
    height_cells: int = 30
    cell_width: float = 1.0
    cell_height: float = 1.0
    revision: int = 1
    schema_version: int = 1
    layers: list[PhaseLayer] = field(default_factory=lambda: [PhaseLayer("default", "Default")])
    entities: list[PhaseEntity] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    objectives: ObjectiveGraph = field(default_factory=ObjectiveGraph)

    def __post_init__(self) -> None:
        self.validate()

    @property
    def world_width(self) -> float:
        return self.width_cells * self.cell_width

    @property
    def world_height(self) -> float:
        return self.height_cells * self.cell_height

    def validate(self) -> None:
        if not self.phase_id or not self.phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        if not self.name or not self.name.strip():
            raise ValueError("O nome da fase não pode ser vazio.")
        if isinstance(self.schema_version, bool) or not isinstance(self.schema_version, int) or self.schema_version != 1:
            raise ValueError("Versão de schema da fase não suportada.")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision deve ser um inteiro maior ou igual a 1.")
        if isinstance(self.width_cells, bool) or not isinstance(self.width_cells, int):
            raise ValueError("width_cells deve ser inteiro.")
        if isinstance(self.height_cells, bool) or not isinstance(self.height_cells, int):
            raise ValueError("height_cells deve ser inteiro.")
        if self.width_cells < 1 or self.height_cells < 1:
            raise ValueError("As dimensões da fase devem ser positivas.")
        if not isfinite(self.cell_width) or not isfinite(self.cell_height):
            raise ValueError("O tamanho da célula deve ser finito.")
        if self.cell_width <= 0 or self.cell_height <= 0:
            raise ValueError("O tamanho da célula deve ser positivo.")

        layer_ids = [layer.layer_id for layer in self.layers]
        if len(layer_ids) != len(set(layer_ids)):
            raise ValueError("Existem IDs de camada duplicados.")
        if not layer_ids:
            raise ValueError("A fase precisa ter pelo menos uma camada.")
        entity_ids = [entity.entity_id for entity in self.entities]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("Existem IDs de entidade duplicados.")
        known_layers = set(layer_ids)
        self.objectives.validate_structure()
        for entity in self.entities:
            entity.validate()
            if entity.layer_id not in known_layers:
                raise ValueError(
                    f"A entidade {entity.entity_id!r} referencia camada inexistente."
                )

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "phase_id": self.phase_id,
            "name": self.name,
            "revision": self.revision,
            "schema_version": self.schema_version,
            "size": {
                "width_cells": self.width_cells,
                "height_cells": self.height_cells,
                "cell_width": self.cell_width,
                "cell_height": self.cell_height,
            },
            "layers": [
                {
                    "layer_id": layer.layer_id,
                    "name": layer.name,
                    "order": layer.order,
                    "visible": layer.visible,
                    "locked": layer.locked,
                }
                for layer in self.layers
            ],
            "entities": [
                {
                    "entity_id": entity.entity_id,
                    "entity_type": entity.entity_type,
                    "layer_id": entity.layer_id,
                    "transform": {
                        "position": {
                            "x": entity.transform.position.x,
                            "y": entity.transform.position.y,
                        },
                        "rotation_radians": entity.transform.rotation_radians,
                        "scale": {
                            "x": entity.transform.scale.x,
                            "y": entity.transform.scale.y,
                        },
                    },
                    "properties": entity.properties,
                    "group_id": entity.group_id,
                }
                for entity in self.entities
            ],
            "metadata": self.metadata,
            "objectives": self.objectives.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PhaseDocument":
        if not isinstance(data, dict):
            raise ValueError("Documento de fase deve ser um objeto.")
        size = data.get("size", {})
        layers = [
            PhaseLayer(
                layer_id=item["layer_id"],
                name=item["name"],
                order=item.get("order", 0),
                visible=item.get("visible", True),
                locked=item.get("locked", False),
            )
            for item in data.get("layers", [])
        ]
        entities: list[PhaseEntity] = []
        for item in data.get("entities", []):
            transform_data = item.get("transform", {})
            position = transform_data.get("position", {})
            scale = transform_data.get("scale", {})
            transform = Transform2D(
                position=Vector2(position.get("x", 0.0), position.get("y", 0.0)),
                rotation_radians=transform_data.get("rotation_radians", 0.0),
                scale=Vector2(scale.get("x", 1.0), scale.get("y", 1.0)),
            )
            entities.append(
                PhaseEntity(
                    entity_id=item["entity_id"],
                    entity_type=item["entity_type"],
                    transform=transform,
                    layer_id=item.get("layer_id", "default"),
                    properties=dict(item.get("properties", {})),
                    group_id=item.get("group_id"),
                )
            )
        return cls(
            phase_id=data["phase_id"],
            name=data["name"],
            width_cells=size.get("width_cells", 40),
            height_cells=size.get("height_cells", 30),
            cell_width=size.get("cell_width", 1.0),
            cell_height=size.get("cell_height", 1.0),
            revision=data.get("revision", 1),
            schema_version=data.get("schema_version", 1),
            layers=layers,
            entities=entities,
            metadata=dict(data.get("metadata", {})),
            objectives=ObjectiveGraph.from_dict(data.get("objectives")),
        )
