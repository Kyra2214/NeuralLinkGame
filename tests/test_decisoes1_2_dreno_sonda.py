"""Sondas de OBSERVABILIDADE do modo temporal — decisões 1 e 2 (G2/G3).

Medição, não correção: estes testes correm o ``TemporalPopulationRunner``
de produção (pop 2, seed 7, fiação de produção) e AFIRMAM as medições
observadas — dreno, pendentes, mortes, sucessos congelados. Nenhum
comportamento é mudado aqui; os números são a linha de base contra a
qual as futuras decisões 1/2 (e a decisão da coorte) serão medidas.

O que cada teste mede (proposta decisões 1-2, §7.1):

- dreno com pendentes no limite: o limite é atingido com nascimentos
  pendentes e a corrida só termina depois de os drenar — mede-se o
  comprimento do dreno em ticks para além do limite;
- limite atingido sem pendentes: o término é no próprio limite;
- determinismo: seed 7, mesmos limites, duas corridas → mesmos números;
- sucesso congelado (G3): o vencedor conta em ``successful_count``,
  sai do conjunto ativo, mas NÃO agenda reposição, NÃO é arquivado e
  continua a ocupar o seu lugar em ``live_by_generation`` — a sua
  linhagem fica sem descendente enquanto ele viver;
- cadência do dreno: os nascimentos do dreno continuam espaçados de
  pelo menos ``birth_interval`` (5) ticks, sem aglomeração.

Também se pina, em todos os casos, que ``completed_generations`` fica
vazio com pop 2 — a coorte nunca completa (investigação da coorte
travada, 2026-12-11): cada morte cria um pendente da mesma geração.
"""

import pytest

from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.experiment_lifecycle import (
    BirthScheduler,
    ExperimentDuration,
    TemporalPopulationRunner,
)
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.service.live_run import wire_chat


def _wired(tmp_path, *, population_size=2, max_steps=10, limit=20):
    """População temporal com a fiação de produção (seed 7)."""
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="decisoes12-sonda",
    )
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=population_size, seed=7,
        spatial_chat_decision=True,
        world_knowledge_memory=world_knowledge,
    )
    policy = IndividualLifePolicy(max_steps=max_steps, minimum_score=-10_000)
    coordinator = EvolutionCoordinator(
        collective_memory=collective,
        world_knowledge_memory=world_knowledge,
        life_policy=policy,
    )
    coordinator.begin_generation(population, seed=7)
    wire_chat(population, world_knowledge)
    runner = TemporalPopulationRunner(
        population,
        scheduler=BirthScheduler.initial(population_size),
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(mode="global_steps", limit=limit),
        runner=PopulationRunner(population),
        seed=7,
    )
    return {"population": population, "runner": runner}


def _measured(runner):
    scheduler = runner.scheduler
    return {
        "global_tick": scheduler.global_tick,
        "pending_births": len(scheduler.pending),
        "successful_count": runner.successful_count,
        "completed": runner.completed,
        "completed_generations": list(scheduler.completed_generations),
        "deaths": len(scheduler.deaths),
        "born": len(scheduler.born),
        "born_ticks": [item["birth_tick"] for item in scheduler.born],
        "archived": len(runner.population.archived_members),
    }


def test_drain_with_pending_at_limit_runs_past_limit(tmp_path):
    """Dreno medido: limite 12, 1 morte no tick 9, término no tick 14.

    A reposição da morte nasce 2 ticks DEPOIS do limite (dreno de 2
    ticks); a coorte não completa (``completed_generations == []``).
    """
    env = _wired(tmp_path, population_size=2, max_steps=10, limit=12)
    result = env["runner"].run()
    measured = _measured(env["runner"])

    assert result["completed"] is True
    assert measured == {
        "global_tick": 14,          # limite 12 + dreno de 2 ticks
        "pending_births": 0,
        "successful_count": 0,
        "completed": True,
        "completed_generations": [],
        "deaths": 1,
        "born": 3,                  # 2 iniciais + 1 reposição
        "born_ticks": [0, 5, 14],
        "archived": 1,
    }
    assert measured["global_tick"] - 12 == 2  # comprimento do dreno
    assert env["runner"].scheduler.deaths[0]["tick"] == 9


def test_limit_reached_with_empty_pending_ends_at_limit(tmp_path):
    """Limite 20 sem pendentes: término no próprio limite, dreno 0."""
    env = _wired(tmp_path, population_size=2, max_steps=10, limit=20)
    result = env["runner"].run()
    measured = _measured(env["runner"])

    assert result["completed"] is True
    assert measured == {
        "global_tick": 20,
        "pending_births": 0,
        "successful_count": 0,
        "completed": True,
        "completed_generations": [],
        "deaths": 2,
        "born": 4,                  # 2 iniciais + 2 reposições
        "born_ticks": [0, 5, 14, 19],  # reposições 5 ticks após as mortes (ticks 9 e 14)
        "archived": 2,
    }


def test_drain_births_keep_cadence_spacing(tmp_path):
    """Os nascimentos do dreno não se aglomeram: gaps >= 5 ticks."""
    env = _wired(tmp_path, population_size=2, max_steps=10, limit=12)
    env["runner"].run()
    ticks = _measured(env["runner"])["born_ticks"]
    gaps = [b - a for a, b in zip(ticks, ticks[1:])]
    assert ticks == sorted(ticks)
    assert all(gap >= 5 for gap in gaps), f"gaps: {gaps}"
    assert ticks[-1] > 12  # o nascimento do dreno é depois do limite


def test_temporal_run_is_deterministic_for_seed_7(tmp_path):
    """Seed 7, mesmos limites, duas corridas → mesmas medições."""
    env_a = _wired(tmp_path / "a", population_size=2, max_steps=10, limit=12)
    env_b = _wired(tmp_path / "b", population_size=2, max_steps=10, limit=12)
    env_a["runner"].run()
    env_b["runner"].run()
    assert _measured(env_a["runner"]) == _measured(env_b["runner"])


def test_success_is_frozen_never_replaced_never_archived(tmp_path):
    """G3 medido: o vencedor congela — conta, mas não repõe nem sai.

    O vencedor sai do conjunto ativo (``completed_members``), mas
    continua pai da linhagem, continua a contar em
    ``live_by_generation`` e nunca é arquivado; nenhuma reposição da
    sua linhagem nasce — nem depois de outra linhagem se reproduzir.
    """
    env = _wired(tmp_path, population_size=2, max_steps=1000, limit=30)
    runner = env["runner"]
    population = env["population"]
    winner = population.members[0]
    winner.episode.status = "success"  # o episódio venceu (estado real)

    for _ in range(10):
        runner.step()

    assert runner.successful_count == 1
    assert winner.status == "success"
    assert winner.eliminated is False
    assert winner in population.members
    assert winner not in population.active_members
    assert winner in population.completed_members
    assert population.archived_members == []
    assert len(runner.scheduler.pending) == 0
    assert runner.scheduler.live_by_generation == {0: 2}
    lineage = runner._lineage_by_member[winner.member_id]
    assert runner._parent_by_lineage[lineage] is winner
    assert runner.population.summary()["completed"] == 1
    assert runner.population.summary()["active"] == 1

    # A outra linhagem morre e reproduz-se; a do vencedor continua parada.
    other = population.members[1]
    other.episode.score_tracker.metrics.deaths = 1
    for _ in range(15):
        runner.step()
    assert runner.successful_count == 1  # sem dupla contagem
    assert winner.status == "success"
    assert winner not in population.archived_members
    born_ids = [item["member_id"] for item in runner.scheduler.born]
    assert born_ids == ["1", "2", "2.1"]  # "1.1" nunca nasce
    assert runner.scheduler.live_by_generation == {0: 2}
