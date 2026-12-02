from math import isclose

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.spatial_grid import (
    MINI_GRID_SUBDIVISIONS,
    cell_center_world,
    world_to_cell,
)
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def test_world_positions_are_mapped_to_ten_by_ten_mini_cells():
    assert MINI_GRID_SUBDIVISIONS == 10
    assert world_to_cell(0.0, 0.0) == (0, 0)
    assert world_to_cell(0.099, 0.099) == (0, 0)
    assert world_to_cell(0.1, 0.1) == (1, 1)
    assert world_to_cell(1.0, 2.0) == (10, 20)


def test_mini_cell_center_converts_back_to_world_units():
    x, y = cell_center_world((13, 27))
    assert isclose(x, 1.35)
    assert isclose(y, 2.75)
    assert world_to_cell(x, y) == (13, 27)


def test_episode_moves_one_mini_cell_per_tick():
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())
    runner.agent.transform = Transform2D(position=Vector2(10.0, 200.0))
    start = runner.agent.transform.position
    runner.step((1.0, 0.0))
    end = runner.agent.transform.position
    assert isclose(end.x - start.x, 0.1, abs_tol=1e-8)
    assert isclose(end.y - start.y, 0.0, abs_tol=1e-8)


def test_mini_cell_displacement_is_independent_of_fixed_delta():
    for delta in (1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0):
        runner = EpisodeRunner(
            create_single_goal_400_phase(),
            SimulationConfig(fixed_delta_seconds=delta),
        )
        runner.agent.transform = Transform2D(position=Vector2(10.0, 200.0))
        start = runner.agent.transform.position
        runner.step((1.0, 0.0))
        end = runner.agent.transform.position
        assert isclose(end.x - start.x, 0.1, abs_tol=1e-8)
        assert isclose(end.y - start.y, 0.0, abs_tol=1e-8)


def test_mini_grid_map_has_ten_times_world_resolution():
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())
    assert runner.individual_map.world_width == 4000.0
    assert runner.individual_map.world_height == 4000.0
    assert runner.spatial_map_id.endswith(":grid:10")
