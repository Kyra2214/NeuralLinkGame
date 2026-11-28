"""Pontuação inicial e métricas separadas de desempenho."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from neural_link_game.engine.events import WorldEvent
    from neural_link_game.engine.world import World


class ScoreEventKind(str, Enum):
    NEW_DISCOVERY = "discovery.new"
    KNOWN_DISCOVERY = "discovery.known"
    WRONG_PATH = "path.wrong"
    DEATH = "entity.died"


@dataclass(frozen=True, slots=True)
class ScoreEvent:
    kind: str
    tick: int
    delta: int
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ScorePolicy:
    new_discovery: int = 2
    known_discovery: int = 0
    wrong_path: int = -1
    death: int = -1


@dataclass(slots=True)
class IndividualMetrics:
    steps: int = 0
    elapsed_seconds: float = 0.0
    distance_traveled: float = 0.0
    collisions: int = 0
    wrong_paths: int = 0
    deaths: int = 0
    completed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "steps": self.steps,
            "elapsed_seconds": self.elapsed_seconds,
            "distance_traveled": self.distance_traveled,
            "collisions": self.collisions,
            "wrong_paths": self.wrong_paths,
            "deaths": self.deaths,
            "completed": self.completed,
        }


class ScoreTracker:
    def __init__(
        self,
        individual_id: str,
        policy: ScorePolicy | None = None,
    ) -> None:
        self.individual_id = individual_id
        self.policy = policy or ScorePolicy()
        self.score = 0
        self.events: list[ScoreEvent] = []
        self.metrics = IndividualMetrics()
        self._last_event_sequence = 0
        self._active_wrong_pairs: set[tuple[str, str]] = set()

    def consume(self, events: tuple[WorldEvent, ...], world: World) -> int:
        before = self.score
        current_wrong_pairs: set[tuple[str, str]] = set()
        for event in events:
            if event.sequence <= self._last_event_sequence:
                continue
            self._last_event_sequence = event.sequence
            payload = dict(event.payload)

            if event.name == ScoreEventKind.NEW_DISCOVERY.value and payload.get("individual_id") == self.individual_id:
                self._apply(event, ScoreEventKind.NEW_DISCOVERY.value, self.policy.new_discovery, payload)
            elif event.name == ScoreEventKind.KNOWN_DISCOVERY.value and payload.get("individual_id") == self.individual_id:
                self._apply(event, ScoreEventKind.KNOWN_DISCOVERY.value, self.policy.known_discovery, payload)
            elif event.name == ScoreEventKind.WRONG_PATH.value and payload.get("individual_id") == self.individual_id:
                self._apply(event, ScoreEventKind.WRONG_PATH.value, self.policy.wrong_path, payload)
            elif event.name == ScoreEventKind.DEATH.value and payload.get("entity_id") == self.individual_id:
                self._apply(event, ScoreEventKind.DEATH.value, self.policy.death, payload)
            elif event.name == "collision.resolved":
                pair = {payload.get("entity_a"), payload.get("entity_b")}
                if self.individual_id in pair:
                    self.metrics.collisions += 1
                    other_id = next((value for value in pair if value != self.individual_id), None)
                    other = None
                    try:
                        other = world.get_entity(other_id)
                    except (KeyError, TypeError):
                        pass
                    blocking_types = {"wall", "obstacle", "moving_obstacle", "door", "platform"}
                    is_wrong_path = payload.get("cause") == "world_bounds" or (
                        other is not None and other.entity_type in blocking_types
                    )
                    if is_wrong_path:
                        pair = tuple(sorted(value for value in pair if isinstance(value, str)))
                        current_wrong_pairs.add(pair)
                        if pair not in self._active_wrong_pairs:
                            self._apply(
                                event,
                                ScoreEventKind.WRONG_PATH.value,
                                self.policy.wrong_path,
                                payload,
                            )
                            self.metrics.wrong_paths += 1
            elif event.name == "entity.died" and payload.get("entity_id") == self.individual_id:
                self._apply(event, ScoreEventKind.DEATH.value, self.policy.death, payload)
                self.metrics.deaths += 1
        self._active_wrong_pairs = current_wrong_pairs
        return self.score - before

    def update_motion(self, distance: float, delta_seconds: float, tick: int) -> None:
        self.metrics.steps = tick
        self.metrics.elapsed_seconds += delta_seconds
        self.metrics.distance_traveled += max(0.0, distance)

    def mark_completed(self) -> None:
        self.metrics.completed = True

    def _apply(self, event, kind: str, delta: int, details: dict[str, Any]) -> None:
        self.score += delta
        self.events.append(
            ScoreEvent(kind=kind, tick=event.tick, delta=delta, details=details)
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "individual_id": self.individual_id,
            "score": self.score,
            "policy": {
                "new_discovery": self.policy.new_discovery,
                "known_discovery": self.policy.known_discovery,
                "wrong_path": self.policy.wrong_path,
                "death": self.policy.death,
            },
            "metrics": self.metrics.to_dict(),
            "events": [
                {
                    "kind": event.kind,
                    "tick": event.tick,
                    "delta": event.delta,
                    "details": event.details,
                }
                for event in self.events
            ],
        }
