"""Testes da geração ao vivo (rodada a rodada) pela fachada de serviço."""
import json
from math import isfinite

from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService


def _service(tmp_path, steps=40, size=3):
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    phase_id = create_simple_route_phase().phase_id
    created = service.handle("experiments.create", {
        "experiment_id": "ao-vivo", "phase_id": phase_id, "population_size": size,
        "seed": 5, "max_steps_per_episode": steps,
    })
    assert created["ok"], created
    return service


def _step(service, steps=1):
    reply = service.handle("experiments.live_step", {"experiment_id": "ao-vivo", "steps": steps})
    assert reply["ok"], reply
    json.dumps(reply)
    return reply["result"]


def test_first_call_starts_the_generation_and_returns_start_positions(tmp_path):
    frame = _step(_service(tmp_path))
    assert frame["started"] is True and frame["tick"] == 1 and frame["advanced"] == 1
    assert len(frame["members"]) == 3
    assert {m["label"] for m in frame["members"]} == {"#1", "#2", "#3"}
    # o primeiro quadro traz o ponto de partida mais o primeiro passo
    assert all(len(points) == 2 for points in frame["trails"].values())
    assert frame["status"]["live"] is True
    assert any(line["kind"] == "sistema" for line in frame["chat"])


def test_one_round_per_call_and_batch_of_rounds(tmp_path):
    service = _service(tmp_path)
    _step(service)
    second = _step(service)
    assert second["started"] is False and second["tick"] == 2
    assert all(len(points) == 1 for points in second["trails"].values())
    batch = _step(service, 5)
    assert batch["tick"] == 7 and batch["advanced"] == 5
    # A política de vida (CP-038) pode encerrar um indivíduo pelo piso de pontuação no meio
    # do lote: quem seguiu vivo avança 5 pontos; quem terminou, menos (e ao menos 1).
    lengths = [len(points) for points in batch["trails"].values()]
    assert max(lengths) == 5 and all(1 <= n <= 5 for n in lengths)


def test_generation_finishes_and_next_call_starts_the_next_one(tmp_path):
    service = _service(tmp_path, steps=12)
    frame = _step(service, 500)
    assert frame["generation_finished"] is True
    assert frame["cycle"]["population_size"] == 3
    assert frame["status"]["generation"] == 1 and frame["status"]["live"] is False
    assert any("concluída" in line["text"] for line in frame["chat"])
    following = _step(service)
    assert following["started"] is True and following["generation"] == 1


def test_descendants_receive_neural_actions_and_move_after_generation_zero(tmp_path):
    service = _service(tmp_path, steps=12)
    first = _step(service, 500)
    assert first["generation_finished"] is True

    # Acompanhar três gerações descendentes, não apenas confirmar o nascimento.
    for expected_generation in (1, 2, 3):
        frame = _step(service)
        assert frame["started"] is True and frame["generation"] == expected_generation
        diagnostics = frame["members"]
        assert len(diagnostics) == 3
        # Toda vida descendente precisa receber observação, produzir saída neural
        # finita e converter alguma decisão em deslocamento físico.
        assert all(member["neural_action"] is not None for member in diagnostics)
        assert all(member["observation_norm"] is not None for member in diagnostics)
        assert all(isfinite(member["observation_norm"]) for member in diagnostics)
        assert all(member["movement_mode"] in {"directional", "differential"} for member in diagnostics)
        assert all(member["effective_movement_speed"] > 0 for member in diagnostics)
        assert all(member["last_action"] is not None for member in diagnostics)
        assert all(member["last_action_magnitude"] is not None for member in diagnostics)
        assert all(isfinite(value) for member in diagnostics for value in member["neural_action"])
        assert all(isfinite(value) for member in diagnostics for value in member["last_action"])
        # O serviço padrão não injeta ações da memória: a decisão aplicada deve ser neural.
        assert all(member["memory_action_source"] is None for member in diagnostics)
        # Não basta um descendente mover: cada indivíduo deve converter sua decisão
        # em deslocamento físico nesta fase aberta, nas gerações 1, 2 e 3.
        assert all(
            member["last_action_magnitude"] > 1e-8
            and member["last_displacement"] is not None
            and sum(value * value for value in member["last_displacement"]) > 1e-12
            for member in diagnostics
        )
        if expected_generation < 3:
            completed = _step(service, 500)
            assert completed["generation_finished"] is True


def test_run_generation_is_refused_while_live_and_abort_restores(tmp_path):
    service = _service(tmp_path)
    _step(service, 3)
    refused = service.handle("experiments.run_generation", {"experiment_id": "ao-vivo"})
    assert refused["ok"] is False and "ao vivo" in refused["error"]["message"]
    resumed = service.handle("experiments.live_frame", {"experiment_id": "ao-vivo"})["result"]
    assert resumed["live"] is True and resumed["full"] is True and resumed["tick"] == 3
    assert all(len(points) == 4 for points in resumed["trails"].values())
    aborted = service.handle("experiments.live_abort", {"experiment_id": "ao-vivo"})
    assert aborted["ok"] and aborted["result"]["aborted"] is True
    assert service.handle("experiments.live_frame", {"experiment_id": "ao-vivo"})["result"]["live"] is False
    assert service.handle("experiments.run_generation", {"experiment_id": "ao-vivo"})["ok"]


def test_live_and_batch_generations_both_keep_working_after_a_live_one(tmp_path):
    service = _service(tmp_path, steps=10)
    _step(service, 500)
    ran = service.handle("experiments.run_generation", {"experiment_id": "ao-vivo"})
    assert ran["ok"], ran
    assert ran["result"]["generation"] == 2


def test_steps_are_validated_and_capped(tmp_path):
    service = _service(tmp_path)
    bad = service.handle("experiments.live_step", {"experiment_id": "ao-vivo", "steps": 0})
    assert bad["ok"] is False
    big = _step(service, 100_000)  # limitado por chamada; não trava
    assert big["advanced"] <= 500


def test_chat_only_carries_relevant_lines(tmp_path):
    service = _service(tmp_path, steps=60)
    seen = []
    for _ in range(200):
        frame = _step(service, 5)
        seen.extend(frame["chat"])
        if frame["generation_finished"]:
            break
    kinds = {line["kind"] for line in seen}
    assert kinds <= {"sistema", "descoberta", "alerta", "chegada", "fim", "morte"}
    assert len({line["seq"] for line in seen}) == len(seen)
