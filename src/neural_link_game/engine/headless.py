"""Execução de episódios sem renderização."""

from neural_link_game.engine.runner import SimulationRunner
from neural_link_game.engine.world import World


def run_headless(
    world: World,
    steps: int,
    fixed_delta_seconds: float,
    *,
    update=None,
) -> World:
    if steps < 0:
        raise ValueError("steps não pode ser negativo.")
    runner = SimulationRunner(world, fixed_delta_seconds, update=update)
    for _ in range(steps):
        runner.step_once()
    return world
