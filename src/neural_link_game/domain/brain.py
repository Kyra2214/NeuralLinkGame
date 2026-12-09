"""Rede neural feedforward autoral, implementada apenas com Python padrão."""

from copy import deepcopy
from dataclasses import dataclass
from math import exp, isfinite, sqrt, tanh
import random
from typing import Any

from neural_link_game.contracts import BrainPort


_ACTIVATIONS = {"tanh", "relu", "sigmoid", "linear"}


@dataclass(frozen=True, slots=True)
class NeuralNetworkConfig:
    input_size: int
    hidden_layers: tuple[int, ...] = (16, 12)
    output_size: int = 2
    hidden_activation: str = "tanh"
    output_activation: str = "tanh"

    def validate(self) -> None:
        if (
            isinstance(self.input_size, bool)
            or not isinstance(self.input_size, int)
            or isinstance(self.output_size, bool)
            or not isinstance(self.output_size, int)
            or self.input_size < 1
            or self.output_size < 1
        ):
            raise ValueError("A rede precisa de entradas e saídas inteiras positivas.")
        if any(isinstance(size, bool) or not isinstance(size, int) for size in self.hidden_layers):
            raise ValueError("Tamanhos de camadas ocultas devem ser inteiros.")
        if any(size < 1 for size in self.hidden_layers):
            raise ValueError("Camadas ocultas precisam ter ao menos um neurônio.")
        if self.hidden_activation not in _ACTIVATIONS or self.output_activation not in _ACTIVATIONS:
            raise ValueError("Função de ativação não suportada.")


@dataclass(frozen=True, slots=True)
class NetworkTrace:
    inputs: tuple[float, ...]
    pre_activations: tuple[tuple[float, ...], ...]
    activations: tuple[tuple[float, ...], ...]
    outputs: tuple[float, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "inputs": list(self.inputs),
            "pre_activations": [list(layer) for layer in self.pre_activations],
            "activations": [list(layer) for layer in self.activations],
            "outputs": list(self.outputs),
        }


class NeuralNetwork(BrainPort):
    SCHEMA_VERSION = 1

    def __init__(
        self,
        config: NeuralNetworkConfig,
        *,
        seed: int = 0,
        weights: list[list[list[float]]] | None = None,
        biases: list[list[float]] | None = None,
        interface: dict[str, Any] | None = None,
    ) -> None:
        """``interface`` é a interface observável para a qual os pesos foram
        construídos (contratos de sensores + ação + blocos extras, no formato
        de ``interface_contract.build_interface``). Cérebros sem interface são
        legados não identificados: só podem ser conectados com
        ``allow_legacy_interface=True`` explícito no ponto de conexão."""
        config.validate()
        if interface is not None:
            if not isinstance(interface, dict):
                raise ValueError("interface do cérebro deve ser um objeto.")
            if not isinstance(interface.get("sensor_contracts"), list) or not isinstance(
                interface.get("action_contract"), dict
            ):
                raise ValueError(
                    "interface do cérebro precisa de sensor_contracts e action_contract."
                )
        self.config = config
        self.seed = seed
        self.interface = deepcopy(interface) if interface is not None else None
        self._random = random.Random(seed)
        layer_sizes = (config.input_size, *config.hidden_layers, config.output_size)
        if (weights is None) != (biases is None):
            raise ValueError("Pesos e biases devem ser fornecidos juntos.")
        if weights is None:
            self.weights, self.biases = self._initialize(layer_sizes)
        else:
            self.weights = self._copy_weights(weights)
            self.biases = self._copy_biases(biases)
            self._validate_parameters(layer_sizes)

    @property
    def input_size(self) -> int:
        return self.config.input_size

    @property
    def output_size(self) -> int:
        return self.config.output_size

    @property
    def layer_sizes(self) -> tuple[int, ...]:
        return (self.config.input_size, *self.config.hidden_layers, self.config.output_size)

    @property
    def parameter_count(self) -> int:
        return sum(len(row) for layer in self.weights for row in layer) + sum(
            len(layer) for layer in self.biases
        )

    def decide(self, observation: tuple[float, ...]) -> tuple[float, ...]:
        return self.forward(observation)

    def forward(self, observation: tuple[float, ...] | list[float]) -> tuple[float, ...]:
        return self.forward_with_trace(observation).outputs

    def forward_with_trace(
        self,
        observation: tuple[float, ...] | list[float],
    ) -> NetworkTrace:
        if len(observation) != self.input_size:
            raise ValueError(
                f"A rede espera {self.input_size} entradas, recebeu {len(observation)}."
            )
        values = tuple(float(value) for value in observation)
        if any(not isfinite(value) for value in values):
            raise ValueError("Observação contém valores não finitos.")

        current = list(values)
        pre_activations: list[tuple[float, ...]] = []
        activations: list[tuple[float, ...]] = []
        for layer_index, (layer_weights, layer_biases) in enumerate(
            zip(self.weights, self.biases)
        ):
            next_pre: list[float] = []
            next_values: list[float] = []
            is_output = layer_index == len(self.weights) - 1
            activation_name = (
                self.config.output_activation
                if is_output
                else self.config.hidden_activation
            )
            for neuron_weights, bias in zip(layer_weights, layer_biases):
                total = bias
                for weight, value in zip(neuron_weights, current):
                    total += weight * value
                next_pre.append(total)
                next_values.append(_activate(total, activation_name))
            current = next_values
            pre_activations.append(tuple(next_pre))
            activations.append(tuple(next_values))
        return NetworkTrace(
            inputs=values,
            pre_activations=tuple(pre_activations),
            activations=tuple(activations),
            outputs=tuple(current),
        )

    def clone(self) -> "NeuralNetwork":
        return NeuralNetwork(
            self.config,
            seed=self.seed,
            weights=self.weights,
            biases=self.biases,
            interface=self.interface,
        )

    def mutate(
        self,
        *,
        seed: int,
        mutation_rate: float = 0.08,
        mutation_strength: float = 0.15,
    ) -> "NeuralNetwork":
        """Cria descendente independente com mutação gaussiana dos parâmetros."""
        if not 0.0 <= mutation_rate <= 1.0:
            raise ValueError("mutation_rate deve estar entre 0 e 1.")
        if mutation_strength < 0.0 or not isfinite(mutation_strength):
            raise ValueError("mutation_strength deve ser finita e não negativa.")
        child = self.clone()
        rng = random.Random(seed)
        parameters = list(child.flatten_parameters())
        changed = False
        for index, value in enumerate(parameters):
            if rng.random() < mutation_rate:
                parameters[index] = value + rng.gauss(0.0, mutation_strength)
                changed = True
        # Garante diferença genética mesmo quando nenhum parâmetro foi sorteado.
        if not changed and parameters:
            index = rng.randrange(len(parameters))
            parameters[index] += rng.gauss(0.0, mutation_strength or 0.01)
        child.load_flat_parameters(parameters)
        child.seed = seed
        child._random = random.Random(seed)
        return child

    def flatten_parameters(self) -> tuple[float, ...]:
        values = [
            weight
            for layer in self.weights
            for neuron in layer
            for weight in neuron
        ]
        values.extend(bias for layer in self.biases for bias in layer)
        return tuple(values)

    def load_flat_parameters(self, parameters: tuple[float, ...] | list[float]) -> None:
        if len(parameters) != self.parameter_count:
            raise ValueError("Quantidade de parâmetros incompatível com a rede.")
        if any(not isfinite(float(value)) for value in parameters):
            raise ValueError("Parâmetros precisam ser finitos.")
        iterator = iter(float(value) for value in parameters)
        new_weights = [
            [[next(iterator) for _ in neuron] for neuron in layer]
            for layer in self.weights
        ]
        new_biases = [
            [next(iterator) for _ in layer]
            for layer in self.biases
        ]
        self.weights = new_weights
        self.biases = new_biases

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "kind": "neural_network",
            "schema_version": self.SCHEMA_VERSION,
            "config": {
                "input_size": self.config.input_size,
                "hidden_layers": list(self.config.hidden_layers),
                "output_size": self.config.output_size,
                "hidden_activation": self.config.hidden_activation,
                "output_activation": self.config.output_activation,
            },
            "seed": self.seed,
            "weights": self.weights,
            "biases": self.biases,
        }
        if self.interface is not None:
            result["interface"] = deepcopy(self.interface)
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "NeuralNetwork":
        if data.get("kind") != "neural_network":
            raise ValueError("Documento não contém uma rede neural.")
        if data.get("schema_version") != cls.SCHEMA_VERSION:
            raise ValueError("Versão de rede neural não suportada.")
        config_data = data["config"]
        config = NeuralNetworkConfig(
            input_size=int(config_data["input_size"]),
            hidden_layers=tuple(int(value) for value in config_data.get("hidden_layers", ())),
            output_size=int(config_data["output_size"]),
            hidden_activation=config_data.get("hidden_activation", "tanh"),
            output_activation=config_data.get("output_activation", "tanh"),
        )
        return cls(
            config,
            seed=int(data.get("seed", 0)),
            weights=data["weights"],
            biases=data["biases"],
            interface=data.get("interface"),
        )

    def _initialize(self, layer_sizes: tuple[int, ...]):
        weights: list[list[list[float]]] = []
        biases: list[list[float]] = []
        for fan_in, fan_out in zip(layer_sizes, layer_sizes[1:]):
            limit = sqrt(6.0 / (fan_in + fan_out))
            weights.append([
                [self._random.uniform(-limit, limit) for _ in range(fan_in)]
                for _ in range(fan_out)
            ])
            biases.append([0.0 for _ in range(fan_out)])
        return weights, biases

    def _validate_parameters(self, layer_sizes: tuple[int, ...]) -> None:
        if len(self.weights) != len(layer_sizes) - 1 or len(self.biases) != len(self.weights):
            raise ValueError("Quantidade de camadas de parâmetros inválida.")
        for index, (fan_in, fan_out) in enumerate(zip(layer_sizes, layer_sizes[1:])):
            if len(self.weights[index]) != fan_out or len(self.biases[index]) != fan_out:
                raise ValueError("Dimensão de neurônios incompatível com a configuração.")
            if any(len(neuron) != fan_in for neuron in self.weights[index]):
                raise ValueError("Dimensão de pesos incompatível com a configuração.")
            if any(
                not isfinite(value)
                for neuron in self.weights[index]
                for value in neuron
            ) or any(not isfinite(value) for value in self.biases[index]):
                raise ValueError("Pesos e biases precisam ser finitos.")

    @staticmethod
    def _copy_weights(weights):
        return [
            [[float(value) for value in neuron] for neuron in layer]
            for layer in weights
        ]

    @staticmethod
    def _copy_biases(biases):
        return [[float(value) for value in layer] for layer in biases]


def _activate(value: float, name: str) -> float:
    if name == "tanh":
        return tanh(value)
    if name == "relu":
        return max(0.0, value)
    if name == "sigmoid":
        if value >= 0:
            z = exp(-value)
            return 1.0 / (1.0 + z)
        z = exp(value)
        return z / (1.0 + z)
    if name == "linear":
        return value
    raise ValueError(f"Ativação desconhecida: {name}")
