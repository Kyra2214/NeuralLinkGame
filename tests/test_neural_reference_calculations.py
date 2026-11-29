"""Experimentos numéricos pequenos da Fase 11 com resultados calculados à mão
e com uma implementação de referência independente (sem reutilizar o código da rede).
Reservados à validação final; não executados durante a implementação."""
import math
import random
import unittest

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.evolution.mutation import MutationConfig, ParameterMutation


def _reference_forward(weights, biases, inputs, hidden, output):
    """Referência independente: forma matricial explícita, ativações por tabela."""
    activations = {
        "tanh": math.tanh,
        "relu": lambda x: x if x > 0.0 else 0.0,
        "sigmoid": lambda x: 1.0 / (1.0 + math.exp(-x)),
        "linear": lambda x: x,
    }
    vector = list(inputs)
    for layer_index in range(len(weights)):
        function = activations[output if layer_index == len(weights) - 1 else hidden]
        rows = weights[layer_index]
        vector = [
            function(sum(w * x for w, x in zip(rows[row], vector)) + biases[layer_index][row])
            for row in range(len(rows))
        ]
    return vector


class HandComputedNetworkTests(unittest.TestCase):
    def test_linear_two_layer_network_matches_hand_calculation(self):
        # h1 = 1*1 + 2*2 + 0.1 = 5.1; h2 = 3*1 - 1*2 - 0.2 = 0.8
        # y  = 0.5*5.1 - 0.5*0.8 + 0.3 = 2.45
        network = NeuralNetwork(
            NeuralNetworkConfig(2, (2,), 1, "linear", "linear"),
            weights=[[[1.0, 2.0], [3.0, -1.0]], [[0.5, -0.5]]],
            biases=[[0.1, -0.2], [0.3]],
        )
        self.assertAlmostEqual(network.forward((1.0, 2.0))[0], 2.45, places=12)

    def test_single_tanh_neuron(self):
        # pré-ativação = 0.5*2 - 0.25*4 + 0.1 = 0.1
        network = NeuralNetwork(
            NeuralNetworkConfig(2, (), 1, "tanh", "tanh"),
            weights=[[[0.5, -0.25]]],
            biases=[[0.1]],
        )
        trace = network.forward_with_trace((2.0, 4.0))
        self.assertAlmostEqual(trace.pre_activations[0][0], 0.1, places=12)
        self.assertAlmostEqual(trace.outputs[0], math.tanh(0.1), places=12)

    def test_relu_and_sigmoid_known_points(self):
        relu = NeuralNetwork(
            NeuralNetworkConfig(1, (), 2, "relu", "relu"),
            weights=[[[1.0], [-1.0]]],
            biases=[[0.0, 0.0]],
        )
        self.assertEqual(relu.forward((0.3,)), (0.3, 0.0))
        sigmoid = NeuralNetwork(
            NeuralNetworkConfig(1, (), 1, "sigmoid", "sigmoid"),
            weights=[[[0.0]]],
            biases=[[0.0]],
        )
        self.assertAlmostEqual(sigmoid.forward((7.0,))[0], 0.5, places=12)

    def test_sigmoid_is_stable_for_large_magnitudes(self):
        network = NeuralNetwork(
            NeuralNetworkConfig(1, (), 1, "sigmoid", "sigmoid"),
            weights=[[[1.0]]],
            biases=[[0.0]],
        )
        self.assertEqual(network.forward((1000.0,))[0], 1.0)
        self.assertEqual(network.forward((-1000.0,))[0], 0.0)


class IndependentReferenceTests(unittest.TestCase):
    def test_random_networks_match_reference_for_all_activations(self):
        for activation in ("tanh", "relu", "sigmoid", "linear"):
            for seed in range(5):
                config = NeuralNetworkConfig(6, (5, 4), 3, activation, activation)
                network = NeuralNetwork(config, seed=seed)
                rng = random.Random(1000 + seed)
                # Biases iniciais são zero; use valores não nulos para exercitar o termo.
                parameters = [value + rng.uniform(-0.3, 0.3) for value in network.flatten_parameters()]
                network.load_flat_parameters(parameters)
                inputs = [rng.uniform(-1.0, 1.0) for _ in range(6)]
                expected = _reference_forward(
                    network.weights, network.biases, inputs, activation, activation
                )
                actual = network.forward(inputs)
                for left, right in zip(actual, expected):
                    self.assertAlmostEqual(left, right, places=12)

    def test_xavier_initialization_respects_declared_limits(self):
        network = NeuralNetwork(NeuralNetworkConfig(10, (8,), 2), seed=3)
        limits = [math.sqrt(6.0 / (10 + 8)), math.sqrt(6.0 / (8 + 2))]
        for layer, limit in zip(network.weights, limits):
            for neuron in layer:
                for weight in neuron:
                    self.assertLessEqual(abs(weight), limit)
        self.assertTrue(all(bias == 0.0 for layer in network.biases for bias in layer))

    def test_flat_parameter_round_trip_preserves_outputs(self):
        network = NeuralNetwork(NeuralNetworkConfig(4, (3,), 2), seed=9)
        before = network.forward((0.1, -0.2, 0.3, -0.4))
        clone = network.clone()
        clone.load_flat_parameters(network.flatten_parameters())
        self.assertEqual(clone.forward((0.1, -0.2, 0.3, -0.4)), before)
        restored = NeuralNetwork.from_dict(network.to_dict())
        self.assertEqual(restored.forward((0.1, -0.2, 0.3, -0.4)), before)


class ParameterUpdateTests(unittest.TestCase):
    def test_mutation_is_deterministic_and_leaves_parent_untouched(self):
        parent = NeuralNetwork(NeuralNetworkConfig(4, (3,), 2), seed=5)
        original = parent.flatten_parameters()
        mutation = ParameterMutation(MutationConfig(parameter_probability=0.3, gaussian_sigma=0.2))
        first = mutation.mutate(parent, seed=11)
        second = mutation.mutate(parent, seed=11)
        self.assertEqual(first.network.flatten_parameters(), second.network.flatten_parameters())
        self.assertEqual(parent.flatten_parameters(), original)
        self.assertGreaterEqual(first.mutated_parameters, 1)

    def test_mutated_fraction_tracks_probability(self):
        parent = NeuralNetwork(NeuralNetworkConfig(26, (16, 12), 2), seed=1)
        result = ParameterMutation(
            MutationConfig(parameter_probability=0.1, gaussian_sigma=0.05)
        ).mutate(parent, seed=21)
        self.assertGreater(result.mutation_ratio, 0.04)
        self.assertLess(result.mutation_ratio, 0.18)


if __name__ == "__main__":
    unittest.main()
