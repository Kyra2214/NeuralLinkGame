"""Mapas iniciais para demonstrar o ciclo de fase e episódio."""

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity, PhaseLayer


def create_simple_route_phase() -> PhaseDocument:
    entities = [
        PhaseEntity(
            "start",
            "start",
            Transform2D(position=Vector2(2.0, 6.0)),
            properties={"radius": 0.3, "color": "#4389c5"},
        ),
        PhaseEntity(
            "goal",
            "goal",
            Transform2D(position=Vector2(18.0, 6.0)),
            properties={"radius": 0.7, "color": "#48a878"},
        ),
        PhaseEntity(
            "top-wall",
            "wall",
            Transform2D(position=Vector2(10.0, 0.25)),
            properties={"shape": "rect", "width": 20.0, "height": 0.5, "color": "#697586"},
        ),
        PhaseEntity(
            "bottom-wall",
            "wall",
            Transform2D(position=Vector2(10.0, 11.75)),
            properties={"shape": "rect", "width": 20.0, "height": 0.5, "color": "#697586"},
        ),
        PhaseEntity(
            "obstacle-a",
            "obstacle",
            Transform2D(position=Vector2(8.0, 6.0)),
            properties={"shape": "rect", "width": 1.0, "height": 3.0, "color": "#8a6d4b"},
        ),
        PhaseEntity(
            "obstacle-b",
            "obstacle",
            Transform2D(position=Vector2(13.0, 6.0)),
            properties={"shape": "rect", "width": 1.0, "height": 3.0, "color": "#8a6d4b"},
        ),
    ]
    objectives = ObjectiveGraph(
        objectives=[
            ObjectiveDefinition(
                objective_id="reach-exit",
                kind=ObjectiveKind.REACH,
                target_entity_id="goal",
                description="Alcançar a área verde de chegada.",
            )
        ]
    )
    return PhaseDocument(
        phase_id="reference-simple-route",
        name="Percurso de referência",
        width_cells=20,
        height_cells=12,
        layers=[PhaseLayer("default", "Default")],
        entities=entities,
        objectives=objectives,
        metadata={"difficulty": "introductory", "reference": True},
    )


def create_alternative_route_phase() -> PhaseDocument:
    entities = [
        PhaseEntity(
            "start",
            "start",
            Transform2D(position=Vector2(2.0, 2.0)),
            properties={"radius": 0.3, "color": "#4389c5"},
        ),
        PhaseEntity(
            "goal",
            "goal",
            Transform2D(position=Vector2(18.0, 10.0)),
            properties={"radius": 0.7, "color": "#48a878"},
        ),
        PhaseEntity(
            "barrier",
            "wall",
            Transform2D(position=Vector2(10.0, 6.0), rotation_radians=0.2),
            properties={"shape": "rect", "width": 1.0, "height": 8.0, "color": "#697586"},
        ),
        PhaseEntity(
            "hazard",
            "damage_zone",
            Transform2D(position=Vector2(6.0, 8.0)),
            properties={"radius": 0.8, "damage": 1.0, "color": "#a94343"},
        ),
    ]
    objectives = ObjectiveGraph(
        objectives=[
            ObjectiveDefinition(
                objective_id="reach-exit",
                kind=ObjectiveKind.REACH,
                target_entity_id="goal",
                description="Encontrar uma rota até a chegada.",
            )
        ]
    )
    return PhaseDocument(
        phase_id="reference-alternative-route",
        name="Percurso alternativo",
        width_cells=20,
        height_cells=12,
        layers=[PhaseLayer("default", "Default")],
        entities=entities,
        objectives=objectives,
        metadata={"difficulty": "introductory", "reference": True},
    )
