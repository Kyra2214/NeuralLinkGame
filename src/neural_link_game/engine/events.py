"""Barramento determinístico de eventos do mundo."""

from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Mapping


class AccessClass(str, Enum):
    """Política de exposição de um evento fora do produtor original."""

    PUBLIC = "public"
    INDIVIDUAL = "individual"
    RESTRICTED = "restricted"
    MISSION_SECRET = "mission_secret"
    DEBUG = "debug"


# Ordem de restrição das classes (módulo 10): espelha
# ``neural_link_game.memory.access_policy._CLASS_RANK`` — a classe mais
# restritiva vence quando payload e consequence de um evento divergem.
# É só a ordem, não uma classificação: o conteúdo continua sendo
# classificado pela política unificada do módulo 01.
_CLASS_RANK = {
    AccessClass.PUBLIC: 0,
    AccessClass.INDIVIDUAL: 1,
    AccessClass.RESTRICTED: 2,
    AccessClass.DEBUG: 3,
    AccessClass.MISSION_SECRET: 4,
}


@dataclass(frozen=True, slots=True)
class WorldEvent:
    sequence: int
    tick: int
    name: str
    payload: Mapping[str, Any]
    experiment_id: str | None = None
    episode_id: str | None = None
    actor_id: str | None = None
    target_id: str | None = None
    decision_id: str | None = None
    action_id: str | None = None
    consequence: Mapping[str, Any] | None = None
    access_class: AccessClass = AccessClass.PUBLIC
    schema_version: int = 1
    provenance: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.sequence < 1:
            raise ValueError("sequence do evento deve ser positivo.")
        if self.tick < 0:
            raise ValueError("tick não pode ser negativo.")
        if not self.name or not self.name.strip():
            raise ValueError("name do evento não pode ser vazio.")
        if not isinstance(self.access_class, AccessClass):
            raise ValueError("access_class deve ser uma classificação explícita.")
        if isinstance(self.schema_version, bool) or self.schema_version < 1:
            raise ValueError("schema_version do evento deve ser positivo.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa o envelope sem descartar campos desconhecidos do payload."""
        return {
            "sequence": self.sequence,
            "tick": self.tick,
            "name": self.name,
            "payload": dict(self.payload),
            "experiment_id": self.experiment_id,
            "episode_id": self.episode_id,
            "actor_id": self.actor_id,
            "target_id": self.target_id,
            "decision_id": self.decision_id,
            "action_id": self.action_id,
            "consequence": None if self.consequence is None else dict(self.consequence),
            "access_class": self.access_class.value,
            "schema_version": self.schema_version,
            "provenance": list(self.provenance),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "WorldEvent":
        if not isinstance(data, Mapping):
            raise TypeError("Evento deve ser um objeto.")
        try:
            access_class = AccessClass(data.get("access_class", AccessClass.PUBLIC.value))
            return cls(
                int(data["sequence"]), int(data["tick"]), str(data["name"]),
                dict(data.get("payload", {})),
                experiment_id=data.get("experiment_id"), episode_id=data.get("episode_id"),
                actor_id=data.get("actor_id"), target_id=data.get("target_id"),
                decision_id=data.get("decision_id"), action_id=data.get("action_id"),
                consequence=data.get("consequence"), access_class=access_class,
                schema_version=int(data.get("schema_version", 1)),
                provenance=tuple(data.get("provenance", ())),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Envelope de evento inválido para restauração.") from exc


EventHandler = Callable[[WorldEvent], None]


# Classificador de conteúdo (módulo 10): a importação é preguiçosa porque
# ``memory.access_policy`` importa ``AccessClass`` deste módulo — um import
# no topo seria circular. A função é resolvida uma vez e reutilizada.
_classify_payload: Callable[[Any], AccessClass] | None = None


def _content_class(event: WorldEvent) -> AccessClass:
    """Classe mais restritiva do conteúdo do evento (payload + consequence).

    Reutiliza a política unificada do módulo 01
    (:func:`neural_link_game.memory.access_policy.classify_payload`): não
    existe segunda classificação aqui. Um marcador ``access_class`` inválido
    no conteúdo classifica como MISSION_SECRET (módulo 09, falha fechada),
    nunca como PUBLIC. Escalares seguros (contagens, identificadores,
    status) continuam PUBLIC pelas mesmas regras do módulo 01.
    """
    global _classify_payload
    if _classify_payload is None:
        from neural_link_game.memory.access_policy import classify_payload

        _classify_payload = classify_payload
    content = _classify_payload(event.payload)
    if event.consequence is not None:
        consequence_class = _classify_payload(event.consequence)
        if _CLASS_RANK[consequence_class] > _CLASS_RANK[content]:
            content = consequence_class
    return content


@dataclass(frozen=True, slots=True)
class DispatchFailure:
    """Falha recuperável de um destinatário específico de um evento."""

    event: WorldEvent
    event_name: str
    handler_name: str
    error_type: str
    error_message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "event": self.event.to_dict(), "event_name": self.event_name,
            "handler_name": self.handler_name, "error_type": self.error_type,
            "error_message": self.error_message,
        }


def _failure_from_dict(item: Any) -> DispatchFailure:
    """Reconstrói um :class:`DispatchFailure` de um registro de journal."""
    if not isinstance(item, Mapping):
        raise ValueError("Registro de falha inválido.")
    event = WorldEvent.from_dict(item.get("event", {}))
    return DispatchFailure(
        event=event, event_name=str(item["event_name"]),
        handler_name=str(item["handler_name"]), error_type=str(item["error_type"]),
        error_message=str(item["error_message"]),
    )


class EventBus:
    """Fila FIFO de eventos com ordem de publicação estável."""

    def __init__(self, *, require_context: bool = False) -> None:
        if type(require_context) is not bool:
            raise ValueError("require_context deve ser booleano.")
        self._queue: deque[WorldEvent] = deque()
        # Por evento: (handler, classes de acesso que o handler pode receber).
        # A autorização é decidida no ponto de acesso: um handler só recebe
        # eventos cuja classe declarou explicitamente (módulo 06, 2026-12-08).
        self._handlers: dict[str, list[tuple[EventHandler, frozenset[AccessClass]]]] = {}
        self._failures: list[DispatchFailure] = []
        # Recusas de conteúdo (módulo 10): entregas bloqueadas porque a
        # classe do conteúdo excede o conjunto permitido do handler. Não
        # são falhas de handler e nunca entram no journal de retry — ficam
        # num journal próprio, distinguível por coleção e por error_type.
        self._content_refusals: list[DispatchFailure] = []
        self._sequence = 0
        self.require_context = require_context

    def subscribe(
        self,
        event_name: str,
        handler: EventHandler,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    ) -> None:
        """Assina eventos declarando as classes de acesso autorizadas.

        Sem declaração explícita, o handler recebe apenas eventos PUBLIC
        (padrão fechado): nenhum consumidor recebe dado INDIVIDUAL,
        RESTRICTED, MISSION_SECRET ou DEBUG por acidente. Quem precisa de
        mais — gravação de auditoria, visão do operador — declara o conjunto
        completo no ponto de assinatura.
        """
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        if allowed_access is None:
            allowed = frozenset({AccessClass.PUBLIC})
        else:
            allowed = frozenset(allowed_access)
            if not allowed or any(not isinstance(item, AccessClass) for item in allowed):
                raise ValueError("allowed_access deve ser um conjunto não vazio de AccessClass.")
        handlers = self._handlers.setdefault(event_name, [])
        if not any(registered == handler for registered, _ in handlers):
            handlers.append((handler, allowed))

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        handlers = self._handlers.get(event_name)
        if handlers:
            self._handlers[event_name] = [
                (registered, allowed)
                for registered, allowed in handlers
                if registered != handler
            ]

    def publish(
        self, tick: int, event_name: str, payload: Mapping[str, Any], **metadata: Any
    ) -> WorldEvent:
        if tick < 0:
            raise ValueError("tick não pode ser negativo.")
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        allowed = {
            "experiment_id", "episode_id", "actor_id", "target_id", "decision_id",
            "action_id", "consequence", "access_class", "schema_version", "provenance",
        }
        unknown = set(metadata) - allowed
        if unknown:
            raise ValueError(f"Metadados de evento desconhecidos: {sorted(unknown)}")
        if self.require_context:
            missing = tuple(
                name for name in ("experiment_id", "episode_id", "access_class")
                if name not in metadata or metadata[name] is None
            )
            if missing:
                raise ValueError(
                    "Publicação normativa exige contexto e classificação explícitos: "
                    + ", ".join(missing)
                )
            for name in ("experiment_id", "episode_id"):
                value = metadata[name]
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{name} deve ser texto não vazio em publicação normativa.")
            if not isinstance(metadata["access_class"], AccessClass):
                raise ValueError("access_class deve ser AccessClass em publicação normativa.")
        self._sequence += 1
        event = WorldEvent(self._sequence, tick, event_name, dict(payload), **metadata)
        self._queue.append(event)
        return event

    def dispatch_pending(self) -> tuple[WorldEvent, ...]:
        dispatched: list[WorldEvent] = []
        while self._queue:
            event = self._queue.popleft()
            dispatched.append(event)
            # A classe do conteúdo é calculada uma vez por evento (não por
            # handler): a verificação por entrega compara essa classe com o
            # conjunto permitido de cada handler.
            content_class = _content_class(event)
            for handler, allowed in tuple(self._handlers.get(event.name, ())):
                self._deliver(event, handler, allowed, content_class=content_class)
            for handler, allowed in tuple(self._handlers.get("*", ())):
                self._deliver(event, handler, allowed, content_class=content_class)
        return tuple(dispatched)

    def _deliver(
        self,
        event: WorldEvent,
        handler: EventHandler,
        allowed: frozenset[AccessClass],
        *,
        content_class: AccessClass | None = None,
    ) -> None:
        # Autorização no ponto de acesso: evento fora das classes declaradas
        # pelo handler não é entregue — e não é falha, é recusa silenciosa.
        if event.access_class not in allowed:
            return
        # Verificação de conteúdo (módulo 10): a classe declarada nunca era
        # confrontada com o conteúdo — um produtor que publica
        # access_class=PUBLIC com goal_distance no payload entregaria o
        # segredo a qualquer handler PUBLIC. A entrega exige que o handler
        # esteja autorizado também para a classe do conteúdo — e a
        # autorização aqui é um teto, não um conjunto exato: quem pode
        # receber RESTRICTED pode receber conteúdo PUBLIC ou INDIVIDUAL,
        # mas não MISSION_SECRET (um handler só RESTRICTED continua
        # recebendo eventos RESTRICTED de conteúdo PUBLIC, como exige o
        # journal de falhas). A classe declarada, acima, continua sendo
        # filtro por conjunto, como no módulo 06. A recusa é silenciosa
        # como a de autorização, mas é registrada no journal de recusas de
        # conteúdo (distinguível de erro de handler) e nunca vira exceção
        # nem entrada de retry.
        if content_class is None:
            content_class = _content_class(event)
        max_allowed = max(allowed, key=_CLASS_RANK.__getitem__)
        if _CLASS_RANK[content_class] > _CLASS_RANK[max_allowed]:
            self._content_refusals.append(DispatchFailure(
                event=event,
                event_name=event.name,
                handler_name=getattr(handler, "__qualname__", repr(handler)),
                error_type="ContentRefused",
                error_message=(
                    f"conteúdo {content_class.value} excede a autorização do handler: "
                    f"classe declarada {event.access_class.value}; "
                    f"handler permite {', '.join(sorted(item.value for item in allowed))}"
                ),
            ))
            return
        try:
            handler(event)
        except Exception as exc:  # noqa: BLE001 - falha é registrada para retry explícito
            self._failures.append(DispatchFailure(
                event=event,
                event_name=event.name,
                handler_name=getattr(handler, "__qualname__", repr(handler)),
                error_type=type(exc).__name__,
                error_message=str(exc),
            ))

    @property
    def failures(self) -> tuple[DispatchFailure, ...]:
        return tuple(self._failures)

    @property
    def content_refusals(self) -> tuple[DispatchFailure, ...]:
        """Recusas de entrega por conteúdo (módulo 10).

        Cada registro é um :class:`DispatchFailure` com
        ``error_type == "ContentRefused"``: o evento foi bloqueado porque a
        classe do seu conteúdo excede a autorização máxima do handler. Não
        é erro de handler, não gera retry e nunca vira exceção — é o
        journal de auditoria da verificação de conteúdo.
        """
        return tuple(self._content_refusals)

    def retry_failed(self) -> tuple[DispatchFailure, ...]:
        """Retrya apenas entregas que falharam; sucessos não são repetidos."""
        pending = tuple(self._failures)
        self._failures.clear()
        remaining: list[DispatchFailure] = []
        for failure in pending:
            handlers = tuple(self._handlers.get(failure.event_name, ())) + tuple(self._handlers.get("*", ()))
            entry = next((item for item in handlers
                          if getattr(item[0], "__qualname__", repr(item[0])) == failure.handler_name), None)
            if entry is None:
                remaining.append(failure)
                continue
            handler, allowed = entry
            # O retry respeita a verificação de conteúdo com a classe do
            # conteúdo calculada no momento do retry: se o handler já não
            # está autorizado para o conteúdo, a entrega é recusada (e
            # registrada como recusa de conteúdo) em vez de falhar de novo.
            self._deliver(failure.event, handler, allowed,
                          content_class=_content_class(failure.event))
        return tuple(remaining) + tuple(self._failures)

    def failures_snapshot(self) -> dict[str, Any]:
        """Exporta falhas pendentes para um journal externo e recuperável.

        Inclui também as recusas de conteúdo (módulo 10), sob a chave
        ``content_refusals`` — são registros de auditoria, não entradas de
        retry, e por isso ficam separados de ``failures``.
        """
        return {
            "schema_version": 1,
            "failures": [item.to_dict() for item in self._failures],
            "content_refusals": [item.to_dict() for item in self._content_refusals],
        }

    def restore_failures_snapshot(self, data: Mapping[str, Any]) -> None:
        """Restaura falhas sem apagá-las; handlers são resolvidos apenas no retry.

        Restaura também as recusas de conteúdo (módulo 10) quando o snapshot
        as traz; snapshots antigos, sem a chave, continuam válidos.
        """
        if not isinstance(data, Mapping) or data.get("schema_version") != 1:
            raise ValueError("Journal de falhas do EventBus incompatível.")
        restored: list[DispatchFailure] = []
        for item in data.get("failures", ()):
            restored.append(_failure_from_dict(item))
        self._failures.extend(restored)
        restored_refusals: list[DispatchFailure] = []
        for item in data.get("content_refusals", ()):
            restored_refusals.append(_failure_from_dict(item))
        self._content_refusals.extend(restored_refusals)

    def clear_pending(self) -> None:
        self._queue.clear()

    @property
    def sequence(self) -> int:
        return self._sequence

    def restore_sequence(self, sequence: int) -> None:
        if sequence < 0 or self._queue:
            raise ValueError("Não é possível restaurar a sequência com fila pendente.")
        self._sequence = sequence

    @property
    def pending_count(self) -> int:
        return len(self._queue)
