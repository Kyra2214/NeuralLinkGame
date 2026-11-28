"""Compatibilidade de importação para validação usada pela UI."""

from neural_link_game.domain.phase_validation import (
    IssueSeverity,
    PhaseValidationIssue,
    PhaseValidationResult,
    PhaseValidator,
)

__all__ = [
    "IssueSeverity",
    "PhaseValidationIssue",
    "PhaseValidationResult",
    "PhaseValidator",
]
