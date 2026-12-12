"""Sondas de RECONCILIAÇÃO da decisão 3 (H-G3/D8) — caracterização.

Propósito: pinar factos que os dois dossiês (DECISAO-3-H-G3-D8-2026-12-12
e PROPOSTA-DECISAO-3-HG3-D8-2026-12-11) afirmam de forma divergente ou
incompleta, sem mudar comportamento:

1. O portão de segredo atual é de CÉLULA, não de identidade: aplicado a
   marcos, excluiria GOAL/KEY/DOOR (células secretas de objetivo) e
   deixaria passar ENEMY/TRAP/TELEPORT neste mapa. Herdar marcos exige
   portão de identidade novo — o atual não serve tal como está.
2. Rota chave→porta: portador da chave sem marco DOOR nem GOAL não tem
   candidato de rota (KEY sai dos candidatos após a coleta); com DOOR
   próprio tem rota para a porta; com GOAL validado a rota é para B e
   o DOOR fica sombreado (prioridade GOAL > DOOR > KEY, primeira rota
   viável vence, desconhecido é passável no BFS).
3. Geometria DOOR→B: a porta é vizinha ortogonal de B e a única entrada
   do quartinho; conhecer a célula da porta reduz B aos vizinhos
   ortogonais dela — vazamento por adjacência demonstrável sem código
   novo (só geometria do mapa + marco no mapa do recém-nascido).

Quadro do MOTOR (y invertido face ao desenho): B (11,0), porta (10,0),
chave (6,5), A (0,11).
"""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import (
    LANDMARK_DOOR,
    LANDMARK_GOAL,
    LANDMARK_KEY,
    EpisodeRunner,
    _cell_is_secret,
    _wall_is_secret_or_adjacent,
)
from neural_link_game.examples.key_door_teleport_12x12 import build_phase

GOAL = (11, 0)
DOOR = (10, 0)
KEY = (6, 5)
# ENEMY/TRAP/TELEPORT no quadro do motor (desenho: inimigo (6,4),
# armadilhas (8,4)/(4,8), pads (10,4)/(1,8)).
NON_SECRET_LANDMARKS = [(6, 7), (8, 7), (4, 3), (10, 7), (1, 3)]


def _runner():
    phase, _info = build_phase()
    return EpisodeRunner(phase, SimulationConfig())


def test_secret_gate_is_cell_based_not_identity_based():
    """Portão atual exclui GOAL/KEY/DOOR e deixa ENEMY/TRAP/TELEPORT."""
    runner = _runner()
    secret = runner._secret_semantic_cells()
    assert secret == frozenset({GOAL, DOOR, KEY})
    for cell in (GOAL, DOOR, KEY):
        assert _cell_is_secret(cell, secret_semantic_cells=secret, frame="semantic")
        assert _wall_is_secret_or_adjacent(cell, secret_semantic_cells=secret)
    for cell in NON_SECRET_LANDMARKS:
        assert not _cell_is_secret(cell, secret_semantic_cells=secret, frame="semantic")
        # Nem o portão largo das paredes (Chebyshev <= 1) os exclui aqui.
        assert not _wall_is_secret_or_adjacent(cell, secret_semantic_cells=secret)


def test_key_carrier_without_door_or_goal_has_no_route():
    """Coleta a chave sem conhecer porta/B: nenhum candidato de rota."""
    runner = _runner()
    runner.individual_map.add_landmark(KEY, LANDMARK_KEY)
    assert runner._route_candidates() == ((LANDMARK_KEY, KEY),)
    runner._mission_funnel["key_collected_tick"] = 100
    assert runner._route_candidates() == ()
    assert runner._current_route() is None


def test_key_carrier_with_own_door_landmark_routes_to_door():
    runner = _runner()
    runner.individual_map.add_landmark(DOOR, LANDMARK_DOOR)
    runner._mission_funnel["key_collected_tick"] = 100
    assert runner._route_candidates() == ((LANDMARK_DOOR, DOOR),)
    route = runner._current_route()
    assert route is not None
    assert route.target_kind == LANDMARK_DOOR
    assert route.target_cell == DOOR


def test_validated_goal_shadows_door_in_route_priority():
    """Com GOAL validado, a rota proposta é para B; DOOR não é o alvo."""
    runner = _runner()
    runner.individual_map.add_landmark(GOAL, LANDMARK_GOAL)
    runner.individual_map.add_landmark(DOOR, LANDMARK_DOOR)
    runner._mission_funnel["key_collected_tick"] = 100
    assert runner._route_candidates()[0] == (LANDMARK_GOAL, GOAL)
    route = runner._current_route()
    assert route is not None
    assert route.target_kind == LANDMARK_GOAL
    # O BFS trata o desconhecido como passável: a rota para B não é
    # obrigada a passar pela célula da porta.
    assert DOOR not in route.waypoints or route.waypoints[-1] == GOAL


def test_door_cell_reveals_b_by_adjacency_geometry():
    """Conhecer a porta reduz B a vizinho ortogonal dela (vazamento)."""
    # Vizinhos ortogonais da porta no quadro do motor.
    neighbors = {(DOOR[0] + dx, DOOR[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    assert GOAL in neighbors
    # B só tem dois vizinhos ortogonais dentro do mapa: porta e parede
    # do quartinho (11,1) — a porta é a única entrada.
    b_neighbors = {
        (GOAL[0] + dx, GOAL[1] + dy)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        if 0 <= GOAL[0] + dx < 12 and 0 <= GOAL[1] + dy < 12
    }
    assert b_neighbors == {DOOR, (11, 1)}
    # Um recém-nascido com marco DOOR herdado já teria sinal direcional
    # não-nulo no tick 0 (route_planning sempre ligado).
    runner = _runner()
    assert runner.individual_map.landmark_features((0, 11)) == (0.0,) * 8
    runner.individual_map.add_landmark(DOOR, LANDMARK_DOOR)
    assert any(v != 0.0 for v in runner.individual_map.landmark_features((0, 11)))
