"""Five deterministic A-to-B maps for behavioral validation.

Every map is a 100x100 mini-cell arena (10x10 large cells, each split 10x10).
The maps define geometry and scenario entities only; they do not teach a route.
"""
from __future__ import annotations

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity, PhaseLayer


MAP_SIZE = 100
START = (3.0, 50.0)
GOAL = (97.0, 50.0)


def _entity(entity_id: str, entity_type: str, x: float, y: float, **properties) -> PhaseEntity:
    return PhaseEntity(
        entity_id,
        entity_type,
        Transform2D(position=Vector2(x, y)),
        properties=properties,
    )


def _arena(phase_id: str, name: str, extras: list[PhaseEntity], *, scenario: str) -> PhaseDocument:
    entities = [
        _entity("start", "start", *START, radius=0.6, color="#4389c5"),
        _entity("goal", "goal", *GOAL, radius=1.2, color="#48a878"),
        # Limites físicos do mapa; não bloqueiam o corredor A->B.
        _entity("north-boundary", "wall", 50.0, 0.25, width=100.0, height=0.5),
        _entity("south-boundary", "wall", 50.0, 99.75, width=100.0, height=0.5),
        _entity("west-boundary", "wall", 0.25, 50.0, width=0.5, height=100.0),
        _entity("east-boundary", "wall", 99.75, 50.0, width=0.5, height=100.0),
        *extras,
    ]
    objectives = ObjectiveGraph(objectives=[
        ObjectiveDefinition(
            objective_id="reach-point-b",
            kind=ObjectiveKind.REACH,
            target_entity_id="goal",
            description="Alcançar B. O ambiente verifica a chegada; nenhuma rota é fornecida.",
        )
    ])
    return PhaseDocument(
        phase_id=phase_id,
        name=name,
        width_cells=MAP_SIZE,
        height_cells=MAP_SIZE,
        cell_width=1.0,
        cell_height=1.0,
        layers=[PhaseLayer("default", "Default")],
        entities=entities,
        objectives=objectives,
        metadata={
            "scenario": scenario,
            "grid": {"large_cells": [10, 10], "subdivisions_per_large_cell": [10, 10],
                     "mini_cells": [100, 100]},
            "start": {"x": START[0], "y": START[1]},
            "goal": {"x": GOAL[0], "y": GOAL[1]},
            "route_guidance": False,
        },
    )


def create_open_map() -> PhaseDocument:
    """Teste 1: somente A, B e limites do tabuleiro."""
    return _arena("scenario-open", "Campo aberto", [], scenario="open")


def create_walls_map() -> PhaseDocument:
    """Teste 2: barreiras alternadas obrigam a contornar, sem bloquear o mapa."""
    walls = [
        _entity("wall-1", "wall", 28.0, 34.0, width=1.2, height=54.0),
        _entity("wall-2", "wall", 52.0, 68.0, width=1.2, height=54.0),
        _entity("wall-3", "wall", 76.0, 34.0, width=1.2, height=54.0),
    ]
    return _arena("scenario-walls", "Paredes e desvios", walls, scenario="walls")


def _door_and_switch() -> list[PhaseEntity]:
    return [
        # A barreira deixa a porta como passagem central.
        _entity("door-north-wall", "wall", 50.0, 20.0, width=1.2, height=38.0),
        _entity("door-south-wall", "wall", 50.0, 80.0, width=1.2, height=38.0),
        _entity("locked-door", "door", 50.0, 50.0, width=1.4, height=22.0,
                is_open=False, color="#b77935"),
        # O dispositivo é uma zona de ativação por proximidade. Ao alcançá-la,
        # sua regra solicita a abertura da porta. Não existe chave automática.
        _entity(
            "door-switch", "safe_zone", 27.0, 50.0, radius=1.0, color="#e0b84f",
            rules=[{
                "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.25},
                "actions": [{"type": "open_door", "door_entity_id": "locked-door"}],
                "once": True,
            }],
        ),
    ]


def create_door_map() -> PhaseDocument:
    """Teste 3: porta fechada e dispositivo de proximidade que abre a porta."""
    return _arena(
        "scenario-door-switch",
        "Porta e dispositivo",
        _door_and_switch(),
        scenario="door_switch",
    )


def create_guard_map() -> PhaseDocument:
    """Teste 4: vigia patrulha um corredor transversal."""
    guard = _entity(
        "guard", "enemy", 50.0, 38.0,
        radius=0.8, behavior="patrol", speed=0.65,
        route=[{"x": 50.0, "y": 30.0}, {"x": 50.0, "y": 70.0}],
        color="#d18a38",
    )
    return _arena("scenario-guard", "Vigia", [guard], scenario="guard")


def create_pursuer_map() -> PhaseDocument:
    """Mapa auxiliar do perseguidor, separado para teste e inspeção do comportamento."""
    pursuer = _entity(
        "pursuer", "enemy", 50.0, 35.0,
        radius=0.8, behavior="pursue", speed=0.9, detection_range=38.0,
        target_entity_id="$agent", color="#c94b4b",
        route=[{"x": 50.0, "y": 30.0}, {"x": 50.0, "y": 70.0}],
    )
    return _arena("scenario-aux-pursuer", "Auxiliar. Perseguidor", [pursuer], scenario="pursuer")


def create_combined_map() -> PhaseDocument:
    """Teste 5: paredes, porta/dispositivo, vigia e perseguidor."""
    extras = _door_and_switch()
    extras.extend([
        _entity(
            "guard", "enemy", 68.0, 35.0,
            radius=0.8, behavior="patrol", speed=0.55,
            route=[{"x": 68.0, "y": 25.0}, {"x": 68.0, "y": 75.0}],
            color="#d18a38",
        ),
        _entity(
            "pursuer", "enemy", 82.0, 65.0,
            radius=0.8, behavior="pursue", speed=0.75, detection_range=42.0,
            target_entity_id="$agent", color="#c94b4b",
            route=[{"x": 82.0, "y": 58.0}, {"x": 82.0, "y": 75.0}],
        ),
        _entity("combined-wall-a", "wall", 35.0, 22.0, width=1.2, height=30.0),
        _entity("combined-wall-b", "wall", 35.0, 82.0, width=1.2, height=30.0),
        _entity("combined-wall-c", "wall", 78.0, 18.0, width=1.2, height=24.0),
    ])
    return _arena(
        "scenario-combined",
        "Ambiente completo",
        extras,
        scenario="combined",
    )


def create_scenarios() -> tuple[PhaseDocument, ...]:
    """Os cinco cenários disponíveis, em ordem de complexidade."""
    return (
        create_open_map(),
        create_walls_map(),
        create_door_map(),
        create_guard_map(),
        create_combined_map(),
    )
