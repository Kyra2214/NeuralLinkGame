"""Testes de ciclo de vida, cópia, inspeção e persistência da MLP autoral."""

import tempfile
import unittest

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.brain_inspector import NetworkInspector
from neural_link_game.persistence.brain_repository import FileBrainRepository


class NeuralNetworkLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.config = NeuralNetworkConfig(3, (4, 2), 2)
        self.network = NeuralNetwork(self.config, seed=42)

    def test_seeded_initialization_is_reproducible(self):
        first = NeuralNetwork(self.config, seed=99)
        second = NeuralNetwork(self.config, seed=99)
        self.assertEqual(first.flatten_parameters(), second.flatten_parameters())

    def test_clone_and_serialization_restore_independent_parameters(self):
        clone = self.network.clone()
        self.assertEqual(clone.flatten_parameters(), self.network.flatten_parameters())
        changed = list(clone.flatten_parameters())
        changed[0] += 0.5
        clone.load_flat_parameters(changed)
        self.assertNotEqual(clone.flatten_parameters(), self.network.flatten_parameters())
        restored = NeuralNetwork.from_dict(self.network.to_dict())
        observation = (0.1, -0.2, 0.3)
        self.assertEqual(restored.forward(observation), self.network.forward(observation))

    def test_file_repository_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = FileBrainRepository(directory)
            path = repository.save("reference-brain", self.network)
            restored = repository.load("reference-brain")
            self.assertTrue(path.is_file())
            self.assertEqual(restored.to_dict(), self.network.to_dict())

    def test_inspector_exposes_layers_weights_biases_and_activations(self):
        inspected = NetworkInspector().inspect(self.network, (0.1, 0.2, 0.3))
        self.assertEqual(inspected["layer_sizes"], [3, 4, 2, 2])
        self.assertEqual(inspected["parameter_count"], self.network.parameter_count)
        self.assertEqual(len(inspected["layers"]), 3)
        self.assertEqual(len(inspected["outputs"]), 2)
        self.assertEqual(len(inspected["layers"][0]["neurons"]), 4)


if __name__ == "__main__":
    unittest.main()
