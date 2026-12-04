import pytest

from neural_link_game.engine.runner import SimulationRunner
from neural_link_game.engine.world import World


def test_advance_ticks_executes_exact_budget_with_fixed_delta():
    updates = []
    delta = 1.0 / 60.0
    world = World()
    runner = SimulationRunner(
        world,
        delta,
        update=lambda current, step: updates.append((current.tick, step)),
    )
    runner.start()

    assert runner.advance_ticks(5) == 5
    assert world.tick == 5
    assert updates == [(tick, delta) for tick in range(1, 6)]


def test_advance_ticks_does_not_run_while_paused_or_ready():
    world = World()
    runner = SimulationRunner(world, 1.0 / 60.0)

    assert runner.advance_ticks(3) == 0
    assert world.tick == 0

    runner.start()
    runner.pause()
    assert runner.advance_ticks(3) == 0
    assert world.tick == 0


def test_advance_ticks_resumes_after_pause():
    world = World()
    runner = SimulationRunner(world, 1.0 / 60.0)
    runner.start()
    runner.pause()

    assert runner.advance_ticks(2) == 0
    runner.resume()
    assert runner.advance_ticks(4) == 4
    assert world.tick == 4


@pytest.mark.parametrize("budget", [-1, 1.5, True, "2", None])
def test_advance_ticks_rejects_invalid_budget(budget):
    runner = SimulationRunner(World(), 1.0 / 60.0)
    runner.start()

    with pytest.raises(ValueError, match="tick_budget"):
        runner.advance_ticks(budget)


def test_zero_tick_budget_is_a_noop():
    world = World()
    runner = SimulationRunner(world, 1.0 / 60.0)
    runner.start()

    assert runner.advance_ticks(0) == 0
    assert world.tick == 0
