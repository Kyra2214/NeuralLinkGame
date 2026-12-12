"""Onda 2 — H-G4 + H-G10 + D6 + D5.4/D5.5 (+ diagnóstico D5.1/D5.2/D5.3/D5.6).

Provas de comportamento real (não só unitário):

(a) H-G4 — com aprendizagem individual DESLIGADA, um vivo recebe em
    vida um B validado por outros no meio da vida (re-verificação de
    25 ticks via rota, sempre ligada). Antes da correção a re-verificação
    vivia só em ``_individual_map_features``, chamada só com o sensor
    de mapa ligado.
(b) H-G10 — o filho nasce com as paredes inferidas do pai; teste
    negativo: nenhuma parede herdada é a célula secreta nem adjacente
    a ela (a parede do quartinho (11,1) e a porta (10,0), ambas
    vizinhas de B (11,0), NÃO viajam — herdá-las permitiria triangular
    B como a única célula adjacente às duas).
(c) D6 — os raios NÃO veem a porta aberta como obstáculo, mas veem a
    porta fechada; D5.5 — a porta fechada tem categoria PRÓPRIA (8),
    distinta de parede/obstáculo (1).
(d) D5.4 — o ProximitySensor sente chave e porta SIMULTANEAMENTE
    (um canal por tipo de alvo).
(e) D5.1/D5.2/D5.3/D5.6 — MEDIÇÃO, não correção: quantificam a perda
    do desenho atual (estes testes passam antes e depois — documentam
    o desenho, não provam um bug a corrigir nesta onda).

Quadro do MOTOR da fase 12×12 (a grade do exemplo inverte y — as
constantes GOAL/KEY_CELL/DOOR_CELL do módulo são do quadro da grade,
não do motor; o portão de segredo vive no quadro do motor).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.interactions import DoorState
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.sensors import (
    ProximitySensor,
    RaySensor,
    _entity_category_code,
)
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.engine.route_planning import (
    LANDMARK_DOOR,
    LANDMARK_GOAL,
    LANDMARK_KEY,
    find_route,
    plan_route,
)
from neural_link_game.engine.world import World
from neural_link_game.evolution.inheritance import (
    build_inherited_map_records,
    transfer_inheritance,
)
from neural_link_game.examples.key_door_teleport_12x12 import build_phase
from neural_link_game.memory.collective_memory import CollectiveMemory

# Quadro do motor (ver test_chat_vivos_h_g1_h_g2.py).
GOAL_MOTOR = (11, 0)  # B
KEY_MOTOR = (6, 5)  # chave
DOOR_MOTOR = (10, 0)  # porta
ROOM_WALL_MOTOR = (11, 1)  # parede real do quartinho, vizinha de B
METADATA = {
    "state": [0.0] * 5,
    "action": [0.5, 0.0],
    "consequence": {"event": "final-point-found", "tick": 5},
}


def _entity(entity_id, entity_type="thing", x=0.0, y=0.0):
    return WorldEntity(entity_id, entity_type, Transform2D(position=Vector2(x, y)))


def _advance_ticks(runner, count):
    for _ in range(count):
        runner.world.begin_step()
        runner.world.finish_step()


def _validate_b(collective, phase):
    """Duas fontes distintas validam B na célula do motor (11, 0)."""
    discovery_id = f"final-point-found:{phase.phase_id}:{phase.revision}"
    for individual_id, context_id, episode_id in (
        ("outro-1", "ctx-a", "ep-1"),
        ("outro-2", "ctx-b", "ep-2"),
    ):
        collective.classify_and_record(
            discovery_id,
            phase_id=phase.phase_id, phase_revision=phase.revision,
            individual_id=individual_id, generation=0, episode_id=episode_id,
            tick=5, context_id=context_id, metadata=dict(METADATA),
            spatial_cell=GOAL_MOTOR,
        )


def _runner_with_collective(tmp_path):
    phase, _info = build_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="test-onda2-h-g4"
    )
    runner = EpisodeRunner(phase, SimulationConfig())
    runner.collective_memory = collective
    return phase, collective, runner


# ------------------------------------------------------------------ (a) H-G4

def test_h_g4_living_receives_validated_b_mid_life_without_individual_learning(tmp_path):
    """(a) H-G4: aprendizagem individual DESLIGADA, B validado no meio
    da vida por outros → o vivo o recebe na re-verificação de 25 ticks
    (via rota, sempre ligada). Aos 24 ticks ainda não; aos 25, sim."""
    phase, collective, runner = _runner_with_collective(tmp_path)
    assert runner.individual_map_sensor_enabled is False  # flag desligada
    runner.observe()  # semeadura one-shot, tick 0: nada validado ainda
    assert not runner.individual_map.knows((110, 0))
    _validate_b(collective, phase)
    _advance_ticks(runner, 24)
    runner.observe()
    assert not runner.individual_map.knows((110, 0))  # o portão é 25 ticks
    _advance_ticks(runner, 1)
    runner.observe()
    assert runner.individual_map.knows((110, 0))
    assert runner.individual_map.landmark_kind(GOAL_MOTOR) == LANDMARK_GOAL


def test_h_g4_recheck_still_works_with_individual_learning_on(tmp_path):
    """Controle: com o sensor de mapa ligado, a re-verificação continua
    a entregar B em vida (a correção move o mecanismo, não o remove)."""
    phase, collective, runner = _runner_with_collective(tmp_path)
    runner.individual_map_sensor_enabled = True
    runner.observe()
    assert not runner.individual_map.knows((110, 0))
    _validate_b(collective, phase)
    _advance_ticks(runner, 25)
    runner.observe()
    assert runner.individual_map.knows((110, 0))
    assert runner.individual_map.landmark_kind(GOAL_MOTOR) == LANDMARK_GOAL


# ------------------------------------------------------------------ (b) H-G10

def _parent_with_walls():
    phase, _info = build_phase()
    parent = EpisodeRunner(phase, SimulationConfig())
    # Paredes legítimas, longe de qualquer célula secreta.
    parent.individual_map.add_wall((3, 0))
    parent.individual_map.add_wall((2, 3))
    # Paredes que revelariam B: a do quartinho (11,1) e a porta (10,0)
    # — ambas vizinhas ortogonais de B (11,0) — e a diagonal (10,1).
    parent.individual_map.add_wall(ROOM_WALL_MOTOR)
    parent.individual_map.add_wall(DOOR_MOTOR)
    parent.individual_map.add_wall((10, 1))
    return phase, parent


def test_h_g10_child_inherits_inferred_walls_but_not_secret_adjacent_ones():
    """(b) H-G10: o filho nasce com as paredes inferidas legítimas do
    pai; as paredes secreta/adjacentes a B NÃO viajam (negativo)."""
    phase, parent = _parent_with_walls()
    child = EpisodeRunner(phase, SimulationConfig())
    summary = transfer_inheritance(
        SimpleNamespace(member_id="pai", episode=parent),
        SimpleNamespace(member_id="filho", episode=child),
    )
    assert child.individual_map.walls() == frozenset({(3, 0), (2, 3)})
    assert ROOM_WALL_MOTOR not in child.individual_map.walls()
    assert DOOR_MOTOR not in child.individual_map.walls()
    assert (10, 1) not in child.individual_map.walls()
    assert summary["inherited_walls_from_parent"] == 2
    assert summary["walls_excluded_secret_or_adjacent"] == 3
    wall_keys = {
        record.knowledge_key
        for record in child.inherited_knowledge
        if getattr(record, "kind", None) == "inferred-wall"
    }
    assert wall_keys == {
        f"inferred-wall:{parent.spatial_map_id}:default:3:0",
        f"inferred-wall:{parent.spatial_map_id}:default:2:3",
    }
    # Nenhum registro herdado carrega coordenada secreta/adjacente.
    assert not any("11:1" in key or "10:0" in key or "10:1" in key for key in wall_keys)


def test_h_g10_inherited_walls_carry_forward_to_grandchild():
    """A cadeia acumula: o neto recebe as paredes que o filho herdou."""
    phase, parent = _parent_with_walls()
    child = EpisodeRunner(phase, SimulationConfig())
    transfer_inheritance(
        SimpleNamespace(member_id="pai", episode=parent),
        SimpleNamespace(member_id="filho", episode=child),
    )
    grandchild = EpisodeRunner(phase, SimulationConfig())
    summary, _records = build_inherited_map_records(child, parent_id="filho")
    assert summary["inherited_walls_carried_forward"] == 2
    transfer_inheritance(
        SimpleNamespace(member_id="filho", episode=child),
        SimpleNamespace(member_id="neto", episode=grandchild),
    )
    assert grandchild.individual_map.walls() == frozenset({(3, 0), (2, 3)})


def test_h_g10_walls_do_not_leak_goal_room_shape_via_adjacency():
    """Negativo de forma: mesmo que o pai SÓ tenha as duas paredes do
    quartinho, o filho nasce sem nenhuma — as duas juntas triangulam B
    como a única célula ortogonalmente adjacente a ambas."""
    phase, _info = build_phase()
    parent = EpisodeRunner(phase, SimulationConfig())
    parent.individual_map.add_wall(ROOM_WALL_MOTOR)
    parent.individual_map.add_wall(DOOR_MOTOR)
    child = EpisodeRunner(phase, SimulationConfig())
    transfer_inheritance(
        SimpleNamespace(member_id="pai", episode=parent),
        SimpleNamespace(member_id="filho", episode=child),
    )
    assert child.individual_map.walls() == frozenset()
    assert not any(
        getattr(record, "kind", None) == "inferred-wall"
        for record in child.inherited_knowledge
    )


# ---------------------------------------------------------------- (c) D6 + D5.5

def _door_world(*, is_open):
    world = World()
    observer = _entity("obs", "individual", 0.0, 0.0)
    door = _entity("door", "door", 3.0, 0.0)
    door.add_component(RectangleCollider(1.0, 1.0))
    door.add_component(DoorState(is_open=is_open))
    world.add_entity(observer)
    world.add_entity(door)
    return world


def test_d6_ray_sensor_ignores_open_door_but_sees_closed_door():
    """(c) D6: a física exclui a porta aberta da colisão; os raios
    passam a excluir também. Porta fechada continua a ser vista."""
    sensor = RaySensor(ray_count=1, max_distance=6.0, field_of_view_degrees=0.0)
    distance, category = sensor._cast(
        _door_world(is_open=True), "obs", Vector2(0, 0), Vector2(1, 0)
    )
    assert distance == pytest.approx(6.0) and category == 0  # atravessa
    distance, category = sensor._cast(
        _door_world(is_open=False), "obs", Vector2(0, 0), Vector2(1, 0)
    )
    assert distance == pytest.approx(2.5)
    assert category == _entity_category_code("door")  # categoria própria (D5.5)


def test_d5_5_closed_door_has_own_ray_category_distinct_from_wall():
    """(c) D5.5: porta fechada ≠ parede nos raios. A escala cresce
    para 8 (precedente da Fase E, 6→7): a porta ganha o código 8."""
    assert _entity_category_code("door") == 8
    assert _entity_category_code("door") != _entity_category_code("wall")
    assert _entity_category_code("wall") == 1
    world = World()
    observer = _entity("obs", "individual", 0.0, 0.0)
    wall = _entity("wall", "wall", 3.0, 0.0)
    wall.add_component(RectangleCollider(1.0, 1.0))
    world.add_entity(observer)
    world.add_entity(wall)
    sensor = RaySensor(ray_count=1, max_distance=6.0, field_of_view_degrees=0.0)
    distance, category = sensor._cast(world, "obs", Vector2(0, 0), Vector2(1, 0))
    assert distance == pytest.approx(2.5) and category == 1  # parede: 1
    distance, category = sensor._cast(
        _door_world(is_open=False), "obs", Vector2(0, 0), Vector2(1, 0)
    )
    assert distance == pytest.approx(2.5) and category == 8  # porta: 8
    # O valor normalizado chega ao cérebro distinto: porta 8/8 = 1,0.
    values = sensor.read(_door_world(is_open=False), "obs")
    assert values == pytest.approx((2.5 / 6.0, 8 / 8.0))


# ------------------------------------------------------------------ (d) D5.4

def _proximity_world():
    world = World()
    world.add_entity(_entity("agent", "individual", 0.0, 0.0))
    world.add_entity(_entity("trap-1", "trap", 2.0, 0.0))
    world.add_entity(_entity("key-1", "key", 3.0, 0.0))
    world.add_entity(_entity("door-1", "door", 5.0, 0.0))
    world.add_entity(_entity("enemy-1", "enemy", 6.0, 0.0))
    world.add_entity(_entity("tp-1", "teleporter", 7.0, 0.0))
    return world


def test_d5_4_proximity_senses_key_and_door_simultaneously():
    """(d) D5.4: um canal por tipo — chave (3,0) e porta (5,0) são
    sentidas ao mesmo tempo, cada uma no seu canal."""
    sensor = ProximitySensor(
        ("enemy", "key", "door", "trap", "teleporter"), max_distance=8.0
    )
    assert sensor.descriptor.output_size == 10  # 2 por tipo
    values = sensor.read(_proximity_world(), "agent")
    assert values == pytest.approx((
        6.0 / 8.0, 1.0,  # enemy presente a 6
        3.0 / 8.0, 1.0,  # key presente a 3
        5.0 / 8.0, 1.0,  # door presente a 5
        2.0 / 8.0, 1.0,  # trap presente a 2
        7.0 / 8.0, 1.0,  # teleporter presente a 7
    ))
    # O alvo mais próximo continua a ser o de menor distância (trap a 2).
    assert sensor.nearest_target(_proximity_world(), "agent").entity_id == "trap-1"


def test_d5_4_proximity_absent_type_reports_no_presence():
    """Canal de tipo ausente: distância 1,0 e presença 0,0."""
    world = World()
    world.add_entity(_entity("agent", "individual", 0.0, 0.0))
    world.add_entity(_entity("key-1", "key", 3.0, 0.0))
    sensor = ProximitySensor(("enemy", "key", "door"), max_distance=8.0)
    assert sensor.read(world, "agent") == pytest.approx((
        1.0, 0.0,  # enemy ausente
        3.0 / 8.0, 1.0,  # key presente
        1.0, 0.0,  # door ausente
    ))


def test_d5_4_single_type_proximity_keeps_two_outputs():
    """Um só tipo continua com 2 saídas: (distância, presença)."""
    sensor = ProximitySensor(("key",), max_distance=8.0)
    assert sensor.descriptor.output_size == 2
    assert sensor.read(_proximity_world(), "agent") == pytest.approx((3.0 / 8.0, 1.0))


# ------------------------------------------- (e) D5.1/D5.2/D5.3/D5.6: medição

def _map_12x12_with_landmarks(specs):
    """Mapa 12×12 (120×120 minicélulas) com os marcos dados."""
    spatial = IndividualSpatialMap(120.0, 120.0)
    for cell, kind in specs:
        spatial.add_landmark(cell, kind)
    return spatial


def test_d5_1_measurement_only_nearest_landmark_per_sector_survives():
    """MEDIÇÃO D5.1: de (0,0), chave (6,6), porta (10,11) e B (11,11)
    caem TODOS no setor NE — só a chave (mais próxima) sobrevive;
    2 de 3 marcos perdem-se num setor. Escala: 8 setores, 6 tipos."""
    spatial = _map_12x12_with_landmarks([
        ((6, 6), LANDMARK_KEY),
        ((10, 11), LANDMARK_DOOR),
        ((11, 11), LANDMARK_GOAL),
    ])
    values = spatial.landmark_features((0, 0))
    assert values[1] == pytest.approx(0.6 * (1.0 - (72 ** 0.5) / (288 ** 0.5)))
    assert sum(1 for value in values if value != 0.0) == 1  # 1 de 3 sobrevive
    # No mapa 12×12, do spawn, 2/3 dos marcos da missão perdem-se por setor.
    assert values[1] != pytest.approx(1.0 * (1.0 - (242 ** 0.5) / (288 ** 0.5)))


def test_d5_1_measurement_distant_goal_is_indistinguishable_from_near_key():
    """MEDIÇÃO D5.1: o escalar do setor não identifica o tipo — um GOAL
    distante (8,9) e uma KEY próxima (6,6), no mesmo setor NE, dão o
    mesmo valor (diferença < 0,02) com significados opostos."""
    goal_map = _map_12x12_with_landmarks([((8, 9), LANDMARK_GOAL)])
    key_map = _map_12x12_with_landmarks([((6, 6), LANDMARK_KEY)])
    goal_value = goal_map.landmark_features((0, 0))[1]
    key_value = key_map.landmark_features((0, 0))[1]
    assert goal_value == pytest.approx(1.0 * (1.0 - (145 ** 0.5) / (288 ** 0.5)))
    assert key_value == pytest.approx(0.6 * (1.0 - (72 ** 0.5) / (288 ** 0.5)))
    assert abs(goal_value - key_value) < 0.02  # indistinguível no escalar


def test_d5_2_measurement_route_features_do_not_encode_target_kind():
    """MEDIÇÃO D5.2: as 4 features da rota são idênticas para um alvo
    GOAL e para um alvo KEY na mesma célula — o tipo do alvo não chega
    à decisão pelo bloco de rota."""
    phase, _info = build_phase()
    episodes = []
    for kind in (LANDMARK_GOAL, LANDMARK_KEY):
        runner = EpisodeRunner(phase, SimulationConfig())
        start = runner._agent_cell()
        from neural_link_game.engine.spatial_grid import minicell_to_grid_cell
        start_semantic = minicell_to_grid_cell(start)  # (0, 11): y do motor é invertido
        target = (start_semantic[0] + 5, start_semantic[1] - 5)  # (5, 6)
        runner.register_validated_landmark(kind, target)
        episodes.append(runner)
    goal_runner, key_runner = episodes
    assert goal_runner._current_route().target_kind == LANDMARK_GOAL
    assert key_runner._current_route().target_kind == LANDMARK_KEY
    assert goal_runner._route_features()[-4:] == key_runner._route_features()[-4:]
    assert goal_runner._route_features()[-4:][0] == 1.0  # há rota nos dois


def test_d5_3_measurement_landmark_under_agent_is_discarded():
    """MEDIÇÃO D5.3: um marco SOB o agente não entra nas features de
    marcos — o vetor é idêntico ao de nenhum marco (só o bloco de rota
    sinaliza a chegada, e só para o alvo escolhido da rota)."""
    spatial = _map_12x12_with_landmarks([((0, 0), LANDMARK_KEY)])
    assert spatial.landmark_features((0, 0)) == (0.0,) * 8
    assert spatial.landmark_features((0, 0)) == IndividualSpatialMap(120.0, 120.0).landmark_features((0, 0))


def test_d5_6_measurement_teleport_is_not_a_route_edge():
    """MEDIÇÃO D5.6: o planejador ignora o teleporte — com uma barreira
    vertical (x=6, y=0..10) e pads em (5,5)<->(7,5), a rota contorna a
    barreira (comprimento do BFS sem teleporte) em vez de a atravessar
    pelo salto, que seria mais curto."""
    walls = frozenset((6, y) for y in range(11))
    route = plan_route(
        start=(0, 0), candidates=(("goal", (11, 11)),),
        walls=walls, cols=12, rows=12,
    )
    assert route is not None
    plain_length = len(route)
    to_pad = find_route(
        start=(0, 0), target=(5, 5), target_kind="teleport",
        walls=walls, cols=12, rows=12,
    )
    from_pad = find_route(
        start=(7, 5), target=(11, 11), target_kind="goal",
        walls=walls, cols=12, rows=12,
    )
    assert to_pad is not None and from_pad is not None
    via_teleport = len(to_pad) + 1 + len(from_pad)  # 1 passo: o salto
    assert plain_length > via_teleport  # o salto pouparia passos e é ignorado
