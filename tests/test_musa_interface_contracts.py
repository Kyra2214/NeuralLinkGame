"""Módulo 07 (G) — contratos semânticos consultados em todos os pontos.

Dimensão igual não prova equivalência: a assinatura canônica da interface
(contratos de sensores + ação + blocos extras) é a identidade semântica da
observação. Este módulo a consulta em:

1. `attach_brain`: cérebro com interface só conecta sob assinatura idêntica;
   cérebro sem interface é legado e exige `allow_legacy_interface=True`.
2. `observe()`: a observação do tick é verificada contra a interface do
   cérebro conectado — uma flag ligada depois do attach sem expansão falha
   alto em vez de reinterpretar pesos.
3. `expand_brain`: os sensores de origem precisam ser prefixo dos de destino,
   contrato por contrato, e os blocos extras de origem precisam aparecer nos
   de destino, na mesma ordem (subsequência — um bloco novo pode ser inserido
   antes de um bloco antigo, com os pesos remapeados); o resultado carrega a
   interface de destino.
4. Snapshots: já validados antes do módulo; aqui, a restauração verifica o
   cérebro carregado contra o snapshot e registra os blocos extras.
5. Transferência (replay): o registro guarda `interface_signature` e a
   política só reutiliza registros com a mesma assinatura.
"""

from copy import deepcopy

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.individual_snapshot import IndividualSnapshot
from neural_link_game.domain.interface_contract import (
    build_interface,
    interface_signature,
)
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.evolution.brain_upgrade import expand_brain
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.memory.collective_memory import CollectiveMemory


# Capability do avaliador (módulo 33): search() bruta só com ela (auditor).
AUTH = issue_evaluator_authorization()
from neural_link_game.memory.decision import MemoryReplayPolicy
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _stamped_brain(individual, input_size=None, output_size=2, seed=1):
    suite = individual.get_component(SensorSuite)
    return NeuralNetwork(
        NeuralNetworkConfig(
            input_size=input_size or suite.input_size,
            hidden_layers=(8,),
            output_size=output_size,
        ),
        seed=seed,
        interface=individual.observation_interface(),
    )


def test_attach_brain_accepts_matching_interface():
    individual = ModularIndividual.create_circle("a")
    brain = _stamped_brain(individual)
    individual.attach_brain(brain)
    assert individual.brain is brain


def test_attach_brain_refuses_same_width_different_semantics():
    individual = ModularIndividual.create_circle("a")
    interface = individual.observation_interface()
    tampered = deepcopy(interface)
    # Mesma dimensão total, semântica diferente: versão do primeiro sensor.
    tampered["sensor_contracts"][0]["version"] += 1
    brain = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=individual.get_component(SensorSuite).input_size,
            hidden_layers=(8,),
            output_size=2,
        ),
        seed=1,
        interface=tampered,
    )
    with pytest.raises(ValueError, match="incompatíveis"):
        individual.attach_brain(brain)


def test_attach_brain_refuses_unidentified_brain_unless_legacy_allowed():
    individual = ModularIndividual.create_circle("a")
    brain = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=individual.get_component(SensorSuite).input_size,
            hidden_layers=(8,),
            output_size=2,
        ),
        seed=1,
    )
    assert brain.interface is None
    with pytest.raises(ValueError, match="sem interface identificada"):
        individual.attach_brain(brain)
    individual.attach_brain(brain, allow_legacy_interface=True)
    assert individual.brain is brain


def test_brain_interface_survives_serialization():
    individual = ModularIndividual.create_circle("a")
    brain = _stamped_brain(individual)
    restored = NeuralNetwork.from_dict(brain.to_dict())
    assert restored.interface == brain.interface
    assert interface_signature(restored.interface) == interface_signature(brain.interface)


def test_legacy_brain_json_loads_without_interface():
    individual = ModularIndividual.create_circle("a")
    brain = _stamped_brain(individual)
    data = brain.to_dict()
    data.pop("interface")
    restored = NeuralNetwork.from_dict(data)
    assert restored.interface is None


def test_expand_brain_requires_prefix_and_stamps_target():
    individual = ModularIndividual.create_circle("a")
    source = individual.observation_interface()
    brain = _stamped_brain(individual)
    target = deepcopy(source)
    target["extra_inputs"] = [{"name": "individual_map", "width": 20}]
    bigger = expand_brain(
        brain, brain.input_size + 20,
        source_interface=source, target_interface=target, seed=5,
    )
    assert bigger.interface == target
    assert bigger.input_size == brain.input_size + 20


def test_expand_brain_inserts_block_before_route_and_preserves_decision():
    """Inserção no meio (2026-12-11): o bloco de rota é sempre ligado e é o
    ÚLTIMO extra — ligar o chat depois dele insere o bloco de chat ANTES
    da rota. A expansão remapeia os pesos da rota para a nova posição e a
    decisão antiga fica idêntica (entradas novas com peso zero)."""
    individual = ModularIndividual.create_circle("a")
    suite = individual.get_component(SensorSuite)
    route = ({"name": "route_planning", "width": 12},)
    chat_first = (
        {"name": "spatial_chat_decision", "width": 3},
        {"name": "route_planning", "width": 12},
    )
    source = individual.observation_interface(extra_inputs=route)
    target = individual.observation_interface(extra_inputs=chat_first)
    brain = NeuralNetwork(
        NeuralNetworkConfig(input_size=suite.input_size + 12, hidden_layers=(8,), output_size=2),
        seed=7,
        interface=source,
    )
    bigger = expand_brain(
        brain, suite.input_size + 15,
        source_interface=source, target_interface=target, seed=5,
    )
    assert bigger.interface == target
    assert bigger.input_size == brain.input_size + 3
    obs = tuple(0.1 * ((i % 7) - 3) for i in range(suite.input_size + 12))
    new_obs = obs[:suite.input_size] + (0.0, 0.0, 0.0) + obs[suite.input_size:]
    assert bigger.decide(new_obs) == brain.decide(obs)


def test_expand_brain_refuses_extra_block_missing_from_target():
    """Subsequência, não qualquer ordem: um bloco de origem que não aparece
    no destino (ou aparece com outro conteúdo) é recusado."""
    individual = ModularIndividual.create_circle("a")
    suite = individual.get_component(SensorSuite)
    source = individual.observation_interface(
        extra_inputs=({"name": "route_planning", "width": 12},)
    )
    target = individual.observation_interface(
        extra_inputs=(
            {"name": "spatial_chat_decision", "width": 3},
            {"name": "individual_map", "width": 20},
        )
    )
    brain = NeuralNetwork(
        NeuralNetworkConfig(input_size=suite.input_size + 12, hidden_layers=(8,), output_size=2),
        seed=7,
        interface=source,
    )
    with pytest.raises(ValueError, match="não aparecem"):
        expand_brain(
            brain, suite.input_size + 23,
            source_interface=source, target_interface=target, seed=5,
        )


def test_expand_brain_rejects_brain_smaller_than_declared_source_interface():
    """Grupo C, Opção B: cérebro declarado não-conforme (menor que a
    interface de origem) é recusado com ValueError com os valores — nunca
    AssertionError nu (que desaparece sob `python -O`)."""
    individual = ModularIndividual.create_circle("a")
    suite = individual.get_component(SensorSuite)
    source = individual.observation_interface(
        extra_inputs=({"name": "route_planning", "width": 12},)
    )
    target = individual.observation_interface(
        extra_inputs=(
            {"name": "spatial_chat_decision", "width": 3},
            {"name": "route_planning", "width": 12},
        )
    )
    small = NeuralNetwork(
        NeuralNetworkConfig(input_size=4, hidden_layers=(4,), output_size=2), seed=1)
    with pytest.raises(ValueError, match="não corresponde") as excinfo:
        expand_brain(
            small, suite.input_size + 15,
            source_interface=source, target_interface=target, seed=5,
        )
    message = str(excinfo.value)
    assert "(4)" in message  # brain.input_size
    assert f"= {suite.input_size + 12}" in message  # largura da origem


def test_expand_brain_stamp_only_applies_to_the_legacy_path():
    """Grupo C (A1): o carimbo da interface de destino só existe no caminho
    legado — com interfaces declaradas, ou sem a permissão legada explícita,
    é recusado."""
    individual = ModularIndividual.create_circle("a")
    source = individual.observation_interface()
    brain = _stamped_brain(individual)
    with pytest.raises(ValueError, match="caminho legado"):
        expand_brain(
            brain, brain.input_size + 1,
            source_interface=source, target_interface=source,
            stamp_interface=source,
        )
    legacy = NeuralNetwork(
        NeuralNetworkConfig(input_size=4, hidden_layers=(4,), output_size=2), seed=1)
    with pytest.raises(ValueError, match="allow_legacy_interface"):
        expand_brain(legacy, 5, stamp_interface=source)
    stamped = expand_brain(
        legacy, 5, allow_legacy_interface=True, stamp_interface=source)
    assert stamped.interface == source


def test_expand_brain_refuses_semantic_change_and_unidentified():
    individual = ModularIndividual.create_circle("a")
    source = individual.observation_interface()
    brain = _stamped_brain(individual)
    changed = deepcopy(source)
    changed["sensor_contracts"][0]["semantics"] = "outro significado"
    with pytest.raises(ValueError, match="prefixo"):
        expand_brain(brain, brain.input_size + 1,
                     source_interface=source, target_interface=changed)
    with pytest.raises(ValueError, match="origem e destino"):
        expand_brain(brain, brain.input_size + 1, source_interface=source)
    legacy = NeuralNetwork(
        NeuralNetworkConfig(input_size=4, hidden_layers=(4,), output_size=2), seed=1)
    with pytest.raises(ValueError, match="sem interfaces"):
        expand_brain(legacy, 5)
    expanded = expand_brain(legacy, 5, allow_legacy_interface=True)
    assert expanded.interface is None


def _record(*, signature, status="validated"):
    return {
        "record_id": "r1", "status": status,
        "payload": {
            "state": [0.0, 0.0], "action": [0.0, 0.0],
            "interface_signature": signature,
        },
    }


def test_replay_policy_matches_interface_signature_not_dimension():
    policy = MemoryReplayPolicy(maximum_state_distance=0.0)
    observation = (0.0, 0.0)
    neural_action = (0.0, 0.0)
    mine = "a" * 64
    other = "b" * 64
    record_mine = _record(signature=mine)
    record_other = _record(signature=other)
    record_legacy = _record(signature=None)
    assert policy.select_action(
        observation, neural_action, (record_mine,), interface_signature=mine
    ) is not None
    assert policy.select_action(
        observation, neural_action, (record_other,), interface_signature=mine
    ) is None
    # Registro legado sem carimbo não vale para chamador identificado.
    assert policy.select_action(
        observation, neural_action, (record_legacy,), interface_signature=mine
    ) is None
    # ...mas vale para chamador legado sem assinatura (comportamento antigo).
    assert policy.select_action(
        observation, neural_action, (record_legacy,), interface_signature=None
    ) is not None


def _env(root):
    population_memory = PopulationMemoryManager(root / "memory")
    collective_memory = CollectiveMemory(population_memory.heritage_path, allow_unscoped=True)
    world_knowledge = WorldKnowledgeMemory(
        population_memory.heritage_path,
        chat_database_path=population_memory.chat_path,
    )
    deposit = CollectiveExperienceDeposit(
        population_memory.root / "experience-deposit.sqlite3")
    return population_memory, collective_memory, world_knowledge, deposit


def _life(root, serial, **overrides):
    population_memory, collective_memory, world_knowledge, deposit = _env(root)
    options = dict(
        phase=create_single_goal_400_phase(),
        config=SimulationConfig(seed=7, max_steps_per_episode=400),
        serial=serial, seed=7, collective_memory=collective_memory,
        world_knowledge=world_knowledge, semantic_memory=None,
        learning_memory=None, semantic_knowledge=None,
        population_memory=population_memory, experience_deposit=deposit,
        experiment_id="musa-module-07", penalty_regime="legacy",
        individual_map_sensor=False,
    )
    options.update(overrides)
    return _make_life(**options), collective_memory


def test_report_discovery_stamps_interface_signature(tmp_path):
    runner, collective = _life(tmp_path, 0)
    signature = runner.observation_interface_signature()
    runner.report_discovery(
        "spatial-cell:1:2000", context_id="ctx-07",
        metadata={
            "state": [0.0, 0.0], "action": [1.0, 0.0],
            "consequence": {"event": "spatial-cell-entered",
                            "cell": {"x": 1, "y": 2000},
                            "previous_cell": {"x": 0, "y": 2000}, "tick": 1},
        },
    )
    records = collective.search(
        phase_id=runner.phase.phase_id, phase_revision=runner.phase.revision,
        authorization=AUTH)
    assert len(records) == 1
    assert records[0]["payload"]["interface_signature"] == signature


def test_observe_refuses_interface_drift_after_attach(tmp_path):
    runner, _ = _life(tmp_path, 0)
    assert runner.individual_map_sensor_enabled is False
    runner.observe()
    # Liga o sensor de mapa depois do attach, sem expandir o cérebro: a
    # observação mudaria de significado e o cérebro não foi expandido.
    runner.individual_map_sensor_enabled = True
    with pytest.raises(RuntimeError, match="Interface de observação mudou"):
        runner.observe()


def test_snapshot_restore_verifies_stamped_brain(tmp_path):
    individual = ModularIndividual.create_circle("agent")
    brain = _stamped_brain(individual)
    individual.attach_brain(brain)
    snapshot = IndividualSnapshot.capture(individual, brain_id="b1")

    class _Repo:
        def load(self, brain_id):
            return brain

    restored = IndividualSnapshot.from_dict(snapshot.to_dict()).instantiate(
        brain_repository=_Repo())
    assert restored.entity_id == "agent"

    other = ModularIndividual.create_circle("agent")
    other_interface = other.observation_interface()
    tampered = deepcopy(other_interface)
    tampered["sensor_contracts"][0]["version"] += 1
    foreign = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=other.get_component(SensorSuite).input_size,
            hidden_layers=(8,), output_size=2),
        seed=9, interface=tampered,
    )

    class _ForeignRepo:
        def load(self, brain_id):
            return foreign

    with pytest.raises(ValueError, match="incompatíveis com o snapshot"):
        IndividualSnapshot.from_dict(snapshot.to_dict()).instantiate(
            brain_repository=_ForeignRepo())
