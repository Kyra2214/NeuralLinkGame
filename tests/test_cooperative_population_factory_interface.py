"""Regressão: `PopulationFactory.create` com interface cooperativa (F25-Y).

Antes da correção, qualquer payload de mensagens ou vocabulário de papéis fazia
`EpisodeRunner.attach_brain` falhar ("Cérebro espera N entradas, mas o contrato fornece 26"),
porque o cérebro era criado com as entradas cooperativas e o episódio só conhecia as dos
sensores. Agora o episódio declara `cooperative_input_size` e `cooperative_output_size`.
"""
from __future__ import annotations

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.curriculum.orchestrator import CurriculumTrainingOrchestrator as Orchestrator
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.evaluation import PopulationEvaluator
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase

ROLES = ("scout", "guard")


@pytest.fixture(scope="module")
def phase():
    return create_single_goal_400_phase()


def _create(phase, size=2, seed=1, steps=None, **kwargs):
    config = SimulationConfig(seed=seed, max_steps_per_episode=steps) if steps else None
    return PopulationFactory().create(
        phase, population_size=size, seed=seed, simulation_config=config, **kwargs
    )


def _roles(size):
    return {"cooperative_role_vocabulary": ROLES,
            "cooperative_role_ids": tuple(ROLES[index % 2] for index in range(size))}


def _sensors(member):
    return member.episode.agent.get_component(SensorSuite).input_size


def _finish(population):
    for member in population.members:
        while member.episode.status == "running":
            member.episode.step((0.1, 0.1))


# ------------------------------------------------------------------------------ criação


@pytest.mark.parametrize("payload, messages, roles", [
    (1, 4, 0), (2, 4, 0), (1, 6, 0), (3, 2, 0), (1, 4, 2), (2, 3, 2), (0, 4, 2),
])
def test_factory_builds_brains_with_cooperative_dimensions(phase, payload, messages, roles):
    kwargs = {"cooperative_message_payload_size": payload, "cooperative_max_messages": messages}
    if roles:
        kwargs.update(_roles(2))

    population = _create(phase, **kwargs)

    for member in population.members:
        sensors = _sensors(member)
        inputs = (messages * (1 + payload) if payload else 0) + roles
        # +12 do bloco de rota (sempre ligado desde 2026-12-11).
        assert member.brain.input_size == sensors + inputs + 12
        assert member.brain.output_size == member.episode.agent.action_size + payload
        assert member.episode.cooperative_input_size == inputs
        assert member.episode.cooperative_output_size == payload


def test_factory_without_cooperation_declares_no_extra_dimensions(phase):
    population = _create(phase)

    for member in population.members:
        assert member.episode.cooperative_input_size == 0
        assert member.episode.cooperative_output_size == 0
        # Sem cooperação, só o bloco de rota (12, sempre ligado).
        assert member.brain.input_size == _sensors(member) + 12


def test_episode_starts_without_cooperative_dimensions(phase):
    from neural_link_game.engine.episode import EpisodeRunner

    runner = EpisodeRunner(phase, SimulationConfig(seed=1))

    assert (runner.cooperative_input_size, runner.cooperative_output_size) == (0, 0)


def test_extra_sizes_do_not_include_cooperative_dimensions(phase):
    population = _create(phase, cooperative_message_payload_size=1)

    # Só o bloco de rota (12, sempre ligado desde 2026-12-11); as
    # dimensões cooperativas não entram em extra_*.
    assert population.members[0].episode.extra_input_size == 12
    assert population.members[0].episode.extra_output_size == 0


def test_explicit_matching_brain_config_is_accepted(phase):
    sensors = _sensors(_create(phase).members[0])
    # 8 da cooperação (4 msgs × (1 + 1 payload)) + 12 da rota (sempre ligada).
    config = NeuralNetworkConfig(input_size=sensors + 8 + 12, hidden_layers=(5,), output_size=3)

    population = _create(phase, brain_config=config, cooperative_message_payload_size=1)

    assert all(member.brain.config == config for member in population.members)


def test_explicit_mismatching_brain_config_is_still_rejected(phase):
    sensors = _sensors(_create(phase).members[0])
    config = NeuralNetworkConfig(input_size=sensors, hidden_layers=(5,), output_size=3)

    with pytest.raises(ValueError, match="Configuração neural espera"):
        _create(phase, brain_config=config, cooperative_message_payload_size=1)


def test_metadata_still_describes_the_cooperative_interface(phase):
    population = _create(phase, cooperative_message_payload_size=2, **_roles(2))

    interface = population.metadata["cooperative_interface"]
    assert interface["message_payload_size"] == 2
    assert tuple(interface["role_vocabulary"]) == ROLES


# --------------------------------------------------------------------------- attach_brain


def test_reattaching_a_brain_with_cooperative_size_works(phase):
    population = _create(phase, cooperative_message_payload_size=1)
    member = population.members[0]
    config = member.brain.config

    member.episode.attach_brain(
        NeuralNetwork(config, seed=9, interface=member.episode.observation_interface()),
        brain_id="novo", generation=2,
    )

    assert member.episode.brain_id == "novo" and member.episode.generation == 2
    assert member.brain.seed == 9


def test_reattaching_a_sensor_only_brain_is_rejected(phase):
    population = _create(phase, cooperative_message_payload_size=1)
    member = population.members[0]
    config = NeuralNetworkConfig(input_size=_sensors(member), hidden_layers=(4,), output_size=2)

    with pytest.raises(ValueError, match="Cérebro espera"):
        member.episode.attach_brain(NeuralNetwork(config, seed=1), brain_id="x", generation=0)


def test_wrong_output_size_is_rejected_with_cooperative_payload(phase):
    population = _create(phase, cooperative_message_payload_size=2)
    member = population.members[0]
    config = NeuralNetworkConfig(
        input_size=member.brain.input_size, hidden_layers=(4,), output_size=2
    )

    with pytest.raises(ValueError, match="exige 4 saídas"):
        member.episode.attach_brain(NeuralNetwork(config, seed=1), brain_id="x", generation=0)


# ------------------------------------------------------------------ reset, ninhada e fase


def test_episode_reset_preserves_cooperative_dimensions_and_brain(phase):
    population = _create(phase, cooperative_message_payload_size=1, **_roles(2))
    member = population.members[0]
    brain = member.brain
    inputs = member.episode.cooperative_input_size

    member.episode.reset()

    assert member.episode.cooperative_input_size == inputs > 0
    assert member.episode.cooperative_output_size == 1
    assert member.brain is brain


def test_breeding_keeps_the_cooperative_interface(phase):
    population = _create(phase, size=3, steps=3, cooperative_message_payload_size=1, **_roles(3))
    _finish(population)

    children = PopulationBreeder().breed(population, PopulationEvaluator().evaluate(population), seed=3)

    assert children.generation == 1
    for child, parent in zip(children.members, population.members):
        assert child.brain.input_size == parent.brain.input_size
        assert child.brain.output_size == parent.brain.output_size
        assert child.episode.cooperative_input_size == parent.episode.cooperative_input_size
        assert child.episode.cooperative_output_size == 1


def test_rebinding_the_phase_preserves_cooperative_dimensions(phase):
    population = _create(phase, size=2, cooperative_message_payload_size=1, **_roles(2))
    expected = [
        (m.episode.cooperative_input_size, m.episode.cooperative_output_size, m.brain.input_size)
        for m in population.members
    ]

    Orchestrator._rebind_population_phase(population, create_single_goal_400_phase())

    assert [
        (m.episode.cooperative_input_size, m.episode.cooperative_output_size, m.brain.input_size)
        for m in population.members
    ] == expected
