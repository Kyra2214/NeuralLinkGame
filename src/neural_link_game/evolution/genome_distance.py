"""Métrica heurística de distância genética para topologias heterogêneas."""
from math import sqrt
from neural_link_game.domain.brain import NeuralNetwork


def topology_signature(network: NeuralNetwork) -> tuple[int, ...]:
    return (
        network.config.input_size,
        *network.config.hidden_layers,
        network.config.output_size,
    )


def genetic_distance(first: NeuralNetwork, second: NeuralNetwork) -> float:
    """Compara parâmetros por ordem serializada e penaliza diferenças de arquitetura.

    É uma métrica de pesquisa, não uma distância funcional entre redes.
    """
    left = tuple(first.flatten_parameters())
    right = tuple(second.flatten_parameters())
    length = max(len(left), len(right))
    squared = 0.0
    for index in range(length):
        a = left[index] if index < len(left) else 0.0
        b = right[index] if index < len(right) else 0.0
        squared += (a - b) ** 2
    a_layers, b_layers = topology_signature(first), topology_signature(second)
    layer_count = max(len(a_layers), len(b_layers))
    for index in range(layer_count):
        a = a_layers[index] if index < len(a_layers) else 0
        b = b_layers[index] if index < len(b_layers) else 0
        squared += (a - b) ** 2
    return sqrt(squared)
