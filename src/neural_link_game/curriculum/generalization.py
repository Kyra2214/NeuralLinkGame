"""Detecção de dependência excessiva de mapas de treino."""

from dataclasses import dataclass
from math import isfinite
from typing import Any, Iterable


@dataclass(frozen=True, slots=True)
class PhaseOutcome:
    member_id: str
    phase_id: str
    cohort: str
    success: bool

    def __post_init__(self) -> None:
        if not isinstance(self.member_id, str) or not self.member_id.strip():
            raise ValueError("member_id não pode ser vazio.")
        if not isinstance(self.phase_id, str) or not self.phase_id.strip():
            raise ValueError("phase_id não pode ser vazio.")
        if self.cohort not in {"training", "evaluation", "novel"}:
            raise ValueError("cohort deve ser training, evaluation ou novel.")
        if not isinstance(self.success, bool):
            raise TypeError("success deve ser booleano.")


@dataclass(frozen=True, slots=True)
class GeneralizationReport:
    training_rate: float | None
    evaluation_rate: float | None
    novel_rate: float | None
    training_evaluation_gap: float | None
    training_novel_gap: float | None
    # None significa inconclusivo: não houve coortes comparáveis suficientes.
    overfitting_detected: bool | None
    threshold: float
    sample_counts: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "training_rate": self.training_rate,
            "evaluation_rate": self.evaluation_rate,
            "novel_rate": self.novel_rate,
            "training_evaluation_gap": self.training_evaluation_gap,
            "training_novel_gap": self.training_novel_gap,
            "overfitting_detected": self.overfitting_detected,
            "threshold": self.threshold,
            "sample_counts": dict(self.sample_counts),
        }


@dataclass(frozen=True, slots=True)
class OverfittingDetector:
    """Compara coortes explicitamente rotuladas, sem inferir o papel do mapa."""

    maximum_allowed_gap: float = 0.2

    def __post_init__(self) -> None:
        if (
            isinstance(self.maximum_allowed_gap, bool)
            or not isinstance(self.maximum_allowed_gap, (int, float))
            or not isfinite(self.maximum_allowed_gap)
            or not 0.0 <= self.maximum_allowed_gap <= 1.0
        ):
            raise ValueError("maximum_allowed_gap deve estar entre 0 e 1.")

    def evaluate(self, outcomes: Iterable[PhaseOutcome]) -> GeneralizationReport:
        items = tuple(outcomes)
        if any(not isinstance(item, PhaseOutcome) for item in items):
            raise TypeError("outcomes deve conter somente PhaseOutcome.")
        rates: dict[str, float | None] = {}
        counts: dict[str, int] = {}
        for cohort in ("training", "evaluation", "novel"):
            selected = [item for item in items if item.cohort == cohort]
            counts[cohort] = len(selected)
            rates[cohort] = (
                sum(item.success for item in selected) / len(selected)
                if selected else None
            )
        train_eval = (
            rates["training"] - rates["evaluation"]
            if rates["training"] is not None and rates["evaluation"] is not None
            else None
        )
        train_novel = (
            rates["training"] - rates["novel"]
            if rates["training"] is not None and rates["novel"] is not None
            else None
        )
        gaps = [gap for gap in (train_eval, train_novel) if gap is not None]
        return GeneralizationReport(
            training_rate=rates["training"],
            evaluation_rate=rates["evaluation"],
            novel_rate=rates["novel"],
            training_evaluation_gap=train_eval,
            training_novel_gap=train_novel,
            overfitting_detected=(
                any(gap > self.maximum_allowed_gap for gap in gaps)
                if gaps else None
            ),
            threshold=float(self.maximum_allowed_gap),
            sample_counts=counts,
        )
