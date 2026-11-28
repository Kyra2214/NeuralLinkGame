"""Relatórios e comparação de desempenho entre gerações."""

from dataclasses import dataclass, field
from typing import Any

from neural_link_game.evolution.evaluation import (
    PopulationDiversity,
    PopulationEvaluation,
)
from neural_link_game.evolution.population import Population
from neural_link_game.evolution.selection import SelectionResult
from neural_link_game.evolution.stagnation import StagnationState


@dataclass(frozen=True, slots=True)
class GenerationReport:
    population_id: str
    generation: int
    population_size: int
    best_score: int
    worst_score: int
    mean_score: float
    completion_rate: float
    survival_rate: float
    diversity: PopulationDiversity
    eliminated_count: int
    top_member_ids: tuple[str, ...]

    @classmethod
    def create(
        cls,
        population: Population,
        evaluation: PopulationEvaluation,
        diversity: PopulationDiversity,
        selection: SelectionResult | None = None,
    ) -> "GenerationReport":
        size = population.size
        completed = sum(member.episode.score_tracker.metrics.completed for member in population.members)
        survived = sum(member.episode.score_tracker.metrics.deaths == 0 for member in population.members)
        return cls(
            population_id=population.population_id,
            generation=population.generation,
            population_size=size,
            best_score=evaluation.best.score,
            worst_score=evaluation.worst.score,
            mean_score=evaluation.mean_score,
            completion_rate=completed / size,
            survival_rate=survived / size,
            diversity=diversity,
            eliminated_count=selection.eliminated_count if selection else 0,
            top_member_ids=tuple(item.member_id for item in evaluation.ranked[:3]),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GenerationReport":
        return cls(
            population_id=str(data["population_id"]),
            generation=int(data["generation"]),
            population_size=int(data["population_size"]),
            best_score=int(data["best_score"]),
            worst_score=int(data["worst_score"]),
            mean_score=float(data["mean_score"]),
            completion_rate=float(data["completion_rate"]),
            survival_rate=float(data["survival_rate"]),
            diversity=PopulationDiversity.from_dict(data["diversity"]),
            eliminated_count=int(data.get("eliminated_count", 0)),
            top_member_ids=tuple(data.get("top_member_ids", ())),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "population_id": self.population_id,
            "generation": self.generation,
            "population_size": self.population_size,
            "best_score": self.best_score,
            "worst_score": self.worst_score,
            "mean_score": self.mean_score,
            "completion_rate": self.completion_rate,
            "survival_rate": self.survival_rate,
            "diversity": self.diversity.to_dict(),
            "eliminated_count": self.eliminated_count,
            "top_member_ids": list(self.top_member_ids),
        }


@dataclass(frozen=True, slots=True)
class GenerationTrend:
    generation: int
    best_score_delta: int
    mean_score_delta: float
    diversity_delta: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "generation": self.generation,
            "best_score_delta": self.best_score_delta,
            "mean_score_delta": self.mean_score_delta,
            "diversity_delta": self.diversity_delta,
        }


@dataclass(slots=True)
class EvolutionHistory:
    reports: list[GenerationReport] = field(default_factory=list)
    stagnation_states: list[StagnationState] = field(default_factory=list)

    def add(
        self,
        report: GenerationReport,
        stagnation: StagnationState | None = None,
    ) -> None:
        if self.reports and report.generation <= self.reports[-1].generation:
            raise ValueError("Relatórios precisam ser adicionados em ordem crescente.")
        self.reports.append(report)
        if stagnation is not None:
            self.stagnation_states.append(stagnation)

    def trends(self) -> tuple[GenerationTrend, ...]:
        results: list[GenerationTrend] = []
        for previous, current in zip(self.reports, self.reports[1:]):
            results.append(
                GenerationTrend(
                    generation=current.generation,
                    best_score_delta=current.best_score - previous.best_score,
                    mean_score_delta=current.mean_score - previous.mean_score,
                    diversity_delta=(
                        current.diversity.mean_distance
                        - previous.diversity.mean_distance
                    ),
                )
            )
        return tuple(results)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EvolutionHistory":
        history = cls()
        history.reports = [
            GenerationReport.from_dict(item)
            for item in data.get("reports", ())
        ]
        history.stagnation_states = [
            StagnationState.from_dict(item)
            for item in data.get("stagnation", ())
        ]
        if any(
            later.generation <= earlier.generation
            for earlier, later in zip(history.reports, history.reports[1:])
        ):
            raise ValueError("Histórico de gerações fora de ordem.")
        return history

    def to_dict(self) -> dict[str, Any]:
        return {
            "reports": [report.to_dict() for report in self.reports],
            "trends": [trend.to_dict() for trend in self.trends()],
            "stagnation": [state.to_dict() for state in self.stagnation_states],
        }
