"""Entidade básica do mundo com composição opcional por componentes."""

from dataclasses import dataclass, field

from neural_link_game.core.coordinates import Transform2D
from neural_link_game.domain.components import ComponentHost


@dataclass(slots=True)
class WorldEntity:
    entity_id: str
    entity_type: str
    transform: Transform2D = Transform2D()
    enabled: bool = True
    components: ComponentHost = field(default_factory=ComponentHost, repr=False)

    def __post_init__(self) -> None:
        if not self.entity_id or not self.entity_id.strip():
            raise ValueError("entity_id não pode ser vazio.")
        if not self.entity_type or not self.entity_type.strip():
            raise ValueError("entity_type não pode ser vazio.")
        self.components.bind(self.entity_id)

    def add_component(self, component):
        return self.components.add(component)

    def get_component(self, component_type):
        return self.components.get(component_type)

    def remove_component(self, component_type):
        return self.components.remove(component_type)
