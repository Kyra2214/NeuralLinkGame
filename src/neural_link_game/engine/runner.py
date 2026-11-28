"""Controle de execução, pausa, passo único e reinício."""

from enum import Enum
from typing import Callable

from neural_link_game.engine.clock import SimulationClock
from neural_link_game.engine.world import World, WorldSnapshot


class RunnerState(str, Enum):
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"


WorldUpdate = Callable[[World, float], None]


class SimulationRunner:
    def __init__(
        self,
        world: World,
        fixed_delta_seconds: float,
        *,
        update: WorldUpdate | None = None,
        max_steps_per_frame: int = 8,
    ) -> None:
        self.world = world
        self.clock = SimulationClock(
            fixed_delta_seconds,
            max_steps_per_frame=max_steps_per_frame,
        )
        self._update = update
        self._initial_snapshot: WorldSnapshot | None = None
        self.state = RunnerState.READY

    def start(self) -> None:
        if self._initial_snapshot is None:
            self._initial_snapshot = self.world.snapshot()
        self.state = RunnerState.RUNNING

    def pause(self) -> None:
        if self.state == RunnerState.RUNNING:
            self.state = RunnerState.PAUSED

    def resume(self) -> None:
        if self.state in {RunnerState.PAUSED, RunnerState.STOPPED}:
            self.state = RunnerState.RUNNING

    def stop(self) -> None:
        self.state = RunnerState.STOPPED
        self.clock.reset()

    def advance_frame(self, elapsed_seconds: float) -> int:
        if self.state != RunnerState.RUNNING:
            return 0
        return self.clock.advance(elapsed_seconds, self._fixed_update)

    def step_once(self) -> None:
        if self.state == RunnerState.RUNNING:
            raise RuntimeError("Pause a simulação antes de avançar um único passo.")
        self._fixed_update(self.clock.fixed_delta_seconds)

    def reset(self) -> None:
        if self._initial_snapshot is not None:
            self.world.restore(self._initial_snapshot)
        self.clock.reset()
        self.state = RunnerState.READY

    def _fixed_update(self, delta_seconds: float) -> None:
        self.world.begin_step()
        if self._update is not None:
            self._update(self.world, delta_seconds)
        self.world.finish_step()
