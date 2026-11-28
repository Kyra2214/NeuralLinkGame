"""Mutação determinística de pesos e biases da rede neural."""

from dataclasses import dataclass
from math import isfinite
import random

from neural_link_game.domain.brain import NeuralNetwork


@dataclass(frozen=True, slots=True)
class MutationConfig:
    parameter_probability: float = 0.05
    gaussian_sigma: float = 0.1

    def validate(self) -> None:
        if (
            not isfinite(self.parameter_probability)
            or not 0.0 <= self.parameter_probability <= 1.0
        ):
            raise ValueError("parameter_probability deve estar entre 0 e 1.")
        if not isfinite(self.gaussian_sigma) or self.gaussian_sigma <= 0:
            raise ValueError("gaussian_sigma deve ser positivo e finito.")


@dataclass(frozen=True, slots=True)
class MutationResult:
    network: NeuralNetwork
    mutated_parameters: int
    total_parameters: int
    seed: int

    @property
    def mutation_ratio(self) -> float:
        if self.total_parameters == 0:
            return 0.0
        return self.mutated_parameters / self.total_parameters


class ParameterMutation:
    """Aplica ruído gaussiano independente a parâmetros selecionados."""

    def __init__(self, config: MutationConfig | None = None) -> None:
        self.config = config or MutationConfig()
        self.config.validate()

    def mutate(self, parent: NeuralNetwork, *, seed: int) -> MutationResult:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed de mutação deve ser inteiro.")
        rng = random.Random(seed)
        child = parent.clone()
        parameters = list(child.flatten_parameters())
        mutated = 0
        for index, value in enumerate(parameters):
            if rng.random() < self.config.parameter_probability:
                parameters[index] = value + rng.gauss(0.0, self.config.gaussian_sigma)
                mutated += 1
        child.load_flat_parameters(parameters)
        return MutationResult(
            network=child,
            mutated_parameters=mutated,
            total_parameters=len(parameters),
            seed=seed,
        )
