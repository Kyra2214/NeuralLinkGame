"""Testes de `_make_life` (examples/run_a_to_b_population.py): montagem de uma vida."""
from __future__ import annotations

import json
import random
from dataclasses import replace

import pytest

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import (
    CollectiveSemanticSensor, GoalVectorSensor, LearnedSkillSensor, ProximitySensor,
    RaySensor, SemanticMemorySensor, SensorSuite,
)
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.spatial_grid import world_to_cell
from neural_link_game.examples import run_a_to_b_population as mod
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

PHASE = create_single_goal_400_phase()
MAP_ID = f"{PHASE.phase_id}:revision:{PHASE.revision}:grid:10"
MEMORY_SENSORS = (SemanticMemorySensor, LearnedSkillSensor, CollectiveSemanticSensor)


class Env:
    def __init__(self, root):
        self.root = root
        self.collective = CollectiveMemory(root / "collective.sqlite3", allow_unscoped=True)
        self.world = WorldKnowledgeMemory(root / "heritage.sqlite3", chat_database_path=root / "chat.sqlite3")
        self.semantic = SemanticMemory(root / "ind.sqlite3")
        self.learning = LearningMemoryRepository(root / "ind.sqlite3")
        self.knowledge = SemanticKnowledgeMemory(root / "ind.sqlite3", table_name="interpreted_semantic_evidence")
        self.config = SimulationConfig(seed=7, max_steps_per_episode=400)

    def plus_x(self, serial=0, manager=None, **overrides):
        manager = manager or PopulationMemoryManager(self.root / "memory")
        self.manager = manager
        options = dict(
            phase=PHASE, config=self.config, serial=serial, seed=7,
            collective_memory=self.collective, world_knowledge=self.world,
            semantic_memory=None, learning_memory=None, semantic_knowledge=None,
            population_memory=manager,
        )
        options.update(overrides)
        return mod._make_life(**options)


def meta(life):
    return life.recorder._metadata


def sensors(life):
    return life.agent.get_component(SensorSuite).sensors


def weights(life):
    return [[list(n) for n in layer] for layer in life.agent.brain.weights]


# ------------------------------------------------------------------ identidade
def test_ids_use_the_zero_padded_serial(tmp_path):
    life = Env(tmp_path).plus_x(serial=42)
    assert life.agent_id == "a-to-b-individual-000042"
    assert life.brain_id == "a-to-b-brain-000042"
    assert meta(life)["life_serial"] == 42 and meta(life)["brain_id"] == "a-to-b-brain-000042"


def test_shared_memory_hooks_and_policies(tmp_path):
    env = Env(tmp_path)
    life = env.plus_x()
    assert life.discovery_classifier == env.collective.classify_and_record
    assert life.discovery_validation_checker == env.collective.is_validated
    assert life.memory_decision_policy is None and life.episodic_replay_policy is None
    assert life.collective_receive_mode == "continuous"
    assert life.spatial_map_id == MAP_ID
    assert (life.life_policy.max_steps, life.life_policy.minimum_score) == (400, -30)


def test_configuration_flags_are_forwarded(tmp_path):
    env = Env(tmp_path)
    off = env.plus_x(individual_map_sensor=False, contextual_planning=False, penalty_regime="contextual")
    assert off.individual_map_sensor_enabled is False and off.contextual_planning_enabled is False
    assert off.penalty_regime == "contextual"
    assert meta(off)["individual_map_sensor"] is False
    assert meta(off)["contextual_planning_enabled"] is False
    assert meta(off)["penalty_regime"] == "contextual"
    on = env.plus_x(serial=4)
    assert on.individual_map_sensor_enabled is True and on.contextual_planning_enabled is True
    assert on.penalty_regime == "contextual" and meta(on)["penalty_regime"] == "contextual"


def test_experiment_id_overrides_the_default(tmp_path):
    env = Env(tmp_path)
    assert meta(env.plus_x(experiment_id="custom-run"))["experiment"] == "custom-run"
    assert meta(env.plus_x(experiment_id="custom-run"))["experiment"] == "custom-run"


def test_birth_metadata_is_recorded(tmp_path):
    life = Env(tmp_path).plus_x(generation=5, birth_reason="replacement", parent_score=77, alpha_parent_id="pai")
    m = meta(life)
    assert (m["generation"], life.generation) == (5, 5)
    assert m["birth_reason"] == "replacement" and m["parent_score_at_birth"] == 77
    assert m["alpha_parent_id"] == "pai" and m["lineage_inheritance"] == "mutated_brain"
    assert m["memory_scope"] == "consolidated_learning_only"
    assert m["semantic_memory_features"] == ["context_confidence", "mean_context_reward", "context_positive_rate"]
    assert m["collective_semantic_features"] == [
        "knowledge_presence", "success_rate", "failure_rate", "evidence_confidence"]


def test_default_birth_metadata(tmp_path):
    m = meta(Env(tmp_path).plus_x())
    assert m["birth_reason"] == "initial_population" and m["parent_score_at_birth"] is None
    assert m["alpha_parent_id"] is None and m["lineage_inheritance"] == "new_random_lineage"
    assert m["generation"] == 0 and m["mutation_strength"] == 0.0
    assert m["topology_mutation"] is None and m["mutated_parameters"] == 0


# ------------------------------------------------------------------------------ sensores
def test_goal_is_hidden_from_observations_and_memory_sensors_come_last(tmp_path):
    life = Env(tmp_path).plus_x()
    found = sensors(life)
    assert not any(isinstance(s, GoalVectorSensor) for s in found)
    assert [type(s) for s in found[-3:]] == list(MEMORY_SENSORS)
    raw = EpisodeRunner(PHASE, individual_id="raw").agent.get_component(SensorSuite).sensors
    assert not any(isinstance(s, GoalVectorSensor) for s in raw)
    assert len(found) == len(raw) + 3


def test_ray_sensors_ignore_goal_entities(tmp_path):
    life = Env(tmp_path).plus_x()
    rays = [s for s in sensors(life) if isinstance(s, RaySensor)]
    assert rays and all("goal" in s.ignored_entity_types for s in rays)


def test_semantic_base_size_counts_only_the_base_sensors(tmp_path):
    life = Env(tmp_path).plus_x()
    found = sensors(life)
    base = [s for s in found if not isinstance(s, MEMORY_SENSORS)]
    assert life.semantic_memory_base_size == sum(s.descriptor.output_size for s in base)


class _GoalProximityRunner(EpisodeRunner):
    """Adiciona sensores de proximidade que citam o destino, para exercitar a filtragem."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        suite = self.agent.get_component(SensorSuite)
        suite.sensors = suite.sensors + (
            ProximitySensor(("goal",)), ProximitySensor(("goal", "key")),
        )


def test_proximity_sensors_drop_goal_targets(tmp_path, monkeypatch):
    monkeypatch.setattr(mod, "EpisodeRunner", _GoalProximityRunner)
    life = Env(tmp_path).plus_x()
    targets = [s.target_types for s in sensors(life) if isinstance(s, ProximitySensor)]
    assert ("goal",) not in targets and ("goal", "key") not in targets
    assert ("key",) in targets
    assert all("goal" not in t for t in targets)
    assert [type(s) for s in sensors(life)[-3:]] == list(MEMORY_SENSORS)


# --------------------------------------------------------------------------------- cérebro
def test_new_brain_shape_matches_sensor_and_action_sizes(tmp_path):
    life = Env(tmp_path).plus_x()
    suite = life.agent.get_component(SensorSuite)
    config = life.agent.brain.config
    assert config.hidden_layers == (16, 12)
    assert config.input_size == suite.input_size + life.extra_input_size
    assert config.output_size == life.agent.action_size + life.extra_output_size
    assert life.genetic_metadata == {
        "topology_mutation": None, "mutated_parameters": 0, "hidden_layers": [16, 12],
    }


def test_new_brain_is_deterministic_by_seed_and_serial(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    a, b = Env(tmp_path / "a"), Env(tmp_path / "b")
    assert weights(a.plus_x(serial=1)) == weights(b.plus_x(serial=1))
    assert weights(a.plus_x(serial=1)) != weights(a.plus_x(serial=2))
    assert weights(a.plus_x(serial=1, seed=8)) != weights(a.plus_x(serial=1, seed=7))


def _parent(env, serial=0):
    return env.plus_x(serial=serial).agent.brain


def _serial_with_topology(seed, want):
    for serial in range(1, 500):
        draw = random.Random(seed + serial + 1_000_003).random() < 0.10
        if draw is want:
            return serial
    raise AssertionError("nenhum serial encontrado")


def test_inherited_brain_is_mutated_and_the_parent_is_untouched(tmp_path):
    env = Env(tmp_path)
    parent = _parent(env)
    before = [[list(n) for n in layer] for layer in parent.weights]
    serial = _serial_with_topology(7, False)
    child = env.plus_x(serial=serial, inherited_brain=parent, alpha_parent_id="pai", mutation_strength=0.3)
    assert [[list(n) for n in layer] for layer in parent.weights] == before
    assert weights(child) != before
    m = meta(child)
    assert m["lineage_inheritance"] == "mutated_brain" and m["mutation_strength"] == 0.3
    assert m["mutated_parameters"] >= 1 and m["topology_mutation"] is None
    assert child.agent.brain.config.hidden_layers == (16, 12)
    assert child.genetic_metadata["mutated_parameters"] == m["mutated_parameters"]


def test_inherited_brain_is_deterministic(tmp_path):
    env = Env(tmp_path)
    parent = _parent(env)
    serial = _serial_with_topology(7, False)
    a = env.plus_x(serial=serial, inherited_brain=parent)
    b = env.plus_x(serial=serial, inherited_brain=parent)
    assert weights(a) == weights(b)
    assert meta(a)["mutation_strength"] == 0.15


def test_topology_mutation_branch_follows_the_seeded_draw(tmp_path):
    env = Env(tmp_path)
    parent = _parent(env)
    serial = _serial_with_topology(7, True)
    child = env.plus_x(serial=serial, inherited_brain=parent)
    m = meta(child)
    assert m["topology_mutation"] is not None
    assert child.genetic_metadata["topology_mutation"] == m["topology_mutation"]
    assert child.genetic_metadata["hidden_layers"] == list(child.agent.brain.config.hidden_layers)
    assert m["mutated_parameters"] >= 1


def test_small_inherited_brain_is_expanded_to_the_current_sizes(tmp_path):
    env = Env(tmp_path)
    reference = _parent(env)
    small = NeuralNetwork(NeuralNetworkConfig(input_size=5, hidden_layers=(16, 12), output_size=1), seed=3)
    serial = _serial_with_topology(7, False)
    child = env.plus_x(serial=serial, inherited_brain=small)
    config = child.agent.brain.config
    assert config.input_size == reference.config.input_size
    assert config.output_size == reference.config.output_size


def test_legacy_expansion_places_old_weights_first_and_stamps_destination_interface(tmp_path):
    """Grupo C (A1): expansão legada — os 5 pesos antigos nas 5 primeiras
    entradas, resto zero, ANTES da mutação; interface de destino carimbada."""
    env = Env(tmp_path)
    reference = _parent(env)
    target = reference.interface
    assert target is not None
    small = NeuralNetwork(NeuralNetworkConfig(input_size=5, hidden_layers=(16, 12), output_size=1), seed=3)
    before = [[list(n) for n in layer] for layer in small.weights]
    first = mod._expand_brain_inputs(
        small, reference.config.input_size,
        target_output_size=reference.config.output_size, seed=11,
        allow_legacy_interface=True, stamp_interface=target,
    )
    second = mod._expand_brain_inputs(
        small, reference.config.input_size,
        target_output_size=reference.config.output_size, seed=11,
        allow_legacy_interface=True, stamp_interface=target,
    )
    assert first.config.input_size == reference.config.input_size == 83
    assert first.config.output_size == reference.config.output_size == 5
    # Determinismo: duas expansões com a mesma seed são idênticas.
    assert first.weights == second.weights and first.biases == second.biases
    # Colocação exata: pesos antigos nas 5 primeiras posições da primeira
    # camada, resto zero; camadas seguintes intactas (só a última ganha as
    # 4 saídas novas, com bias zero).
    for neuron_new, neuron_old in zip(first.weights[0], before[0]):
        assert neuron_new[:5] == neuron_old
        assert neuron_new[5:] == [0.0] * (83 - 5)
    assert first.weights[1] == before[1]
    assert first.weights[2][:1] == before[2]
    assert first.biases[0] == small.biases[0] and first.biases[1] == small.biases[1]
    assert first.biases[2][:1] == small.biases[2] and first.biases[2][1:] == [0.0] * 4
    # A1: a interface de destino fica carimbada no cérebro expandido.
    assert first.interface == target
    # O cérebro original não é tocado.
    assert small.weights == before and small.interface is None


def test_make_life_with_legacy_brain_attaches_stamped_brain_and_marks_provenance(tmp_path):
    """Grupo C (A1): _make_life com cérebro sem interface devolve vida
    anexada válida, com a interface de destino carimbada e o marcador
    `legacy_expansion` nos metadados do nascimento."""
    env = Env(tmp_path)
    reference = _parent(env)
    small = NeuralNetwork(NeuralNetworkConfig(input_size=5, hidden_layers=(16, 12), output_size=1), seed=3)
    serial = _serial_with_topology(7, False)
    child = env.plus_x(serial=serial, inherited_brain=small)
    config = child.agent.brain.config
    assert config.input_size == reference.config.input_size == 83
    assert config.output_size == reference.config.output_size == 5
    assert child.agent.brain.interface == child.observation_interface()
    assert meta(child)["legacy_expansion"] is True
    # Nascimento normal (sem herança legada) não carrega o marcador.
    assert meta(env.plus_x(serial=serial + 1))["legacy_expansion"] is False


def test_legacy_expansion_round_trips_through_behavior_archive(tmp_path, monkeypatch):
    """Grupo C (A1): cérebro nascido por expansão legada vai ao arquivo,
    é sorteado como pai e renasce por _make_life — o ciclo não morre e, com
    a interface carimbada, o neto preserva exatamente os pesos do filho
    (remapeamento identidade). A mutação é fixada no teste para isolar a
    expansão; a asserção de forma do teste original não é enfraquecida."""
    from neural_link_game.evolution.behavior_archive import BehaviorArchive
    from neural_link_game.evolution.mutation import MutationResult

    class _IdentityParameterMutation:
        def __init__(self, config=None):
            pass

        def mutate(self, network, seed):
            return MutationResult(
                network=network, mutated_parameters=0,
                total_parameters=len(list(network.flatten_parameters())), seed=seed,
            )

    monkeypatch.setattr(mod, "ParameterMutation", _IdentityParameterMutation)
    env = Env(tmp_path)
    small = NeuralNetwork(NeuralNetworkConfig(input_size=5, hidden_layers=(16, 12), output_size=1), seed=3)
    serials = [
        serial for serial in range(1, 500)
        if random.Random(7 + serial + 1_000_003).random() >= 0.10
    ][:2]
    child = env.plus_x(serial=serials[0], inherited_brain=small)
    assert meta(child)["legacy_expansion"] is True
    child_brain = child.agent.brain
    archive = BehaviorArchive(tmp_path / "behavior-archive.json")
    assert archive.record(
        brain=child_brain, individual_id=child.agent_id,
        position_x=0.0, position_y=200.0, score=5, discoveries=1,
        generation=0, curiosity_score=1.0,
    )
    sampled, _info = archive.sample_parent(seed=7)
    assert sampled.interface is not None  # A1: o arquivo guarda o cérebro identificado
    grandchild = env.plus_x(serial=serials[1], inherited_brain=sampled, generation=1)
    assert meta(grandchild)["legacy_expansion"] is False
    assert grandchild.agent.brain.weights == child_brain.weights
    assert grandchild.agent.brain.biases == child_brain.biases
    assert grandchild.agent.brain.interface == child_brain.interface


def test_mutation_strength_has_a_floor_for_the_noise(tmp_path, monkeypatch):
    seen = []
    real = mod.MutationConfig

    def spy(**kwargs):
        seen.append(kwargs["gaussian_sigma"])
        return real(**kwargs)

    monkeypatch.setattr(mod, "MutationConfig", spy)
    env = Env(tmp_path)
    parent = _parent(env)
    serial = _serial_with_topology(7, False)
    env.plus_x(serial=serial, inherited_brain=parent, mutation_strength=0.0)
    env.plus_x(serial=serial, inherited_brain=parent, mutation_strength=0.4)
    assert seen == [0.01, 0.4]


# ---------------------------------------------------------------------------- mapa próprio
def test_spawn_cell_is_known_without_any_reward(tmp_path):
    life = Env(tmp_path).plus_x()
    cell = world_to_cell(life.spawn_position.x, life.spawn_position.y)
    assert life.individual_map.knows(cell)
    assert life.score_tracker.score == 0


# ------------------------------------------------------------------------------------ 2+X
def test_2plusx_life_enables_every_cooperative_feature(tmp_path):
    env = Env(tmp_path)
    life = env.plus_x()
    assert life.spatial_chat_decision_enabled and life.collective_publish_enabled
    assert life.collective_publish_decision_enabled and life.collective_evidence_overlay
    assert life.spatial_chat_enriched_enabled is True and meta(life)["enriched_chat_decision"] is True
    assert life.individual_memory is not None and life.population_memory is env.manager
    assert meta(life)["experiment"] == "a-to-b-2plusx"
    assert life.collective_baseline is None and life.collective_excluded_senders == ()


def test_2plusx_enriched_chat_can_be_disabled(tmp_path):
    life = Env(tmp_path).plus_x(enriched_chat_decision=False)
    assert life.spatial_chat_enriched_enabled is False and life.spatial_chat_decision_enabled is True


def test_2plusx_replaces_memories_with_the_individual_database(tmp_path):
    env = Env(tmp_path)
    life = env.plus_x()
    path = life.individual_memory.database_path
    assert life.semantic_memory is not None and life.learning_memory is not None
    assert life.semantic_memory.database_path == path
    assert life.learning_memory.database_path == path
    assert life.semantic_knowledge_memory.database_path == path


def test_2plusx_message_cursor_starts_at_the_latest_message(tmp_path):
    env = Env(tmp_path)
    env.plus_x(serial=0)
    last = 0
    for tick in (1, 2, 3):
        last = env.world.publish_message(
            map_id=MAP_ID, sender_id="outro", generation=0, episode_id="e1", tick=tick,
            message_type="aviso", payload={"tick": tick},
        )
    assert last > 0
    newborn = env.plus_x(serial=1, manager=env.manager)
    assert newborn._collective_message_cursor == last == env.world.latest_message_id(map_id=MAP_ID)


def test_2plusx_with_deposit_sets_baseline_and_excluded_senders(tmp_path):
    env = Env(tmp_path)
    manager = PopulationMemoryManager(tmp_path / "memory")
    deposit = CollectiveExperienceDeposit(manager.root / "experience-deposit.sqlite3")
    life = env.plus_x(manager=manager, experience_deposit=deposit, lineage_sender_ids=("pai", "avo"))
    assert life.collective_excluded_senders == ("pai", "avo")
    assert life.collective_baseline["lazy_contexts"] and life.collective_baseline["contexts"] == ()
    assert "as_of" in life.collective_baseline


def test_2plusx_inherits_records_from_the_parent_memory(tmp_path):
    env = Env(tmp_path)
    parent = env.plus_x(serial=0, generation=0)
    context = tuple(
        v for s in sensors(parent) if not isinstance(s, MEMORY_SENSORS)
        for v in s.read(parent.world, parent.agent_id)
    )
    parent.semantic_memory.record_outcome(
        observation=context, reward=4.0, individual_id=parent.agent_id,
        generation=0, episode_id=parent.episode_id, tick=10,
    )
    env.manager.consolidate_and_release(
        individual_id=parent.agent_id, generation=0, episode_id=parent.episode_id,
    )
    child = env.plus_x(
        serial=1, manager=env.manager, parent_memory_id=parent.agent_id,
        parent_memory_generation=0, parent_memory_episode_id=parent.episode_id, generation=1,
    )
    assert len(child.inherited_knowledge) >= 1
    assert meta(child)["inherited_knowledge_records"] == len(child.inherited_knowledge)


# ------------------------------------------------- reforços (mutantes sobreviventes)
def _draw(seed, serial):
    return random.Random(seed + serial + 1_000_003).random()


def _serial_with_draw(seed, low, high):
    for serial in range(1, 2000):
        if low <= _draw(seed, serial) < high:
            return serial
    raise AssertionError("nenhum serial encontrado")


def test_proximity_sensor_with_only_goal_is_dropped_not_emptied(tmp_path, monkeypatch):
    raw = [s for s in EpisodeRunner(PHASE, individual_id="raw").agent.get_component(SensorSuite).sensors
           if isinstance(s, ProximitySensor)]
    monkeypatch.setattr(mod, "EpisodeRunner", _GoalProximityRunner)
    life = Env(tmp_path).plus_x()
    found = [s for s in sensors(life) if isinstance(s, ProximitySensor)]
    assert all(s.target_types for s in found)
    # ("goal",) some; ("goal", "key") vira ("key",): um sensor a mais que o original.
    assert len(found) == len(raw) + 1


def test_topology_threshold_is_ten_percent(tmp_path):
    env = Env(tmp_path)
    parent = _parent(env)
    mid = _serial_with_draw(7, 0.10, 0.5)
    low = _serial_with_draw(7, 0.0, 0.10)
    assert meta(env.plus_x(serial=mid, inherited_brain=parent))["topology_mutation"] is None
    assert meta(env.plus_x(serial=low, inherited_brain=parent))["topology_mutation"] is not None


def test_mutation_configuration_and_seeds_are_passed_through(tmp_path, monkeypatch):
    calls = {"config": [], "mutate": [], "expand": [], "topology_input": []}
    real_config, real_param, real_expand = mod.MutationConfig, mod.ParameterMutation, mod._expand_brain_inputs
    real_topology = mod.EvolvableTopologyMutator

    def config(**kw):
        calls["config"].append(kw)
        return real_config(**kw)

    class Param:
        def __init__(self, cfg):
            self.inner = real_param(cfg)

        def mutate(self, network, seed):
            result = self.inner.mutate(network, seed=seed)
            calls["mutate"].append((network, seed, result))
            return result

    class Topology:
        def __init__(self, cfg):
            self.inner = real_topology(cfg)

        def mutate(self, network, seed):
            calls["topology_input"].append((network, seed))
            return self.inner.mutate(network, seed=seed)

    def expand(brain, size, **kw):
        calls["expand"].append((size, kw))
        return real_expand(brain, size, **kw)

    monkeypatch.setattr(mod, "MutationConfig", config)
    monkeypatch.setattr(mod, "ParameterMutation", Param)
    monkeypatch.setattr(mod, "EvolvableTopologyMutator", Topology)
    monkeypatch.setattr(mod, "_expand_brain_inputs", expand)
    env = Env(tmp_path)
    parent = _parent(env)
    serial = _serial_with_draw(7, 0.0, 0.10)
    child = env.plus_x(serial=serial, inherited_brain=parent)

    assert calls["config"][0]["parameter_probability"] == 0.08
    assert calls["config"][0]["ensure_at_least_one"] is True
    size, kw = calls["expand"][0]
    assert size == parent.config.input_size
    assert kw["target_output_size"] == parent.config.output_size
    assert kw["seed"] == 7 + serial
    # Módulo 07: a expansão recebe as interfaces de origem e destino. O pai
    # do teste é legado (sem interface), então a origem é identificada pela
    # interface do episódio — igual à de destino aqui.
    assert kw["source_interface"] == kw["target_interface"] == child.observation_interface()
    assert calls["mutate"][0][1] == 7 + serial
    (network, topology_seed), = calls["topology_input"]
    assert network is calls["mutate"][0][2].network
    assert topology_seed == 7 + serial + 1_000_004
    assert child.agent.brain is not None


def test_2plusx_birth_archives_the_running_chat_into_the_deposit(tmp_path):
    env = Env(tmp_path)
    manager = PopulationMemoryManager(tmp_path / "memory")
    deposit = CollectiveExperienceDeposit(manager.root / "experience-deposit.sqlite3")
    last = 0
    for tick in (1, 2):
        last = env.world.publish_message(
            map_id=MAP_ID, sender_id="outro", generation=0, episode_id="e1", tick=tick,
            message_type="aviso", payload={"tick": tick},
        )
    assert deposit.last_archived_id(MAP_ID) == 0
    life = env.plus_x(manager=manager, experience_deposit=deposit)
    assert deposit.last_archived_id(MAP_ID) == last
    # O cursor do recém-nascido também fica depois do que já foi dito.
    assert life._collective_message_cursor == last


def test_2plusx_semantic_memory_receives_the_inherited_records(tmp_path):
    env = Env(tmp_path)
    parent = env.plus_x(serial=0, generation=0)
    context = tuple(
        v for s in sensors(parent) if not isinstance(s, MEMORY_SENSORS)
        for v in s.read(parent.world, parent.agent_id)
    )
    parent.semantic_memory.record_outcome(
        observation=context, reward=4.0, individual_id=parent.agent_id,
        generation=0, episode_id=parent.episode_id, tick=10,
    )
    env.manager.consolidate_and_release(
        individual_id=parent.agent_id, generation=0, episode_id=parent.episode_id,
    )
    child = env.plus_x(
        serial=1, manager=env.manager, parent_memory_id=parent.agent_id,
        parent_memory_generation=0, parent_memory_episode_id=parent.episode_id, generation=1,
    )
    assert child.semantic_memory._inherited_contexts
    orphan = env.plus_x(serial=2, manager=env.manager)
    assert orphan.inherited_knowledge == () and not orphan.semantic_memory._inherited_contexts

def test_2plusx_declining_publication_keeps_real_private_evidence(tmp_path):
    env = Env(tmp_path)
    life = env.plus_x()

    local_record = {
        "knowledge_key": "experience-note:private-publication",
        "kind": "experience-note",
        "payload": {"lesson": "found a safe passage"},
        "outcome": "positive",
        "evidence": {"origin": "own-observation"},
    }
    life._queue_collective_publication(
        "experience-note",
        {"lesson": "found a safe passage"},
        local_record=local_record,
        deferred=False,
    )
    life._resolve_collective_publication_choice(-0.7)

    knowledge = life.individual_memory.query_local_knowledge(kind="experience-note")
    evidence = life.individual_memory.query_local_evidence(kind="experience-note")
    assert len(knowledge) == 1
    assert knowledge[0]["knowledge_key"] == local_record["knowledge_key"]
    assert knowledge[0]["payload"] == local_record["payload"]
    assert len(evidence) == 1
    assert evidence[0]["individual_id"] == life.agent_id
    assert evidence[0]["episode_id"] == life.episode_id
    assert evidence[0]["evidence"] == local_record["evidence"]
    assert life.collective_publication_report()["withheld"] == 1
    assert life.recent_collective_messages(limit=10) == ()

def test_2plusx_inheritance_is_transitive_across_three_generations(tmp_path):
    env = Env(tmp_path)

    grandparent = env.plus_x(serial=0, generation=0)
    grandparent.semantic_memory.record_outcome(
        observation=(0.1, 0.2, 0.3), reward=4.0,
        individual_id=grandparent.agent_id, generation=0,
        episode_id=grandparent.episode_id, tick=1,
    )
    env.manager.consolidate_and_release(
        individual_id=grandparent.agent_id, generation=0,
        episode_id=grandparent.episode_id,
    )

    parent = env.plus_x(
        serial=1, manager=env.manager, parent_memory_id=grandparent.agent_id,
        parent_memory_generation=0, parent_memory_episode_id=grandparent.episode_id,
        generation=1,
    )
    assert len(parent.semantic_memory._inherited_contexts) == 1
    parent.semantic_memory.record_outcome(
        observation=(0.7, 0.8, 0.9), reward=2.0,
        individual_id=parent.agent_id, generation=1,
        episode_id=parent.episode_id, tick=1,
    )
    env.manager.consolidate_and_release(
        individual_id=parent.agent_id, generation=1,
        episode_id=parent.episode_id,
    )

    child = env.plus_x(
        serial=2, manager=env.manager, parent_memory_id=parent.agent_id,
        parent_memory_generation=1, parent_memory_episode_id=parent.episode_id,
        generation=2,
    )
    semantic_records = [
        record for record in child.inherited_knowledge
        if record.kind == "semantic-context"
    ]
    assert len(semantic_records) == 2
    assert len(child.semantic_memory._inherited_contexts) == 2

def test_2plusx_live_snapshot_remains_inheritable_after_ancestor_consolidates(tmp_path):
    env = Env(tmp_path)
    grandparent = env.plus_x(serial=0, generation=0)
    grandparent.semantic_memory.record_outcome(
        observation=(0.15, 0.25, 0.35), reward=4.0,
        individual_id=grandparent.agent_id, generation=0,
        episode_id=grandparent.episode_id, tick=1,
    )

    # O pai nasce enquanto o avô ainda está vivo: recebe um snapshot transitório.
    parent = env.plus_x(
        serial=1, manager=env.manager, parent_memory_id=grandparent.agent_id,
        parent_memory_generation=0, parent_memory_episode_id=grandparent.episode_id,
        generation=1,
    )
    assert len(parent.semantic_memory._inherited_contexts) == 1

    # O avô publica a evidência canônica depois do nascimento do pai.
    env.manager.consolidate_and_release(
        individual_id=grandparent.agent_id, generation=0,
        episode_id=grandparent.episode_id,
    )

    # O pai continua vivo e tem um filho antes de consolidar a própria vida.
    child = env.plus_x(
        serial=2, manager=env.manager, parent_memory_id=parent.agent_id,
        parent_memory_generation=1, parent_memory_episode_id=parent.episode_id,
        generation=2,
    )
    assert len(child.semantic_memory._inherited_contexts) == 1

def test_2plusx_parent_local_evidence_published_by_sibling_is_still_inherited(tmp_path):
    env = Env(tmp_path)
    parent = env.plus_x(serial=0, generation=0)
    parent.semantic_memory.record_outcome(
        observation=(0.2, 0.4, 0.6), reward=3.0,
        individual_id=parent.agent_id, generation=0,
        episode_id=parent.episode_id, tick=1,
    )

    # O primeiro filho herda o fato local do pai e o publica ao consolidar.
    first_child = env.plus_x(
        serial=1, manager=env.manager, parent_memory_id=parent.agent_id,
        parent_memory_generation=0, parent_memory_episode_id=parent.episode_id,
        generation=1,
    )
    assert len(first_child.semantic_memory._inherited_contexts) == 1
    env.manager.consolidate_and_release(
        individual_id=first_child.agent_id, generation=1,
        episode_id=first_child.episode_id,
    )

    # O pai segue ativo; a evidência local já existe na herança canônica.
    second_child = env.plus_x(
        serial=2, manager=env.manager, parent_memory_id=parent.agent_id,
        parent_memory_generation=0, parent_memory_episode_id=parent.episode_id,
        generation=1,
    )
    assert len(second_child.semantic_memory._inherited_contexts) == 1

def test_partial_published_semantic_relation_snapshot_merges_only_unpublished_evidence(tmp_path):
    manager = PopulationMemoryManager(tmp_path / "memory")
    key = "semantic-relation:door:opens:room"
    payload = {
        "message_type": "interaction-result", "subject": "door",
        "relation": "opens", "object": "room",
        "evidence_count": 2, "success_count": 2, "failure_count": 0,
        "partial_count": 0, "confidence_sum": 1.4,
    }
    first = {
        "evidence_hash": "collective-message-1", "knowledge_key": key,
        "individual_id": "grandparent", "generation": 0,
        "episode_id": "grandparent-episode", "tick": 1, "outcome": "success",
        "evidence_json": '{"outcome":"success","confidence":0.7}', "recorded_at": 10.0,
    }
    second = {
        "evidence_hash": "collective-message-2", "knowledge_key": key,
        "individual_id": "grandparent", "generation": 0,
        "episode_id": "grandparent-episode", "tick": 2, "outcome": "success",
        "evidence_json": '{"outcome":"success","confidence":0.7}', "recorded_at": 11.0,
    }

    sibling = manager.acquire("sibling")
    sibling.add_inherited_snapshot(
        record_id="live-sibling", knowledge_key=key, kind="semantic-relation",
        payload={**payload, "evidence_count": 1, "success_count": 1, "confidence_sum": 0.7},
        original_source_id="grandparent", evidence=[first],
    )
    manager.consolidate_and_release(
        individual_id="sibling", generation=1, episode_id="sibling-episode",
    )

    parent = manager.acquire("parent")
    parent.add_inherited_snapshot(
        record_id="live-parent", knowledge_key=key, kind="semantic-relation",
        payload=payload, original_source_id="grandparent", evidence=[first, second],
    )
    child = manager.acquire("child")
    (inherited,) = manager.load_inheritance(
        parent_id="parent", child_id="child", child_memory=child,
    )

    assert inherited.payload["evidence_count"] == 2
    assert inherited.payload["success_count"] == 2
    assert inherited.payload["confidence_sum"] == pytest.approx(1.4)
    (snapshot,) = child.inherited_snapshot_records()
    assert [item["evidence_hash"] for item in snapshot["evidence"]] == ["collective-message-2"]

def test_partial_published_snapshots_rebuild_all_supported_aggregate_kinds(tmp_path):
    cases = [
        {
            "kind": "semantic-context", "key": "semantic-context:partial",
            "first": {"reward": 1.0}, "second": {"reward": 2.0},
            "first_payload": {"evidence_count": 1, "reward_sum": 1.0, "positive_count": 1, "negative_count": 0, "last_seen": 10.0},
            "total_payload": {"evidence_count": 2, "reward_sum": 3.0, "positive_count": 2, "negative_count": 0, "last_seen": 11.0},
            "expected": {"evidence_count": 2, "reward_sum": 3.0, "positive_count": 2, "negative_count": 0, "last_seen": 11.0},
        },
        {
            "kind": "learned-skill", "key": "learned-skill:route-planning",
            "first": {"evidence_count": 1, "success_count": 1, "failure_count": 0, "reward_sum": 1.0, "contributors_json": json.dumps(["grandparent"]), "last_seen": 10.0},
            "second": {"evidence_count": 2, "success_count": 2, "failure_count": 0, "reward_sum": 2.0, "contributors_json": json.dumps(["parent"]), "last_seen": 11.0},
            "first_payload": {"evidence_count": 1, "success_count": 1, "failure_count": 0, "reward_sum": 1.0, "contributors_json": json.dumps(["grandparent"]), "status": "candidate", "last_seen": 10.0},
            "total_payload": {"evidence_count": 3, "success_count": 3, "failure_count": 0, "reward_sum": 3.0, "contributors_json": json.dumps(["grandparent", "parent"]), "status": "validated", "last_seen": 11.0},
            "expected": {"evidence_count": 3, "success_count": 3, "failure_count": 0, "reward_sum": 3.0, "contributors_json": json.dumps(["grandparent", "parent"]), "status": "validated", "last_seen": 11.0},
        },
        {
            "kind": "transition-evidence", "key": "transition-evidence:door-open",
            "first": {"reward": 1.0, "consequences": ["opened"]},
            "second": {"reward": 2.0, "consequences": ["opened", "hit"]},
            "first_payload": {"count": 1, "reward_sum": 1.0, "consequences": {"opened": 1}},
            "total_payload": {"count": 2, "reward_sum": 3.0, "consequences": {"opened": 2, "hit": 1}},
            "expected": {"count": 2, "reward_sum": 3.0, "consequences": {"opened": 2, "hit": 1}},
        },
    ]

    for index, case in enumerate(cases):
        manager = PopulationMemoryManager(tmp_path / f"aggregate-{index}")
        evidence = []
        for number, data in enumerate((case["first"], case["second"]), start=1):
            evidence.append({
                "evidence_hash": f"{case['kind']}-evidence-{number}",
                "knowledge_key": case["key"],
                "individual_id": "grandparent" if number == 1 else "parent",
                "generation": 0 if number == 1 else 1,
                "episode_id": "source-episode", "tick": number,
                "outcome": "success",
                "evidence_json": json.dumps(data, sort_keys=True),
                "recorded_at": 9.0 + number,
            })

        sibling = manager.acquire("sibling")
        sibling.add_inherited_snapshot(
            record_id="live-sibling", knowledge_key=case["key"],
            kind=case["kind"], payload=case["first_payload"],
            original_source_id="grandparent", evidence=[evidence[0]],
        )
        manager.consolidate_and_release(
            individual_id="sibling", generation=1, episode_id="sibling-episode",
        )

        parent = manager.acquire("parent")
        parent.add_inherited_snapshot(
            record_id="live-parent", knowledge_key=case["key"],
            kind=case["kind"], payload=case["total_payload"],
            original_source_id="grandparent", evidence=evidence,
        )
        child = manager.acquire("child")
        (inherited,) = manager.load_inheritance(
            parent_id="parent", child_id="child", child_memory=child,
        )
        for field, expected in case["expected"].items():
            actual = inherited.payload[field]
            if isinstance(expected, float):
                assert actual == pytest.approx(expected)
            elif field == "contributors_json":
                assert json.loads(actual) == json.loads(expected)
            else:
                assert actual == expected
        (snapshot,) = child.inherited_snapshot_records()
        assert [item["evidence_hash"] for item in snapshot["evidence"]] == [
            evidence[1]["evidence_hash"]
        ]
