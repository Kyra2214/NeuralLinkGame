"""Seleção dos menores scores sem apagar o conhecimento coletado."""

from dataclasses import dataclass
from math import ceil

from neural_link_game.evolution.evaluation import PopulationEvaluation
from neural_link_game.evolution.population import Population


@dataclass(frozen=True, slots=True)
class SelectionPolicy:
    survival_ratio: float = 0.5
    minimum_survivors: int = 2
    # Preserva uma cópia intacta do melhor genoma para evitar que a mutação
    # destrua todo o comportamento de melhor ranking entre gerações.
    elite_count: int = 1

    def validate(self, population_size: int) -> None:
        if isinstance(self.survival_ratio, bool) or not 0 < self.survival_ratio <= 1:
            raise ValueError("survival_ratio deve estar no intervalo (0, 1].")
        if (
            isinstance(self.minimum_survivors, bool)
            or not isinstance(self.minimum_survivors, int)
            or self.minimum_survivors < 1
        ):
            raise ValueError("minimum_survivors deve ser inteiro positivo.")
        if (
            isinstance(self.elite_count, bool)
            or not isinstance(self.elite_count, int)
            or self.elite_count < 0
        ):
            raise ValueError("elite_count deve ser inteiro não negativo.")
        if self.elite_count > population_size:
            raise ValueError("elite_count não pode superar o tamanho da população.")


@dataclass(frozen=True, slots=True)
class SelectionResult:
    population_id: str
    generation: int
    survivor_ids: tuple[str, ...]
    eliminated_ids: tuple[str, ...]
    survivor_count: int
    eliminated_count: int

    def to_dict(self) -> dict:
        return {
            "population_id": self.population_id,
            "generation": self.generation,
            "survivor_ids": list(self.survivor_ids),
            "eliminated_ids": list(self.eliminated_ids),
            "survivor_count": self.survivor_count,
            "eliminated_count": self.eliminated_count,
        }


class SelectionOperator:
    """Mantém os melhores scores e marca os indivíduos inferiores como eliminados."""

    def __init__(self, policy: SelectionPolicy | None = None) -> None:
        self.policy = policy or SelectionPolicy()

    def select(
        self,
        population: Population,
        evaluation: PopulationEvaluation,
    ) -> SelectionResult:
        if any(member.episode.status == "running" for member in population.members):
            raise RuntimeError("Não é possível selecionar antes do fim dos episódios.")
        if (
            evaluation.population_id != population.population_id
            or evaluation.generation != population.generation
        ):
            raise ValueError("A avaliação não pertence a esta população/geração.")
        self.policy.validate(population.size)
        member_ids = {member.member_id for member in population.members}
        ranked_ids = [item.member_id for item in evaluation.ranked]
        if len(ranked_ids) != len(set(ranked_ids)) or set(ranked_ids) != member_ids:
            raise ValueError("O ranking precisa conter cada indivíduo exatamente uma vez.")
        if any(
            evaluation.ranked[index].fitness_key < evaluation.ranked[index + 1].fitness_key
            for index in range(len(evaluation.ranked) - 1)
        ):
            raise ValueError("A avaliação recebida não está ordenada do melhor para o pior.")

        keep_count = max(
            self.policy.minimum_survivors,
            ceil(population.size * self.policy.survival_ratio),
        )
        keep_count = min(population.size, keep_count)
        survivor_ids = tuple(ranked_ids[:keep_count])
        survivor_set = set(survivor_ids)
        eliminated_ids = tuple(
            member.member_id
            for member in population.members
            if member.member_id not in survivor_set
        )
        for member in population.members:
            member.eliminated = member.member_id not in survivor_set

        return SelectionResult(
            population_id=population.population_id,
            generation=population.generation,
            survivor_ids=survivor_ids,
            eliminated_ids=eliminated_ids,
            survivor_count=len(survivor_ids),
            eliminated_count=len(eliminated_ids),
        )
