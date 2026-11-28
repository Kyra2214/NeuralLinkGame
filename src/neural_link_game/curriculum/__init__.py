"""Ferramentas de curriculum e generalização."""

from neural_link_game.curriculum.dataset import PhaseDatasetSplit, PhaseDatasetSplitter
from neural_link_game.curriculum.assessment import (
    PhaseReintroductionScheduler,
    ReintroductionSelection,
    RetentionDue,
    RetentionObservation,
    RetentionTracker,
    TransferObservation,
    TransferTracker,
)
from neural_link_game.curriculum.generalization import (
    GeneralizationReport,
    OverfittingDetector,
    PhaseOutcome,
)
from neural_link_game.curriculum.novel import NovelPhaseGenerator
from neural_link_game.curriculum.orchestrator import (
    CurriculumTrainingOrchestrator,
    CurriculumTrainingResult,
)
from neural_link_game.curriculum.progression import DifficultyChange, DifficultyScheduler
from neural_link_game.curriculum.routes import AlternativeRouteGenerator
from neural_link_game.curriculum.skills import (
    SkillDefinition,
    SkillDemonstration,
    SkillLedger,
)
from neural_link_game.curriculum.variants import (
    PhaseVariation,
    PhaseVariationConfig,
    PhaseVariationGenerator,
)

__all__ = [
    "AlternativeRouteGenerator",
    "DifficultyChange",
    "DifficultyScheduler",
    "CurriculumTrainingOrchestrator",
    "CurriculumTrainingResult",
    "NovelPhaseGenerator",
    "PhaseDatasetSplit",
    "PhaseDatasetSplitter",
    "PhaseReintroductionScheduler",
    "ReintroductionSelection",
    "RetentionDue",
    "RetentionObservation",
    "RetentionTracker",
    "TransferObservation",
    "TransferTracker",
    "GeneralizationReport",
    "OverfittingDetector",
    "PhaseOutcome",
    "PhaseVariation",
    "SkillDefinition",
    "SkillDemonstration",
    "SkillLedger",
    "PhaseVariationConfig",
    "PhaseVariationGenerator",
]
