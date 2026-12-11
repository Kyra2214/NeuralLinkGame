"""Cobertura de `lab/research.py`: `ResearchMatrixRunner.run`.

A maior parte dos testes troca fábrica de populações, coordenador, barramento e avaliador de
papéis por dublês (espiões) do próprio módulo, porque uma execução real cobre 10.000 passos por
indivíduo e custa segundos. Os dublês gravam o que `run` pede e devolvem estruturas mínimas, o
que permite conferir cada repasse (sementes, configuração, memória, máscara, camadas) isolado.
Dois testes executam o caminho real (população pequena, uma geração) para provar a integração
e a reprodutibilidade.

Os testes finais usam a fábrica real com coordenador sem simulação, cobrindo variantes cooperativas
(regressão do defeito corrigido no F25-Y).
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.observation import ObservationMask
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.evolution.topology import TopologyMutationConfig
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.lab import research as research_module
from neural_link_game.lab.research import (
    ResearchMatrixResult,
    ResearchMatrixRunner,
    ResearchProtocol,
    ResearchRunRecord,
    ResearchVariant,
)
from neural_link_game.memory.decision import MemoryRetentionPolicy

SENSORS = 4
PHASE = SimpleNamespace(phase_id="phase-x", revision=3)


# ---------------------------------------------------------------------------- dublês e montagem


def _brain(hidden=(16, 12), seed=0):
    config = NeuralNetworkConfig(input_size=SENSORS, hidden_layers=hidden, output_size=2)
    return NeuralNetwork(config, seed=seed)


class FakeEpisode:
    def __init__(self, sensors, hidden):
        self.agent = SimpleNamespace(
            brain=_brain(hidden),
            get_component=lambda _type: SimpleNamespace(input_size=sensors),
        )
        self.observation_mask = None
        self.attached = []

    def attach_brain(self, brain, *, brain_id, generation):
        self.attached.append((brain, brain_id, generation))
        self.agent.brain = brain


class FakeMember:
    def __init__(self, member_id, sensors, hidden, generation):
        self.member_id = member_id
        self.brain_id = member_id.replace("individual", "brain")
        self.generation = generation
        self.episode = FakeEpisode(sensors, hidden)

    @property
    def brain(self):
        return self.episode.agent.brain


class FakePopulation:
    def __init__(self, size, generation, sensors, hidden_cycle):
        self.generation = generation
        self.members = [
            FakeMember(
                f"g{generation}-individual-{index}", sensors,
                hidden_cycle[index % len(hidden_cycle)], generation,
            )
            for index in range(size)
        ]


class Lab:
    """Estado compartilhado dos dublês de uma execução."""

    def __init__(self):
        self.sensors = SENSORS
        self.hidden_cycle = [(16, 12)]
        self.factory_calls = []
        self.coordinators = []
        self.buses = []
        self.role_populations = []
        self.final = {}       # índice do coordenador -> (flags, média, melhor)
        self.generation_flags = {}  # (índice, geração) -> flags

    def new_population(self, size, generation):
        return FakePopulation(size, generation, self.sensors, self.hidden_cycle)


@pytest.fixture
def lab(monkeypatch):
    state = Lab()

    class FakeFactory:
        def create(self, phase, **kwargs):
            state.factory_calls.append((phase, kwargs))
            return state.new_population(kwargs["population_size"], 0)

    class FakeBus:
        def __init__(self, capacity, default_ttl_ticks):
            self.capacity = capacity
            self.default_ttl_ticks = default_ttl_ticks
            state.buses.append(self)

    class FakeRoleEvaluator:
        def evaluate(self, population):
            state.role_populations.append(population)
            generation = population.generation
            return SimpleNamespace(to_dict=lambda: {"role_generation": generation})

    class FakeCoordinator:
        def __init__(self, **kwargs):
            self.index = len(state.coordinators)
            self.kwargs = kwargs
            self.calls = []
            self.cycles = []
            self.evaluated = []
            self.evaluator = SimpleNamespace(evaluate=self._evaluate)
            state.coordinators.append(self)

        def run_generation(self, population, *, seed, parallel):
            self.calls.append((population, seed, parallel))
            generation = population.generation
            size = len(population.members)
            flags = state.generation_flags.get((self.index, generation), (False,) * size)
            index = self.index
            cycle = SimpleNamespace(
                evaluation=SimpleNamespace(
                    mean_score=10.0 * index + generation + 0.5,
                    best=SimpleNamespace(score=100 * index + generation),
                    ranked=[SimpleNamespace(completed=flag) for flag in flags],
                ),
                diversity=SimpleNamespace(
                    to_dict=lambda: {"generation": generation, "coordinator": index}
                ),
                execution_summary={"stop_reason": "all_finished", "generation": generation},
                next_population=state.new_population(size, generation + 1),
            )
            self.cycles.append(cycle)
            return cycle

        def _evaluate(self, population):
            self.evaluated.append(population)
            size = len(population.members)
            flags, mean, best = state.final.get(self.index, ((False,) * size, 0.0, 0))
            return SimpleNamespace(
                ranked=[SimpleNamespace(completed=flag) for flag in flags],
                mean_score=mean,
                best=SimpleNamespace(score=best),
            )

    monkeypatch.setattr(research_module, "PopulationFactory", FakeFactory)
    monkeypatch.setattr(research_module, "TeamCommunicationBus", FakeBus)
    monkeypatch.setattr(research_module, "RoleSpecializationEvaluator", FakeRoleEvaluator)
    monkeypatch.setattr(research_module, "EvolutionCoordinator", FakeCoordinator)
    return state


def _protocol(variants=None, *, seeds=(1, 2), size=3, generations=2, baseline="base", **kwargs):
    variants = variants or (ResearchVariant("base", "Base"),)
    return ResearchProtocol("proto", tuple(seeds), size, generations, tuple(variants), baseline, **kwargs)


def _run(protocol, **kwargs):
    return ResearchMatrixRunner().run(PHASE, protocol, **kwargs)


# --------------------------------------------------------------------------------- validação


def test_parallel_execution_is_rejected_before_anything_is_created(lab):
    with pytest.raises(ValueError, match="sequencial"):
        _run(_protocol(), parallel=True)

    assert lab.factory_calls == [] and lab.coordinators == [] and lab.buses == []


def test_parallel_false_is_the_default_and_is_accepted(lab):
    assert len(_run(_protocol(seeds=(1,), generations=1)).runs) == 1
    assert len(_run(_protocol(seeds=(1,), generations=1), parallel=False).runs) == 1


def test_invalid_causal_contrast_is_rejected_before_any_run(lab):
    protocol = _protocol((
        ResearchVariant("base", "Base"),
        ResearchVariant(
            "roles", "Roles", role_vocabulary=("a", "b"),
            role_assignments=("a", "b", "a"), role_assignment_randomized=True,
            cooperative_max_messages=5,
        ),
    ))

    with pytest.raises(ValueError, match="cooperative_max_messages"):
        _run(protocol)

    assert lab.factory_calls == [] and lab.coordinators == []


def test_causal_contrasts_only_for_randomized_variants(lab):
    protocol = _protocol((
        ResearchVariant("base", "Base"),
        ResearchVariant("fixed", "Fixed", role_vocabulary=("a", "b"), role_assignments=("a", "b", "a")),
        ResearchVariant(
            "roles", "Roles", role_vocabulary=("a", "b"),
            role_assignments=("a", "b", "a"), role_assignment_randomized=True,
        ),
    ))

    result = _run(protocol)

    assert result.causal_role_contrasts == (protocol.validate_role_intervention("base", "roles"),)
    assert result.causal_role_contrasts[0]["treatment_variant_id"] == "roles"


def test_no_causal_contrast_without_randomized_variants(lab):
    assert _run(_protocol()).causal_role_contrasts == ()


def test_memory_variant_without_any_factory_is_rejected(lab):
    variant = ResearchVariant("mem", "Mem", memory_replay_enabled=True)

    with pytest.raises(ValueError, match="episode_memory_factory ou collective_memory_factory"):
        _run(_protocol((variant,), baseline="mem"))

    assert lab.coordinators == []


# -------------------------------------------------------------------------------- estrutura


def test_result_carries_protocol_and_phase_metadata(lab):
    result = _run(_protocol(baseline="base"))

    assert isinstance(result, ResearchMatrixResult)
    assert (result.protocol_id, result.phase_id, result.phase_revision) == ("proto", "phase-x", 3)
    assert result.baseline_variant_id == "base"
    assert all(isinstance(item, ResearchRunRecord) for item in result.runs)
    assert isinstance(result.runs, tuple)


def test_runs_follow_variant_then_seed_order(lab):
    protocol = _protocol(
        (ResearchVariant("base", "Base"), ResearchVariant("other", "Other")), seeds=(7, 3, 5)
    )

    result = _run(protocol)

    assert [(item.variant_id, item.seed) for item in result.runs] == [
        ("base", 7), ("base", 3), ("base", 5), ("other", 7), ("other", 3), ("other", 5),
    ]
    assert len(lab.coordinators) == 6


def test_one_population_and_one_coordinator_per_run(lab):
    _run(_protocol(seeds=(1, 2, 3)))

    assert len(lab.factory_calls) == len(lab.coordinators) == 3
    assert all(call[0] is PHASE for call in lab.factory_calls)


def test_factory_receives_seed_size_config_and_cooperative_settings(lab):
    variant = ResearchVariant(
        "base", "Base", cooperative_message_payload_size=2, cooperative_max_messages=6,
        role_vocabulary=("a", "b"), role_assignments=("a", "b", "a"),
    )

    _run(_protocol((variant,), seeds=(4, 9), size=3, generations=1))

    for (_, kwargs), seed in zip(lab.factory_calls, (4, 9)):
        assert kwargs == {
            "population_size": 3,
            "seed": seed,
            "simulation_config": SimulationConfig(seed=seed),
            "cooperative_message_payload_size": 2,
            "cooperative_max_messages": 6,
            "cooperative_role_vocabulary": ("a", "b"),
            "cooperative_role_ids": ("a", "b", "a"),
        }


def test_factory_defaults_without_cooperation(lab):
    _run(_protocol(seeds=(1,), generations=1))

    kwargs = lab.factory_calls[0][1]
    assert kwargs["cooperative_message_payload_size"] == 0
    assert kwargs["cooperative_max_messages"] == 4
    assert kwargs["cooperative_role_vocabulary"] == ()
    assert kwargs["cooperative_role_ids"] == ()


# ---------------------------------------------------------------------------- barramento


def test_no_bus_without_message_payload(lab):
    _run(_protocol(seeds=(1,), generations=1))

    assert lab.buses == []
    assert lab.coordinators[0].kwargs["cooperative_bus"] is None


@pytest.mark.parametrize("size, capacity", [(2, 256), (4, 256), (5, 320), (10, 640)])
def test_bus_capacity_scales_with_population_but_has_a_floor(lab, size, capacity):
    variant = ResearchVariant("base", "Base", cooperative_message_payload_size=1)

    _run(_protocol((variant,), seeds=(1,), size=size, generations=1))

    assert [bus.capacity for bus in lab.buses] == [capacity]
    assert lab.buses[0].default_ttl_ticks == 1


def test_each_run_gets_its_own_bus_passed_to_the_coordinator(lab):
    variant = ResearchVariant("base", "Base", cooperative_message_payload_size=1)

    _run(_protocol((variant,), seeds=(1, 2), generations=1))

    assert len(lab.buses) == 2 and lab.buses[0] is not lab.buses[1]
    assert [item.kwargs["cooperative_bus"] for item in lab.coordinators] == lab.buses


# ---------------------------------------------------------------------------- coordenador


def test_coordinator_receives_variant_configuration(lab):
    mutation = TopologyMutationConfig(add_neuron_probability=0.5)
    variant = ResearchVariant(
        "base", "Base", topology_mutation=mutation, cooperative_message_payload_size=3,
        cooperative_max_messages=5, role_vocabulary=("a", "b"), role_assignments=("a", "b", "a"),
    )

    _run(_protocol((variant,), seeds=(1,), generations=1))

    kwargs = lab.coordinators[0].kwargs
    assert kwargs["topology_mutation_config"] is mutation
    assert kwargs["cooperative_message_payload_size"] == 3
    assert kwargs["cooperative_max_messages"] == 5
    assert kwargs["cooperative_role_vocabulary"] == ("a", "b")
    assert kwargs["collective_memory"] is None
    assert kwargs["episode_memory_repository"] is None


def test_memory_disabled_ignores_factories_and_retention_policy(lab):
    calls = []
    variant = ResearchVariant("base", "Base", memory_replay_maximum_state_distance=0.0)

    _run(
        _protocol((variant,), seeds=(1,), generations=1),
        episode_memory_factory=lambda *a: calls.append(a),
        collective_memory_factory=lambda *a: calls.append(a),
    )

    kwargs = lab.coordinators[0].kwargs
    assert calls == []
    assert kwargs["memory_replay_enabled"] is False
    assert kwargs["memory_retention_policy"] is None
    assert kwargs["collective_memory"] is None and kwargs["episode_memory_repository"] is None


MEMORY_VARIANT = ResearchVariant(
    "mem", "Mem", memory_replay_enabled=True, memory_replay_maximum_state_distance=0.5,
    memory_max_age_generations=3, memory_max_records_per_context=7,
    memory_minimum_confidence=0.25, memory_consolidate_exact_duplicates=True,
)


def test_memory_variant_builds_memories_per_variant_and_seed(lab):
    calls = []
    episode_memory = object()
    collective_memory = object()

    def episode_factory(variant_id, seed):
        calls.append(("episode", variant_id, seed))
        return episode_memory

    def collective_factory(variant_id, seed):
        calls.append(("collective", variant_id, seed))
        return collective_memory

    protocol = _protocol((ResearchVariant("base", "Base"), MEMORY_VARIANT), seeds=(1, 2), generations=1)

    _run(protocol, episode_memory_factory=episode_factory, collective_memory_factory=collective_factory)

    assert calls == [
        ("episode", "mem", 1), ("collective", "mem", 1),
        ("episode", "mem", 2), ("collective", "mem", 2),
    ]
    base_kwargs = [item.kwargs for item in lab.coordinators[:2]]
    mem_kwargs = [item.kwargs for item in lab.coordinators[2:]]
    assert all(item["episode_memory_repository"] is None for item in base_kwargs)
    assert all(item["episode_memory_repository"] is episode_memory for item in mem_kwargs)
    assert all(item["collective_memory"] is collective_memory for item in mem_kwargs)


def test_memory_variant_accepts_only_the_episode_factory(lab):
    episode_memory = object()

    _run(
        _protocol((MEMORY_VARIANT,), baseline="mem", seeds=(1,), generations=1),
        episode_memory_factory=lambda variant_id, seed: episode_memory,
    )

    kwargs = lab.coordinators[0].kwargs
    assert kwargs["episode_memory_repository"] is episode_memory
    assert kwargs["collective_memory"] is None


def test_memory_variant_accepts_only_the_collective_factory(lab):
    collective_memory = object()

    _run(
        _protocol((MEMORY_VARIANT,), baseline="mem", seeds=(1,), generations=1),
        collective_memory_factory=lambda variant_id, seed: collective_memory,
    )

    kwargs = lab.coordinators[0].kwargs
    assert kwargs["collective_memory"] is collective_memory
    assert kwargs["episode_memory_repository"] is None


def test_memory_variant_passes_replay_distance_and_retention_policy(lab):
    _run(
        _protocol((MEMORY_VARIANT,), baseline="mem", seeds=(1,), generations=1),
        episode_memory_factory=lambda variant_id, seed: object(),
    )

    kwargs = lab.coordinators[0].kwargs
    assert kwargs["memory_replay_enabled"] is True
    assert kwargs["memory_replay_maximum_state_distance"] == 0.5
    assert kwargs["memory_retention_policy"] == MemoryRetentionPolicy(
        max_age_generations=3, max_records_per_context=7, minimum_confidence=0.25,
        consolidate_exact_duplicates=True,
    )


# --------------------------------------------------------------------------------- gerações


def test_each_run_executes_the_requested_number_of_generations(lab):
    _run(_protocol(seeds=(1, 2), generations=3))

    assert [len(item.calls) for item in lab.coordinators] == [3, 3]


def test_generation_seed_is_run_seed_plus_generation_and_never_parallel(lab):
    _run(_protocol(seeds=(10, 50), generations=3))

    assert [[call[1] for call in item.calls] for item in lab.coordinators] == [[10, 11, 12], [50, 51, 52]]
    assert all(call[2] is False for item in lab.coordinators for call in item.calls)


def test_populations_are_chained_through_next_population(lab):
    _run(_protocol(seeds=(1,), generations=3))

    coordinator = lab.coordinators[0]
    assert coordinator.calls[0][0].generation == 0
    for previous, following in zip(coordinator.cycles, coordinator.calls[1:]):
        assert following[0] is previous.next_population
    assert [call[0].generation for call in coordinator.calls] == [0, 1, 2]


def test_generation_record_content(lab):
    lab.generation_flags[(0, 0)] = (True, False, True)
    lab.generation_flags[(0, 1)] = (False, False, False)

    result = _run(_protocol(seeds=(1,), generations=2))

    first, second = result.runs[0].generation_records
    assert first["generation"] == 0 and second["generation"] == 1
    assert first["mean_score"] == 0.5 and second["mean_score"] == 1.5
    assert first["best_score"] == 0 and second["best_score"] == 1
    assert first["success_count"] == 2 and second["success_count"] == 0
    assert first["population_size"] == second["population_size"] == 3
    assert first["diversity"] == {"generation": 0, "coordinator": 0}
    assert first["execution"] == {"stop_reason": "all_finished", "generation": 0}
    assert first["role_performance"] == {"role_generation": 0}
    assert second["role_performance"] == {"role_generation": 1}


def test_generation_record_execution_is_a_copy(lab):
    result = _run(_protocol(seeds=(1,), generations=1))

    record = result.runs[0].generation_records[0]
    assert record["execution"] == lab.coordinators[0].cycles[0].execution_summary
    assert record["execution"] is not lab.coordinators[0].cycles[0].execution_summary


def test_role_performance_is_evaluated_on_the_evaluated_population(lab):
    _run(_protocol(seeds=(1,), generations=2))

    coordinator = lab.coordinators[0]
    assert lab.role_populations == [call[0] for call in coordinator.calls]


def test_generation_record_topology_signatures_are_sorted_and_unique(lab):
    lab.hidden_cycle = [(16, 12), (8,), (16, 12)]

    result = _run(_protocol(seeds=(1,), generations=1))

    assert result.runs[0].generation_records[0]["topology_signatures"] == [(8,), (16, 12)]


def test_generation_record_observation_mask_and_memory_fields_without_mask(lab):
    record = _run(_protocol(seeds=(1,), generations=1)).runs[0].generation_records[0]

    assert record["observation_mask"] is None
    assert record["memory_replay_enabled"] is False
    assert record["memory_replay_maximum_state_distance"] == 0.0
    assert record["memory_retention_policy"] == {
        "max_age_generations": None, "max_records_per_context": 100,
        "minimum_confidence": 0.0, "validated_only": True, "successful_episodes_only": True,
        "consolidate_exact_duplicates": False, "deletes_persisted_records": False,
    }


def test_generation_record_memory_fields_for_memory_variant(lab):
    result = _run(
        _protocol((MEMORY_VARIANT,), baseline="mem", seeds=(1,), generations=1),
        episode_memory_factory=lambda variant_id, seed: object(),
    )

    record = result.runs[0].generation_records[0]
    assert record["memory_replay_enabled"] is True
    assert record["memory_replay_maximum_state_distance"] == 0.5
    assert record["memory_retention_policy"] == {
        "max_age_generations": 3, "max_records_per_context": 7, "minimum_confidence": 0.25,
        "validated_only": True, "successful_episodes_only": True,
        "consolidate_exact_duplicates": True, "deletes_persisted_records": False,
    }


# ----------------------------------------------------------------------------- resultado final


def test_final_metrics_come_from_the_last_evaluated_population(lab):
    lab.final[0] = ((True, False, False), 12.5, 40)

    result = _run(_protocol(seeds=(1,), generations=2))

    record = result.runs[0]
    coordinator = lab.coordinators[0]
    assert coordinator.evaluated == [coordinator.calls[-1][0]]
    assert coordinator.evaluated[0] is not coordinator.cycles[-1].next_population
    assert record.final_success_rate == pytest.approx(1 / 3)
    assert record.final_mean_score == 12.5
    assert record.final_best_score == 40


def test_final_signatures_are_sorted_unique_tuples_of_the_evaluated_population(lab):
    lab.hidden_cycle = [(16, 12), (8,), (16, 12)]

    record = _run(_protocol(seeds=(1,), generations=1)).runs[0]

    assert record.topology_signatures == ((8,), (16, 12))


def test_negative_result_when_nobody_completes(lab):
    record = _run(_protocol(seeds=(1,), generations=1)).runs[0]

    assert record.final_success_rate == 0.0
    assert record.negative_result is True


@pytest.mark.parametrize("flags", [(True, False, False), (True, True, True)])
def test_result_is_not_negative_when_anyone_completes(lab, flags):
    lab.final[0] = (flags, 1.0, 1)

    record = _run(_protocol(seeds=(1,), generations=1)).runs[0]

    assert record.final_success_rate > 0
    assert record.negative_result is False


def test_limitations_are_copied_from_the_variant(lab):
    variant = ResearchVariant("base", "Base", limitations=("amostra pequena", "sem validação"))

    record = _run(_protocol((variant,), seeds=(1,), generations=1)).runs[0]

    assert record.limitations == ("amostra pequena", "sem validação")


def test_runs_are_scored_independently_per_coordinator(lab):
    lab.final[0] = ((True, True, True), 5.0, 9)
    lab.final[1] = ((False, False, False), -3.0, -1)

    result = _run(_protocol(seeds=(1, 2), generations=1))

    assert [item.final_success_rate for item in result.runs] == [1.0, 0.0]
    assert [item.final_mean_score for item in result.runs] == [5.0, -3.0]
    assert [item.negative_result for item in result.runs] == [False, True]


# ----------------------------------------------------------------------------------- papéis


ROLES = ("scout", "guard")
ASSIGNMENTS = ("scout", "guard", "scout")


def test_fixed_role_assignment_is_passed_through_and_recorded(lab):
    variant = ResearchVariant("roles", "Roles", role_vocabulary=ROLES, role_assignments=ASSIGNMENTS)

    result = _run(_protocol((variant,), baseline="roles", seeds=(1, 2), generations=1))

    assert [item.role_assignment for item in result.runs] == [ASSIGNMENTS, ASSIGNMENTS]
    assert [item.role_assignment_randomized for item in result.runs] == [False, False]
    assert all(call[1]["cooperative_role_ids"] == ASSIGNMENTS for call in lab.factory_calls)


def test_no_role_assignment_recorded_without_vocabulary(lab):
    record = _run(_protocol(seeds=(1,), generations=1)).runs[0]

    assert record.role_assignment is None
    assert record.role_assignment_randomized is False


def test_randomized_role_assignment_is_a_per_seed_permutation(lab):
    protocol = _protocol((
        ResearchVariant("base", "Base"),
        ResearchVariant(
            "roles", "Roles", role_vocabulary=ROLES, role_assignments=ASSIGNMENTS,
            role_assignment_randomized=True,
        ),
    ), seeds=(1, 2, 3, 4))

    result = _run(protocol)

    roles_runs = [item for item in result.runs if item.variant_id == "roles"]
    factory_ids = [call[1]["cooperative_role_ids"] for call in lab.factory_calls[4:]]
    for record, ids in zip(roles_runs, factory_ids):
        expected = ResearchMatrixRunner._randomize_role_assignments(ASSIGNMENTS, record.seed)
        assert record.role_assignment == expected == ids
        assert sorted(record.role_assignment) == sorted(ASSIGNMENTS)
        assert record.role_assignment_randomized is True
    assert any(item.role_assignment != ASSIGNMENTS for item in roles_runs)


# ------------------------------------------------------------------------ máscara e camadas


def test_observation_mask_is_applied_to_initial_and_following_populations(lab):
    mask = ObservationMask(input_size=SENSORS)
    variant = ResearchVariant("base", "Base", observation_mask=mask)

    result = _run(_protocol((variant,), seeds=(1,), generations=2))

    coordinator = lab.coordinators[0]
    populations = [call[0] for call in coordinator.calls] + [coordinator.cycles[-1].next_population]
    for population in populations:
        assert all(member.episode.observation_mask is mask for member in population.members)
    assert result.runs[0].generation_records[0]["observation_mask"] == mask.to_dict()


def test_without_mask_populations_are_left_unmasked(lab):
    _run(_protocol(seeds=(1,), generations=2))

    coordinator = lab.coordinators[0]
    populations = [call[0] for call in coordinator.calls] + [coordinator.cycles[-1].next_population]
    assert all(member.episode.observation_mask is None for p in populations for member in p.members)


def test_observation_mask_with_wrong_sensor_count_is_rejected(lab):
    variant = ResearchVariant("base", "Base", observation_mask=ObservationMask(input_size=SENSORS + 1))

    with pytest.raises(ValueError, match="Máscara espera"):
        _run(_protocol((variant,), seeds=(1,), generations=1))

    assert lab.coordinators == []


def test_default_hidden_layers_keep_the_factory_brains(lab):
    _run(_protocol(seeds=(1,), generations=1))

    population = lab.coordinators[0].calls[0][0]
    assert all(member.episode.attached == [] for member in population.members)


def test_custom_hidden_layers_replace_the_brain_of_every_initial_member(lab):
    _run(_protocol(seeds=(5,), generations=1, hidden_layers=(6, 3)))

    population = lab.coordinators[0].calls[0][0]
    for index, member in enumerate(population.members):
        assert len(member.episode.attached) == 1
        brain, brain_id, generation = member.episode.attached[0]
        expected = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=SENSORS, hidden_layers=(6, 3), output_size=2,
                hidden_activation="tanh", output_activation="tanh",
            ),
            seed=5 + index,
        )
        assert brain.config == expected.config
        assert brain.weights == expected.weights and brain.biases == expected.biases
        assert (brain_id, generation) == (member.brain_id, member.generation)
        assert member.brain is brain


def test_custom_hidden_layers_are_reflected_in_the_first_generation_signature(lab):
    result = _run(_protocol(seeds=(1,), generations=1, hidden_layers=(6, 3)))

    assert result.runs[0].generation_records[0]["topology_signatures"] == [(6, 3)]


def test_custom_hidden_layers_do_not_touch_following_populations(lab):
    _run(_protocol(seeds=(1,), generations=2, hidden_layers=(6, 3)))

    coordinator = lab.coordinators[0]
    following = coordinator.calls[1][0]
    assert all(member.episode.attached == [] for member in following.members)


def test_custom_hidden_layers_keep_previous_activations(lab, monkeypatch):
    class Config:
        input_size = SENSORS
        output_size = 2
        hidden_layers = (16, 12)
        hidden_activation = "relu"
        output_activation = "sigmoid"

    original = lab.new_population

    def with_activations(size, generation):
        population = original(size, generation)
        for member in population.members:
            member.episode.agent.brain.config = Config
        return population

    monkeypatch.setattr(lab, "new_population", with_activations)

    _run(_protocol(seeds=(1,), generations=1, hidden_layers=(6,)))

    brain = lab.coordinators[0].calls[0][0].members[0].episode.attached[0][0]
    assert (brain.config.hidden_activation, brain.config.output_activation) == ("relu", "sigmoid")


# ------------------------------------------------------------------------------- comparações


def test_comparisons_are_built_from_protocol_and_all_records(lab, monkeypatch):
    seen = []

    def spy(protocol, records):
        seen.append((protocol, list(records)))
        return {"sentinel": {"ok": True}}

    monkeypatch.setattr(ResearchMatrixRunner, "_compare", staticmethod(spy))
    protocol = _protocol((ResearchVariant("base", "Base"), ResearchVariant("other", "Other")))

    result = _run(protocol)

    assert result.comparisons == {"sentinel": {"ok": True}}
    assert len(seen) == 1 and seen[0][0] is protocol
    assert seen[0][1] == list(result.runs) and len(seen[0][1]) == 4


def test_real_comparisons_cover_every_variant_with_paired_seeds(lab):
    lab.final[2] = ((True, True, True), 9.0, 9)
    lab.final[3] = ((True, True, True), 9.0, 9)
    protocol = _protocol((ResearchVariant("base", "Base"), ResearchVariant("other", "Other")))

    result = _run(protocol)

    assert set(result.comparisons) == {"base", "other"}
    assert result.comparisons["base"]["baseline"] is True
    assert result.comparisons["other"]["baseline"] is False
    assert result.comparisons["other"]["paired_seed_count"] == 2
    assert result.comparisons["other"]["success_rate_delta_vs_baseline"] == 1.0
    assert result.comparisons["other"]["all_runs_negative"] is False
    assert result.comparisons["base"]["all_runs_negative"] is True


def test_result_of_a_fake_run_is_serializable(lab):
    result = _run(_protocol((ResearchVariant("base", "Base"), ResearchVariant("other", "Other"))))

    document = json.loads(json.dumps(result.to_dict(), allow_nan=False))

    assert document["kind"] == "neural_link_game_research_matrix"
    assert len(document["runs"]) == 4
    assert document["runs"][0]["generation_records"][0]["generation"] == 0


# ------------------------------------------------------------------------------ caminho real


@pytest.fixture(scope="module")
def real_runs():
    phase = create_single_goal_400_phase()
    protocol = ResearchProtocol(
        "real", (1,), 2, 1, (ResearchVariant("base", "Base", limitations=("amostra mínima",)),), "base"
    )
    return phase, protocol, ResearchMatrixRunner().run(phase, protocol), ResearchMatrixRunner().run(phase, protocol)


def test_real_run_produces_a_complete_record(real_runs):
    phase, protocol, result, _ = real_runs

    assert result.protocol_id == "real"
    assert (result.phase_id, result.phase_revision) == (phase.phase_id, phase.revision)
    assert len(result.runs) == 1
    record = result.runs[0]
    assert (record.variant_id, record.seed) == ("base", 1)
    assert record.limitations == ("amostra mínima",)
    assert record.topology_signatures == ((16, 12),)
    assert 0.0 <= record.final_success_rate <= 1.0
    assert record.negative_result == (record.final_success_rate == 0.0)
    generation = record.generation_records[0]
    assert generation["generation"] == 0 and generation["population_size"] == 2
    assert generation["execution"]["stop_reason"] == "all_finished"
    assert set(result.comparisons) == {"base"}


def test_real_run_result_is_serializable_and_writable(real_runs, tmp_path):
    _, _, result, _ = real_runs

    target = result.write_json(tmp_path / "matrix.json")

    document = json.loads(target.read_text(encoding="utf-8"))
    assert document["protocol_id"] == "real"
    assert document["runs"][0]["variant_id"] == "base"
    assert document["validation_status"] == "not_validated"


def test_real_run_is_reproducible_for_the_same_seeds(real_runs):
    _, _, first, second = real_runs

    a, b = first.runs[0], second.runs[0]
    assert (a.final_success_rate, a.final_mean_score, a.final_best_score) == (
        b.final_success_rate, b.final_mean_score, b.final_best_score,
    )
    assert a.topology_signatures == b.topology_signatures
    members_a = a.generation_records[0]["execution"]["members"]
    members_b = b.generation_records[0]["execution"]["members"]
    assert members_a == members_b
    assert first.comparisons == second.comparisons


# ------------------------------- fábrica real com interface cooperativa (regressão do F25-X/F25-Y)


@pytest.fixture
def stub_coordinator(monkeypatch):
    """Coordenador sem simulação: devolve a mesma população, para exercitar a fábrica real."""
    populations = []

    class Stub:
        def __init__(self, **kwargs):
            self.evaluator = SimpleNamespace(evaluate=lambda population: self._ranked(population))

        @staticmethod
        def _ranked(population):
            return SimpleNamespace(
                ranked=[SimpleNamespace(completed=False) for _ in population.members],
                mean_score=0.0, best=SimpleNamespace(score=0),
            )

        def run_generation(self, population, *, seed, parallel):
            populations.append(population)
            return SimpleNamespace(
                evaluation=self._ranked(population), diversity=SimpleNamespace(to_dict=dict),
                execution_summary={}, next_population=population,
            )

    monkeypatch.setattr(research_module, "EvolutionCoordinator", Stub)
    monkeypatch.setattr(
        research_module, "RoleSpecializationEvaluator",
        lambda: SimpleNamespace(evaluate=lambda population: SimpleNamespace(to_dict=dict)),
    )
    return populations


@pytest.mark.parametrize("hidden_layers", [(16, 12), (6,)])
def test_cooperative_variant_creates_real_populations(stub_coordinator, hidden_layers):
    variant = ResearchVariant(
        "coop", "Coop", cooperative_message_payload_size=1, cooperative_max_messages=3,
        role_vocabulary=ROLES, role_assignments=("scout", "guard"),
    )
    protocol = ResearchProtocol(
        "proto", (1,), 2, 1, (variant,), "coop", hidden_layers=hidden_layers
    )

    result = ResearchMatrixRunner().run(create_single_goal_400_phase(), protocol)

    population = stub_coordinator[0]
    for member in population.members:
        sensors = member.episode.agent.get_component(SensorSuite).input_size
        # cooperação (3 msgs × (1 + 1 payload)) + papéis (2) + rota (12, sempre ligada)
        assert member.brain.input_size == sensors + 3 * 2 + 2 + 12
        assert member.brain.output_size == member.episode.agent.action_size + 1
        assert tuple(member.brain.config.hidden_layers) == hidden_layers
    assert result.runs[0].topology_signatures == (hidden_layers,)
    assert result.runs[0].role_assignment == ("scout", "guard")
