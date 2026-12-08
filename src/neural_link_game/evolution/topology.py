"""Mutação experimental de topologia para MLPs densas.

A mutação preserva parâmetros não afetados e valida que toda saída continue
alcançável por ao menos um caminho de conexões não nulas.
"""
from dataclasses import dataclass
from math import isfinite, sqrt
import random

from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig


@dataclass(frozen=True, slots=True)
class TopologyMutationConfig:
    add_neuron_probability: float = 0.08
    remove_neuron_probability: float = 0.04
    prune_connection_probability: float = 0.04
    regrow_connection_probability: float = 0.04
    maximum_neurons_per_layer: int = 64

    def validate(self) -> None:
        for name in (
            "add_neuron_probability", "remove_neuron_probability",
            "prune_connection_probability", "regrow_connection_probability",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} deve estar entre 0 e 1.")
        if (
            isinstance(self.maximum_neurons_per_layer, bool)
            or not isinstance(self.maximum_neurons_per_layer, int)
            or self.maximum_neurons_per_layer < 1
        ):
            raise ValueError("maximum_neurons_per_layer deve ser inteiro positivo.")


@dataclass(frozen=True, slots=True)
class TopologyMutationResult:
    network: NeuralNetwork
    operation: str | None
    changed: bool
    previous_hidden_layers: tuple[int, ...]
    resulting_hidden_layers: tuple[int, ...]
    reason: str | None = None


class EvolvableTopologyMutator:
    """Adiciona/remove neurônios e poda/reativa conexões de uma MLP."""

    def __init__(self, config: TopologyMutationConfig | None = None) -> None:
        self.config = config or TopologyMutationConfig()
        self.config.validate()

    def mutate(self, network: NeuralNetwork, *, seed: int) -> TopologyMutationResult:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        rng = random.Random(seed)
        previous = network.config.hidden_layers
        operations = [
            ("add_neuron", self.config.add_neuron_probability),
            ("remove_neuron", self.config.remove_neuron_probability),
            ("prune_connection", self.config.prune_connection_probability),
            ("regrow_connection", self.config.regrow_connection_probability),
        ]
        available = [(name, weight) for name, weight in operations if weight > 0]
        if not available:
            return TopologyMutationResult(network.clone(), None, False, previous, previous, "mutação topológica desativada")
        first = rng.choices(
            [name for name, _ in available],
            weights=[weight for _, weight in available],
            k=1,
        )[0]
        ordered = [first] + [name for name, _ in available if name != first]
        reasons = []
        for operation in ordered:
            candidate = self._apply(network, operation, rng)
            if candidate is not None:
                return TopologyMutationResult(
                    candidate, operation, True, previous,
                    candidate.config.hidden_layers,
                )
            reasons.append(f"{operation}: indisponível ou violaria conectividade")
        return TopologyMutationResult(
            network.clone(), None, False, previous, previous, "; ".join(reasons)
        )

    def _apply(self, network: NeuralNetwork, operation: str, rng: random.Random) -> NeuralNetwork | None:
        weights = [[list(row) for row in layer] for layer in network.weights]
        biases = [list(layer) for layer in network.biases]
        hidden = list(network.config.hidden_layers)

        if operation == "add_neuron":
            if not hidden:
                if self.config.maximum_neurons_per_layer < 1:
                    return None
                fan_in, fan_out = network.config.input_size, network.config.output_size
                incoming_limit = sqrt(6.0 / (fan_in + 1))
                outgoing_limit = sqrt(6.0 / (1 + fan_out))
                new_weights = [
                    [[rng.uniform(-incoming_limit, incoming_limit) for _ in range(fan_in)]],
                    [[rng.uniform(-outgoing_limit, outgoing_limit)] for _ in range(fan_out)],
                ]
                new_biases = [[0.0], list(biases[0])]
                hidden = [1]
                return self._build(network, hidden, new_weights, new_biases)
            candidates = [index for index, size in enumerate(hidden) if size < self.config.maximum_neurons_per_layer]
            if not candidates:
                return None
            index = rng.choice(candidates)
            old_size = hidden[index]
            fan_in = len(weights[index][0])
            fan_out = len(weights[index + 1])
            incoming_limit = sqrt(6.0 / (fan_in + old_size + 1))
            outgoing_limit = sqrt(6.0 / (old_size + 1 + fan_out))
            weights[index].append([rng.uniform(-incoming_limit, incoming_limit) for _ in range(fan_in)])
            biases[index].append(0.0)
            for row in weights[index + 1]:
                row.append(rng.uniform(-outgoing_limit, outgoing_limit))
            hidden[index] += 1
            return self._build(network, hidden, weights, biases)

        if operation == "remove_neuron":
            candidates = [index for index, size in enumerate(hidden) if size > 1]
            if not candidates:
                return None
            index = rng.choice(candidates)
            neuron = rng.randrange(hidden[index])
            del weights[index][neuron]
            del biases[index][neuron]
            for row in weights[index + 1]:
                del row[neuron]
            hidden[index] -= 1
            if not self._all_outputs_reachable(weights, network.config.input_size):
                return None
            return self._build(network, hidden, weights, biases)

        if operation == "prune_connection":
            candidates = [
                (layer_index, row_index, column_index)
                for layer_index, layer in enumerate(weights)
                for row_index, row in enumerate(layer)
                for column_index, value in enumerate(row)
                if value != 0.0
            ]
            rng.shuffle(candidates)
            for layer_index, row_index, column_index in candidates:
                trial = [[list(row) for row in layer] for layer in weights]
                trial[layer_index][row_index][column_index] = 0.0
                if self._all_outputs_reachable(trial, network.config.input_size):
                    return self._build(network, hidden, trial, biases)
            return None

        if operation == "regrow_connection":
            candidates = [
                (layer_index, row_index, column_index)
                for layer_index, layer in enumerate(weights)
                for row_index, row in enumerate(layer)
                for column_index, value in enumerate(row)
                if value == 0.0
            ]
            if not candidates:
                return None
            layer_index, row_index, column_index = rng.choice(candidates)
            fan_in = len(weights[layer_index][row_index])
            fan_out = len(weights[layer_index])
            limit = sqrt(6.0 / (fan_in + fan_out))
            weights[layer_index][row_index][column_index] = rng.uniform(-limit, limit)
            return self._build(network, hidden, weights, biases)
        raise ValueError(f"Operação topológica desconhecida: {operation}")

    @staticmethod
    def _all_outputs_reachable(weights, input_size: int) -> bool:
        reachable = set(range(input_size))
        for layer in weights:
            next_reachable = {
                row_index
                for row_index, row in enumerate(layer)
                if any(value != 0.0 and source_index in reachable
                       for source_index, value in enumerate(row))
            }
            reachable = next_reachable
        return len(reachable) == (len(weights[-1]) if weights else 0)

    @staticmethod
    def _build(network, hidden, weights, biases) -> NeuralNetwork:
        config = NeuralNetworkConfig(
            input_size=network.config.input_size,
            hidden_layers=tuple(hidden),
            output_size=network.config.output_size,
            hidden_activation=network.config.hidden_activation,
            output_activation=network.config.output_activation,
        )
        return NeuralNetwork(
            config, seed=network.seed, weights=weights, biases=biases,
            interface=getattr(network, "interface", None),
        )
