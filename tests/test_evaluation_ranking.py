"""Contratos do ranking: score primário e métricas de missão como desempate.

Estes testes documentam o modo legado ``ranking_mode="score"`` — o padrão
oficial desde a Fase B (2026-12-09) é o modo estável missão-primeiro
(ver ``test_stable_ranking.py`` e
``docs/forense-12x12/fase-B-pontuacao-selecao.md``). O modo histórico
continua disponível e inalterado; os testes o passam explicitamente.
"""

from neural_link_game.evolution.evaluation import PopulationEvaluator
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _population():
    return PopulationFactory().create(
        create_single_goal_400_phase(),
        population_size=2,
        seed=9201,
        population_id="evaluation-ranking-contract",
    )


def _finish(member, *, score, completed, deaths, wrong_paths=0, steps=10):
    episode = member.episode
    episode.status = "success" if completed else "failure"
    tracker = episode.score_tracker
    tracker.score = score
    tracker.metrics.completed = completed
    tracker.metrics.deaths = deaths
    tracker.metrics.wrong_paths = wrong_paths
    tracker.metrics.steps = steps


def test_score_is_primary_even_when_other_metrics_favor_another_agent():
    population = _population()
    higher_score = population.members[0]
    better_mission_result = population.members[1]

    _finish(
        higher_score,
        score=20,
        completed=False,
        deaths=1,
        wrong_paths=5,
        steps=100,
    )
    _finish(
        better_mission_result,
        score=19,
        completed=True,
        deaths=0,
        wrong_paths=0,
        steps=1,
    )

    result = PopulationEvaluator(ranking_mode="score").evaluate(population)

    assert result.best.member_id == higher_score.member_id
    assert result.best.fitness_key[0] == 20


def test_mission_completion_and_survival_break_a_score_tie():
    population = _population()
    incomplete = population.members[0]
    completed = population.members[1]

    _finish(incomplete, score=20, completed=False, deaths=1)
    _finish(completed, score=20, completed=True, deaths=0)

    result = PopulationEvaluator(ranking_mode="score").evaluate(population)

    assert result.best.member_id == completed.member_id
    assert result.best.fitness_key[:3] == (20, 1, 1)
