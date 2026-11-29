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



def create_exploration_return_phase() -> PhaseDocument:
    """Explorar o extremo distante, coletar um item e retornar ao ponto inicial."""
    entities = [
        PhaseEntity("start", "start", Transform2D(position=Vector2(2.0, 6.0)),
                    properties={"radius": 0.3}),
        PhaseEntity("return-goal", "goal", Transform2D(position=Vector2(2.0, 6.0)),
                    properties={"radius": 0.7}),
        PhaseEntity("map-fragment", "key", Transform2D(position=Vector2(18.0, 6.0)),
                    properties={"radius": 0.25, "key_id": "map-fragment"}),
        PhaseEntity("north-wall", "wall", Transform2D(position=Vector2(10.0, 0.25)),
                    properties={"width": 20.0, "height": 0.5}),
        PhaseEntity("south-wall", "wall", Transform2D(position=Vector2(10.0, 11.75)),
                    properties={"width": 20.0, "height": 0.5}),
        PhaseEntity("detour-block", "obstacle", Transform2D(position=Vector2(10.0, 6.0)),
                    properties={"width": 1.0, "height": 4.0}),
    ]
    objectives = ObjectiveGraph(objectives=[
        ObjectiveDefinition(
            "explore-and-collect", ObjectiveKind.COLLECT,
            target_entity_id="map-fragment",
            description="Explorar o extremo distante e coletar o fragmento.",
        ),
        ObjectiveDefinition(
            "return-to-start", ObjectiveKind.REACH,
            target_entity_id="return-goal",
            prerequisites=("explore-and-collect",),
            description="Retornar ao ponto inicial depois da coleta.",
        ),
    ])
    return PhaseDocument(
        phase_id="reference-exploration-return",
        name="Exploração e retorno",
        width_cells=20,
        height_cells=12,
        entities=entities,
        objectives=objectives,
        metadata={
            "reference": True,
            "curriculum": {
                "skills": [{
                    "skill_id": "exploration-return",
                    "description": "Explorar, coletar um objetivo distante e retornar",
                    "objective_ids": ["explore-and-collect", "return-to-start"],
                }]
            },
        },
    )


def create_compound_interaction_phase() -> PhaseDocument:
    """Combina chave/porta, neutralização, transporte e chegada."""
    entities = [
        PhaseEntity("start", "start", Transform2D(position=Vector2(2.0, 2.0)),
                    properties={"radius": 0.3}),
        PhaseEntity("red-key", "key", Transform2D(position=Vector2(4.0, 2.0)),
                    properties={"radius": 0.25, "key_id": "red-key"}),
        PhaseEntity(
            "red-door", "door", Transform2D(position=Vector2(10.0, 2.0)),
            properties={
                "width": 0.3, "height": 2.0, "key_id": "red-key",
                "rules": [{
                    "condition": {"type": "has_item", "item_id": "red-key"},
                    "actions": [{"type": "open_door", "door_entity_id": "red-door"}],
                    "once": True,
                }],
            },
        ),
        PhaseEntity(
            "guard", "enemy", Transform2D(position=Vector2(8.0, 8.0)),
            properties={
                "radius": 0.4, "behavior": "patrol", "speed": 0.5,
                "route": [{"x": 7.0, "y": 8.0}, {"x": 9.0, "y": 8.0}],
                "rules": [{
                    "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
                    "actions": [{"type": "neutralize", "target_entity_id": "guard"}],
                    "once": True,
                }],
            },
        ),
        PhaseEntity(
            "supply-crate", "crate", Transform2D(position=Vector2(13.0, 6.0)),
            properties={"width": 0.8, "height": 0.8, "auto_pickup": True, "maximum_impulse": 4.0},
        ),
        PhaseEntity("exit", "goal", Transform2D(position=Vector2(18.0, 10.0)),
                    properties={"radius": 0.8}),
    ]
    objectives = ObjectiveGraph(objectives=[
        ObjectiveDefinition(
            "collect-red-key", ObjectiveKind.COLLECT,
            target_entity_id="red-key",
            description="Coletar a chave vermelha.",
        ),
        ObjectiveDefinition(
            "open-red-door", ObjectiveKind.ACTIVATE,
            target_entity_id="red-door",
            prerequisites=("collect-red-key",),
            description="Abrir a porta vermelha com a chave.",
        ),
        ObjectiveDefinition(
            "neutralize-guard", ObjectiveKind.ELIMINATE,
            target_entity_id="guard",
            prerequisites=("collect-red-key",),
            description="Neutralizar o guarda.",
        ),
        ObjectiveDefinition(
            "deliver-crate", ObjectiveKind.TRANSPORT,
            target_entity_id="supply-crate",
            destination_entity_id="exit",
            prerequisites=("open-red-door",),
            description="Transportar a caixa até a saída.",
        ),
        ObjectiveDefinition(
            "reach-exit", ObjectiveKind.REACH,
            target_entity_id="exit",
            prerequisites=("neutralize-guard", "deliver-crate"),
            description="Alcançar a saída após concluir as etapas.",
        ),
    ])
    return PhaseDocument(
        phase_id="reference-compound-interaction",
        name="Enigma composto: chave, guarda e transporte",
        width_cells=20,
        height_cells=12,
        entities=entities,
        objectives=objectives,
        metadata={
            "reference": True,
            "curriculum": {
                "skills": [
                    {"skill_id": "key-and-door", "objective_ids": ["collect-red-key", "open-red-door"]},
                    {"skill_id": "enemy-neutralization", "objective_ids": ["neutralize-guard"]},
                    {"skill_id": "object-transport", "objective_ids": ["deliver-crate"]},
                    {"skill_id": "compound-planning", "objective_ids": [
                        "collect-red-key", "open-red-door", "neutralize-guard",
                        "deliver-crate", "reach-exit",
                    ]},
                ]
            },
        },
    )


def create_single_goal_400_phase() -> PhaseDocument:
    """Experimento mínimo: um indivíduo parte de A e deve alcançar B."""
    entities = [
        PhaseEntity(
            "start",
            "start",
            Transform2D(position=Vector2(0.0, 200.0)),
            properties={"radius": 0.5, "color": "#4389c5"},
        ),
        PhaseEntity(
            "goal",
            "goal",
            Transform2D(position=Vector2(300.0, 200.0)),
            properties={"radius": 1.0, "color": "#48a878"},
        ),
    ]
    objectives = ObjectiveGraph(
        objectives=[
            ObjectiveDefinition(
                objective_id="reach-point-b",
                kind=ObjectiveKind.REACH,
                target_entity_id="goal",
                description="Saia do ponto A e chegue ao ponto B.",
            )
        ]
    )
    return PhaseDocument(
        phase_id="single-individual-a-to-b-400",
        name="Experimento A até B: indivíduo único",
        width_cells=400,
        height_cells=400,
        cell_width=1.0,
        cell_height=1.0,
        layers=[PhaseLayer("default", "Default")],
        entities=entities,
        objectives=objectives,
        metadata={
            "difficulty": "controlled-baseline",
            "experiment": "single-individual-a-to-b",
            "agent_body": {"type": "circle", "max_speed": 60.0},
            "rule": "Saia do ponto A e chegue ao ponto B.",
            "initial_position": {"x": 0.0, "y": 200.0},
            "goal_position": {"x": 300.0, "y": 200.0},
            "distance_units": 300.0,
            "nominal_units_per_tick_at_full_action": 1.0,
        },
    )
