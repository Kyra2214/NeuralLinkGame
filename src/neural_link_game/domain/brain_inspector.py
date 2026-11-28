"""Inspeção explícita da arquitetura e das ativações da rede."""

from typing import Any

from neural_link_game.domain.brain import NeuralNetwork


class NetworkInspector:
    def inspect(
        self,
        network: NeuralNetwork,
        observation: tuple[float, ...] | None = None,
    ) -> dict[str, Any]:
        trace = network.forward_with_trace(
            observation if observation is not None else tuple(0.0 for _ in range(network.input_size))
        )
        return {
            "layer_sizes": list(network.layer_sizes),
            "parameter_count": network.parameter_count,
            "layers": [
                {
                    "layer_index": index,
                    "neurons": [
                        {
                            "neuron_index": neuron_index,
                            "weights": list(network.weights[index][neuron_index]),
                            "bias": network.biases[index][neuron_index],
                            "pre_activation": trace.pre_activations[index][neuron_index],
                            "activation": trace.activations[index][neuron_index],
                        }
                        for neuron_index in range(network.layer_sizes[index + 1])
                    ],
                }
                for index in range(len(network.weights))
            ],
            "outputs": list(trace.outputs),
        }
