"""Entidade básica do mundo com composição opcional por componentes."""

from dataclasses import dataclass, field

from neural_link_game.core.coordinates import Transform2D
from neural_link_game.domain.components import ComponentHost
from neural_link_game.domain.zones import CircularZone, ZoneKind


def is_goal_entity(entity) -> bool:
    """True se a entidade é B (a chegada), pela semântica da zona.

    Reconhece GOAL pelo tipo textual ``"goal"`` ou por uma
    ``CircularZone`` de tipo ``GOAL`` anexada — a mesma regra que os
    sensores usavam localmente (módulo 20: definição única, usada
    também pelo ponto de acesso do ``World``). É a entidade cuja
    posição é o segredo da missão: nenhum leitor sem autorização
    declarada pode resolvê-la, nem por id nem por iteração.
    """
    if entity.entity_type == "goal":
        return True
    zone = entity.components.try_get(CircularZone)
    return zone is not None and zone.kind == ZoneKind.GOAL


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
