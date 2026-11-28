"""Testes de mutação topológica. Reservados à validação final."""
import unittest

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.evolution.topology import (
    EvolvableTopologyMutator, TopologyMutationConfig,
)


class EvolvableTopologyTests(unittest.TestCase):
    def test_add_neuron_preserves_all_output_paths(self):
        network = NeuralNetwork(NeuralNetworkConfig(3, (4,), 2), seed=3)
        mutator = EvolvableTopologyMutator(TopologyMutationConfig(
            add_neuron_probability=1, remove_neuron_probability=0,
            prune_connection_probability=0, regrow_connection_probability=0,
            maximum_neurons_per_layer=8,
        ))
        result = mutator.mutate(network, seed=5)
        self.assertTrue(result.changed)
        self.assertEqual(result.resulting_hidden_layers, (5,))
        self.assertEqual(len(result.network.forward((0.1, 0.2, 0.3))), 2)

    def test_remove_neuron_keeps_layer_nonempty(self):
        network = NeuralNetwork(NeuralNetworkConfig(3, (4,), 2), seed=3)
        mutator = EvolvableTopologyMutator(TopologyMutationConfig(
            add_neuron_probability=0, remove_neuron_probability=1,
            prune_connection_probability=0, regrow_connection_probability=0,
        ))
        result = mutator.mutate(network, seed=7)
        self.assertTrue(result.changed)
        self.assertEqual(result.resulting_hidden_layers, (3,))

    def test_topology_mutation_is_reproducible(self):
        network = NeuralNetwork(NeuralNetworkConfig(3, (4, 3), 2), seed=9)
        mutator = EvolvableTopologyMutator()
        first = mutator.mutate(network, seed=11)
        second = mutator.mutate(network, seed=11)
        self.assertEqual(first.operation, second.operation)
        self.assertEqual(first.network.to_dict(), second.network.to_dict())


if __name__ == "__main__":
    unittest.main()
