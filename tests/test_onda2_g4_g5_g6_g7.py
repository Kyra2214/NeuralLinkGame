"""Onda 2 — G4 + G5 + G6 + G7 (população/ciclo de vida, moderados).

Auditoria (AUDITORIA-COMPLETA-2026-12-11, §1 G4–G7; REGRAS_DO_PROJETO.md §8).

- G5: cadência fixa de nascimento — 1 nascimento a cada ``birth_interval``
  (padrão 5, configurável), com espaçamento constante seja a fila vazia ou
  cheia, sem aglomeração. Semântica única: o relógio de cadência
  ``next_birth_tick`` reserva um slot por nascimento.
- G4: dois campos explícitos — geração genética do substituto (pai + 1) e
  coorte temporal (a do evento) — refletidos no membro e no ``summary()``.
- G6: poda/arquivo de membros terminados — a população viva fica limitada e
  o histórico vai para ``archived_members`` (registros leves).
- G7: nascimento duplicado e pai desconhecido levantam erro; o slot inicial
  só é consumido por nascimento inicial, nunca descartado por uma reposição.

Achado desta onda (nuance à auditoria, NÃO corrigido aqui): a regra de
conclusão de coorte (``live==0`` e nenhum pendente da mesma geração) nunca
dispara para população >= 2 — cada morte cria um pendente da mesma geração,
então ``temporal_generation`` fica em 0 para sempre (sonda: 300 mortes em
1500 ticks, 0 coortes completas; com população 1, avança a cada ciclo). Mudar
a regra é decisão de desenho ligada aos modos de duração e ao G3 (segurado);
estes testes fixam o comportamento observado.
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


# ---- helpers ---------------------------------------------------------------

def _wired_temporal(tmp_path, *, population_size=2, max_steps=1000,
                    minimum_score=-10_000):
    """População temporal com a fiação de produção (como em test_temporal_replacement_wiring)."""
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="test-onda2"
    )
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=population_size, seed=7,
        spatial_chat_decision=True,
        world_knowledge_memory=world_knowledge,
    )
    policy = IndividualLifePolicy(max_steps=max_steps, minimum_score=minimum_score)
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
        duration=ExperimentDuration(mode="global_steps", limit=1000),
        runner=PopulationRunner(population),
        seed=7,
    )
    return {"population": population, "runner": runner}


def _kill(member):
    member.episode.score_tracker.metrics.deaths = 1
    assert member.status == "dead"


def _drain_release(runner, max_ticks=30):
    """Avança o relógio liberando nascimentos vencidos (sem podar: não é step())."""
    for _ in range(max_ticks):
        runner._release_current_tick(runner.scheduler.advance(1))


def _drain_steps(runner, max_steps=30):
    """Avança por step() (caminho de produção: observa, libera e poda)."""
    for _ in range(max_steps):
        runner.step()


# ---- G5: cadência fixa -----------------------------------------------------

def test_g5_empty_queue_waits_full_interval():
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)
    # Antes: fila vazia → reposição no próprio tick da morte (atraso de 1 tick).
    assert scheduler.pending[0].scheduled_tick == 5
    assert scheduler.release(tick=0) == ()
    assert scheduler.release(tick=4) == ()
    born = scheduler.release(tick=5)
    assert [item["member_id"] for item in born] == ["1.1"]
    assert born[0]["birth_tick"] == 5


def test_g5_full_queue_spacing_is_constant():
    scheduler = BirthScheduler.initial(5)
    assert [item["member_id"] for item in scheduler.release(tick=0)] == ["1"]
    scheduler.record_death("1", "1", tick=0)
    # Antes: morte no tick 0 com as 4 iniciais pendentes caía no tick 25, com
    # o atraso dependendo do tamanho da fila. Agora a reposição é o próximo
    # slot da cadência — e os nascimentos ficam todos a 5 ticks um do outro.
    assert scheduler.pending[-1].scheduled_tick == 25
    birth_ticks = [0]
    for _ in range(5):
        released = scheduler.advance(5)
        assert len(released) == 1
        birth_ticks.append(released[0]["birth_tick"])
    assert [item["member_id"] for item in scheduler.born] == [
        "1", "2", "3", "4", "5", "1.1",
    ]
    assert birth_ticks == [0, 5, 10, 15, 20, 25]
    assert all(b - a == 5 for a, b in zip(birth_ticks, birth_ticks[1:]))


def test_g5_simultaneous_deaths_are_fifo_and_spaced():
    scheduler = BirthScheduler.initial(3)
    scheduler.advance(10)
    assert [item["member_id"] for item in scheduler.born] == ["1", "2", "3"]
    for root in ("1", "2", "3"):
        scheduler.record_death(root, root, tick=10)
    assert [item.scheduled_tick for item in scheduler.pending] == [15, 20, 25]
    assert [item["member_id"] for item in scheduler.advance(5)] == ["1.1"]
    assert [item["member_id"] for item in scheduler.advance(5)] == ["2.1"]
    assert [item["member_id"] for item in scheduler.advance(5)] == ["3.1"]
    assert scheduler.pending == []


def test_g5_custom_interval_is_respected():
    fast = BirthScheduler.initial(2, birth_interval=3)
    assert [item["member_id"] for item in fast.release(tick=0)] == ["1"]
    assert [item["member_id"] for item in fast.advance(3)] == ["2"]
    fast.record_death("1", "1", tick=3)
    assert fast.pending[0].scheduled_tick == 6
    assert [item["member_id"] for item in fast.advance(3)] == ["1.1"]

    slow = BirthScheduler.initial(2, birth_interval=10)
    assert [item["member_id"] for item in slow.release(tick=0)] == ["1"]
    assert slow.advance(9) == ()
    assert [item["member_id"] for item in slow.advance(1)] == ["2"]


def test_g5_next_birth_tick_is_the_cadence_clock():
    scheduler = BirthScheduler.initial(3)
    assert scheduler.next_birth_tick == 15
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)
    assert scheduler.pending[-1].scheduled_tick == 15
    assert scheduler.next_birth_tick == 20
    # Estado restaurado/antigo com o relógio atrás da fila: o relógio é
    # reconciliado para depois do último nascimento agendado, senão a
    # próxima reposição aglomeraria com a fila existente.
    stale = scheduler.to_dict()
    stale["next_birth_tick"] = 0
    restored = BirthScheduler.from_dict(stale)
    assert restored.next_birth_tick == 20
    assert restored.to_dict() == scheduler.to_dict()


def test_g5_birth_interval_configurable_via_experiments_create(tmp_path):
    from neural_link_game.persistence.phase_codec import encode_phase
    from neural_link_game.service.core_service import CoreService

    phase = create_single_goal_400_phase()
    root = tmp_path / "project"
    service = CoreService(root)
    assert service.handle("phases.save", {"document": encode_phase(phase)})["ok"]

    for interval, experiment_id in ((3, "g5-tres"), (10, "g5-dez")):
        created = service.handle("experiments.create", {
            "experiment_id": experiment_id,
            "phase_id": phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 20,
            "birth_interval": interval,
            "duration": {"mode": "global_steps", "limit": 100},
        })
        assert created["ok"], created
        assert created["result"]["birth_interval"] == interval
        frame = service.handle(
            "experiments.live_step", {"experiment_id": experiment_id, "steps": 7}
        )
        assert frame["ok"], frame
        scheduler = service._sessions[experiment_id].live.lifecycle.scheduler
        assert scheduler.birth_interval == interval
        born_ids = [item["member_id"] for item in scheduler.born]
        if interval == 3:
            # O segundo nascimento inicial cai no tick 3: já nasceu.
            assert born_ids == ["1", "2"]
        else:
            # Com intervalo 10, o segundo nascimento só chega no tick 10.
            assert born_ids == ["1"]

    # Padrão 5 quando omitido; 0 e não-inteiro são rejeitados.
    default = service.handle("experiments.create", {
        "experiment_id": "g5-padrao",
        "phase_id": phase.phase_id,
        "population_size": 2,
        "seed": 7,
        "duration": {"mode": "global_steps", "limit": 100},
    })
    assert default["ok"] and default["result"]["birth_interval"] == 5
    for bad in (0, -1, "5"):
        rejected = service.handle("experiments.create", {
            "experiment_id": f"g5-ruim-{bad}",
            "phase_id": phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "birth_interval": bad,
            "duration": {"mode": "global_steps", "limit": 100},
        })
        assert rejected["ok"] is False, rejected


# ---- G4: geração genética + coorte temporal ---------------------------------

def test_g4_replacement_carries_genetic_generation_and_cohort(tmp_path):
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    _drain_release(runner, max_ticks=5)  # nasce o inicial "2" (tick 5)
    assert len(population.members) == 2
    parent = population.members[0]
    lineage = runner._lineage_by_member[parent.member_id]
    _kill(parent)
    runner._observe_finished()
    _drain_release(runner)
    child = next(m for m in population.members if m.member_id == f"{lineage}.1")
    # Dois campos explícitos: a geração genética avança (pai + 1) e a coorte
    # temporal é a do evento (0 — a linhagem continua viva na mesma coorte).
    assert child.generation == parent.generation + 1 == 1
    assert child.temporal_generation == 0
    assert child.parent_ids == (parent.member_id,)
    assert population.generation == 0  # a geração genética da população não avança no temporal
    summary = population.summary()
    assert summary["generation"] == 0
    assert summary["temporal_generation"] == 0
    entry = next(m for m in summary["members"] if m["member_id"] == child.member_id)
    assert entry["generation"] == 1
    assert entry["temporal_generation"] == 0


def test_g4_cohort_advances_in_summary_for_single_member_population(tmp_path):
    env = _wired_temporal(tmp_path, population_size=1)
    population, runner = env["population"], env["runner"]
    parent = population.members[0]
    _kill(parent)
    runner._observe_finished()
    _drain_release(runner)
    child = population.members[-1]
    assert child.member_id == "1.1"
    assert child.generation == 1
    assert child.temporal_generation == 1
    assert runner.scheduler.completed_generations == [0]
    summary = population.summary()
    assert summary["temporal_generation"] == 1
    entry = next(m for m in summary["members"] if m["member_id"] == "1.1")
    assert entry["temporal_generation"] == 1


def test_g4_cohort_stays_zero_for_multi_member_population(tmp_path):
    # Comportamento observado (ver docstring do módulo): com população >= 2 a
    # coorte nunca completa — cada morte cria um pendente da mesma geração e
    # a regra de conclusão nunca dispara. O summary reflete a coorte real (0),
    # não uma coorte inventada.
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    _drain_release(runner, max_ticks=5)
    for _ in range(4):
        living = [m for m in population.members if not m.eliminated]
        assert living, "a população ficou sem vivos"
        _kill(living[0])
        runner._observe_finished()
        _drain_release(runner)
    assert runner.scheduler.temporal_generation == 0
    assert runner.scheduler.completed_generations == []
    assert population.summary()["temporal_generation"] == 0
    assert all(m.temporal_generation == 0 for m in population.members)


# ---- G6: poda/arquivo -------------------------------------------------------

def test_g6_pruning_bounds_members_and_archives_history(tmp_path):
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    _drain_steps(runner, max_steps=5)  # nasce o inicial "2" (tick 5)
    assert len(population.members) == 2

    for _ in range(4):
        living = [m for m in population.members if not m.eliminated]
        victim = living[0]
        victim_id = victim.member_id
        _kill(victim)
        _drain_steps(runner)
        # A reposição nasceu e o morto foi podado no mesmo step: a população
        # viva volta a 2 e o histórico fica no arquivo.
        assert victim_id not in {m.member_id for m in population.members}
        assert len(population.members) == 2
    assert len(population.archived_members) == 4
    assert {m.member_id for m in population.members} == {"1.2", "2.2"}
    for record in population.archived_members:
        assert record["lineage_root"] in ("1", "2")
        assert record["generation"] >= 0
        assert record["temporal_generation"] == 0
        assert isinstance(record["parent_ids"], list)
        assert record["birth_tick"] is not None
        assert record["death_tick"] is not None
        assert record["death_tick"] >= record["birth_tick"]
        assert record["status"] == "dead"
        assert isinstance(record["score"], (int, float))
    assert runner.to_dict()["archived_members"] == population.archived_members
    summary = population.summary()
    assert summary["archived"] == 4
    assert summary["size"] == 2


def test_g6_parent_is_kept_while_replacement_is_pending(tmp_path):
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    _drain_steps(runner, max_steps=5)
    victim = population.members[0]
    _kill(victim)
    runner.step()  # morte observada; a reposição ainda está pendente
    assert victim in population.members  # o morto ainda é o pai da reposição
    assert population.archived_members == []
    _drain_steps(runner)
    assert victim not in population.members
    assert len(population.archived_members) == 1
    assert population.archived_members[0]["member_id"] == victim.member_id


def test_g6_archive_survives_pickle_resume(tmp_path):
    # O pickle cru de uma população com fiação falha (os 4 campos de runtime
    # carregam RLock) — a produção destaca-os em _persist_lifecycle. O teste
    # usa esse caminho real: TemporalLiveRun com state_path, e a retomada
    # passa por um segundo TemporalLiveRun sobre o estado salvo.
    import base64
    import pickle

    from neural_link_game.persistence.lifecycle_state_repository import (
        LifecycleStateRepository,
    )
    from neural_link_game.service.live_run import TemporalLiveRun

    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="test-onda2"
    )
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=2, seed=7,
        spatial_chat_decision=True,
        world_knowledge_memory=world_knowledge,
    )
    coordinator = EvolutionCoordinator(
        collective_memory=collective,
        world_knowledge_memory=world_knowledge,
        life_policy=IndividualLifePolicy(max_steps=1000, minimum_score=-10_000),
    )
    state_path = str(tmp_path / "lifecycle-state.json")
    live = TemporalLiveRun(
        coordinator, population, world_knowledge, seed=7,
        duration=ExperimentDuration(mode="global_steps", limit=1000),
        state_path=state_path,
    )
    for _ in range(2):
        living = [m for m in live.population.members if not m.eliminated]
        _kill(living[0])
        before = len(live.population.archived_members)
        for _ in range(15):
            live.advance(1)
            if len(live.population.archived_members) > before:
                break
        assert len(live.population.archived_members) == before + 1
    assert len(live.population.archived_members) == 2
    assert len(live.population.members) == 2

    state = LifecycleStateRepository(state_path).load()
    restored_population = pickle.loads(base64.b64decode(state["population_pickle"]))
    assert restored_population.archived_members == live.population.archived_members
    second_live = TemporalLiveRun(
        coordinator, restored_population, world_knowledge, seed=7,
        duration=ExperimentDuration(mode="global_steps", limit=1000),
        state_path=state_path,
    )
    assert second_live.population.archived_members == live.population.archived_members
    assert (
        second_live.lifecycle.to_dict()["archived_members"]
        == live.population.archived_members
    )
    second_live.advance(1)  # a retomada continua sem erro


# ---- G7: sem perda silenciosa -----------------------------------------------

def test_g7_duplicate_birth_raises(tmp_path):
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    member = population.members[0]
    lineage = runner._lineage_by_member[member.member_id]
    event = {
        "member_id": member.member_id,
        "lineage_root": lineage,
        "parent_id": "x",
        "birth_sequence": 99,
        "birth_tick": 0,
        "temporal_generation": 0,
    }
    with pytest.raises(ValueError, match="duplicado"):
        runner._release_current_tick((event,))


def test_g7_unknown_parent_raises_and_keeps_slots(tmp_path):
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    assert len(runner._initial_slots) == 1  # o inicial "2" ainda pendente
    event = {
        "member_id": "99.1",
        "lineage_root": "99",
        "parent_id": "99",
        "birth_sequence": 99,
        "birth_tick": 0,
        "temporal_generation": 0,
    }
    with pytest.raises(ValueError, match="Pai desconhecido"):
        runner._release_current_tick((event,))
    assert len(runner._initial_slots) == 1  # nenhum slot consumido pelo erro


def test_g7_replacement_does_not_consume_initial_slot(tmp_path):
    # Perda silenciosa latente (achado P-G1): com o pai conhecido e slots
    # iniciais pendentes, o código antigo fazia pop(0) do slot e o descartava.
    # Via scheduler real o entrelaçamento não ocorre (FIFO ordenada), então o
    # guarda é fixado com o evento entregue diretamente, como o scheduler o
    # entregaria.
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    parent = population.members[0]
    lineage = runner._lineage_by_member[parent.member_id]
    _kill(parent)
    runner._observe_finished()  # agenda a reposição; pai registado
    assert len(runner._initial_slots) == 1
    event = {
        "member_id": f"{lineage}.1",
        "lineage_root": lineage,
        "parent_id": parent.member_id,
        "birth_sequence": 3,
        "birth_tick": 10,
        "temporal_generation": 0,
    }
    runner._release_current_tick((event,))
    child = next(m for m in population.members if m.member_id == f"{lineage}.1")
    assert child.parent_ids == (parent.member_id,)
    assert len(runner._initial_slots) == 1  # o slot do inicial "2" sobrevive
    assert runner._initial_slots[0].eliminated is True  # ainda não nascido


def test_g7_initial_birth_without_slot_raises(tmp_path):
    env = _wired_temporal(tmp_path, population_size=1)
    population, runner = env["population"], env["runner"]
    assert runner._initial_slots == []  # o único slot já foi usado
    event = {
        "member_id": "9",
        "lineage_root": "9",
        "parent_id": None,
        "birth_sequence": 99,
        "birth_tick": 0,
        "temporal_generation": 0,
    }
    with pytest.raises(ValueError, match="sem slot"):
        runner._release_current_tick((event,))
