"""Contratos do ranking estável (F1.A): score não estacionário não decide a seleção."""

import pytest

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.scoring import ScoreEvent
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.evaluation import (
    NON_STATIONARY_SCORE_KINDS,
    PopulationEvaluator,
    distinct_cells_visited,
    stable_score,
)
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.evolution.selection import SelectionPolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _population(seed=9301):
    return PopulationFactory().create(
        create_single_goal_400_phase(),
        population_size=2,
        seed=seed,
        population_id="stable-ranking-contract",
    )


def _finish(member, *, events, cells, discovery_id=None):
    episode = member.episode
    episode.status = "failure"
    tracker = episode.score_tracker
    tracker.events = [
        ScoreEvent(
            kind=kind,
            tick=index + 1,
            delta=delta,
            details={"discovery_id": discovery_id} if discovery_id else {},
        )
        for index, (kind, delta) in enumerate(events)
    ]
    tracker.score = sum(delta for _, delta in events)
    tracker.metrics.steps = 10
    episode.trajectory = [Vector2(float(x) + 0.5, 0.5) for x in range(cells)]


def test_stable_score_ignores_non_stationary_events():
    population = _population()
    member = population.members[0]
    _finish(member, events=[("discovery.new", 2), ("exploration.pressure", -10),
                            ("cell.repeated", -30), ("progress.feedback", 1)], cells=3)
    assert stable_score(member.episode.score_tracker) == -29
    assert member.episode.score_tracker.score == -37


def test_non_stationary_kinds_are_the_documented_ones():
    assert NON_STATIONARY_SCORE_KINDS == {"discovery.new", "exploration.pressure"}


def test_distinct_cells_counts_individual_cells_only():
    trajectory = [Vector2(0.2, 0.2), Vector2(0.8, 0.4), Vector2(1.5, 0.5), Vector2(0.3, 0.3)]
    assert distinct_cells_visited(trajectory) == 2


def test_same_genome_same_phase_and_seed_keeps_stable_fitness_across_generations():
    """Isola a mudança do estado global sem alterar genoma, fase, seed ou trajetória."""
    first_generation = _population()
    later_generation = _population()
    first_generation.generation = 0
    later_generation.generation = 1

    first = first_generation.members[0]
    later = later_generation.members[0]
    assert first.brain.flatten_parameters() == later.brain.flatten_parameters()
    assert first.episode.phase.to_dict() == later.episode.phase.to_dict()
    assert first.episode.config.seed == later.episode.config.seed

    # O mesmo comportamento recebeu +2 quando a descoberta era globalmente nova.
    # Na geração seguinte, a memória global já a conhecia e houve pressão -10.
    for member in first_generation.members:
        _finish(member, events=[("discovery.new", 2)], cells=5)
    for member in later_generation.members:
        _finish(member, events=[("exploration.pressure", -10)], cells=5)

    stable_evaluator = PopulationEvaluator(ranking_mode="stable")
    first_stable = next(
        item for item in stable_evaluator.evaluate(first_generation).ranked
        if item.member_id == first.member_id
    )
    later_stable = next(
        item for item in stable_evaluator.evaluate(later_generation).ranked
        if item.member_id == later.member_id
    )
    assert first_stable.score == 2
    assert later_stable.score == -10
    assert first_stable.fitness_key == later_stable.fitness_key

    # O modo histórico continua refletindo o score bruto e, portanto, a diferença.
    score_evaluator = PopulationEvaluator(ranking_mode="score")
    first_raw = next(
        item for item in score_evaluator.evaluate(first_generation).ranked
        if item.member_id == first.member_id
    )
    later_raw = next(
        item for item in score_evaluator.evaluate(later_generation).ranked
        if item.member_id == later.member_id
    )
    assert first_raw.fitness_key != later_raw.fitness_key


def test_stable_mode_ranks_by_completion_then_local_exploration():
    population = _population()
    lucky, explorer = population.members
    # "lucky" tem score bruto maior só por descoberta global; "explorer" visitou mais células
    _finish(lucky, events=[("discovery.new", 50)], cells=2)
    _finish(explorer, events=[("exploration.pressure", -10)], cells=6)

    raw = PopulationEvaluator(ranking_mode="score").evaluate(population)
    stable = PopulationEvaluator(ranking_mode="stable").evaluate(population)

    assert raw.best.member_id == lucky.member_id
    assert stable.best.member_id == explorer.member_id
    assert stable.best.score == -10  # score bruto continua registrado
    assert stable.best.stable_score == 0 and stable.best.distinct_cells == 6
    assert stable.best.progress == stable.ranked[1].progress == 0.0
    assert stable.best.reevaluable_fitness == stable.best.fitness_key


def test_reevaluable_key_uses_discovery_identity_not_global_reward_kind():
    first_generation = _population()
    later_generation = _population()
    first = first_generation.members[0]
    later = later_generation.members[0]
    _finish(first, events=[("discovery.new", 2)], cells=5, discovery_id="d-1")
    _finish(later, events=[("discovery.known", 0)], cells=5, discovery_id="d-1")
    for member in first_generation.members[1:]:
        _finish(member, events=[], cells=1)
    for member in later_generation.members[1:]:
        _finish(member, events=[], cells=1)

    first_item = next(
        item for item in PopulationEvaluator(ranking_mode="stable").evaluate(first_generation).ranked
        if item.member_id == first.member_id
    )
    later_item = next(
        item for item in PopulationEvaluator(ranking_mode="stable").evaluate(later_generation).ranked
        if item.member_id == later.member_id
    )

    assert first_item.score == 2 and later_item.score == 0
    assert first_item.discovery_count == later_item.discovery_count == 1
    assert first_item.reevaluable_fitness == later_item.reevaluable_fitness
    assert first_item.fitness_key == first_item.reevaluable_fitness


def test_historical_score_mode_keeps_key_shape():
    """O modo legado "score" mantém o formato histórico da chave.

    Fase B: o padrão do avaliador passou a ser "stable"; o modo "score"
    é legado e precisa ser pedido explicitamente.
    """
    population = _population()
    for member in population.members:
        _finish(member, events=[("discovery.new", 4)], cells=1)
    result = PopulationEvaluator(ranking_mode="score").evaluate(population)
    assert len(result.best.fitness_key) == 7
    assert result.best.fitness_key[0] == 4


def test_default_mode_is_stable_mission_first():
    """O padrão oficial é o ranking estável missão-primeiro (Fase B, P0-1)."""
    population = _population()
    for member in population.members:
        _finish(member, events=[("discovery.new", 4)], cells=1)
    result = PopulationEvaluator().evaluate(population)
    assert result.best.fitness_key == result.best.reevaluable_fitness
    assert result.best.fitness_key[0] == 0  # ninguém concluiu
    assert result.best.fitness_key[1] == 0.0


def test_invalid_ranking_mode_is_rejected():
    with pytest.raises(ValueError):
        PopulationEvaluator(ranking_mode="progress")


def test_stable_mode_elitism_preserves_best_reevaluable_genome_without_mutation():
    population = _population(seed=9412)
    lucky, explorer = population.members
    _finish(lucky, events=[("discovery.new", 50)], cells=2)
    _finish(explorer, events=[("exploration.pressure", -10)], cells=6)

    coordinator = EvolutionCoordinator(
        selection_policy=SelectionPolicy(
            survival_ratio=0.5,
            minimum_survivors=1,
            elite_count=1,
        ),
        ranking_mode="stable",
    )
    evaluation = coordinator.evaluator.evaluate(population)

    assert evaluation.best.member_id == explorer.member_id
    assert evaluation.best.score < next(
        item.score for item in evaluation.ranked if item.member_id == lucky.member_id
    )

    next_population = coordinator.breeder.breed(
        population,
        evaluation,
        seed=9413,
        target_size=2,
    )
    elite_child = next_population.members[0]

    assert elite_child.parent_ids == (explorer.member_id,)
    assert elite_child.history[-1]["elite"] is True
    assert elite_child.history[-1]["mutated_parameters"] == 0
    assert elite_child.brain.flatten_parameters() == explorer.brain.flatten_parameters()
