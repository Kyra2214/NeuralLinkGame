"""Curiosidade intrínseca por novidade de estados e transições observáveis."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class NoveltySignal:
    state_novelty: float
    transition_novelty: float
    intrinsic_reward: float
    new_state: bool
    new_transition: bool


class CuriosityArchive:
    """Arquivo coletivo de novidade; não contém posições nem conhecimento do objetivo."""
    SCHEMA_VERSION = 1

    def __init__(self, path: str | Path, *, max_signatures: int = 100_000) -> None:
        if max_signatures < 1:
            raise ValueError("max_signatures deve ser positivo.")
        self.path = Path(path)
        self.max_signatures = int(max_signatures)
        self.state_visits: dict[str, int] = {}
        self.transition_visits: dict[str, int] = {}
        self.total_transitions = 0
        self._load()

    @staticmethod
    def _signature(values: Iterable[float]) -> str:
        quantized = [round(float(value), 1) for value in values]
        if any(not math.isfinite(value) for value in quantized):
            raise ValueError("Curiosidade recebeu valores não finitos.")
        payload = json.dumps(quantized, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def observe_transition(self, *, observation: Iterable[float], action: Iterable[float],
                           next_observation: Iterable[float]) -> NoveltySignal:
        current = tuple(float(value) for value in observation)
        selected_action = tuple(float(value) for value in action)
        following = tuple(float(value) for value in next_observation)
        if not current or not following or not selected_action:
            raise ValueError("Transição de curiosidade incompleta.")
        next_key = self._signature(following)
        current_key = self._signature(current)
        action_key = self._signature(selected_action)
        transition_key = hashlib.sha256(
            f"{current_key}:{action_key}:{next_key}".encode("ascii")
        ).hexdigest()
        previous_state = self.state_visits.get(next_key, 0)
        previous_transition = self.transition_visits.get(transition_key, 0)
        can_record_state = next_key in self.state_visits or len(self.state_visits) < self.max_signatures
        can_record_transition = (
            transition_key in self.transition_visits
            or len(self.transition_visits) < self.max_signatures
        )
        state_novelty = (
            1.0 / math.sqrt(1.0 + previous_state) if can_record_state else 0.0
        )
        transition_novelty = (
            1.0 / math.sqrt(1.0 + previous_transition)
            if can_record_transition else 0.0
        )
        if can_record_state:
            self.state_visits[next_key] = previous_state + 1
        if can_record_transition:
            self.transition_visits[transition_key] = previous_transition + 1
        self.total_transitions += 1
        new_state = can_record_state and previous_state == 0
        new_transition = can_record_transition and previous_transition == 0
        return NoveltySignal(
            state_novelty=state_novelty,
            transition_novelty=transition_novelty,
            intrinsic_reward=0.5 * state_novelty + 0.5 * transition_novelty,
            new_state=new_state,
            new_transition=new_transition,
        )

    def stats(self) -> dict[str, int]:
        return {
            "unique_states": len(self.state_visits),
            "unique_transitions": len(self.transition_visits),
            "total_transitions": self.total_transitions,
        }

    def flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps({
            "schema_version": self.SCHEMA_VERSION,
            "total_transitions": self.total_transitions,
            "state_visits": self.state_visits,
            "transition_visits": self.transition_visits,
        }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        temporary.replace(self.path)

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("schema_version") != self.SCHEMA_VERSION:
                return
            self.state_visits = {str(k): int(v) for k, v in data.get("state_visits", {}).items()}
            self.transition_visits = {str(k): int(v) for k, v in data.get("transition_visits", {}).items()}
            self.total_transitions = int(data.get("total_transitions", 0))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            self.state_visits, self.transition_visits, self.total_transitions = {}, {}, 0
