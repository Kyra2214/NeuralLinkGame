"""Cobertura dos ramos de mutação topológica e preservação de conectividade."""

import pytest

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.evolution.topology import (
    EvolvableTopologyMutator,
    TopologyMutationConfig,
)


def _mutator(**probabilities):
    values = {
        "add_neuron_probability": 0,
        "remove_neuron_probability": 0,
        "prune_connection_probability": 0,
        "regrow_connection_probability": 0,
    }
    values.update(probabilities)
    return EvolvableTopologyMutator(TopologyMutationConfig(**values))


@pytest.mark.parametrize("field,value", [
    ("add_neuron_probability", True),
    ("remove_neuron_probability", -0.1),
    ("prune_connection_probability", 1.1),
    ("regrow_connection_probability", float("nan")),
])
def test_topology_config_rejects_invalid_probabilities(field, value):
    with pytest.raises(ValueError, match=field):
        _mutator(**{field: value})


@pytest.mark.parametrize("maximum", [True, 0, -1, 1.5])
def test_topology_config_rejects_invalid_neuron_limit(maximum):
    with pytest.raises(ValueError, match="maximum_neurons_per_layer"):
        EvolvableTopologyMutator(TopologyMutationConfig(maximum_neurons_per_layer=maximum))


@pytest.mark.parametrize("seed", [True, 1.5, "1", None])
def test_topology_mutation_rejects_non_integer_seed(seed):
    network = NeuralNetwork(NeuralNetworkConfig(3, (2,), 2), seed=1)
    with pytest.raises(ValueError, match="seed deve ser inteiro"):
        _mutator().mutate(network, seed=seed)


def test_all_disabled_operations_return_an_unchanged_clone():
    network = NeuralNetwork(NeuralNetworkConfig(3, (2,), 2), seed=1)

    result = _mutator().mutate(network, seed=2)

    assert result.changed is False
    assert result.operation is None
    assert result.network is not network
    assert result.network.to_dict() == network.to_dict()
    assert result.reason == "mutação topológica desativada"


def test_add_neuron_can_create_the_first_hidden_layer():
    network = NeuralNetwork(NeuralNetworkConfig(3, (), 2), seed=3)
    mutator = _mutator(add_neuron_probability=1)

    result = mutator.mutate(network, seed=5)

    assert result.changed is True
    assert result.operation == "add_neuron"
    assert result.previous_hidden_layers == ()
    assert result.resulting_hidden_layers == (1,)
    assert len(result.network.forward((0.1, 0.2, 0.3))) == 2


def test_add_neuron_respects_the_per_layer_limit_without_mutating_source():
    network = NeuralNetwork(NeuralNetworkConfig(3, (2,), 2), seed=3)
    mutator = EvolvableTopologyMutator(TopologyMutationConfig(
        add_neuron_probability=1,
        remove_neuron_probability=0,
        prune_connection_probability=0,
        regrow_connection_probability=0,
        maximum_neurons_per_layer=2,
    ))

    result = mutator.mutate(network, seed=5)

    assert result.changed is False
    assert result.operation is None
    assert result.resulting_hidden_layers == (2,)
    assert result.network.to_dict() == network.to_dict()


def test_remove_neuron_does_not_empty_a_hidden_layer():
    network = NeuralNetwork(NeuralNetworkConfig(3, (1,), 2), seed=3)

    result = _mutator(remove_neuron_probability=1).mutate(network, seed=7)

    assert result.changed is False
    assert result.operation is None
    assert result.resulting_hidden_layers == (1,)


def test_prune_connection_keeps_every_output_reachable():
    network = NeuralNetwork(NeuralNetworkConfig(4, (4, 4), 3), seed=9)

    result = _mutator(prune_connection_probability=1).mutate(network, seed=11)

    assert result.changed is True
    assert result.operation == "prune_connection"
    assert EvolvableTopologyMutator._all_outputs_reachable(
        result.network.weights, result.network.config.input_size
    )


def test_regrow_connection_fills_an_existing_zero_weight():
    network = NeuralNetwork(
        NeuralNetworkConfig(3, (2,), 2),
        seed=13,
        weights=[
            [[0.0, 0.2, 0.3], [0.4, 0.5, 0.6]],
            [[0.7, 0.8], [0.9, 1.0]],
        ],
        biases=[[0.0, 0.0], [0.0, 0.0]],
    )

    result = _mutator(regrow_connection_probability=1).mutate(network, seed=17)

    assert result.changed is True
    assert result.operation == "regrow_connection"
    assert any(
        value != 0.0
        for layer in result.network.weights
        for row in layer
        for value in row
    )
    assert result.network.to_dict() != network.to_dict()


def test_unknown_topology_operation_is_rejected():
    network = NeuralNetwork(NeuralNetworkConfig(3, (2,), 2), seed=1)
    with pytest.raises(ValueError, match="Operação topológica desconhecida"):
        _mutator()._apply(network, "unknown", __import__("random").Random(1))
