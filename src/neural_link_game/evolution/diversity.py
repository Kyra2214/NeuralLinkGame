"""Preservação de diversidade genética no conjunto de progenitores."""

from dataclasses import dataclass
from math import isfinite
from typing import Any

from neural_link_game.evolution.evaluation import PopulationEvaluation
from neural_link_game.evolution.population import Population


@dataclass(frozen=True, slots=True)
class DiversityPolicy:
    parent_pool_size: int = 4

    def validate(self, survivor_count: int) -> None:
        if (
            isinstance(self.parent_pool_size, bool)
            or not isinstance(self.parent_pool_size, int)
            or self.parent_pool_size < 1
        ):
            raise ValueError("parent_pool_size deve ser inteiro positivo.")
        if survivor_count < 1:
            raise ValueError("A preservação de diversidade exige progenitores.")


@dataclass(frozen=True, slots=True)
class DiversitySelection:
    parent_ids: tuple[str, ...]
    candidate_count: int
    selected_count: int
    mean_nearest_distance: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "parent_ids": list(self.parent_ids),
            "candidate_count": self.candidate_count,
            "selected_count": self.selected_count,
            "mean_nearest_distance": self.mean_nearest_distance,
        }


class DiversityPreserver:
    """Escolhe um conjunto de progenitores por seleção de pontos mais distantes."""

    def __init__(self, policy: DiversityPolicy | None = None) -> None:
        self.policy = policy or DiversityPolicy()

    def select_parent_pool(
        self,
        population: Population,
        evaluation: PopulationEvaluation,
        survivor_ids: tuple[str, ...],
    ) -> DiversitySelection:
        if (
            evaluation.population_id != population.population_id
            or evaluation.generation != population.generation
        ):
            raise ValueError("A avaliação não pertence à população/geração.")
        by_id = {member.member_id: member for member in population.members}
        if not survivor_ids or any(member_id not in by_id for member_id in survivor_ids):
            raise ValueError("Conjunto de progenitores sobreviventes inválido.")
        self.policy.validate(len(survivor_ids))

        ranked_survivors = [
            item.member_id
            for item in evaluation.ranked
            if item.member_id in set(survivor_ids)
        ]
        genomes = {
            member_id: tuple(float(value) for value in by_id[member_id].brain.flatten_parameters())
            for member_id in ranked_survivors
        }
        dimensions = {len(genome) for genome in genomes.values()}
        if len(dimensions) != 1:
            raise ValueError("Topologias neurais incompatíveis no conjunto de progenitores.")
        if any(not isfinite(value) for genome in genomes.values() for value in genome):
            raise ValueError("Genoma contém parâmetros não finitos.")

        target_count = min(self.policy.parent_pool_size, len(ranked_survivors))
        selected = [ranked_survivors[0]]
        selected_distances: list[float] = []
        remaining = ranked_survivors[1:]

        while remaining and len(selected) < target_count:
            best_id: str | None = None
            best_distance = -1.0
            for candidate_id in remaining:
                distances = [
                    _distance(genomes[candidate_id], genomes[selected_id])
                    for selected_id in selected
                ]
                nearest = min(distances)
                if nearest > best_distance:
                    best_id = candidate_id
                    best_distance = nearest
            if best_id is None:
                break
            selected.append(best_id)
            selected_distances.append(best_distance)
            remaining.remove(best_id)

        return DiversitySelection(
            parent_ids=tuple(selected),
            candidate_count=len(ranked_survivors),
            selected_count=len(selected),
            mean_nearest_distance=(
                sum(selected_distances) / len(selected_distances)
                if selected_distances
                else 0.0
            ),
        )


def _distance(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    return sum((a - b) ** 2 for a, b in zip(left, right)) ** 0.5
