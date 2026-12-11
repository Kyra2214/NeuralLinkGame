"""Testes do mapa navegável + planejamento próprio de rota (mudança de desenho 2026-12-10).

Cobertura:
- BFS próprio do agente (``route_planning``): rota, desvio de parede,
  alvo murado (porta fechada), sem rota, prioridade de alvos, direção.
- Mapa: paredes inferidas (e desmarcadas ao entrar), marcos com
  identidade, sensor direcional de marcos.
- Episódio: 12 entradas novas ao final, sempre ligadas desde 2026-12-11
  (decisão de Alexandre — não existe desativar); segredo
  de B (negativo: sem validação não há marco nem rota para B); B
  validado (positivo: marco, rota e direção chegam à decisão).
- Integração: planejador usa o waypoint da rota; inferência de parede
  por colisão com comando; resumo sem coordenadas; reset preserva a flag.
- Regressão da feature de fração (investigação §3.1): na construção
  real do episódio (120×120 minicélulas) ela NÃO satura — a prova da
  investigação usou ``IndividualSpatialMap(12, 12)``, construção que
  nunca acontece em produção.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import MAP_FEATURE_COUNT, EpisodeRunner
from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.engine.individual_planning import IndividualPlanner
from neural_link_game.engine.route_planning import (
    LANDMARK_DOOR,
    LANDMARK_ENEMY,
    LANDMARK_GOAL,
    LANDMARK_KEY,
    LANDMARK_TELEPORT,
    LANDMARK_TRAP,
    ROUTE_FEATURE_COUNT,
    Route,
    find_route,
    plan_route,
    waypoint_direction,
)
from neural_link_game.engine.spatial_grid import MINI_GRID_SUBDIVISIONS as SUB
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.key_door_teleport_12x12 import build_phase
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


# --------------------------------------------------------------------- BFS
def test_route_open_grid_is_shortest_and_connected():
    route = find_route(
        start=(0, 0), target=(2, 2), target_kind=LANDMARK_GOAL,
        walls=frozenset(), cols=5, rows=5,
    )
    assert route is not None
    assert route.target_kind == LANDMARK_GOAL
    assert route.target_cell == (2, 2)
    assert len(route) == 4  # Manhattan
    assert route.next_waypoint in ((1, 0), (0, 1))
    cells = [(0, 0), *route.waypoints]
    assert all(
        abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
        for a, b in zip(cells, cells[1:])
    )


def test_route_goes_around_walls():
    walls = frozenset({(1, 0), (1, 1), (1, 2)})
    route = find_route(
        start=(0, 1), target=(2, 1), target_kind=LANDMARK_KEY,
        walls=walls, cols=5, rows=5,
    )
    assert route is not None
    assert not any(cell in walls for cell in route.waypoints)
    assert len(route) == 6  # a coluna 1 está bloqueada nas linhas 0-2: desvia por baixo


def test_route_none_when_target_enclosed():
    walls = frozenset({(1, 2), (3, 2), (2, 1), (2, 3)})
    assert (
        find_route(
            start=(0, 0), target=(2, 2), target_kind=LANDMARK_GOAL,
            walls=walls, cols=5, rows=5,
        )
        is None
    )


def test_walled_target_is_approached_not_entered():
    # Porta fechada: a rota termina no melhor vizinho alcançável.
    walls = frozenset({(2, 2)})
    route = find_route(
        start=(0, 2), target=(2, 2), target_kind=LANDMARK_DOOR,
        walls=walls, cols=5, rows=5,
    )
    assert route is not None
    assert route.target_cell == (2, 2)
    assert route.waypoints[-1] in ((1, 2), (2, 1), (2, 3))
    assert (2, 2) not in route.waypoints


def test_route_already_at_target_is_empty():
    route = find_route(
        start=(2, 2), target=(2, 2), target_kind=LANDMARK_GOAL,
        walls=frozenset(), cols=5, rows=5,
    )
    assert route is not None
    assert len(route) == 0
    assert route.next_waypoint is None


def test_plan_route_tries_candidates_in_priority_order():
    walls = frozenset({(1, 2), (3, 2), (2, 1), (2, 3)})  # B cercado
    route = plan_route(
        start=(0, 0),
        candidates=((LANDMARK_GOAL, (2, 2)), (LANDMARK_DOOR, (4, 4))),
        walls=walls, cols=5, rows=5,
    )
    assert route is not None
    assert route.target_kind == LANDMARK_DOOR
    assert route.target_cell == (4, 4)
    assert (
        plan_route(
            start=(0, 0),
            candidates=((LANDMARK_GOAL, (2, 2)),),
            walls=walls, cols=5, rows=5,
        )
        is None
    )


def test_plan_route_rejects_out_of_bounds():
    with pytest.raises(ValueError):
        find_route(
            start=(0, 0), target=(9, 9), target_kind=LANDMARK_GOAL,
            walls=frozenset(), cols=5, rows=5,
        )


def test_waypoint_direction_is_unit_and_zero_at_target():
    assert waypoint_direction(current=(0, 0), waypoint=(3, 0)) == pytest.approx((1.0, 0.0))
    dx, dy = waypoint_direction(current=(0, 0), waypoint=(1, 1))
    assert dx == pytest.approx(2 ** 0.5 / 2) and dy == pytest.approx(2 ** 0.5 / 2)
    assert waypoint_direction(current=(2, 2), waypoint=(2, 2)) == (0.0, 0.0)


# --------------------------------------------------------------------- mapa
def test_walls_are_added_removed_and_cleared_on_entry():
    spatial = IndividualSpatialMap(120.0, 120.0)
    assert spatial.add_wall((3, 11))
    assert spatial.is_wall((3, 11))
    assert not spatial.add_wall((3, 11))  # idempotente
    assert spatial.walls() == frozenset({(3, 11)})
    assert spatial.remove_wall((3, 11))
    assert not spatial.is_wall((3, 11))
    assert not spatial.remove_wall((3, 11))
    spatial.add_wall((3, 11))
    spatial.record_visit((35, 115))  # minicélula da célula semântica (3, 11)
    assert not spatial.is_wall((3, 11))  # entrou: não é parede


def test_landmarks_have_identity_and_first_wins():
    spatial = IndividualSpatialMap(120.0, 120.0)
    assert spatial.add_landmark((11, 0), LANDMARK_GOAL)
    assert spatial.landmark_kind((11, 0)) == LANDMARK_GOAL
    assert spatial.landmark_kind((0, 0)) is None
    assert spatial.landmark_cells(LANDMARK_GOAL) == frozenset({(11, 0)})
    assert spatial.landmark_cells(LANDMARK_KEY) == frozenset()
    assert not spatial.add_landmark((11, 0), LANDMARK_KEY)  # primeira vence
    assert spatial.landmark_kind((11, 0)) == LANDMARK_GOAL
    with pytest.raises(ValueError):
        spatial.add_landmark((1, 1), "tesouro")
    with pytest.raises(ValueError):
        spatial.landmark_cells("tesouro")
    spatial.clear()
    assert spatial.landmark_kind((11, 0)) is None
    assert spatial.walls() == frozenset()


def test_landmark_features_distinguish_goal_from_trap():
    spatial = IndividualSpatialMap(120.0, 120.0)
    spatial.add_landmark((11, 5), LANDMARK_GOAL)  # leste do agente (5, 5)
    spatial.add_landmark((0, 5), LANDMARK_TRAP)  # oeste
    values = spatial.landmark_features((5, 5))
    assert len(values) == 8
    assert values[0] > 0.0  # E: B atrai
    assert values[4] < 0.0  # O: armadilha repele
    assert all(value == 0.0 for index, value in enumerate(values) if index not in (0, 4))
    assert values[0] > abs(values[4])  # B pesa mais que armadilha


def test_landmark_features_are_zero_without_landmarks():
    spatial = IndividualSpatialMap(120.0, 120.0)
    spatial.record_visit((50, 50))
    assert spatial.landmark_features((5, 5)) == (0.0,) * 8


def test_fraction_feature_is_alive_in_production_construction():
    # Regressão da investigação §3.1: a construção real do episódio é
    # 120×120 minicélulas (12×12 mundo × 10). Semear B (100 minicélulas)
    # dá ~0,007 — não 0,694 nem saturação. A prova da investigação usou
    # IndividualSpatialMap(12, 12), que nunca acontece em produção.
    spatial = IndividualSpatialMap(12 * SUB, 12 * SUB)
    assert spatial.features(0.5 * SUB, 11.5 * SUB)[19] == 0.0
    b_cells = [
        (mx, my)
        for mx in range(11 * SUB, 12 * SUB)
        for my in range(0, SUB)
    ]
    spatial.add_known_many(b_cells, origin="memory")
    fraction_with_b = spatial.features(0.5 * SUB, 11.5 * SUB)[19]
    assert fraction_with_b == pytest.approx(100 / 14400)
    assert fraction_with_b < 0.01
    spatial.add_known_many(
        [(x, 50) for x in range(1000)], origin="memory"
    )
    assert spatial.features(0.5 * SUB, 11.5 * SUB)[19] > fraction_with_b


# ------------------------------------------------------------------ episódio
def _route_runner(*, validated_b: bool = False) -> EpisodeRunner:
    phase, _info = build_phase()
    runner = EpisodeRunner(phase, SimulationConfig())
    runner.individual_map_sensor_enabled = True
    runner.route_planning_enabled = True
    if validated_b:
        runner.collective_memory = SimpleNamespace(
            validated_final_point=lambda *, phase_id, phase_revision, authorization: (11, 0)
        )
    return runner


def _route_block(runner: EpisodeRunner) -> tuple[float, ...]:
    return tuple(runner.observe()[-ROUTE_FEATURE_COUNT:])


def test_route_flag_adds_twelve_inputs_at_the_end():
    # Desde 2026-12-11 o planejamento de rota é SEMPRE ligado (decisão
    # de Alexandre — não existe desativar): todo episódio já nasce com
    # o bloco de rota ao final da observação.
    phase, _info = build_phase()
    runner = EpisodeRunner(phase, SimulationConfig())
    runner.individual_map_sensor_enabled = True
    assert runner.route_planning_enabled is True
    layout = runner.observation_extra_layout()
    assert layout[-1] == {"name": "route_planning", "width": ROUTE_FEATURE_COUNT}
    assert runner.sensor_layout()[-1] == {
        "name": "route_planning", "output_size": ROUTE_FEATURE_COUNT,
    }
    assert runner.extra_input_size == ROUTE_FEATURE_COUNT + MAP_FEATURE_COUNT
    # 24 sensores base + 20 do mapa individual + 12 da rota (sempre ligada).
    assert len(runner.observe()) == 56


def test_no_landmark_means_no_route_and_no_leak():
    runner = _route_runner()
    assert _route_block(runner) == (0.0,) * ROUTE_FEATURE_COUNT
    assert runner.individual_map.landmark_kind((11, 0)) is None
    assert runner._current_route() is None


def test_secret_cells_never_become_landmarks_by_visit():
    # Negativo de segredo: visitar células (inclusive perto de B) não
    # cria marco de B — o portão do módulo 04 continua valendo.
    runner = _route_runner()
    runner._record_spatial_visit((105, 5), (106, 5))  # perto de B, sem ser B
    runner._record_spatial_visit((106, 5), (115, 5))  # célula de B: secreta
    assert runner.individual_map.landmark_kind((11, 0)) is None
    assert runner._current_route() is None
    assert _route_block(runner) == (0.0,) * ROUTE_FEATURE_COUNT


def test_validated_b_becomes_landmark_and_route():
    runner = _route_runner(validated_b=True)
    block = _route_block(runner)
    landmark_values, route_values = block[:8], block[8:]
    assert runner.individual_map.landmark_kind((11, 0)) == LANDMARK_GOAL
    route = runner._current_route()
    assert route is not None
    assert route.target_kind == LANDMARK_GOAL
    assert route.target_cell == (11, 0)
    assert len(route) == 22  # 11 leste + 11 sul, sem paredes conhecidas
    assert route.next_waypoint in ((1, 11), (0, 10))
    assert route_values[0] == 1.0  # tem rota
    assert route_values[1] == pytest.approx(
        waypoint_direction(current=(0, 11), waypoint=route.next_waypoint)[0]
    )
    assert route_values[2] == pytest.approx(
        waypoint_direction(current=(0, 11), waypoint=route.next_waypoint)[1]
    )
    assert 0.0 < route_values[3] <= 1.0
    # O marco de B aparece no setor SE (índice 7) e em nenhum outro.
    assert landmark_values[7] > 0.0
    assert all(value == 0.0 for index, value in enumerate(landmark_values) if index != 7)


def test_register_validated_landmark_rejects_out_of_bounds_and_bad_kind():
    runner = _route_runner()
    with pytest.raises(ValueError):
        runner.register_validated_landmark(LANDMARK_GOAL, (12, 0))
    with pytest.raises(ValueError):
        runner.register_validated_landmark("tesouro", (1, 1))
    assert runner.register_validated_landmark(LANDMARK_KEY, (6, 6))
    assert runner.individual_map.landmark_kind((6, 6)) == LANDMARK_KEY


def test_planner_uses_route_waypoint_in_follow_known():
    spatial = IndividualSpatialMap(120.0, 120.0)
    planner = IndividualPlanner((5, 5))
    planner.declare(
        tick_before=0, cell=(5, 5), action=(1.0, 0.0),
        mode="follow_known", individual_map=spatial,
        route_waypoint=(8, 5),
    )
    # Alvo = centro da célula semântica (8, 5), em minicélulas.
    assert planner.target == (8 * SUB + SUB // 2, 5 * SUB + SUB // 2)
    planner2 = IndividualPlanner((5, 5))
    planner2.declare(
        tick_before=0, cell=(5, 5), action=(1.0, 0.0),
        mode="follow_known", individual_map=spatial,
    )
    assert planner2.target == (5 + 3, 5)  # heurística antiga, sem rota


def test_wall_inference_from_blocked_move():
    runner = _route_runner()
    # Agente em A (0.5, 11.5) -> célula semântica (0, 11).
    assert runner._infer_wall_from_blocked_move((1.0, 0.0), (0.0, 0.0)) == (1, 11)
    assert runner._infer_wall_from_blocked_move((0.0, -1.0), (0.0, 0.0)) == (0, 10)
    # Deslizando para o leste (deslocou em x): só o eixo y está bloqueado.
    # No quadro do motor y cresce para cima: empurrar (1, -1) e não sair
    # do lugar em y marca a parede ao sul.
    assert runner._infer_wall_from_blocked_move((1.0, -1.0), (0.09, 0.0)) == (0, 10)
    # Sem comando, ou sem eixo bloqueado: nenhuma inferência.
    assert runner._infer_wall_from_blocked_move((0.0, 0.0), (0.0, 0.0)) is None
    assert runner._infer_wall_from_blocked_move((1.0, 0.0), (0.09, 0.0)) is None
    # Comando fraco não infere.
    assert runner._infer_wall_from_blocked_move((0.2, 0.0), (0.0, 0.0)) is None


def test_planning_summary_has_route_without_coordinates():
    runner = _route_runner(validated_b=True)
    runner.contextual_planning_enabled = True
    runner.observe()
    summary = runner.planning_summary  # propriedade, não método
    assert summary is not None
    route_info = summary["route"]
    assert route_info["enabled"] is True
    assert route_info["has_route"] is True
    assert route_info["target_kind"] == LANDMARK_GOAL
    assert route_info["waypoints_remaining"] == 22
    assert "target_cell" not in route_info
    assert "(11, 0)" not in str(route_info)


def test_reset_preserves_route_flag_and_map():
    runner = _route_runner(validated_b=True)
    runner.observe()  # semeia B
    runner.reset()
    assert runner.route_planning_enabled
    assert runner.individual_map.landmark_kind((11, 0)) == LANDMARK_GOAL


# ------------------------------------------------------------------- factory
def test_factory_route_flag_cannot_be_disabled(tmp_path):
    # Desde 2026-12-11: route_planning é sempre ligado; False é rejeitado.
    phase, _info = build_phase()
    with pytest.raises(ValueError):
        PopulationFactory().create(
            phase, population_size=1, seed=7, route_planning=False
        )


def test_factory_route_on_without_individual_learning(tmp_path):
    # A rota lê o mapa navegável do episódio (que existe sempre), não o
    # sensor de mapa da aprendizagem individual: não exige mais
    # individual_learning. 24 sensores base + 12 da rota.
    phase, _info = build_phase()
    pop = PopulationFactory().create(phase, population_size=1, seed=7)
    episode = pop.members[0].episode
    assert episode.route_planning_enabled is True
    assert len(episode.observe()) == 36
    assert pop.metadata["neural_interface"]["route_planning"] is True


def test_factory_route_flag_grows_interface_by_twelve(tmp_path):
    phase, _info = build_phase()
    pop = PopulationFactory().create(
        phase, population_size=1, seed=7,
        individual_learning=True, spatial_chat_decision=True,
        route_planning=True, learning_memory_dir=str(tmp_path),
    )
    episode = pop.members[0].episode
    assert len(episode.observe()) == 66  # 54 com canal ligado + 12 da rota
    assert pop.metadata["neural_interface"]["route_planning"] is True


def test_enable_route_planning_retrofit(tmp_path):
    # Desde 2026-12-11 a fábrica já cria a população com a rota ligada:
    # ``enable_route_planning`` é legado e devolve False (já estava ligada).
    from neural_link_game.evolution.population import enable_route_planning

    phase, _info = build_phase()
    pop = PopulationFactory().create(
        phase, population_size=2, seed=7,
        individual_learning=True, spatial_chat_decision=True,
        learning_memory_dir=str(tmp_path),
    )
    assert len(pop.members[0].episode.observe()) == 66
    assert enable_route_planning(pop) is False  # já ligada; nada a expandir


# --------------------------------------------------------------------- smoke
class _EastBrain:
    """Cérebro fixo: empurra para o leste, modo seguir-conhecido."""

    def decide(self, observation):
        return (1.0, 0.0, 0.0, 0.8)


def test_smoke_east_push_infers_wall_and_route_appears_with_validated_b(tmp_path):
    phase, _info = build_phase()
    pop = PopulationFactory().create(
        phase, population_size=1, seed=7,
        individual_learning=True, spatial_chat_decision=True,
        route_planning=True, learning_memory_dir=str(tmp_path),
    )
    episode = pop.members[0].episode
    episode.agent.brain = _EastBrain()
    walls_before = set(episode.individual_map.walls())
    alive = True
    for _ in range(120):
        observation = episode.observe()
        action = episode.decide(observation)
        alive = episode.step(action)  # True = a vida continua
        if episode.individual_map.walls() - walls_before:
            break
        if not alive:
            break
    walls = episode.individual_map.walls()
    # Empurrando para o leste a partir de A, o primeiro obstáculo é a
    # parede em (3, 11) no quadro do motor.
    assert (3, 11) in walls
    # Sem B validado, a rota continua inexistente (segredo mantido vivo).
    assert episode._current_route() is None
    # Com B validado, a rota própria aparece e desvia da parede inferida.
    episode.collective_memory = SimpleNamespace(
        validated_final_point=lambda *, phase_id, phase_revision, authorization: (11, 0)
    )
    episode._route_cache_tick = None
    episode._individual_map_seeded = False
    episode.observe()
    route = episode._current_route()
    assert route is not None
    assert route.target_kind == LANDMARK_GOAL
    assert route.target_cell == (11, 0)
    assert (3, 11) not in route.waypoints
    # O desvio pela linha de baixo não custa mais que o Manhattan: a
    # parede é contornada sem alongar a rota.
    from neural_link_game.engine.spatial_grid import minicell_to_grid_cell

    current = minicell_to_grid_cell(episode._agent_cell())
    manhattan = abs(current[0] - 11) + abs(current[1] - 0)
    assert len(route) == manhattan
    assert route.waypoints[-1] == (11, 0)
