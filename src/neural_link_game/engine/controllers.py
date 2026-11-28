"""Controladores de referência para episódios."""

import random
from typing import Protocol


class Controller(Protocol):
    def decide(self, observation: tuple[float, ...]) -> tuple[float, float]: ...


class RandomController:
    """Controlador aleatório reproduzível, sem acesso à posição da chegada."""

    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)

    def decide(self, observation: tuple[float, ...]) -> tuple[float, float]:
        return (
            self._random.uniform(-1.0, 1.0),
            self._random.uniform(-1.0, 1.0),
        )
