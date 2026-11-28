"""Ferramentas de curriculum e generalização."""

from neural_link_game.curriculum.dataset import PhaseDatasetSplit, PhaseDatasetSplitter
from neural_link_game.curriculum.novel import NovelPhaseGenerator
from neural_link_game.curriculum.progression import DifficultyChange, DifficultyScheduler
from neural_link_game.curriculum.routes import AlternativeRouteGenerator
from neural_link_game.curriculum.variants import (
    PhaseVariation,
    PhaseVariationConfig,
    PhaseVariationGenerator,
)

__all__ = [
    "AlternativeRouteGenerator",
    "DifficultyChange",
    "DifficultyScheduler",
    "NovelPhaseGenerator",
    "PhaseDatasetSplit",
    "PhaseDatasetSplitter",
    "PhaseVariation",
    "PhaseVariationConfig",
    "PhaseVariationGenerator",
]
