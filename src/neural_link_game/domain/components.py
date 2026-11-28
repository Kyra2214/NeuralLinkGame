"""Sistema autoral de composição de componentes."""

from typing import TypeVar

from neural_link_game.contracts import Component, EntityId


TComponent = TypeVar("TComponent", bound=Component)


class ComponentHost:
    """Armazena componentes por tipo concreto e controla seu ciclo de vida."""

    def __init__(self) -> None:
        self._components: dict[type[Component], Component] = {}
        self._entity_id: EntityId | None = None

    def bind(self, entity_id: EntityId) -> None:
        if self._entity_id is not None and self._entity_id != entity_id:
            raise RuntimeError("O host já está associado a outra entidade.")
        self._entity_id = entity_id
        for component in self._components.values():
            component.on_attach(entity_id)

    def add(self, component: TComponent) -> TComponent:
        component_type = type(component)
        if component_type in self._components:
            raise ValueError(f"Componente duplicado: {component_type.__name__}")
        self._components[component_type] = component
        if self._entity_id is not None:
            component.on_attach(self._entity_id)
        return component

    def get(self, component_type: type[TComponent]) -> TComponent:
        try:
            return self._components[component_type]  # type: ignore[return-value]
        except KeyError as exc:
            raise KeyError(f"Componente ausente: {component_type.__name__}") from exc

    def try_get(self, component_type: type[TComponent]) -> TComponent | None:
        return self._components.get(component_type)  # type: ignore[return-value]

    def remove(self, component_type: type[TComponent]) -> TComponent:
        try:
            component = self._components.pop(component_type)
        except KeyError as exc:
            raise KeyError(f"Componente ausente: {component_type.__name__}") from exc
        component.on_detach()
        return component  # type: ignore[return-value]

    def detach_all(self) -> None:
        for component in reversed(tuple(self._components.values())):
            component.on_detach()
        self._components.clear()

    def values(self) -> tuple[Component, ...]:
        return tuple(self._components.values())

    def __contains__(self, component_type: type[Component]) -> bool:
        return component_type in self._components
