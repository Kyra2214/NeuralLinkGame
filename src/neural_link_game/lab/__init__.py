"""Laboratório de experimentos, observabilidade e reprodução (núcleo, sem interface).

O painel Tk fica em ``neural_link_game.lab.tk_dashboard`` e deve ser importado explicitamente.
"""

from neural_link_game.lab.dashboard import ExperimentDashboard
from neural_link_game.lab.metadata import ExperimentMetadataBuilder
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.lab.replay import EpisodeReplay, ReplayResult

__all__ = [
    "ExperimentDashboard",
    "ExperimentMetadataBuilder",
    "ExperimentRepository",
    "EpisodeReplay",
    "ReplayResult",
]
