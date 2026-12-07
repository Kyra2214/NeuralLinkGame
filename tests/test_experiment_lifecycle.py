import pytest

from neural_link_game.evolution.experiment_lifecycle import (
    BirthScheduler,
    DurationMode,
    ExperimentDuration,
)


def test_primeiro_nascimento_no_tick_zero_e_demais_a_cada_cinco():
    scheduler = BirthScheduler.initial(3)
    assert [item["member_id"] for item in scheduler.release(tick=0)] == ["1"]
    assert scheduler.advance(4) == ()
    assert [item["member_id"] for item in scheduler.advance(1)] == ["2"]
    assert [item["member_id"] for item in scheduler.advance(5)] == ["3"]


def test_morte_agenda_reposicao_e_preserva_linhagem():
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)
    assert scheduler.release(tick=0) == ({
        "member_id": "1.1",
        "lineage_root": "1",
        "parent_id": "1",
        "birth_sequence": 2,
        "birth_tick": 0,
        "temporal_generation": 1,
    },)


def test_mortes_simultaneas_sao_fifo_e_nao_somem_quando_populacao_fica_vazia():
    scheduler = BirthScheduler.initial(2)
    scheduler.release(tick=0)
    scheduler.advance(5)
    scheduler.record_death("1", "1", tick=0)
    scheduler.record_death("2", "2", tick=0)
    assert scheduler.release(tick=0)[0]["lineage_root"] == "1"
    assert len(scheduler.pending) == 1
    assert scheduler.advance(5)[0]["lineage_root"] == "2"


def test_geracao_temporal_muda_so_depois_de_esvaziar_coorte():
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    scheduler.record_death("1", "1", tick=0)
    event = scheduler.release(tick=0)[0]
    assert event["temporal_generation"] == 1


def test_ids_de_linhagem_sao_deterministicamente_hierarquicos():
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    for parent in ("1", "1.1"):
        scheduler.record_death("1", parent, tick=scheduler.global_tick)
        scheduler.release(tick=scheduler.global_tick)
    assert [item["member_id"] for item in scheduler.born] == ["1", "1.1", "1.2"]


def test_duracao_tem_tres_modos_exclusivos():
    assert ExperimentDuration(mode=DurationMode.GLOBAL_STEPS, limit=10).to_dict()["limit"] == 10
    assert ExperimentDuration(mode=DurationMode.GENERATIONS, limit=2).mode is DurationMode.GENERATIONS
    assert ExperimentDuration(
        mode=DurationMode.UNTIL_COMPLETION, limit=None, completion_target=3
    ).completion_target == 3
    with pytest.raises(ValueError):
        ExperimentDuration(mode=DurationMode.UNTIL_COMPLETION, limit=1, completion_target=3)
    with pytest.raises(ValueError):
        ExperimentDuration(mode=DurationMode.GLOBAL_STEPS, limit=1, completion_target=3)


def test_serializacao_preserva_relogio_fila_e_sequencia():
    scheduler = BirthScheduler.initial(2)
    scheduler.release(tick=0)
    scheduler.advance(5)
    scheduler.record_death("1", "1", tick=5)
    restored = BirthScheduler.from_dict(scheduler.to_dict())
    assert restored.global_tick == scheduler.global_tick
    assert [item.to_dict() for item in restored.pending] == [item.to_dict() for item in scheduler.pending]
    assert restored.next_sequence == scheduler.next_sequence
    assert restored.advance(5) == scheduler.advance(5)


def test_repositorio_lifecycle_escreve_estado_atomico(tmp_path):
    from neural_link_game.persistence.lifecycle_state_repository import LifecycleStateRepository

    repository = LifecycleStateRepository(tmp_path / "runs" / "x" / "lifecycle-state.json")
    scheduler = BirthScheduler.initial(1)
    scheduler.release(tick=0)
    state = {"scheduler": scheduler.to_dict(), "paused": True}
    repository.save(state)
    assert repository.load() == state
    assert not list((tmp_path / "runs" / "x").glob("*.tmp"))
