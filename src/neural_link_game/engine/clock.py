"""Relógio de simulação com passo fixo."""

from math import isfinite
from typing import Callable


class SimulationClock:
    def __init__(
        self,
        fixed_delta_seconds: float,
        *,
        max_steps_per_frame: int = 8,
    ) -> None:
        if not isfinite(fixed_delta_seconds) or fixed_delta_seconds <= 0:
            raise ValueError("fixed_delta_seconds deve ser positivo e finito.")
        if max_steps_per_frame < 1:
            raise ValueError("max_steps_per_frame deve ser pelo menos 1.")
        self.fixed_delta_seconds = fixed_delta_seconds
        self.max_steps_per_frame = max_steps_per_frame
        self._accumulator = 0.0

    @property
    def interpolation_alpha(self) -> float:
        return min(1.0, self._accumulator / self.fixed_delta_seconds)

    @property
    def accumulated_seconds(self) -> float:
        return self._accumulator

    def advance(self, elapsed_seconds: float, update: Callable[[float], None]) -> int:
        if not isfinite(elapsed_seconds) or elapsed_seconds < 0:
            raise ValueError("elapsed_seconds deve ser finito e não negativo.")
        self._accumulator += elapsed_seconds
        steps = 0
        while (
            self._accumulator >= self.fixed_delta_seconds
            and steps < self.max_steps_per_frame
        ):
            update(self.fixed_delta_seconds)
            self._accumulator -= self.fixed_delta_seconds
            steps += 1
        return steps

    def reset(self) -> None:
        self._accumulator = 0.0
