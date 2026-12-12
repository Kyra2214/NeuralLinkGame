"""Sondas de caracterização — rede de segurança no nascimento (Fase 3).

Propósito: fixar o comportamento ATUAL (HEAD b1639a0e), sem o corrigir,
para a decisão V0–V4 de Alexandre
(docs/experiments/chat-vivos-fase1/RECONCILIACAO-REDE-SEGURANCA-2026-12-12.md):

1. O fantasma: ``release()``/``record_birth`` consomem o ``BirthRequest``
   e incrementam ``live_by_generation``/``live_by_lineage``/``born`` ANTES
   de ``breed_replacement`` correr. Se o nascimento falhar e a política
   futura for "skip" sem reconciliação de contadores, o scheduler regista
   um vivo que nunca existiu — e com pop=1 (o único caso em que a coorte
   hoje avança) a coorte seguinte nunca completa: travamento silencioso,
   sem exceção, sem pendentes, sem ativos.
2. Hoje nenhuma rede apanha a exceção: ela propaga por ``step()``.
3. No exemplo 12×12, uma falha tardia em ``_make_life`` (depois de
   ``acquire``) deixa o slot individual ATIVO e abandonado no
   ``PopulationMemoryManager`` — não é um ficheiro órfão detetável por
   ``orphaned_slots`` (o slot consta como conhecido/ativo), o mesmo
   ``individual_id`` não pode ser readquirido e ``close()`` recusa.
   O banco de herança não é escrito por essa tentativa falhada.

Estes testes devem FALHAR (ou ser reescritos) quando a variante escolhida
for implementada — é esse o ponto de uma sonda de caracterização.
"""

from __future__ import annotations

import hashlib

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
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
from neural_link_game.examples import run_a_to_b_population as mod
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.service.live_run import wire_chat


class _RaisingBreeder(PopulationBreeder):
    """Breeder que falha sempre na reposição (falha injetada)."""

    def breed_replacement(self, parent, **kwargs):
        raise ValueError("falha de nascimento injetada (sonda)")


def _wired_pop1(tmp_path):
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="rede-seguranca-sonda"
    )
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=1, seed=7,
        spatial_chat_decision=True,
        world_knowledge_memory=world_knowledge,
    )
    coordinator = EvolutionCoordinator(
        collective_memory=collective,
        world_knowledge_memory=world_knowledge,
        life_policy=IndividualLifePolicy(max_steps=1000, minimum_score=-10_000),
    )
    coordinator.begin_generation(population, seed=7)
    wire_chat(population, world_knowledge)
    runner = TemporalPopulationRunner(
        population,
        scheduler=BirthScheduler.initial(1),
        breeder=_RaisingBreeder(),
        duration=ExperimentDuration(mode="generations", limit=2),
        runner=PopulationRunner(population),
        seed=7,
    )
    return runner


def test_fantasma_pop1_skip_sem_reconciliacao_trava_coorte(tmp_path):
    """Falha de reposição propaga hoje; o fantasma fica nos contadores.

    E se o chamador simplesmente engolisse a exceção (skip ingénuo) e
    continuasse a dar steps, a corrida nunca terminaria nem avançaria:
    sem ativos, sem pendentes, coorte 1 eternamente por completar.
    """
    runner = _wired_pop1(tmp_path)
    scheduler = runner.scheduler
    (initial,) = runner.population.members
    initial.episode.score_tracker.metrics.deaths = 1
    assert initial.status == "dead"

    # Morte registada no tick 0; reposição agendada para o tick 5
    # (cadência fixa). A coorte 0 completa (pop=1 é o caso que funciona).
    with pytest.raises(ValueError, match="falha de nascimento injetada"):
        for _ in range(10):
            runner.step()

    # O pedido foi consumido e os contadores incrementados ANTES de
    # breed_replacement correr: nasceu no papel, nunca existiu.
    assert scheduler.pending == []
    assert scheduler.completed_generations == [0]
    assert scheduler.live_by_generation == {0: 0, 1: 1}  # o fantasma
    assert scheduler.live_by_lineage == {"1": 1}
    assert scheduler.born[-1]["member_id"] == "1.1"
    assert scheduler.born[-1]["temporal_generation"] == 1
    # Mas nenhum membro corresponde ao fantasma:
    assert "1.1" not in runner._lineage_by_member
    assert [m.member_id for m in runner.population.members] == [initial.member_id]
    assert list(runner.population.active_members) == []
    # O pai morto fica retido como pai da linhagem (nunca podado):
    assert runner._parent_by_lineage["1"] is initial
    assert runner.population.archived_members == []

    # Skip ingénuo (engolir e continuar): travamento silencioso.
    tick_before = scheduler.global_tick
    for _ in range(50):
        runner.step()
    assert scheduler.global_tick == tick_before + 50
    assert runner.completed is False
    assert scheduler.completed_generations == [0]  # a coorte 1 nunca fecha
    assert scheduler.pending == []
    assert list(runner.population.active_members) == []


def test_scheduler_puro_release_consome_antes_do_nascimento():
    """Nível puro: release() já contou o vivo antes de ele existir."""
    scheduler = BirthScheduler.initial(1)
    (initial_event,) = scheduler.release(tick=0)
    assert initial_event["member_id"] == "1"
    scheduler.record_death("1", "1", tick=0, birth_generation=0)
    assert scheduler.completed_generations == [0]
    assert scheduler.pending[0].scheduled_tick == 5

    (replacement_event,) = scheduler.advance(5)
    # A partir daqui, se breed_replacement falhar, tudo isto já aconteceu:
    assert replacement_event["member_id"] == "1.1"
    assert scheduler.pending == []
    assert scheduler.live_by_generation == {0: 0, 1: 1}
    assert scheduler.live_by_lineage == {"1": 1}
    assert len(scheduler.born) == 2
    # Não existe método de reconciliação/rollback no scheduler:
    assert not hasattr(scheduler, "record_birth_failure")
    assert not hasattr(scheduler, "rollback_birth")


def test_make_life_falha_tardia_deixa_slot_ativo_abandonado(tmp_path, monkeypatch):
    """Exemplo 12×12: falha após acquire não liberta o slot individual.

    O slot fica ATIVO no manager (não aparece em orphaned_slots), o mesmo
    individual_id não pode ser readquirido, close() recusa — e o banco de
    herança não foi escrito pela tentativa falhada.
    """
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    world = WorldKnowledgeMemory(
        tmp_path / "world.sqlite3", chat_database_path=tmp_path / "chat.sqlite3"
    )
    manager = PopulationMemoryManager(tmp_path / "memory")
    heritage_before = hashlib.sha256(manager.heritage_path.read_bytes()).hexdigest()

    def _boom(self, brain, **kwargs):
        raise ValueError("attach_brain injetado (sonda)")

    monkeypatch.setattr(EpisodeRunner, "attach_brain", _boom)
    with pytest.raises(ValueError, match="attach_brain injetado"):
        mod._make_life(
            phase=phase,
            config=SimulationConfig(seed=7, max_steps_per_episode=400),
            serial=0,
            seed=7,
            collective_memory=collective,
            world_knowledge=world,
            semantic_memory=None,
            learning_memory=None,
            semantic_knowledge=None,
            population_memory=manager,
        )

    # Slot individual criado e ainda ATIVO/abandonado:
    assert manager.active_count == 1
    slot_files = list(manager.individual_root.glob("individual-*.sqlite3"))
    assert len(slot_files) == 1
    # Não é detetado como órfão: consta como conhecido (ativo).
    assert manager.orphaned_slots == ()
    # Retry com o mesmo serial/id é impossível sem limpeza manual:
    with pytest.raises(ValueError, match="já possui memória ativa"):
        manager.acquire("a-to-b-individual-000000")
    # E o manager não fecha limpo:
    with pytest.raises(RuntimeError, match="indivíduos ativos"):
        manager.close()
    # Herança intocada pela tentativa falhada:
    heritage_after = hashlib.sha256(manager.heritage_path.read_bytes()).hexdigest()
    assert heritage_after == heritage_before
