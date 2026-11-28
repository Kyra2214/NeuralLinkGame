"""Progressão gradual e reproduzível de dificuldade do curriculum."""

from collections import deque
from dataclasses import dataclass, field
from math import isfinite


@dataclass(frozen=True, slots=True)
class DifficultyChange:
    previous: float
    current: float
    success_rate: float
    observations: int
    reason: str

    @property
    def changed(self) -> bool:
        return self.previous != self.current

    def to_dict(self) -> dict[str, object]:
        return {
            "previous": self.previous,
            "current": self.current,
            "success_rate": self.success_rate,
            "observations": self.observations,
            "reason": self.reason,
            "changed": self.changed,
        }


@dataclass(slots=True)
class DifficultyScheduler:
    """Ajusta dificuldade por janelas completas, com avanço e regressão graduais."""

    current: float = 0.0
    window_size: int = 10
    advance_threshold: float = 0.8
    regress_threshold: float = 0.3
    adjustment: float = 0.1
    minimum: float = 0.0
    maximum: float = 1.0
    _outcomes: deque[bool] = field(init=False, repr=False, default_factory=deque)

    def __post_init__(self) -> None:
        self._validate_config()
        self._outcomes: deque[bool] = deque(maxlen=self.window_size)

    def _validate_config(self) -> None:
        for name in ("current", "advance_threshold", "regress_threshold", "adjustment", "minimum", "maximum"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
                raise ValueError(f"{name} deve ser numérico e finito.")
        if not 0.0 <= self.minimum <= self.current <= self.maximum <= 1.0:
            raise ValueError("É necessário 0 <= minimum <= current <= maximum <= 1.")
        if not 0.0 <= self.regress_threshold < self.advance_threshold <= 1.0:
            raise ValueError("Os limiares devem satisfazer 0 <= regress < advance <= 1.")
        if not 0.0 < self.adjustment <= 1.0:
            raise ValueError("adjustment deve estar entre 0 e 1.")
        if isinstance(self.window_size, bool) or not isinstance(self.window_size, int) or self.window_size < 1:
            raise ValueError("window_size deve ser inteiro positivo.")

    @property
    def recent_outcomes(self) -> tuple[bool, ...]:
        return tuple(self._outcomes)

    def observe(self, success: bool) -> DifficultyChange | None:
        if not isinstance(success, bool):
            raise TypeError("success deve ser booleano.")
        self._outcomes.append(success)
        if len(self._outcomes) < self.window_size:
            return None
        rate = sum(self._outcomes) / len(self._outcomes)
        previous = self.current
        reason = "stable"
        if rate >= self.advance_threshold and self.current < self.maximum:
            self.current = min(self.maximum, self.current + self.adjustment)
            reason = "advance"
        elif rate <= self.regress_threshold and self.current > self.minimum:
            self.current = max(self.minimum, self.current - self.adjustment)
            reason = "regress"
        else:
            return DifficultyChange(previous, previous, rate, len(self._outcomes), reason)
        observations = len(self._outcomes)
        self._outcomes.clear()
        return DifficultyChange(previous, self.current, rate, observations, reason)

    def to_dict(self) -> dict[str, object]:
        return {
            "current": self.current,
            "window_size": self.window_size,
            "advance_threshold": self.advance_threshold,
            "regress_threshold": self.regress_threshold,
            "adjustment": self.adjustment,
            "minimum": self.minimum,
            "maximum": self.maximum,
            "recent_outcomes": list(self._outcomes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "DifficultyScheduler":
        if not isinstance(data, dict):
            raise TypeError("Estado do scheduler deve ser um objeto.")
        keys = (
            "current", "window_size", "advance_threshold", "regress_threshold",
            "adjustment", "minimum", "maximum",
        )
        scheduler = cls(**{key: data[key] for key in keys if key in data})
        outcomes = data.get("recent_outcomes", [])
        if not isinstance(outcomes, list) or any(not isinstance(item, bool) for item in outcomes):
            raise ValueError("recent_outcomes deve conter somente booleanos.")
        if len(outcomes) > scheduler.window_size:
            raise ValueError("recent_outcomes excede window_size.")
        scheduler._outcomes.extend(outcomes)
        return scheduler
