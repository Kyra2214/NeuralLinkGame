"""Controle de execução, pausa, passo único e reinício."""

from enum import Enum
from typing import Callable

from neural_link_game.engine.clock import SimulationClock
from neural_link_game.engine.events import issue_evaluator_authorization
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
        # Módulo 29 (C4): o runner é um sistema do avaliador — guarda o
        # snapshot inicial integral para o restart e apresenta a sua
        # própria capability em snapshot_for. O snapshot padrão (redigido)
        # não é restaurável.
        self._evaluator_authorization = issue_evaluator_authorization()
        self._update = update
        self._initial_snapshot: WorldSnapshot | None = None
        self.state = RunnerState.READY

    def start(self) -> None:
        if self._initial_snapshot is None:
            # Módulo 29 (C4): o snapshot inicial é integral (o restart
            # repõe o mundo inteiro, incluindo B) e vem de snapshot_for.
            self._initial_snapshot = self.world.snapshot_for(
                self._evaluator_authorization
            )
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
        """Avança em tempo real, preservando o passo fixo e o acumulador."""
        if self.state != RunnerState.RUNNING:
            return 0
        return self.clock.advance(elapsed_seconds, self._fixed_update)

    def advance_ticks(self, tick_budget: int) -> int:
        """Executa um orçamento explícito de ticks lógicos em um ciclo.

        Diferente de ``advance_frame``, este caminho não depende do tempo de
        parede nem altera ``fixed_delta_seconds``. A interface/coordenador pode
        solicitar mais ticks por ciclo para acelerar a simulação sem mudar a
        física ou a sequência lógica de decisões.
        """
        if (
            isinstance(tick_budget, bool)
            or not isinstance(tick_budget, int)
            or tick_budget < 0
        ):
            raise ValueError("tick_budget deve ser um inteiro não negativo.")
        if self.state != RunnerState.RUNNING or tick_budget == 0:
            return 0
        for _ in range(tick_budget):
            self._fixed_update(self.clock.fixed_delta_seconds)
        return tick_budget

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
