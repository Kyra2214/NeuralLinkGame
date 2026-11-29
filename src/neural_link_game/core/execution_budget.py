"""Limites explícitos para duração e paralelismo de uma execução."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    max_population_steps: int | None = None
    max_wall_seconds: float | None = None
    max_workers: int | None = None
    max_population_size: int | None = None
    max_entities_per_world: int | None = None
    max_memory_bytes: int | None = None
    hard_memory_limit_bytes: int | None = None

    def __post_init__(self) -> None:
        if self.max_population_steps is not None and (
            isinstance(self.max_population_steps, bool)
            or not isinstance(self.max_population_steps, int)
            or self.max_population_steps < 1
        ):
            raise ValueError("max_population_steps deve ser inteiro positivo.")
        if self.max_wall_seconds is not None and (
            isinstance(self.max_wall_seconds, bool)
            or not isinstance(self.max_wall_seconds, (int, float))
            or not isfinite(self.max_wall_seconds)
            or self.max_wall_seconds <= 0
        ):
            raise ValueError("max_wall_seconds deve ser positivo e finito.")
        if self.max_population_size is not None and (
            isinstance(self.max_population_size, bool)
            or not isinstance(self.max_population_size, int)
            or self.max_population_size < 1
        ):
            raise ValueError("max_population_size deve ser inteiro positivo.")
        if self.max_entities_per_world is not None and (
            isinstance(self.max_entities_per_world, bool)
            or not isinstance(self.max_entities_per_world, int)
            or self.max_entities_per_world < 1
        ):
            raise ValueError("max_entities_per_world deve ser inteiro positivo.")
        if self.max_memory_bytes is not None and (
            isinstance(self.max_memory_bytes, bool)
            or not isinstance(self.max_memory_bytes, int)
            or self.max_memory_bytes < 1
        ):
            raise ValueError("max_memory_bytes deve ser inteiro positivo.")
        if self.hard_memory_limit_bytes is not None and (
            isinstance(self.hard_memory_limit_bytes, bool)
            or not isinstance(self.hard_memory_limit_bytes, int)
            or self.hard_memory_limit_bytes < 1
        ):
            raise ValueError("hard_memory_limit_bytes deve ser inteiro positivo.")
        if self.max_workers is not None and (
            isinstance(self.max_workers, bool)
            or not isinstance(self.max_workers, int)
            or self.max_workers < 1
        ):
            raise ValueError("max_workers deve ser inteiro positivo.")
