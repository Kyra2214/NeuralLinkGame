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
    PROGRESS_FEEDBACK = "progress.feedback"
    REPEATED_CELL = "cell.repeated"


@dataclass(frozen=True, slots=True)
class ScoreEvent:
    kind: str
    tick: int
    delta: int
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ScorePolicy:
    """Política de score; descoberta inédita é paga uma vez pela memória coletiva."""
    new_discovery: int = 2
    known_discovery: int = 0
    wrong_path: int = -1
    repeated_cell: int = -30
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

    def consume(self, events: tuple[WorldEvent, ...], world: World) -> int:
        before = self.score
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
                self.metrics.wrong_paths += 1
            elif event.name == ScoreEventKind.DEATH.value and payload.get("entity_id") == self.individual_id:
                self._apply(event, ScoreEventKind.DEATH.value, self.policy.death, payload)
                self.metrics.deaths += 1
            elif event.name == "collision.resolved":
                pair = {payload.get("entity_a"), payload.get("entity_b")}
                if self.individual_id in pair:
                    self.metrics.collisions += 1
        return self.score - before

    def apply_late_discovery_reward(
        self,
        *,
        record_id: str,
        tick: int,
        delta: int,
    ) -> bool:
        if not record_id or isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("record_id e tick válidos são obrigatórios.")
        if isinstance(delta, bool) or not isinstance(delta, int) or delta <= 0:
            raise ValueError("delta deve ser inteiro positivo.")
        if any(event.details.get("record_id") == record_id for event in self.events):
            return True
        self.score += delta
        self.events.append(
            ScoreEvent(
                kind=ScoreEventKind.NEW_DISCOVERY.value,
                tick=tick,
                delta=delta,
                details={
                    "record_id": record_id,
                    "late_validation": True,
                },
            )
        )
        return True

    def apply_repeated_cell_penalty(self, *, cell_x: int, cell_y: int, visit_count: int, tick: int) -> None:
        """Rejeita a regra suspensa: contagem de visitas não prova improdutividade."""
        raise RuntimeError(
            "A penalidade por repetição de célula está suspensa; "
            "visitas não podem gerar pontuação sem evidência contextual."
        )

    def apply_penalty(self, *, kind: str, delta: int, tick: int, details: dict[str, Any]) -> None:
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError("kind deve ser texto não vazio.")
        if kind == ScoreEventKind.REPEATED_CELL.value or delta == -30:
            raise RuntimeError(
                "A penalidade de -30 está suspensa; repetição de célula "
                "não pode gerar pontuação sem evidência contextual."
            )
        if isinstance(delta, bool) or not isinstance(delta, int) or delta >= 0:
            raise ValueError("delta deve ser inteiro negativo.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick deve ser inteiro positivo.")
        self.score += delta
        self.events.append(ScoreEvent(kind=kind, tick=tick, delta=delta, details=dict(details)))

    def apply_progress_feedback(
        self,
        *,
        delta: int,
        tick: int,
        distance_before: float,
        distance_after: float,
    ) -> None:
        """Registra +1 ao aproximar-se do alvo ou -1 sem reduzir a distância."""
        from math import isfinite

        if isinstance(delta, bool) or delta not in (-1, 1):
            raise ValueError("delta de progresso deve ser -1 ou +1.")
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick deve ser inteiro positivo.")
        if any(not isfinite(value) or value < 0 for value in (distance_before, distance_after)):
            raise ValueError("distâncias devem ser finitas e não negativas.")
        self.score += delta
        self.events.append(
            ScoreEvent(
                kind=ScoreEventKind.PROGRESS_FEEDBACK.value,
                tick=tick,
                delta=delta,
                details={
                    "distance_before": distance_before,
                    "distance_after": distance_after,
                    "progress": delta > 0,
                },
            )
        )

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
                # Compatibilidade explícita: o valor histórico é preservado
                # somente como legado e não representa uma penalidade aplicável.
                "repeated_cell": None,
                "legacy_repeated_cell": self.policy.repeated_cell,
                "repeated_cell_status": "suspended",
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
