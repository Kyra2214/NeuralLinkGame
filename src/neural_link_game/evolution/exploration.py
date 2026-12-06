"""Pressão de exploração com relógio global e referência geométrica espacial."""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean


@dataclass(slots=True)
class ExplorationPressureTracker:
    """Cobra por falta de contribuição global nova, sem confundir isso com inatividade.

    Os primeiros 100 passos formam a janela inicial de exploração. Sem descoberta
    global nova, a primeira cobrança ocorre após mais 50 passos (passo 150).
    Qualquer descoberta global nova reinicia o relógio; somente descobertas
    espaciais atualizam a referência geométrica usada para estimar o intervalo.
    """

    sample_interval: int = 100
    penalty_per_threshold: int = -10
    initial_grace_steps: int = 100
    initial_threshold: int = 50
    samples: list[float] = field(default_factory=list)
    last_green_tick: int | None = None
    last_discovery_tick: int | None = None
    last_green_cell: tuple[int, int] | None = None
    last_green_distance: float | None = None
    steps_since_green: int = 0
    penalties_applied: int = 0

    def __post_init__(self) -> None:
        if self.sample_interval < 1:
            raise ValueError("sample_interval deve ser positivo.")
        if self.penalty_per_threshold >= 0:
            raise ValueError("penalty_per_threshold deve ser negativo.")
        if self.initial_grace_steps < 0 or self.initial_threshold < 1:
            raise ValueError("janela inicial e intervalo inicial inválidos.")

    @property
    def threshold(self) -> int:
        # Uma única rota já fornece a referência: distância / 2.
        # Com várias amostras, usa a média das distâncias / 2.
        if self.samples:
            reference_distance = mean(self.samples)
        elif self.last_green_distance is not None:
            reference_distance = self.last_green_distance
        else:
            return self.initial_threshold
        return max(1, round(reference_distance / 2))

    def record_discovery(self, *, tick: int) -> None:
        """Reinicia a pressão após qualquer descoberta global nova e válida."""
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick da descoberta deve ser inteiro positivo.")
        self.last_discovery_tick = tick
        self.steps_since_green = 0
        self.penalties_applied = 0

    def record_green(
        self, *, tick: int, cell: tuple[int, int], distance_from_origin: float
    ) -> dict:
        """Registra uma descoberta espacial e atualiza também a referência geométrica."""
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick da descoberta deve ser inteiro positivo.")
        if distance_from_origin < 0:
            raise ValueError("distância desde A não pode ser negativa.")
        self.record_discovery(tick=tick)
        self.last_green_tick = tick
        self.last_green_cell = cell
        self.last_green_distance = float(distance_from_origin)
        return {
            "tick": tick,
            "cell": {"x": cell[0], "y": cell[1]},
            "distance_from_origin": float(distance_from_origin),
        }

    def advance(self, *, tick: int) -> tuple[int, ...]:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick deve ser positivo.")

        # Sem descoberta própria, a janela inicial termina no passo 100.
        # A partir daí, o intervalo padrão de 50 passos cobra no passo 150.
        reference_tick = (
            self.last_discovery_tick
            if self.last_discovery_tick is not None
            else self.initial_grace_steps
        )
        self.steps_since_green = max(0, tick - reference_tick)

        if tick % self.sample_interval == 0 and self.last_green_distance is not None:
            self.samples.append(self.last_green_distance)

        due = self.steps_since_green // self.threshold
        penalties = []
        while self.penalties_applied < due:
            self.penalties_applied += 1
            penalties.append(self.penalty_per_threshold)
        return tuple(penalties)

    def to_dict(self) -> dict:
        return {
            "sample_interval": self.sample_interval,
            "initial_grace_steps": self.initial_grace_steps,
            "initial_penalty_interval": self.initial_threshold,
            "green_distance_samples_from_A": list(self.samples),
            "last_green_tick": self.last_green_tick,
            "last_discovery_tick": self.last_discovery_tick,
            "last_green_cell": {"x": self.last_green_cell[0], "y": self.last_green_cell[1]} if self.last_green_cell else None,
            "steps_since_green": self.steps_since_green,  # chave legada de diagnóstico
            "steps_since_discovery": self.steps_since_green,
            "average_green_distance_from_A": mean(self.samples) if self.samples else None,
            "penalty_interval": self.threshold,
            "penalties_applied": self.penalties_applied,
        }
