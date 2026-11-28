"""Testes de população com topologias heterogêneas. Não executados."""
import unittest
from types import SimpleNamespace

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.evolution.evaluation import measure_population_diversity
from neural_link_game.evolution.genome_distance import genetic_distance


class HeterogeneousTopologyTests(unittest.TestCase):
    def test_distance_compares_different_hidden_layer_shapes(self):
        first = NeuralNetwork(NeuralNetworkConfig(3, (4,), 2), seed=1)
        second = NeuralNetwork(NeuralNetworkConfig(3, (5, 2), 2), seed=2)
        self.assertGreater(genetic_distance(first, second), 0)

    def test_population_diversity_accepts_heterogeneous_topologies(self):
        first = NeuralNetwork(NeuralNetworkConfig(3, (4,), 2), seed=1)
        second = NeuralNetwork(NeuralNetworkConfig(3, (5,), 2), seed=2)
        population = SimpleNamespace(members=[
            SimpleNamespace(brain=first),
            SimpleNamespace(brain=second),
        ])
        report = measure_population_diversity(population)
        self.assertEqual(report.member_count, 2)
        self.assertEqual(report.unique_genomes, 2)
        self.assertGreater(report.mean_distance, 0)


if __name__ == "__main__":
    unittest.main()
