"""Registro serializável de episódios reproduzíveis."""

from typing import Any
from math import isfinite

from neural_link_game.engine.events import AccessClass, EventBus, WorldEvent
from neural_link_game.persistence.json_document import encode_document


class EpisodeRecorder:
    SCHEMA_VERSION = 1

    def __init__(
        self,
        *,
        phase_id: str,
        phase_version: str,
        seed: int,
        code_version: str,
        episode_id: str | None = None,
    ) -> None:
        if not phase_id or not phase_version or not code_version:
            raise ValueError("Fase, versão da fase e versão do código são obrigatórias.")
        self._metadata = {
            "episode_id": episode_id,
            "phase_id": phase_id,
            "phase_version": phase_version,
            "seed": seed,
            "code_version": code_version,
        }
        self._events: list[dict[str, Any]] = []
        self._observations: list[dict[str, Any]] = []
        self._actions: list[dict[str, Any]] = []
        self._network_traces: list[dict[str, Any]] = []
        self._trajectory: list[dict[str, Any]] = []
        self._outcome: str | None = None
        self._final_tick: int | None = None
        self._initial_individual_state: dict[str, Any] | None = None
        self._final_individual_state: dict[str, Any] | None = None
        self._attached_bus: EventBus | None = None

    def attach(self, event_bus: EventBus) -> None:
        if self._attached_bus is event_bus:
            return
        self.detach()
        self._attached_bus = event_bus
        # Papel de auditoria, declarado explicitamente: a gravação é um
        # arquivo de auditoria, nunca entregue a agentes. Por isso recebe
        # todas as classes — a autorização de leitura da gravação é do
        # operador, não do cérebro.
        event_bus.subscribe("*", self._record_event, allowed_access=frozenset(AccessClass))

    def detach(self) -> None:
        if self._attached_bus is not None:
            self._attached_bus.unsubscribe("*", self._record_event)
            self._attached_bus = None

    def record_observation(
        self,
        *,
        tick: int,
        individual_id: str,
        values: tuple[float, ...],
    ) -> None:
        self._observations.append(
            {"tick": tick, "individual_id": individual_id, "values": list(values)}
        )

    def record_action(
        self,
        *,
        tick: int,
        individual_id: str,
        values: tuple[float, ...],
        decision_id: str | None = None,
        action_id: str | None = None,
        source: str | None = None,
    ) -> None:
        action = {"tick": tick, "individual_id": individual_id, "values": list(values)}
        for key, value in (
            ("decision_id", decision_id),
            ("action_id", action_id),
            ("source", source),
        ):
            if value is not None:
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{key} deve ser texto não vazio ou None.")
                action[key] = value
        self._actions.append(action)

    def record_position(
        self, *, tick: int, individual_id: str, x: float, y: float
    ) -> None:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick da trajetória deve ser inteiro não negativo.")
        if not isinstance(individual_id, str) or not individual_id.strip():
            raise ValueError("individual_id da trajetória não pode ser vazio.")
        if (
            isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x)
            or isinstance(y, bool) or not isinstance(y, (int, float)) or not isfinite(y)
        ):
            raise ValueError("Coordenadas da trajetória devem ser números finitos.")
        self._trajectory.append({
            "tick": tick,
            "individual_id": individual_id,
            "x": float(x),
            "y": float(y),
        })

    def record_network_trace(
        self,
        *,
        tick: int,
        individual_id: str,
        trace: Any,
        decision_id: str | None = None,
    ) -> None:
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 1:
            raise ValueError("tick do trace deve ser inteiro positivo.")
        if not individual_id:
            raise ValueError("individual_id do trace não pode ser vazio.")
        payload = trace.to_dict() if hasattr(trace, "to_dict") else trace
        if not isinstance(payload, dict):
            raise TypeError("trace deve ser serializável como objeto.")
        record = {
            "tick": tick,
            "individual_id": individual_id,
            "trace": dict(payload),
        }
        if decision_id is not None:
            if not isinstance(decision_id, str) or not decision_id.strip():
                raise ValueError("decision_id deve ser texto não vazio ou None.")
            record["decision_id"] = decision_id
        self._network_traces.append(record)

    def set_metadata(self, key: str, value: Any) -> None:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Chave de metadata não pode ser vazia.")
        self._metadata[key] = value

    def record_individual_states(
        self,
        *,
        initial: dict[str, Any] | None = None,
        final: dict[str, Any] | None = None,
    ) -> None:
        if initial is not None:
            self._initial_individual_state = dict(initial)
        if final is not None:
            self._final_individual_state = dict(final)

    def finish(self, *, outcome: str, final_tick: int) -> None:
        if self._outcome is not None:
            raise RuntimeError("O episódio já foi finalizado.")
        if not outcome:
            raise ValueError("outcome não pode ser vazio.")
        if final_tick < 0:
            raise ValueError("final_tick não pode ser negativo.")
        self._outcome = outcome
        self._final_tick = final_tick
        self.detach()

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": dict(self._metadata),
            "events": list(self._events),
            "observations": list(self._observations),
            "actions": list(self._actions),
            "network_traces": list(self._network_traces),
            "trajectory": list(self._trajectory),
            "outcome": self._outcome,
            "final_tick": self._final_tick,
            "individual_state": {
                "initial": self._initial_individual_state,
                "final": self._final_individual_state,
            },
        }

    def to_json(self) -> str:
        return encode_document(
            "episode_record",
            self.SCHEMA_VERSION,
            self.to_dict(),
        )

    def _record_event(self, event: WorldEvent) -> None:
        # O envelope é persistido aditivamente. Registros antigos continuam válidos
        # porque consumidores devem tratar os metadados ausentes como legado.
        self._events.append(event.to_dict())
