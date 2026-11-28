"""Fundamentos independentes de interface gráfica e bibliotecas neurais."""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.core.errors import ConfigurationError, NeuralLinkGameError
from neural_link_game.core.randomness import RandomStreamFactory

__all__ = [
    "ConfigurationError",
    "NeuralLinkGameError",
    "RandomStreamFactory",
    "SimulationConfig",
    "Transform2D",
    "Vector2",
]
