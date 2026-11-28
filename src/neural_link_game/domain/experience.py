"""Registro de experiência individual por transição."""

from dataclasses import dataclass, field
from math import isfinite
from typing import Any


@dataclass(frozen=True, slots=True)
class ExperienceStep:
    tick: int
    observation: tuple[float, ...]
    action: tuple[float, ...]
    reward: float
    next_observation: tuple[float, ...]
    done: bool
    context_id: str | None = None


@dataclass(slots=True)
class ExperienceBuffer:
    steps: list[ExperienceStep] = field(default_factory=list)

    def append(self, step: ExperienceStep) -> None:
        if step.tick < 1:
            raise ValueError("O tick da experiência deve ser positivo.")
        if len(step.observation) != len(step.next_observation):
            raise ValueError("Observação e próxima observação possuem dimensões diferentes.")
        if not step.action:
            raise ValueError("A experiência precisa conter ao menos uma ação.")
        if step.context_id is not None and (
            not isinstance(step.context_id, str) or not step.context_id.strip()
        ):
            raise ValueError("context_id da experiência deve ser texto não vazio ou None.")
        values = (*step.observation, *step.action, step.reward, *step.next_observation)
        if any(not isfinite(float(value)) for value in values):
            raise ValueError("A experiência contém valores não finitos.")
        if self.steps and step.tick <= self.steps[-1].tick:
            raise ValueError("Os ticks das experiências devem ser estritamente crescentes.")
        if self.steps:
            previous = self.steps[0]
            if len(step.observation) != len(previous.observation):
                raise ValueError("A dimensão das observações mudou durante o episódio.")
            if len(step.action) != len(previous.action):
                raise ValueError("A dimensão das ações mudou durante o episódio.")
        self.steps.append(step)

    @property
    def total_reward(self) -> float:
        return sum(step.reward for step in self.steps)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_reward": self.total_reward,
            "steps": [
                {
                    "tick": step.tick,
                    "observation": list(step.observation),
                    "action": list(step.action),
                    "reward": step.reward,
                    "next_observation": list(step.next_observation),
                    "done": step.done,
                    "context_id": step.context_id,
                }
                for step in self.steps
            ],
        }



@dataclass(frozen=True, slots=True)
class EpisodeComparison:
    score_before: int
    score_after: int
    score_delta: int
    completed_before: bool
    completed_after: bool
    steps_before: int
    steps_after: int
    distance_before: float
    distance_after: float

    @classmethod
    def from_results(cls, before: Any, after: Any) -> "EpisodeComparison":
        before_metrics = before.metrics
        after_metrics = after.metrics
        return cls(
            score_before=int(before.score),
            score_after=int(after.score),
            score_delta=int(after.score) - int(before.score),
            completed_before=bool(before_metrics.get("completed", False)),
            completed_after=bool(after_metrics.get("completed", False)),
            steps_before=int(before_metrics.get("steps", 0)),
            steps_after=int(after_metrics.get("steps", 0)),
            distance_before=float(before_metrics.get("distance_traveled", 0.0)),
            distance_after=float(after_metrics.get("distance_traveled", 0.0)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "score_before": self.score_before,
            "score_after": self.score_after,
            "score_delta": self.score_delta,
            "completed_before": self.completed_before,
            "completed_after": self.completed_after,
            "steps_before": self.steps_before,
            "steps_after": self.steps_after,
            "distance_before": self.distance_before,
            "distance_after": self.distance_after,
        }
