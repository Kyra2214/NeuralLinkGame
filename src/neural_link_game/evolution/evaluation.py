"""Avaliação objetiva de indivíduos sem misturar score e métricas."""

from dataclasses import dataclass
from math import floor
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
    """Retorna apenas o resultado binário da missão, nunca distância até B.

    ``phase`` e ``trajectory`` permanecem na assinatura por compatibilidade com
    relatórios e consumidores existentes. Aproximação espacial a qualquer
    objetivo não é evidência autorizada de exploração nem critério de seleção.
    """
    del phase, trajectory
    return 1.0 if completed else 0.0


def mission_milestones_completed(episode: Any) -> int:
    """Objetivos concluídos pelo próprio indivíduo (Fase B).

    Evidência local e reavaliável: o estado dos objetivos do episódio
    não depende da memória global nem de outros indivíduos. É o
    "chave > porta > exploração" do ranking missão-primeiro — um
    indivíduo que coletou a chave e abriu a porta está mais perto da
    missão que um fazendeiro de novidades, mesmo com menos descobertas.
    Episódios sem sistema de objetivos (duplos de teste) somam 0.
    """
    objectives = getattr(episode, "objectives", None)
    statuses = getattr(objectives, "statuses", None)
    if not isinstance(statuses, dict):
        return 0
    return sum(
        1
        for status in statuses.values()
        if str(getattr(status, "value", status)) == "completed"
    )


def validated_skills_count(episode: Any, individual_id: str) -> int:
    """Habilidades validadas do indivíduo, pelo contrato existente (Fase B).

    Lê ``episode.learning_memory`` (``LearningMemoryRepository``) quando
    presente: só habilidades com status ``validated`` — 3 sucessos e
    mais sucessos que falhas — e com o indivíduo entre os contribuidores.
    Sem memória de aprendizagem ligada, 0. Tentativa não conta: um
    candidato sem sucesso comprovado soma 0 aqui.
    """
    repository = getattr(episode, "learning_memory", None)
    if repository is None:
        return 0
    counter = getattr(repository, "validated_skill_count", None)
    if counter is None:
        return 0
    return int(counter(individual_id))


def reevaluable_fitness_key(
    *,
    progress: float,
    completed: bool,
    mission_milestones: int = 0,
    validated_skills: int = 0,
    discoveries: int,
    distinct_cells: int,
    survived: bool,
    deaths: int,
    wrong_paths: int,
    steps: int,
    genetic_novelty: float,
) -> tuple[float, ...]:
    """Chave de seleção baseada apenas em evidências locais reavaliáveis.

    Ordem oficial (Fase B, decisão P0-1 da forense 12×12 — ver
    ``docs/forense-12x12/fase-B-pontuacao-selecao.md``):

    1. conclusão da missão (vitória);
    2. resultado binário de conclusão, sem distância, direção ou
       progresso até o alvo;
    3. marcos da missão concluídos (chave > porta > exploração);
    4. competências validadas (sucessos comprovados e repetidos);
    5. descobertas individuais por identidade (novas OU conhecidas —
       o que conta é o que o indivíduo observou, não a recompensa
       global esgotável);
    6. células distintas visitadas;
    7. sobrevivência, mortes, caminhos errados, passos e novidade
       genética como desempates locais.

    O score bruto (e o +100 da vitória na tabela oficial) NÃO entra na
    chave: o bônus de conclusão é contabilidade/auditoria, não um
    atalho que esconda os demais problemas. A recompensa tardia de
    descoberta também não entra — por isso um clone da elite não herda
    a recompensa de novidade da geração anterior.
    """
    return (
        int(completed),
        progress,
        mission_milestones,
        validated_skills,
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
    mission_milestones: int = 0
    validated_skills: int = 0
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
            "mission_milestones": self.mission_milestones,
            "validated_skills": self.validated_skills,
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

    ``ranking_mode="stable"`` (padrão oficial desde a Fase B, 2026-12-09):
    chave reavaliável missão-primeiro — conclusão, marcos da missão,
    competências validadas, descobertas individuais, exploração e custos
    locais. O score bruto e o ``stable_score`` continuam registrados,
    mas não decidem a seleção. É a decisão P0-1 da forense 12×12: o modo
    ``score`` premiava novidade não-herdável e não-estacionária (a elite
    foi um fazendeiro de descobertas com 142, não o vencedor com 38).
    ``ranking_mode="score"`` (legado histórico): score primário; métricas
    só desempatam. Mantido para compatibilidade e auditoria — não é mais
    o padrão.
    """

    def __init__(self, ranking_mode: str = "stable") -> None:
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
            milestones = mission_milestones_completed(episode)
            skills = validated_skills_count(episode, member.member_id)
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
                mission_milestones=milestones,
                validated_skills=skills,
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
                    mission_milestones=milestones,
                    validated_skills=skills,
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
