"""Avaliação objetiva de indivíduos sem misturar score e métricas."""

from dataclasses import dataclass
from math import floor, hypot
from typing import Any, Iterable, Mapping

from neural_link_game.evolution.population import Population
from neural_link_game.evolution.genome_distance import genetic_distance, topology_signature


RANKING_MODES = ("score", "stable")

# Eventos de score cujo valor depende do estado global compartilhado entre gerações
# (primeira descoberta global e pressão por ausência de descoberta global). Um mesmo
# genoma não os reproduz em gerações seguintes; por isso ficam fora do ranking "stable".
NON_STATIONARY_SCORE_KINDS = frozenset({"discovery.new", "exploration.pressure"})


def stable_score(tracker: Any) -> int:
    """Score reproduzível: soma dos eventos que não dependem da memória global."""
    return sum(
        int(event.delta)
        for event in tracker.events
        if event.kind not in NON_STATIONARY_SCORE_KINDS
    )


def distinct_cells_visited(trajectory: Iterable[Any]) -> int:
    """Células distintas visitadas pelo próprio indivíduo (independe de outros)."""
    return len({(floor(point.x), floor(point.y)) for point in trajectory})


def individual_discovery_count(tracker: Any) -> int:
    """Conta descobertas do indivíduo por identidade, sem usar a recompensa global."""
    identities: set[object] = set()
    for event in tracker.events:
        if event.kind not in {"discovery.new", "discovery.known"}:
            continue
        details = event.details or {}
        identity = details.get("discovery_id") or details.get("record_id")
        if identity is not None:
            identities.add(identity)
    return len(identities)


def individual_progress(phase: Any, trajectory: Iterable[Any], completed: bool) -> float:
    """Progresso espacial reavaliável, limitado a ``[0, 1]``.

    O cálculo usa somente a fase, a trajetória e o resultado do próprio indivíduo.
    Fases sem objetivo ``reach`` usam conclusão como único sinal de progresso.
    """
    if completed:
        return 1.0
    points = tuple(trajectory)
    if not points:
        return 0.0
    target = None
    entities = {entity.entity_id: entity for entity in phase.entities}
    for objective in phase.objectives.objectives:
        kind = getattr(objective.kind, "value", objective.kind)
        if kind == "reach" and objective.target_entity_id in entities:
            position = entities[objective.target_entity_id].transform.position
            target = (float(position.x), float(position.y))
            break
    if target is None:
        return 0.0
    distances = [hypot(point.x - target[0], point.y - target[1]) for point in points]
    initial = distances[0]
    if initial <= 0.0:
        return 1.0
    return max(0.0, min(1.0, 1.0 - min(distances) / initial))


def reevaluable_fitness_key(
    *,
    progress: float,
    completed: bool,
    discoveries: int,
    distinct_cells: int,
    survived: bool,
    deaths: int,
    wrong_paths: int,
    steps: int,
    genetic_novelty: float,
) -> tuple[float, ...]:
    """Chave de seleção baseada apenas em evidências locais reavaliáveis."""
    return (
        int(completed),
        progress,
        discoveries,
        distinct_cells,
        int(survived),
        -deaths,
        -wrong_paths,
        -steps,
        genetic_novelty,
    )


@dataclass(frozen=True, slots=True)
class IndividualEvaluation:
    member_id: str
    brain_id: str
    score: int
    completed: bool
    survived: bool
    steps: int
    elapsed_seconds: float
    distance_traveled: float
    collisions: int
    wrong_paths: int
    deaths: int
    genetic_novelty: float
    fitness_key: tuple[float, ...]
    stable_score: int = 0
    distinct_cells: int = 0
    progress: float = 0.0
    discovery_count: int = 0
    reevaluable_fitness: tuple[float, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "brain_id": self.brain_id,
            "score": self.score,
            "completed": self.completed,
            "survived": self.survived,
            "steps": self.steps,
            "elapsed_seconds": self.elapsed_seconds,
            "distance_traveled": self.distance_traveled,
            "collisions": self.collisions,
            "wrong_paths": self.wrong_paths,
            "deaths": self.deaths,
            "genetic_novelty": self.genetic_novelty,
            "fitness_key": list(self.fitness_key),
            "stable_score": self.stable_score,
            "distinct_cells": self.distinct_cells,
            "progress": self.progress,
            "discovery_count": self.discovery_count,
            "reevaluable_fitness": list(self.reevaluable_fitness),
        }


@dataclass(frozen=True, slots=True)
class PopulationEvaluation:
    population_id: str
    generation: int
    ranked: tuple[IndividualEvaluation, ...]

    @property
    def best(self) -> IndividualEvaluation:
        return self.ranked[0]

    @property
    def worst(self) -> IndividualEvaluation:
        return self.ranked[-1]

    @property
    def mean_score(self) -> float:
        return sum(item.score for item in self.ranked) / len(self.ranked)

    def to_dict(self) -> dict[str, Any]:
        return {
            "population_id": self.population_id,
            "generation": self.generation,
            "member_count": len(self.ranked),
            "mean_score": self.mean_score,
            "best_member_id": self.best.member_id,
            "worst_member_id": self.worst.member_id,
            "ranking": [
                {"rank": index + 1, **item.to_dict()}
                for index, item in enumerate(self.ranked)
            ],
        }


@dataclass(frozen=True, slots=True)
class GeneralizationResult:
    member_id: str
    phase_count: int
    completed_phases: int
    success_rate: float
    mean_score: float
    scores_by_phase: dict[str, float]
    run_count: int
    runs_by_phase: dict[str, int]
    successes_by_phase: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "phase_count": self.phase_count,
            "completed_phases": self.completed_phases,
            "success_rate": self.success_rate,
            "mean_score": self.mean_score,
            "scores_by_phase": dict(self.scores_by_phase),
            "run_count": self.run_count,
            "runs_by_phase": dict(self.runs_by_phase),
            "successes_by_phase": dict(self.successes_by_phase),
        }


class PopulationEvaluator:
    """Ranking da população.

    ``ranking_mode="score"`` (padrão histórico): score primário; métricas só desempatam.
    ``ranking_mode="stable"``: usa uma chave reavaliável derivada da conclusão,
    progresso, descobertas individuais, exploração e custos locais. O score bruto e
    o ``stable_score`` continuam registrados, mas não decidem a seleção.
    """

    def __init__(self, ranking_mode: str = "score") -> None:
        if ranking_mode not in RANKING_MODES:
            raise ValueError(f"ranking_mode deve ser um de {RANKING_MODES}.")
        self.ranking_mode = ranking_mode

    def evaluate(self, population: Population) -> PopulationEvaluation:
        if not population.members:
            raise ValueError("Não é possível avaliar uma população vazia.")
        if any(member.episode.status == "running" for member in population.members):
            raise RuntimeError("Todos os episódios precisam terminar antes do ranking.")

        evaluations: list[IndividualEvaluation] = []
        for member in population.members:
            episode = member.episode
            metrics = episode.score_tracker.metrics
            score = episode.score_tracker.score
            completed = metrics.completed
            survived = metrics.deaths == 0
            peer_distances = [
                genetic_distance(member.brain, peer.brain)
                for peer in population.members
                if peer.member_id != member.member_id
            ]
            genetic_novelty = (
                sum(peer_distances) / len(peer_distances)
                if peer_distances
                else 0.0
            )
            stable = stable_score(episode.score_tracker)
            cells = distinct_cells_visited(episode.trajectory)
            discoveries = individual_discovery_count(episode.score_tracker)
            progress = individual_progress(episode.phase, episode.trajectory, completed)
            tail = (
                int(completed),
                int(survived),
                -metrics.deaths,
                -metrics.wrong_paths,
                -metrics.steps,
                genetic_novelty,
            )
            reevaluable = reevaluable_fitness_key(
                progress=progress,
                completed=completed,
                discoveries=discoveries,
                distinct_cells=cells,
                survived=survived,
                deaths=metrics.deaths,
                wrong_paths=metrics.wrong_paths,
                steps=metrics.steps,
                genetic_novelty=genetic_novelty,
            )
            fitness_key = (
                (score, *tail)
                if self.ranking_mode == "score"
                else reevaluable
            )
            evaluations.append(
                IndividualEvaluation(
                    member_id=member.member_id,
                    brain_id=member.brain_id,
                    score=score,
                    completed=completed,
                    survived=survived,
                    steps=metrics.steps,
                    elapsed_seconds=metrics.elapsed_seconds,
                    distance_traveled=metrics.distance_traveled,
                    collisions=metrics.collisions,
                    wrong_paths=metrics.wrong_paths,
                    deaths=metrics.deaths,
                    genetic_novelty=genetic_novelty,
                    fitness_key=fitness_key,
                    stable_score=stable,
                    distinct_cells=cells,
                    progress=progress,
                    discovery_count=discoveries,
                    reevaluable_fitness=reevaluable,
                )
            )

        ranked = tuple(
            sorted(evaluations, key=lambda item: item.fitness_key, reverse=True)
        )
        return PopulationEvaluation(
            population_id=population.population_id,
            generation=population.generation,
            ranked=ranked,
        )

    def evaluate_generalization(
        self,
        runs_by_member: Mapping[str, Iterable[Any]],
    ) -> tuple[GeneralizationResult, ...]:
        """Agrega todas as repetições por fase, sem sobrescrever seeds/episódios."""
        reports: list[GeneralizationResult] = []
        for member_id, runs in sorted(runs_by_member.items()):
            scores: dict[str, list[int]] = {}
            successes: dict[str, int] = {}
            for result in runs:
                phase_id = result.phase_id
                if not isinstance(phase_id, str) or not phase_id.strip():
                    raise ValueError("Cada resultado de generalização precisa de phase_id não vazio.")
                scores.setdefault(phase_id, []).append(int(result.score))
                successes.setdefault(phase_id, 0)
                if result.status == "success":
                    successes[phase_id] += 1
            phase_count = len(scores)
            if phase_count == 0:
                continue
            runs_by_phase = {phase_id: len(values) for phase_id, values in scores.items()}
            scores_by_phase = {
                phase_id: sum(values) / len(values)
                for phase_id, values in scores.items()
            }
            run_count = sum(runs_by_phase.values())
            success_count = sum(successes.values())
            completed_phases = sum(
                successes[phase_id] == runs_by_phase[phase_id]
                for phase_id in runs_by_phase
            )
            reports.append(
                GeneralizationResult(
                    member_id=member_id,
                    phase_count=phase_count,
                    completed_phases=completed_phases,
                    success_rate=success_count / run_count,
                    mean_score=sum(sum(values) for values in scores.values()) / run_count,
                    scores_by_phase=scores_by_phase,
                    run_count=run_count,
                    runs_by_phase=runs_by_phase,
                    successes_by_phase=successes,
                )
            )
        return tuple(reports)


@dataclass(frozen=True, slots=True)
class PopulationDiversity:
    member_count: int
    genome_dimensions: int
    unique_genomes: int
    pair_count: int
    mean_distance: float
    minimum_distance: float
    maximum_distance: float

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PopulationDiversity":
        return cls(
            member_count=int(data["member_count"]),
            genome_dimensions=int(data["genome_dimensions"]),
            unique_genomes=int(data["unique_genomes"]),
            pair_count=int(data["pair_count"]),
            mean_distance=float(data["mean_distance"]),
            minimum_distance=float(data["minimum_distance"]),
            maximum_distance=float(data["maximum_distance"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_count": self.member_count,
            "genome_dimensions": self.genome_dimensions,
            "unique_genomes": self.unique_genomes,
            "pair_count": self.pair_count,
            "mean_distance": self.mean_distance,
            "minimum_distance": self.minimum_distance,
            "maximum_distance": self.maximum_distance,
        }


def measure_population_diversity(population: Population) -> PopulationDiversity:
    members = list(population.members)
    if not members:
        raise ValueError("Não é possível medir diversidade de população vazia.")
    dimensions = max(len(member.brain.flatten_parameters()) for member in members)

    distances: list[float] = []
    for first_index, first in enumerate(members):
        for second in members[first_index + 1:]:
            distances.append(genetic_distance(first.brain, second.brain))

    unique = len({
        (topology_signature(member.brain), tuple(member.brain.flatten_parameters()))
        for member in members
    })
    return PopulationDiversity(
        member_count=len(members),
        genome_dimensions=dimensions,
        unique_genomes=unique,
        pair_count=len(distances),
        mean_distance=sum(distances) / len(distances) if distances else 0.0,
        minimum_distance=min(distances) if distances else 0.0,
        maximum_distance=max(distances) if distances else 0.0,
    )
