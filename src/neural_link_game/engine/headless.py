"""Execução de episódios sem renderização."""

from neural_link_game.engine.runner import SimulationRunner
from neural_link_game.engine.world import World


def run_headless(
    world: World,
    steps: int,
    fixed_delta_seconds: float,
) -> World:
    if steps < 0:
        raise ValueError("steps não pode ser negativo.")
    runner = SimulationRunner(world, fixed_delta_seconds)
    runner.start()
    for _ in range(steps):
        runner.step_once()
    return world
