"""A política de vida individual do núcleo é respeitada pelo serviço (execução rápida e ao vivo)."""
import json

from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService


def _service(tmp_path, *, life_policy=None, steps=500, size=3):
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    params = {
        "experiment_id": "vida", "phase_id": create_simple_route_phase().phase_id,
        "population_size": size, "seed": 5, "max_steps_per_episode": steps,
    }
    if life_policy is not None:
        params["life_policy"] = life_policy
    created = service.handle("experiments.create", params)
    assert created["ok"], created
    return service


def _live(service, steps=1):
    reply = service.handle("experiments.live_step", {"experiment_id": "vida", "steps": steps})
    assert reply["ok"], reply
    json.dumps(reply)
    return reply["result"]


def _members(service):
    return service._sessions["vida"].population.members


def test_default_is_the_core_policy_not_a_second_one(tmp_path):
    service = _service(tmp_path)
    _live(service)
    assert all(m.episode.life_policy == IndividualLifePolicy() for m in _members(service))


def test_custom_limits_end_every_life_in_the_live_run(tmp_path):
    service = _service(tmp_path, life_policy={"max_steps": 7, "minimum_score": -3})
    frame = _live(service, 500)
    assert frame["generation_finished"] is True
    assert frame["tick"] <= 7
    assert any(line["kind"] == "fim" for line in frame["chat"])


def test_descendants_inherit_the_policy_in_the_next_generation(tmp_path):
    service = _service(tmp_path, life_policy={"max_steps": 6, "minimum_score": -3})
    _live(service, 500)
    following = _live(service)
    assert following["started"] is True and following["generation"] == 1
    assert all(
        m.episode.life_policy == IndividualLifePolicy(max_steps=6, minimum_score=-3)
        for m in _members(service)
    )


def test_policy_is_recorded_in_the_experiment_manifest(tmp_path):
    service = _service(tmp_path, life_policy={"max_steps": 9, "minimum_score": -4})
    metadata = service._experiments.read_manifest("vida")["metadata"]
    assert metadata["life_policy"] == {"max_steps": 9, "minimum_score": -4}


def test_invalid_policy_is_rejected_without_creating_the_experiment(tmp_path):
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    base = {"experiment_id": "vida", "phase_id": create_simple_route_phase().phase_id}
    unknown = service.handle("experiments.create", {**base, "life_policy": {"outro": 1}})
    assert unknown["ok"] is False
    invalid = service.handle("experiments.create", {**base, "life_policy": {"max_steps": 0}})
    assert invalid["ok"] is False
    assert service.handle("experiments.list", {})["result"]["experiments"] == []


def test_score_floor_ends_a_life_in_the_live_service_path(tmp_path):
    """Prova em execução (ponto 5): o piso encerra vidas pelo mesmo caminho que o app usa."""
    service = _service(tmp_path, life_policy={"minimum_score": -30})
    # Isola a integração do piso com o serviço: a exploração aleatória não deve
    # decidir se a condição terminal será atingida durante este teste.
    _live(service)  # inicia a LiveRun, que prepara a geração e seus indivíduos
    target = _members(service)[0]
    assert target.episode.status == "running"
    # O primeiro deslocamento pode render +2 pela descoberta da célula; começa
    # em -32 para terminar exatamente no piso -30 após essa recompensa legítima.
    target.episode.score_tracker.score = -32
    _live(service)  # o próximo tick deve aplicar a política já dentro da execução ao vivo
    finished = [m for m in _members(service) if m.episode.status == "failure"]
    ended = [m for m in finished if m.episode.result().reason == "score_floor"]
    assert ended, "nenhuma vida terminou pelo piso de pontuação"
    assert all(m.episode.result().score <= -30 for m in ended)
