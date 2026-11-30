"""Expansão compatível de cérebros: entradas novas ao final com peso zero, saídas novas sorteadas."""

from __future__ import annotations

import random

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig


def expand_brain(
    brain: NeuralNetwork, target_input_size: int, *,
    target_output_size: int | None = None, seed: int = 0,
) -> NeuralNetwork:
    """Amplia entradas/saídas preservando todos os parâmetros existentes.

    Entradas novas entram com peso 0: a decisão do cérebro antigo fica idêntica até a
    mutação começar a usá-las. Saídas novas recebem pesos Xavier determinísticos pela seed.
    """
    output_size = target_output_size or brain.output_size
    if brain.input_size > target_input_size or brain.output_size > output_size:
        raise ValueError("Cérebro herdado possui dimensões maiores que as exigidas pelo experimento.")
    weights = [[list(neuron) for neuron in layer] for layer in brain.weights]
    biases = [list(layer) for layer in brain.biases]
    extra_inputs = target_input_size - brain.input_size
    if extra_inputs:
        for neuron_weights in weights[0]:
            neuron_weights.extend([0.0] * extra_inputs)
    extra_outputs = output_size - brain.output_size
    if extra_outputs:
        rng = random.Random(seed)
        fan_in = len(weights[-1][0])
        limit = (6.0 / (fan_in + output_size)) ** 0.5
        for _ in range(extra_outputs):
            weights[-1].append([rng.uniform(-limit, limit) for _ in range(fan_in)])
            biases[-1].append(0.0)
    config = NeuralNetworkConfig(
        input_size=target_input_size, hidden_layers=brain.config.hidden_layers,
        output_size=output_size, hidden_activation=brain.config.hidden_activation,
        output_activation=brain.config.output_activation,
    )
    return NeuralNetwork(config, seed=seed or brain.seed, weights=weights, biases=biases)
