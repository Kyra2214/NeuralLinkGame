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


@dataclass(frozen=True, slots=True)
class MemoryRetentionPolicy:
    """Limita a recuperação sem apagar nem compactar os registros persistidos."""

    max_age_generations: int | None = None
    max_records_per_context: int = 100
    minimum_confidence: float = 0.0
    validated_only: bool = True
    successful_episodes_only: bool = True

    def __post_init__(self) -> None:
        if self.max_age_generations is not None and (
            isinstance(self.max_age_generations, bool)
            or not isinstance(self.max_age_generations, int)
            or self.max_age_generations < 0
        ):
            raise ValueError("max_age_generations deve ser inteiro não negativo.")
        if (
            isinstance(self.max_records_per_context, bool)
            or not isinstance(self.max_records_per_context, int)
            or not 1 <= self.max_records_per_context <= 10000
        ):
            raise ValueError("max_records_per_context deve estar entre 1 e 10000.")
        if (
            isinstance(self.minimum_confidence, bool)
            or not isinstance(self.minimum_confidence, (int, float))
            or not isfinite(self.minimum_confidence)
            or not 0.0 <= self.minimum_confidence <= 1.0
        ):
            raise ValueError("minimum_confidence deve estar entre 0 e 1.")
        if not isinstance(self.validated_only, bool):
            raise TypeError("validated_only deve ser booleano.")
        if not isinstance(self.successful_episodes_only, bool):
            raise TypeError("successful_episodes_only deve ser booleano.")

    def filter_collective(
        self,
        records: tuple[dict[str, Any], ...],
        *,
        current_generation: int,
    ) -> tuple[dict[str, Any], ...]:
        self._validate_generation(current_generation)
        groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
        for record in records:
            if self.validated_only and record.get("status") != "validated":
                continue
            try:
                confidence = float(record.get("confidence", 0.0))
            except (TypeError, ValueError):
                continue
            if not isfinite(confidence) or confidence < self.minimum_confidence:
                continue
            if self.max_age_generations is not None:
                evidence = record.get("evidence", ())
                if not isinstance(evidence, (tuple, list)):
                    evidence = ()
                generations = [
                    item.get("generation") for item in evidence
                    if isinstance(item, dict)
                    and isinstance(item.get("generation"), int)
                    and not isinstance(item.get("generation"), bool)
                    and item["generation"] >= 0
                ]
                latest_generation = record.get("latest_generation")
                if (
                    isinstance(latest_generation, int)
                    and not isinstance(latest_generation, bool)
                    and latest_generation >= 0
                ):
                    generations.append(latest_generation)
                if not generations:
                    continue
                age = current_generation - max(generations)
                if age < 0 or age > self.max_age_generations:
                    continue
            key = (
                str(record.get("phase_id", "")),
                str(record.get("phase_revision", "")),
                str(record.get("context_id", "")),
            )
            groups.setdefault(key, []).append(record)
        retained = []
        for items in groups.values():
            retained.extend(sorted(
                items,
                key=lambda item: (
                    float(item.get("last_seen_at", 0.0)),
                    str(item.get("record_id", "")),
                ),
                reverse=True,
            )[:self.max_records_per_context])
        return tuple(sorted(
            retained,
            key=lambda item: (
                float(item.get("last_seen_at", 0.0)),
                str(item.get("record_id", "")),
            ),
            reverse=True,
        ))

    def filter_episodes(
        self,
        episodes: tuple[dict[str, Any], ...],
        *,
        current_generation: int,
    ) -> tuple[dict[str, Any], ...]:
        self._validate_generation(current_generation)
        groups: dict[str, list[dict[str, Any]]] = {}
        for episode in episodes:
            if self.successful_episodes_only and episode.get("outcome") != "success":
                continue
            generation = episode.get("generation")
            if self.max_age_generations is not None:
                if (
                    isinstance(generation, bool)
                    or not isinstance(generation, int)
                    or generation < 0
                ):
                    continue
                age = current_generation - generation
                if age < 0 or age > self.max_age_generations:
                    continue
            groups.setdefault(str(episode.get("phase_id", "")), []).append(episode)
        retained = []
        for items in groups.values():
            retained.extend(sorted(
                items,
                key=lambda item: (
                    self._generation_rank(item),
                    float(item.get("recorded_at", 0.0)),
                    str(item.get("episode_id", "")),
                ),
                reverse=True,
            )[:self.max_records_per_context])
        return tuple(sorted(
            retained,
            key=lambda item: (
                self._generation_rank(item),
                float(item.get("recorded_at", 0.0)),
                str(item.get("episode_id", "")),
            ),
            reverse=True,
        ))

    @staticmethod
    def _generation_rank(episode: dict[str, Any]) -> int:
        """Recência por geração (a medida usada em ``max_age_generations``); sem geração válida, por último."""
        generation = episode.get("generation")
        if isinstance(generation, bool) or not isinstance(generation, int):
            return -1
        return generation

    @staticmethod
    def _validate_generation(value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("current_generation deve ser inteiro não negativo.")
