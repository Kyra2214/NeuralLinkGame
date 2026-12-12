import pytest

from neural_link_game.evolution.experiment_lifecycle import BirthScheduler, DurationMode, ExperimentDuration, TemporalPopulationRunner


def test_primeiro_nascimento_no_tick_zero_e_demais_a_cada_cinco():
    scheduler = BirthScheduler.initial(3)
    assert [item["member_id"] for item in scheduler.release(tick=0)] == ["1"]
    assert scheduler.advance(4) == ()
    assert [item["member_id"] for item in scheduler.advance(1)] == ["2"]
    assert [item["member_id"] for item in scheduler.advance(5)] == ["3"]


def test_morte_agenda_reposicao_e_preserva_linhagem():
    scheduler = BirthScheduler.initial(1); scheduler.release(tick=0); scheduler.record_death("1", "1", tick=0)
    # G5 (cadência fixa, REGRAS §8.3): com a fila vazia, a reposição espera um
    # intervalo inteiro — nasce no tick 5, não no tick da morte (antes, o
    # atraso efetivo era de 1 tick).
    assert scheduler.release(tick=0) == ()
    assert scheduler.release(tick=5) == ({"member_id": "1.1", "lineage_root": "1", "parent_id": "1", "birth_sequence": 2, "birth_tick": 5, "temporal_generation": 1},)


def test_mortes_simultaneas_sao_fifo_e_nao_somem_quando_populacao_fica_vazia():
    scheduler = BirthScheduler.initial(2); scheduler.release(tick=0); scheduler.advance(5)
    scheduler.record_death("1", "1", tick=0); scheduler.record_death("2", "2", tick=0)
    # G5 (cadência fixa, REGRAS §8.3): as duas reposições ficam a 5 ticks uma
    # da outra (ticks 10 e 15), em FIFO — nenhuma nasce no tick da morte.
    assert scheduler.release(tick=0) == ()
    assert scheduler.advance(5)[0]["lineage_root"] == "1"
    assert len(scheduler.pending) == 1
    assert scheduler.advance(5)[0]["lineage_root"] == "2"


def test_geracao_temporal_muda_so_depois_de_esvaziar_coorte():
    scheduler = BirthScheduler.initial(1); scheduler.release(tick=0); scheduler.record_death("1", "1", tick=0)
    # G5: a reposição da coorte seguinte nasce no tick 5, não no tick da morte.
    assert scheduler.release(tick=5)[0]["temporal_generation"] == 1


def test_ids_de_linhagem_sao_deterministicamente_hierarquicos():
    scheduler = BirthScheduler.initial(1); scheduler.release(tick=0)
    for parent in ("1", "1.1"):
        # G5: cada reposição espera um intervalo inteiro de cadência.
        scheduler.record_death("1", parent, tick=scheduler.global_tick); scheduler.advance(5)
    assert [item["member_id"] for item in scheduler.born] == ["1", "1.1", "1.2"]


def test_duracao_tem_tres_modos_exclusivos():
    assert ExperimentDuration(mode=DurationMode.GLOBAL_STEPS, limit=10).to_dict()["limit"] == 10
    assert ExperimentDuration(mode=DurationMode.GENERATIONS, limit=2).mode is DurationMode.GENERATIONS
    assert ExperimentDuration(mode=DurationMode.UNTIL_COMPLETION, limit=None, completion_target=3).completion_target == 3
    with pytest.raises(ValueError): ExperimentDuration(mode=DurationMode.UNTIL_COMPLETION, limit=1, completion_target=3)
    with pytest.raises(ValueError): ExperimentDuration(mode=DurationMode.GLOBAL_STEPS, limit=1, completion_target=3)


def test_serializacao_preserva_relogio_fila_e_sequencia():
    scheduler = BirthScheduler.initial(2); scheduler.release(tick=0); scheduler.advance(5); scheduler.record_death("1", "1", tick=5)
    restored = BirthScheduler.from_dict(scheduler.to_dict())
    assert restored.global_tick == scheduler.global_tick
    assert [item.to_dict() for item in restored.pending] == [item.to_dict() for item in scheduler.pending]
    assert restored.next_sequence == scheduler.next_sequence
    assert restored.advance(5) == scheduler.advance(5)


def test_repositorio_lifecycle_escreve_estado_atomico(tmp_path):
    from neural_link_game.persistence.lifecycle_state_repository import LifecycleStateRepository
    repository = LifecycleStateRepository(tmp_path / "runs" / "x" / "lifecycle-state.json")
    scheduler = BirthScheduler.initial(1); scheduler.release(tick=0)
    repository.save({"scheduler": scheduler.to_dict(), "paused": True})
    loaded = repository.load()
    assert loaded["paused"] is True
    assert BirthScheduler.from_dict(loaded["scheduler"]).to_dict() == scheduler.to_dict()
    assert not list((tmp_path / "runs" / "x").glob("*.tmp"))


def test_limite_de_geracoes_conta_coortes_completas_1_2_e_3():
    for limit in (1, 2, 3):
        scheduler = BirthScheduler.initial(1); scheduler.release(tick=0); parent = "1"
        for generation in range(limit):
            scheduler.record_death("1", parent, tick=scheduler.global_tick)
            # G5: a reposição de cada coorte espera um intervalo inteiro.
            event = scheduler.advance(5)[0]
            assert event["temporal_generation"] == generation + 1
            assert scheduler.completed_generations == list(range(generation + 1))
            parent = event["member_id"]


def test_retomada_preserva_population_scheduler_e_eventos(tmp_path):
    import base64, pickle
    from neural_link_game.engine.population_runner import PopulationRunner
    from neural_link_game.evolution.breeding import PopulationBreeder
    from neural_link_game.evolution.population import PopulationFactory
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase
    from neural_link_game.persistence.lifecycle_state_repository import LifecycleStateRepository
    population = PopulationFactory().create(create_single_goal_400_phase(), population_size=2, seed=17)
    duration = ExperimentDuration(mode=DurationMode.GLOBAL_STEPS, limit=8)
    first = TemporalPopulationRunner(population, scheduler=BirthScheduler.initial(2), breeder=PopulationBreeder(), duration=duration, runner=PopulationRunner(population), seed=17)
    first.step(); state = first.to_dict(); state["population_pickle"] = base64.b64encode(pickle.dumps(population)).decode("ascii")
    repository = LifecycleStateRepository(tmp_path / "lifecycle-state.json"); repository.save(state)
    restored_state = repository.load(); restored_population = pickle.loads(base64.b64decode(restored_state.pop("population_pickle")))
    second = TemporalPopulationRunner(restored_population, scheduler=BirthScheduler.from_dict(restored_state["scheduler"]), breeder=PopulationBreeder(), duration=duration, runner=PopulationRunner(restored_population), seed=17, restored_state=restored_state)
    assert second.scheduler.to_dict() == first.scheduler.to_dict()
    assert second.to_dict()["member_lineages"] == first.to_dict()["member_lineages"]
    first.step(); second.step()
    assert second.scheduler.to_dict() == first.scheduler.to_dict()
    assert [m.member_id for m in second.population.members] == [m.member_id for m in first.population.members]


def test_core_service_resume_reidrata_tick_temporal(tmp_path):
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase
    from neural_link_game.persistence.phase_codec import encode_phase
    from neural_link_game.service.core_service import CoreService
    root = tmp_path / "project"; first = CoreService(root); phase = create_single_goal_400_phase()
    assert first.handle("phases.save", {"document": encode_phase(phase)})["ok"]
    assert first.handle("experiments.create", {"experiment_id": "resume-temporal", "phase_id": phase.phase_id, "population_size": 2, "seed": 7, "max_steps_per_episode": 20, "duration": {"mode": "global_steps", "limit": 6}})["ok"]
    frame = first.handle("experiments.live_step", {"experiment_id": "resume-temporal", "steps": 1})
    assert frame["ok"] and frame["result"]["tick"] == 1
    second = CoreService(root); resumed = second.handle("experiments.resume", {"experiment_id": "resume-temporal"})
    assert resumed["ok"], resumed
    next_frame = second.handle("experiments.live_step", {"experiment_id": "resume-temporal", "steps": 1})
    assert next_frame["ok"], next_frame
    assert next_frame["result"]["tick"] == 2


def test_morte_do_primeiro_nao_fecha_coorte_com_nascimentos_iniciais_pendentes():
    scheduler = BirthScheduler.initial(5)
    assert [event["member_id"] for event in scheduler.release(tick=0)] == ["1"]

    scheduler.record_death("1", "1", tick=0)

    assert scheduler.completed_generations == []
    for tick, expected_id in ((5, "2"), (10, "3"), (15, "4"), (20, "5")):
        released = scheduler.release(tick=tick)
        assert [event["member_id"] for event in released] == [expected_id]
        assert released[0]["temporal_generation"] == 0
        assert scheduler.completed_generations == []


def test_limite_de_geracoes_preserva_nascimento_pendente():
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)

    assert scheduler.completed_generations == [0]
    assert len(scheduler.pending) == 1
    assert scheduler.pending[0].temporal_generation == 1
    # G5: a reposição espera um intervalo inteiro de cadência (antes, caía no
    # tick da morte quando a fila estava vazia).
    assert scheduler.pending[0].scheduled_tick == 5


def _run_scheduler_to_tick(scheduler: BirthScheduler, end_tick: int) -> None:
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)
    for _ in range(end_tick):
        scheduler.advance(1)


def test_execucao_continua_e_pausada_retomada_sao_temporalmente_equivalentes():
    continuous = BirthScheduler.initial(5)
    _run_scheduler_to_tick(continuous, 25)

    paused = BirthScheduler.initial(5)
    paused.release(tick=0)
    paused.record_death("1", "1", tick=0)
    for _ in range(7):
        paused.advance(1)
    resumed = BirthScheduler.from_dict(paused.to_dict())
    for _ in range(18):
        resumed.advance(1)

    assert resumed.to_dict() == continuous.to_dict()
    assert [event["member_id"] for event in resumed.born] == [
        event["member_id"] for event in continuous.born
    ]


def test_morte_nao_e_contada_como_sucesso_no_modo_ate_conclusao():
    from neural_link_game.engine.population_runner import PopulationRunner
    from neural_link_game.evolution.breeding import PopulationBreeder
    from neural_link_game.evolution.population import PopulationFactory
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase

    population = PopulationFactory().create(
        create_single_goal_400_phase(), population_size=1, seed=23
    )
    runner = TemporalPopulationRunner(
        population,
        scheduler=BirthScheduler.initial(1),
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(
            mode=DurationMode.UNTIL_COMPLETION, limit=None, completion_target=1
        ),
        runner=PopulationRunner(population),
        seed=23,
    )
    member = population.members[0]
    member.episode.score_tracker.metrics.deaths = 1
    runner._observe_finished()

    assert runner.successful_count == 0
    assert runner.completed is False
    assert runner.scheduler.completed_generations == [0]


def test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar():
    from dataclasses import replace
    from neural_link_game.engine.population_runner import PopulationRunner
    from neural_link_game.evolution.breeding import PopulationBreeder
    from neural_link_game.evolution.population import PopulationFactory
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase

    population = PopulationFactory().create(
        create_single_goal_400_phase(), population_size=1, seed=31
    )
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)
    # A geração 0 já terminou, mas a reposição da geração 1 continua na fila.
    scheduler.pending[0] = replace(scheduler.pending[0], scheduled_tick=5)
    assert scheduler.completed_generations == [0]
    assert len(scheduler.pending) == 1

    temporal = TemporalPopulationRunner(
        population,
        scheduler=scheduler,
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(mode=DurationMode.GENERATIONS, limit=1),
        runner=PopulationRunner(population),
        seed=31,
    )

    assert temporal._should_finish() is False
    # Onda 2 (G7): o membro inicial nasceu antes da construção do runner (o
    # scheduler já o tinha liberado) — o runner sincroniza-o como vivo, e o
    # step() anda-o. Antes, o slot nunca era registado, o membro ficava
    # ``eliminated`` e o step() não fazia nada até a reposição nascer.
    stepped = temporal.step()
    assert len(stepped) == 1
    assert stepped[0]["member_id"] == population.members[0].member_id
    assert temporal.completed is False
    assert len(temporal.scheduler.pending) == 1

    temporal.run(max_ticks=10)

    assert temporal.completed is True
    assert temporal.scheduler.global_tick == 5
    assert temporal.scheduler.pending == []
    assert [event["member_id"] for event in temporal.scheduler.born] == ["1", "1.1"]


def test_nascimentos_escalonados_viram_membros_ativos_ao_avancar_o_relogio():
    """Regressão: ``step`` descartava os nascimentos devolvidos por ``scheduler.advance``,
    então só o indivíduo do tick 0 ficava ativo e a população parava."""
    from neural_link_game.engine.population_runner import PopulationRunner
    from neural_link_game.evolution.breeding import PopulationBreeder
    from neural_link_game.evolution.population import PopulationFactory
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase

    population = PopulationFactory().create(
        create_single_goal_400_phase(), population_size=4, seed=5
    )
    runner = TemporalPopulationRunner(
        population,
        scheduler=BirthScheduler.initial(4),
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(
            mode=DurationMode.GLOBAL_STEPS, limit=1000, completion_target=None
        ),
        runner=PopulationRunner(population),
        seed=5,
    )
    assert sum(not m.eliminated for m in population.members) == 1
    for _ in range(15):
        runner.step()
    born_ids = {event["member_id"] for event in runner.scheduler.born}
    assert born_ids == {"1", "2", "3", "4"}
    # Todo nascimento registrado precisa ter um membro correspondente na simulação.
    assert len(runner._lineage_by_member) == 4
    assert not runner._initial_slots
