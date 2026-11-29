"""Pressão de exploração baseada no último ponto verde observado em cada bloco."""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean


@dataclass(slots=True)
class ExplorationPressureTracker:
    """Registra o tick exato da última descoberta verde em blocos de 100 passos.

    O valor de cada amostra é o tick da descoberta, não o tick de fim do bloco.
    A média das amostras dividida por dois define o intervalo de pressão.
    """

    sample_interval: int = 100
    penalty_per_threshold: int = -10
    samples: list[int] = field(default_factory=list)
    last_green_tick: int | None = None
    last_sampled_green_tick: int | None = None
    steps_since_green: int = 0
    penalties_applied: int = 0
    last_checkpoint: int = 0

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

    def record_green(self, *, tick: int, cell: tuple[int, int]) -> dict:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick da descoberta deve ser inteiro positivo.")
        self.last_green_tick = tick
        self.steps_since_green = 0
        self.penalties_applied = 0
        return {"tick": tick, "cell": {"x": cell[0], "y": cell[1]}}

    def advance(self, *, tick: int) -> tuple[int, ...]:
        """Avança um passo e retorna as penalidades vencidas neste passo."""
        if tick < 1:
            raise ValueError("tick deve ser positivo.")
        if tick == self.last_green_tick:
            return ()
        if self.last_green_tick is None:
            return ()
        self.steps_since_green += 1
        if tick % self.sample_interval == 0 and self.last_green_tick != self.last_sampled_green_tick:
            self.samples.append(self.last_green_tick)
            self.last_sampled_green_tick = self.last_green_tick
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
            "green_tick_samples": list(self.samples),
            "last_green_tick": self.last_green_tick,
            "steps_since_green": self.steps_since_green,
            "average_green_tick": mean(self.samples) if self.samples else None,
            "penalty_interval": self.threshold,
            "penalties_applied": self.penalties_applied,
        }
