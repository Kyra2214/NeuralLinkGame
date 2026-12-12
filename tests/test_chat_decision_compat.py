"""Decisão por chat nas decisões (ponto 2): compatibilidade com cérebros e checkpoints salvos."""
import json

import pytest

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.evolution.brain_upgrade import expand_brain
from neural_link_game.evolution.population import PopulationFactory, enable_spatial_chat_decision
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService


def _service(tmp_path, **extra):
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    params = {
        "experiment_id": "chat", "phase_id": create_simple_route_phase().phase_id,
        "population_size": 3, "seed": 5, "max_steps_per_episode": 40, **extra,
    }
    reply = service.handle("experiments.create", params)
    assert reply["ok"], reply
    return service


def _members(service):
    return service._sessions["chat"].population.members


def test_expand_keeps_movement_identical():
    brain = NeuralNetwork(NeuralNetworkConfig(input_size=4, hidden_layers=(5,), output_size=2), seed=3)
    bigger = expand_brain(brain, 7, target_output_size=3, seed=9, allow_legacy_interface=True)
    obs = (0.1, -0.2, 0.3, 0.4)
    assert bigger.decide(obs + (0.9, -0.9, 0.5))[:2] == brain.decide(obs)
    assert (bigger.input_size, bigger.output_size) == (7, 3)
    with pytest.raises(ValueError):
        expand_brain(brain, 3, allow_legacy_interface=True)


def test_factory_sizes_with_and_without_chat():
    phase = create_simple_route_phase()
    plain = PopulationFactory().create(phase, population_size=2, seed=1)
    chat = PopulationFactory().create(phase, population_size=2, seed=1, spatial_chat_decision=True)
    assert chat.members[0].brain.input_size == plain.members[0].brain.input_size + 3
    assert chat.members[0].brain.output_size == plain.members[0].brain.output_size + 1
    assert chat.metadata["neural_interface"]["chat_decision"] is True
    assert plain.metadata["neural_interface"]["chat_decision"] is False


def test_enable_spatial_chat_decision_upgrades_legacy_member():
    """Grupo C (A1): membro legado (sem interface, largura diferente) não
    derruba a retoma — expande pelo ramo legado, com carimbo do destino."""
    phase = create_simple_route_phase()
    population = PopulationFactory().create(phase, population_size=2, seed=1)
    member = population.members[0]
    other = population.members[1]
    before_other = other.episode.decide(other.episode.observe())
    legacy = NeuralNetwork(
        NeuralNetworkConfig(input_size=4, hidden_layers=(5,), output_size=2), seed=3)
    member.episode.agent.brain = legacy
    assert enable_spatial_chat_decision(population, seed=1) is True
    upgraded = population.members[0].brain
    assert upgraded.input_size == other.brain.input_size
    assert upgraded.output_size == other.brain.output_size
    assert upgraded.interface == member.episode.observation_interface()
    # O cérebro expandido decide sobre a observação completa (47 entradas,
    # 3 saídas); `episode.decide()` devolve só a ação (2 valores).
    assert len(upgraded.decide(member.episode.observe())) == 3
    assert len(member.episode.decide(member.episode.observe())) == 2
    # O membro conforme continua pelo caminho conforme, sem alterar a decisão.
    after_other = other.episode.decide(other.episode.observe())
    assert after_other[:len(before_other)] == before_other


def test_upgrade_old_population_is_idempotent_and_preserves_movement():
    phase = create_simple_route_phase()
    population = PopulationFactory().create(phase, population_size=2, seed=1)
    member = population.members[0]
    obs = member.episode.observe()
    before = member.brain.decide(obs)
    assert enable_spatial_chat_decision(population, seed=1) is True
    assert enable_spatial_chat_decision(population, seed=1) is False
    after = member.brain.decide(member.episode.observe())
    assert after[:len(before)] == before


def test_default_is_unchanged_and_manifest_says_off(tmp_path):
    service = _service(tmp_path)
    assert not any(m.episode.spatial_chat_decision_enabled for m in _members(service))
    manifest = service._experiments.read_manifest("chat")
    assert manifest["metadata"]["chat_decision"] is False


def test_chat_decision_runs_live_and_propagates_to_next_generation(tmp_path):
    service = _service(tmp_path, chat_decision=True)
    assert all(m.episode.spatial_chat_decision_enabled for m in _members(service))
    assert service._experiments.read_manifest("chat")["metadata"]["chat_decision"] is True
    for _ in range(200):
        reply = service.handle("experiments.live_step", {"experiment_id": "chat", "steps": 20})
        assert reply["ok"], reply
        json.dumps(reply)
        if reply["result"].get("generation_finished"):
            break
    else:
        pytest.fail("a geração não terminou")
    members = _members(service)
    assert members[0].episode.generation >= 1
    assert all(m.episode.spatial_chat_decision_enabled for m in members)
    n_in = members[0].brain.input_size
    assert all(m.brain.input_size == n_in for m in members)


def test_resume_upgrades_checkpoint_saved_without_chat(tmp_path):
    service = _service(tmp_path)
    reply = service.handle("experiments.live_step", {"experiment_id": "chat", "steps": 1})
    assert reply["ok"], reply
    old_input = _members(service)[0].brain.input_size
    service.handle("experiments.live_abort", {"experiment_id": "chat"})
    service.handle("experiments.finish", {"experiment_id": "chat", "status": "cancelled"})

    resumed = service.handle("experiments.resume", {"experiment_id": "chat", "chat_decision": True})
    assert resumed["ok"], resumed
    members = _members(service)
    assert all(m.episode.spatial_chat_decision_enabled for m in members)
    assert members[0].brain.input_size == old_input + 3
    step = service.handle("experiments.live_step", {"experiment_id": "chat", "steps": 3})
    assert step["ok"], step
