"""Fundamentos independentes de interface gráfica e bibliotecas neurais."""

from neural_link_game.core.config import ProjectConfig, SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.core.errors import ConfigurationError, NeuralLinkGameError
from neural_link_game.core.randomness import RandomStreamFactory

__all__ = [
    "ConfigurationError",
    "NeuralLinkGameError",
    "ProjectConfig",
    "RandomStreamFactory",
    "SimulationConfig",
    "Transform2D",
    "Vector2",
]
