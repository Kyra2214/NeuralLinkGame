"""Detecção de estagnação entre gerações."""

from dataclasses import dataclass
from math import isfinite

from neural_link_game.evolution.evaluation import PopulationEvaluation


@dataclass(frozen=True, slots=True)
class StagnationState:
    best_score: int
    best_generation: int
    generations_without_improvement: int
    is_stagnant: bool
    last_generation: int | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "StagnationState":
        best_generation = int(data["best_generation"])
        without_improvement = int(data["generations_without_improvement"])
        return cls(
            best_score=int(data["best_score"]),
            best_generation=best_generation,
            generations_without_improvement=without_improvement,
            is_stagnant=bool(data["is_stagnant"]),
            last_generation=int(
                data.get("last_generation", best_generation + without_improvement)
            ),
        )

    def to_dict(self) -> dict:
        return {
            "best_score": self.best_score,
            "best_generation": self.best_generation,
            "generations_without_improvement": self.generations_without_improvement,
            "is_stagnant": self.is_stagnant,
            "last_generation": (
                self.last_generation
                if self.last_generation is not None
                else self.best_generation + self.generations_without_improvement
            ),
        }


class StagnationTracker:
    def __init__(self, *, patience: int = 10, minimum_improvement: float = 0.0) -> None:
        if isinstance(patience, bool) or not isinstance(patience, int) or patience < 1:
            raise ValueError("patience deve ser inteiro positivo.")
        if not isfinite(minimum_improvement) or minimum_improvement < 0:
            raise ValueError("minimum_improvement deve ser finito e não negativo.")
        self.patience = patience
        self.minimum_improvement = minimum_improvement
        self.best_score: float | None = None
        self.best_generation: int | None = None
        self.generations_without_improvement = 0
        self._last_generation = -1

    def restore(self, state: StagnationState) -> None:
        self.best_score = float(state.best_score)
        self.best_generation = state.best_generation
        self.generations_without_improvement = state.generations_without_improvement
        self._last_generation = (
            state.last_generation
            if state.last_generation is not None
            else state.best_generation + state.generations_without_improvement
        )

    def observe(self, evaluation: PopulationEvaluation) -> StagnationState:
        if evaluation.generation <= self._last_generation:
            raise ValueError("As gerações precisam ser observadas em ordem crescente.")
        self._last_generation = evaluation.generation
        current_score = float(evaluation.best.score)
        if (
            self.best_score is None
            or current_score > self.best_score + self.minimum_improvement
        ):
            self.best_score = current_score
            self.best_generation = evaluation.generation
            self.generations_without_improvement = 0
        else:
            self.generations_without_improvement += 1

        return StagnationState(
            best_score=int(self.best_score),
            best_generation=int(self.best_generation),
            generations_without_improvement=self.generations_without_improvement,
            is_stagnant=self.generations_without_improvement >= self.patience,
            last_generation=self._last_generation,
        )
