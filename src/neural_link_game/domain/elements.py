"""Catálogo de domínio para tipos de elementos de fase."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from neural_link_game.core.coordinates import Vector2

from neural_link_game.domain.phase import PhaseEntity


@dataclass(frozen=True, slots=True)
class PropertySpec:
    key: str
    value_type: str
    required: bool = False
    default: Any = None
    minimum: float | None = None
    choices: tuple[Any, ...] = ()


@dataclass(frozen=True, slots=True)
class ElementDefinition:
    entity_type: str
    label: str
    category: str
    shape: str
    preview_color: str
    properties: tuple[PropertySpec, ...] = ()
    supports_rotation: bool = True

    def default_properties(self) -> dict[str, Any]:
        return {
            spec.key: deepcopy(spec.default)
            for spec in self.properties
            if spec.default is not None
        }


class ElementCatalog:
    def __init__(self, definitions: tuple[ElementDefinition, ...] | None = None) -> None:
        self._definitions: dict[str, ElementDefinition] = {}
        for definition in definitions or builtin_elements():
            self.register(definition)

    def register(self, definition: ElementDefinition) -> None:
        if not definition.entity_type or definition.entity_type in self._definitions:
            raise ValueError(f"Tipo de elemento vazio ou duplicado: {definition.entity_type!r}")
        self._definitions[definition.entity_type] = definition

    def get(self, entity_type: str) -> ElementDefinition:
        try:
            return self._definitions[entity_type]
        except KeyError as exc:
            raise KeyError(f"Tipo de elemento desconhecido: {entity_type}") from exc

    def list(self, *, category: str | None = None) -> tuple[ElementDefinition, ...]:
        definitions = self._definitions.values()
        if category is not None:
            definitions = (item for item in definitions if item.category == category)
        return tuple(sorted(definitions, key=lambda item: (item.category, item.label)))

    def create_entity(
        self,
        entity_id: str,
        entity_type: str,
        position: Vector2,
        *,
        layer_id: str = "default",
        overrides: dict[str, Any] | None = None,
    ) -> PhaseEntity:
        definition = self.get(entity_type)
        properties = definition.default_properties()
        properties.update(overrides or {})
        properties.setdefault("shape", definition.shape)
        properties.setdefault("color", definition.preview_color)
        from neural_link_game.core.coordinates import Transform2D
        return PhaseEntity(
            entity_id=entity_id,
            entity_type=entity_type,
            transform=Transform2D(position=position),
            layer_id=layer_id,
            properties=properties,
        )


def builtin_elements() -> tuple[ElementDefinition, ...]:
    number = lambda key, default, minimum=0.0: PropertySpec(
        key, "number", default=default, minimum=minimum
    )
    return (
        ElementDefinition("floor", "Piso", "terrain", "rect", "#39434f", (
            number("width", 1.0, 0.01), number("height", 1.0, 0.01),
            PropertySpec("color", "string", default="#39434f"),
        ), False),
        ElementDefinition("path", "Caminho", "terrain", "rect", "#596675", (
            number("width", 1.0, 0.01), number("height", 0.25, 0.01),
            PropertySpec("color", "string", default="#596675"),
        ), True),
        ElementDefinition("wall", "Parede", "collision", "rect", "#7d8794", (
            number("width", 1.0, 0.01), number("height", 1.0, 0.01),
        ), True),
        ElementDefinition("obstacle", "Obstáculo estático", "collision", "rect", "#8a6d4b", (
            number("width", 1.0, 0.01), number("height", 1.0, 0.01),
        ), True),
        ElementDefinition("moving_obstacle", "Obstáculo móvel", "entities", "rect", "#b18a4a", (
            number("width", 1.0, 0.01), number("height", 1.0, 0.01),
            number("speed", 1.0, 0.0),
            PropertySpec("route", "array", required=True, default=[]),
            PropertySpec("loop", "boolean", default=False),
        ), True),
        ElementDefinition("trap", "Armadilha", "hazards", "circle", "#bd594e", (
            number("radius", 0.5, 0.01), number("damage", 1.0, 0.0),
            PropertySpec("trigger", "string", default="contact", choices=("contact", "proximity", "timed")),
            number("trigger_range", 1.0, 0.0),
            number("delay_seconds", 1.0, 0.0),
        ), False),
        ElementDefinition("damage_zone", "Zona de dano", "hazards", "circle", "#a94343", (
            number("radius", 0.75, 0.01), number("damage", 1.0, 0.0),
            PropertySpec("trigger", "string", default="contact", choices=("contact", "proximity", "timed")),
            number("trigger_range", 1.0, 0.0),
            number("delay_seconds", 1.0, 0.0),
        ), False),
        ElementDefinition("safe_zone", "Zona segura", "zones", "circle", "#438b70", (
            number("radius", 0.75, 0.01),
        ), False),
        ElementDefinition("start", "Início", "markers", "circle", "#4389c5", (
            number("radius", 0.25, 0.01),
        ), False),
        ElementDefinition("goal", "Chegada", "markers", "circle", "#48a878", (
            number("radius", 0.6, 0.01),
        ), False),
        ElementDefinition("door", "Porta", "interactions", "rect", "#9a8050", (
            number("width", 0.25, 0.01), number("height", 1.0, 0.01),
            PropertySpec("is_open", "boolean", default=False),
            PropertySpec("key_id", "string", default=""),
        ), False),
        ElementDefinition("key", "Chave", "interactions", "circle", "#d4b84c", (
            number("radius", 0.2, 0.01),
            PropertySpec("key_id", "string", required=True, default="main-key"),
        ), False),
        ElementDefinition("teleporter", "Teletransportador", "interactions", "circle", "#8b68bd", (
            number("radius", 0.4, 0.01),
            PropertySpec("target_entity_id", "string", required=True),
            PropertySpec("dangerous", "boolean", default=False),
            PropertySpec("cooldown_steps", "integer", default=1, minimum=0),
        ), False),
        ElementDefinition("platform", "Plataforma", "terrain", "rect", "#647d83", (
            number("width", 2.0, 0.01), number("height", 0.5, 0.01),
        ), True),
        ElementDefinition("crate", "Caixa interativa", "interactions", "rect", "#9a7656", (
            number("width", 0.8, 0.05), number("height", 0.8, 0.05),
            PropertySpec("auto_pickup", "boolean", default=False),
            number("maximum_impulse", 5.0, 0.0),
        ), True),
        ElementDefinition("enemy", "Inimigo", "entities", "circle", "#b84c54", (
            number("radius", 0.4, 0.01),
            PropertySpec("behavior", "string", default="patrol", choices=("patrol", "pursue", "guard")),
            PropertySpec("route", "array", default=[]),
            PropertySpec("target_entity_id", "string", default=""),
            PropertySpec("guard_target_id", "string", default=""),
            number("speed", 1.0, 0.0),
            number("detection_range", 5.0, 0.0),
            number("fov_degrees", 360.0, 0.0),
            number("guard_radius", 2.0, 0.0),
            PropertySpec("objective", "string", default="protect"),
            PropertySpec("loop", "boolean", default=False),
        ), True),
    )
