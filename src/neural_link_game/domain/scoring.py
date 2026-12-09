"""Pontuação inicial e métricas separadas de desempenho."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from typing import TYPE_CHECKING

from neural_link_game.domain.scoring_table import reward_for_discovery

if TYPE_CHECKING:
    from neural_link_game.engine.events import WorldEvent
    from neural_link_game.engine.world import World


class ScoreEventKind(str, Enum):
    NEW_DISCOVERY = "discovery.new"
    KNOWN_DISCOVERY = "discovery.known"
    # Aposentado no módulo 05 (2026-12-08): o tipo de evento continua
    # existindo para registros antigos, mas não gera mais score nem contagem.
    WRONG_PATH = "path.wrong"
    DEATH = "entity.died"
    # Aposentado no módulo 05 (2026-12-08): recompensa/punição por
    # aproximação de B, proibida pelo plano (§2.2). O tipo continua
    # existindo para registros antigos; nenhum código novo o produz.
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
    """Política de score; descoberta inédita é paga uma vez pela memória coletiva.

    ``wrong_path`` está aposentado desde o módulo 05 (2026-12-08): nenhum
    caminho é punido por julgamento externo, e nenhum evento "path.wrong"
    altera score ou contagem. O campo permanece para compatibilidade de
    checkpoints serializados.

    Fase B (2026-12-09): o valor oficial de cada descoberta vive na tabela
    oficial (``domain/scoring_table.py``) e é ela que decide o pagamento
    dos claims e dos eventos ``discovery.new`` com tipo reconhecível.
    ``new_discovery`` aqui é só o fallback legado para eventos sem tipo
    reconhecível — nunca um valor oficial.
    """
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
    # Fase E (métricas separadas da missão): contadores brutos, sem
    # pontuação — coletou ≠ abriu ≠ chegou ≠ atravessou ≠ alcançou B;
    # teleporte usado ≠ útil ≠ seguro. Diagnóstico, não seleção.
    items_collected: int = 0
    doors_unlocked: int = 0
    doors_opened: int = 0
    teleports_used: int = 0
    traps_triggered: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "steps": self.steps,
            "elapsed_seconds": self.elapsed_seconds,
            "distance_traveled": self.distance_traveled,
            "collisions": self.collisions,
            "wrong_paths": self.wrong_paths,
            "deaths": self.deaths,
            "completed": self.completed,
            "items_collected": self.items_collected,
            "doors_unlocked": self.doors_unlocked,
            "doors_opened": self.doors_opened,
            "teleports_used": self.teleports_used,
            "traps_triggered": self.traps_triggered,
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

    # Campos de contabilidade que o score pode guardar de um evento.
    # Invariante do módulo 06 (2026-12-08): ScoreEvent.details nunca carrega
    # payload INDIVIDUAL — em particular, o campo "metadata" de discovery.*
    # (consequence/célula/estado/ação) é descartado no ponto de acesso. O
    # score precisa só de identidade e validação, não do conteúdo.
    _ACCOUNTING_FIELDS: dict[str, tuple[str, ...]] = {
        "discovery.new": ("individual_id", "discovery_id", "discovery_kind", "context_id", "globally_validated"),
        "discovery.known": ("individual_id", "discovery_id", "discovery_kind", "context_id", "globally_validated"),
        "entity.died": ("entity_id",),
    }

    @staticmethod
    def _discovery_delta(payload: dict[str, Any], fallback: int) -> int:
        """Valor oficial da descoberta, ou o fallback legado sem tipo reconhecível.

        Fase B: o tipo vem do campo ``discovery_kind`` do evento (o bus o
        carrega; para descobertas espaciais o ``discovery_id`` no bus é só
        o digest opaco) ou, sem ele, do prefixo do ``discovery_id``.
        Tipo sem valor oficial → fallback da política (legado), nunca um
        valor inventado aqui.
        """
        kind = payload.get("discovery_kind")
        discovery_id = payload.get("discovery_id")
        if isinstance(kind, str) and kind.strip():
            amount = reward_for_discovery(kind)
            if amount is not None:
                return amount
        if isinstance(discovery_id, str) and discovery_id.strip():
            amount = reward_for_discovery(discovery_id)
            if amount is not None:
                return amount
        return fallback

    def consume(self, events: tuple[WorldEvent, ...], world: World) -> int:
        before = self.score
        for event in events:
            if event.sequence <= self._last_event_sequence:
                continue
            self._last_event_sequence = event.sequence
            payload = dict(event.payload)

            if event.name == ScoreEventKind.NEW_DISCOVERY.value and payload.get("individual_id") == self.individual_id:
                self._apply(event, ScoreEventKind.NEW_DISCOVERY.value,
                            self._discovery_delta(payload, self.policy.new_discovery),
                            self._accounting_details(event.name, payload))
            elif event.name == ScoreEventKind.KNOWN_DISCOVERY.value and payload.get("individual_id") == self.individual_id:
                self._apply(event, ScoreEventKind.KNOWN_DISCOVERY.value, self.policy.known_discovery,
                            self._accounting_details(event.name, payload))
            # path.wrong (módulo 05): um evento "caminho errado" não tem
            # mais nenhum efeito de score nem de contagem. Julgar o caminho
            # do indivíduo por um controlador externo viola as regras do
            # projeto (§2.5); o evento continua visível no fluxo de eventos
            # do mundo, mas nenhum consumidor pode punir por ele.
            elif event.name == ScoreEventKind.DEATH.value and payload.get("entity_id") == self.individual_id:
                self._apply(event, ScoreEventKind.DEATH.value, self.policy.death,
                            self._accounting_details(event.name, payload))
                self.metrics.deaths += 1
            elif event.name == "collision.resolved":
                pair = {payload.get("entity_a"), payload.get("entity_b")}
                if self.individual_id in pair:
                    self.metrics.collisions += 1
            # Fase E: contadores brutos da missão, sem pontuação — cada
            # evento conta para o indivíduo que o causou, uma vez por
            # evento (a dedução por sequência acima já impede a
            # contagem dupla).
            elif event.name == "item.collected" and payload.get("agent_id") == self.individual_id:
                self.metrics.items_collected += 1
            elif event.name == "door.unlocked" and payload.get("actor_entity_id") == self.individual_id:
                self.metrics.doors_unlocked += 1
            elif event.name == "door.opened" and payload.get("actor_entity_id") == self.individual_id:
                self.metrics.doors_opened += 1
            elif event.name == "entity.teleported" and payload.get("entity_id") == self.individual_id:
                self.metrics.teleports_used += 1
            elif event.name == "trap.triggered" and payload.get("agent_id") == self.individual_id:
                self.metrics.traps_triggered += 1
        return self.score - before

    @classmethod
    def _accounting_details(cls, event_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Projeta o payload para os campos de contabilidade do evento.

        Tudo o que não está na lista é descartado aqui — o score não guarda
        conteúdo de descoberta, só a identidade do registro e sua validação.
        """
        fields = cls._ACCOUNTING_FIELDS.get(event_name, ())
        return {key: payload[key] for key in fields if key in payload}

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
