"""Política conservadora de recuperação de ações validadas."""

from dataclasses import dataclass
from math import dist, isfinite
from typing import Any


@dataclass(frozen=True, slots=True)
class MemoryAction:
    action: tuple[float, ...]
    record_id: str
    distance: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": list(self.action),
            "record_id": self.record_id,
            "distance": self.distance,
        }


@dataclass(frozen=True, slots=True)
class MemoryReplayPolicy:
    """Reutiliza uma ação validada apenas para estado suficientemente semelhante."""

    maximum_state_distance: float = 0.0

    def __post_init__(self) -> None:
        if (
            isinstance(self.maximum_state_distance, bool)
            or not isfinite(self.maximum_state_distance)
            or self.maximum_state_distance < 0
        ):
            raise ValueError("maximum_state_distance deve ser finito e não negativo.")

    def select_action(
        self,
        observation: tuple[float, ...],
        neural_action: tuple[float, ...],
        memories: tuple[dict[str, Any], ...],
    ) -> MemoryAction | None:
        best: MemoryAction | None = None
        selected_action: tuple[float, ...] | None = None
        for record in memories:
            if record.get("status") != "validated":
                continue
            payload = record.get("payload")
            if not isinstance(payload, dict):
                continue
            state = payload.get("state")
            action = payload.get("action")
            if not isinstance(state, (list, tuple)) or not isinstance(action, (list, tuple)):
                continue
            if len(state) != len(observation) or len(action) != len(neural_action):
                continue
            try:
                state_values = tuple(float(value) for value in state)
                action_values = tuple(float(value) for value in action)
            except (TypeError, ValueError):
                continue
            if any(not isfinite(value) for value in (*state_values, *action_values)):
                continue
            if any(value < -1.0 or value > 1.0 for value in action_values):
                continue
            distance = dist(observation, state_values)
            if distance > self.maximum_state_distance:
                continue
            if selected_action is None:
                selected_action = action_values
            elif action_values != selected_action:
                return None
            candidate = MemoryAction(
                action=action_values,
                record_id=str(record["record_id"]),
                distance=distance,
            )
            if best is None or candidate.distance < best.distance:
                best = candidate
        return best


@dataclass(frozen=True, slots=True)
class EpisodicReplayPolicy:
    """Reutiliza transições não negativas de episódios anteriores bem-sucedidos."""

    maximum_state_distance: float = 0.0

    def __post_init__(self) -> None:
        if (
            isinstance(self.maximum_state_distance, bool)
            or not isfinite(self.maximum_state_distance)
            or self.maximum_state_distance < 0
        ):
            raise ValueError("maximum_state_distance deve ser finito e não negativo.")

    def select_action(
        self,
        observation: tuple[float, ...],
        neural_action: tuple[float, ...],
        episodes: tuple[dict[str, Any], ...],
        *,
        context_id: str,
    ) -> MemoryAction | None:
        best: MemoryAction | None = None
        selected_action: tuple[float, ...] | None = None
        for episode in episodes:
            if episode.get("outcome") != "success":
                continue
            experience = episode.get("experience")
            if not isinstance(experience, dict):
                continue
            for step in experience.get("steps", ()):
                if not isinstance(step, dict) or step.get("context_id") != context_id:
                    continue
                try:
                    reward = float(step.get("reward", -1.0))
                except (TypeError, ValueError):
                    continue
                if not isfinite(reward) or reward < 0:
                    continue
                state = step.get("observation")
                action = step.get("action")
                if not isinstance(state, (list, tuple)) or not isinstance(action, (list, tuple)):
                    continue
                if len(state) != len(observation) or len(action) != len(neural_action):
                    continue
                try:
                    state_values = tuple(float(value) for value in state)
                    action_values = tuple(float(value) for value in action)
                except (TypeError, ValueError):
                    continue
                if any(not isfinite(value) for value in (*state_values, *action_values)):
                    continue
                if any(value < -1.0 or value > 1.0 for value in action_values):
                    continue
                distance = dist(observation, state_values)
                if distance > self.maximum_state_distance:
                    continue
                if selected_action is None:
                    selected_action = action_values
                elif action_values != selected_action:
                    return None
                record_id = f"{episode['episode_id']}:tick:{step.get('tick', 0)}"
                candidate = MemoryAction(action_values, record_id, distance)
                if best is None or candidate.distance < best.distance:
                    best = candidate
        return best
