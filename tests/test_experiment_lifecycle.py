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
    assert scheduler.release(tick=0) == ({"member_id": "1.1", "lineage_root": "1", "parent_id": "1", "birth_sequence": 2, "birth_tick": 0, "temporal_generation": 1},)


def test_mortes_simultaneas_sao_fifo_e_nao_somem_quando_populacao_fica_vazia():
    scheduler = BirthScheduler.initial(2); scheduler.release(tick=0); scheduler.advance(5)
    scheduler.record_death("1", "1", tick=0); scheduler.record_death("2", "2", tick=0)
    assert scheduler.release(tick=0)[0]["lineage_root"] == "1"
    assert len(scheduler.pending) == 1
    assert scheduler.advance(5)[0]["lineage_root"] == "2"


def test_geracao_temporal_muda_so_depois_de_esvaziar_coorte():
    scheduler = BirthScheduler.initial(1); scheduler.release(tick=0); scheduler.record_death("1", "1", tick=0)
    assert scheduler.release(tick=0)[0]["temporal_generation"] == 1


def test_ids_de_linhagem_sao_deterministicamente_hierarquicos():
    scheduler = BirthScheduler.initial(1); scheduler.release(tick=0)
    for parent in ("1", "1.1"):
        scheduler.record_death("1", parent, tick=scheduler.global_tick); scheduler.release(tick=scheduler.global_tick)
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
            event = scheduler.release(tick=scheduler.global_tick)[0]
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
