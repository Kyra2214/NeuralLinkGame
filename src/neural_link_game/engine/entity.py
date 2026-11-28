"""Entidade básica do mundo, antes da composição por componentes."""

from dataclasses import dataclass

from neural_link_game.core.coordinates import Transform2D


@dataclass(slots=True)
class WorldEntity:
    entity_id: str
    entity_type: str
    transform: Transform2D = Transform2D()
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.entity_id or not self.entity_id.strip():
            raise ValueError("entity_id não pode ser vazio.")
        if not self.entity_type or not self.entity_type.strip():
            raise ValueError("entity_type não pode ser vazio.")
