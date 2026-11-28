"""Medição descritiva de desempenho por papel cooperativo."""
from dataclasses import dataclass
from typing import Any

from neural_link_game.evolution.population import Population


@dataclass(frozen=True, slots=True)
class RolePerformance:
    role_id: str
    member_count: int
    success_rate: float
    mean_score: float
    mean_steps: float
    mean_deaths: float
    distinct_topologies: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_id": self.role_id, "member_count": self.member_count,
            "success_rate": self.success_rate, "mean_score": self.mean_score,
            "mean_steps": self.mean_steps, "mean_deaths": self.mean_deaths,
            "distinct_topologies": self.distinct_topologies,
        }


@dataclass(frozen=True, slots=True)
class RoleSpecializationReport:
    population_id: str
    generation: int
    roles: tuple[RolePerformance, ...]
    score_gap: float
    success_rate_gap: float
    interpretation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "population_id": self.population_id,
            "generation": self.generation,
            "roles": [item.to_dict() for item in self.roles],
            "score_gap": self.score_gap,
            "success_rate_gap": self.success_rate_gap,
            "interpretation": self.interpretation,
        }


class RoleSpecializationEvaluator:
    """Resume métricas por papel sem inferir causalidade ou habilidade aprendida."""

    def evaluate(self, population: Population) -> RoleSpecializationReport:
        if any(member.episode.status == "running" for member in population.members):
            raise RuntimeError("Todos os episódios precisam terminar antes da análise por papel.")
        groups: dict[str, list[Any]] = {}
        for member in population.members:
            if member.role_id is not None:
                groups.setdefault(member.role_id, []).append(member)
        reports = []
        for role_id, members in sorted(groups.items()):
            metrics = [member.episode.score_tracker.metrics for member in members]
            topologies = {
                tuple(member.brain.config.hidden_layers) for member in members
            }
            reports.append(RolePerformance(
                role_id=role_id,
                member_count=len(members),
                success_rate=sum(item.completed for item in metrics) / len(metrics),
                mean_score=sum(member.episode.score_tracker.score for member in members) / len(members),
                mean_steps=sum(item.steps for item in metrics) / len(metrics),
                mean_deaths=sum(item.deaths for item in metrics) / len(metrics),
                distinct_topologies=len(topologies),
            ))
        score_values = [item.mean_score for item in reports]
        success_values = [item.success_rate for item in reports]
        return RoleSpecializationReport(
            population.population_id,
            population.generation,
            tuple(reports),
            max(score_values) - min(score_values) if score_values else 0.0,
            max(success_values) - min(success_values) if success_values else 0.0,
            "Descritivo: diferenças entre papéis não demonstram especialização causal ou competência aprendida.",
        )
