"""Registro de experiência individual por transição."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ExperienceStep:
    tick: int
    observation: tuple[float, ...]
    action: tuple[float, ...]
    reward: float
    next_observation: tuple[float, ...]
    done: bool


@dataclass(slots=True)
class ExperienceBuffer:
    steps: list[ExperienceStep] = field(default_factory=list)

    def append(self, step: ExperienceStep) -> None:
        if len(step.observation) != len(step.next_observation):
            raise ValueError("Observação e próxima observação possuem dimensões diferentes.")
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
                }
                for step in self.steps
            ],
        }
