"""Regras determinísticas de encerramento da vida de um indivíduo.

A política é independente do tick global: recebe os passos da vida atual,
a pontuação de sobrevivência e o estado do objetivo.
"""

from dataclasses import dataclass
from enum import StrEnum


class LifeEndReason(StrEnum):
    """Causas de encerramento de uma vida individual."""

    SCORE_FLOOR = "score_floor"
    STEP_LIMIT = "step_limit"
    GOAL_REACHED = "goal_reached"


@dataclass(frozen=True, slots=True)
class IndividualLifePolicy:
    """Limites por vida, não por geração ou população."""

    max_steps: int = 1_000
    minimum_score: int = -30

    def __post_init__(self) -> None:
        if isinstance(self.max_steps, bool) or not isinstance(self.max_steps, int) or self.max_steps < 1:
            raise ValueError("max_steps deve ser inteiro positivo.")
        if isinstance(self.minimum_score, bool) or not isinstance(self.minimum_score, int):
            raise ValueError("minimum_score deve ser inteiro.")

    def termination_reason(
        self,
        *,
        life_steps: int,
        life_score: int,
        goal_reached: bool = False,
    ) -> LifeEndReason | None:
        """Retorna a primeira condição terminal, sem confundir vitória com morte."""
        if isinstance(life_steps, bool) or not isinstance(life_steps, int) or life_steps < 0:
            raise ValueError("life_steps deve ser inteiro não negativo.")
        if isinstance(life_score, bool) or not isinstance(life_score, int):
            raise ValueError("life_score deve ser inteiro.")
        if not isinstance(goal_reached, bool):
            raise TypeError("goal_reached deve ser booleano.")

        # Vitória tem prioridade: nunca eliminar quem alcançou B no mesmo tick.
        if goal_reached:
            return LifeEndReason.GOAL_REACHED
        if life_score <= self.minimum_score:
            return LifeEndReason.SCORE_FLOOR
        if life_steps >= self.max_steps:
            return LifeEndReason.STEP_LIMIT
        return None
