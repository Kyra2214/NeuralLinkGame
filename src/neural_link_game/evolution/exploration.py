"""Pressão de exploração baseada no último ponto verde de cada bloco de 100 passos."""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean


@dataclass(slots=True)
class ExplorationPressureTracker:
    """Amostra a distância A→última célula verde, nunca o fim do turno."""

    sample_interval: int = 100
    penalty_per_threshold: int = -10
    samples: list[float] = field(default_factory=list)
    last_green_tick: int | None = None
    last_green_cell: tuple[int, int] | None = None
    last_green_distance: float | None = None
    steps_since_green: int = 0
    penalties_applied: int = 0

    def __post_init__(self) -> None:
        if self.sample_interval < 1:
            raise ValueError("sample_interval deve ser positivo.")
        if self.penalty_per_threshold >= 0:
            raise ValueError("penalty_per_threshold deve ser negativo.")

    @property
    def threshold(self) -> int | None:
        if not self.samples:
            return None
        return max(1, round(mean(self.samples) / 2))

    def record_green(
        self, *, tick: int, cell: tuple[int, int], distance_from_origin: float
    ) -> dict:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick da descoberta deve ser inteiro positivo.")
        if distance_from_origin < 0:
            raise ValueError("distância desde A não pode ser negativa.")
        self.last_green_tick = tick
        self.last_green_cell = cell
        self.last_green_distance = float(distance_from_origin)
        self.steps_since_green = 0
        self.penalties_applied = 0
        return {
            "tick": tick,
            "cell": {"x": cell[0], "y": cell[1]},
            "distance_from_origin": float(distance_from_origin),
        }

    def advance(self, *, tick: int) -> tuple[int, ...]:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick deve ser positivo.")
        if self.last_green_tick is None:
            return ()
        if tick > self.last_green_tick:
            self.steps_since_green += 1
        if tick % self.sample_interval == 0 and self.last_green_distance is not None:
            self.samples.append(self.last_green_distance)
        threshold = self.threshold
        if threshold is None:
            return ()
        due = self.steps_since_green // threshold
        penalties = []
        while self.penalties_applied < due:
            self.penalties_applied += 1
            penalties.append(self.penalty_per_threshold)
        return tuple(penalties)

    def to_dict(self) -> dict:
        return {
            "sample_interval": self.sample_interval,
            "green_distance_samples_from_A": list(self.samples),
            "last_green_tick": self.last_green_tick,
            "last_green_cell": {"x": self.last_green_cell[0], "y": self.last_green_cell[1]} if self.last_green_cell else None,
            "steps_since_green": self.steps_since_green,
            "average_green_distance_from_A": mean(self.samples) if self.samples else None,
            "penalty_interval": self.threshold,
            "penalties_applied": self.penalties_applied,
        }
