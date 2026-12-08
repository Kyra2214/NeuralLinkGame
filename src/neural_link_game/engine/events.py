"""Barramento determinístico de eventos do mundo."""

import functools
import re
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


# ---------------------------------------------------------------------------
# Identificação segura de handlers e mensagens de erro (módulo 14)
# ---------------------------------------------------------------------------

def _handler_name(handler: EventHandler) -> str:
    """Identificação segura de um handler — nunca incorpora estado.

    Usa ``__qualname__`` quando existe e é texto (funções, métodos,
    classes) e, caso contrário, o ``__qualname__`` do tipo (instâncias
    chamáveis) ou do chamável embrulhado (``functools.partial``). O
    ``repr(handler)`` usado antes nestes pontos podia incorporar o estado
    do handler — inclusive dados secretos: o repr de um ``partial``
    inclui os argumentos vinculados, e o de uma instância chamável pode
    incluir qualquer atributo. O repr nunca é chamado aqui: nem o valor
    nem o efeito colateral entram no registro. O nome é determinístico
    (sem endereço de memória), então continua servindo para localizar o
    handler no retry — inclusive após restauração de snapshot, o que o
    repr com endereço não permitia.
    """
    qualname = getattr(handler, "__qualname__", None)
    if isinstance(qualname, str) and qualname:
        return qualname
    if isinstance(handler, functools.partial):
        wrapped = getattr(handler.func, "__qualname__", None)
        if isinstance(wrapped, str) and wrapped:
            return f"partial({wrapped})"
        return f"partial({type(handler.func).__qualname__})"
    return type(handler).__qualname__


def _structured_error_message(
    *,
    error_type: str,
    handler_name: str,
    event: WorldEvent,
    content_class: AccessClass,
) -> str:
    """Mensagem de erro de falha de handler — só metadados estruturados.

    Política de mensagens de erro (módulo 14): o texto livre da exceção
    (``str(exc)``) NUNCA entra num registro — nem aqui, nem na
    propriedade ``failures``, nem no snapshot, nem no retorno do retry.
    É texto não confiável: um handler pode lançar uma exceção que inclua
    coordenadas, conteúdo do payload, estado próprio ou qualquer dado de
    missão, e as regras de texto do módulo 01 não conseguem provar que o
    texto está limpo — elas redigem pares de coordenadas delimitados ou
    rotulados, mas um número isolado (``"goal_distance 307"``), uma
    coordenada sem delimitadores (``"137 211"``) ou uma palavra da
    denylist passam como PUBLIC. Redigir o texto seria, portanto, provar
    conteúdo com um classificador que não cobre o caso — por isso o texto
    é descartado, não redigido. O que é preservado (diagnóstico
    suficiente para localizar a falha): tipo da exceção, handler, nome do
    evento, sequência, tick, classe declarada e classe do conteúdo. O
    texto completo da exceção não é guardado em nenhum canal do
    barramento: não existe canal restrito seguro para ele (toda
    superfície que poderia guardá-lo — propriedade, snapshot, retorno de
    retry — é legível sem autorização), então nenhum é inventado; quem
    depura a falha do handler a reproduz no barramento vivo, onde a
    exceção é observável no ponto do raise.
    """
    return (
        f"{error_type} em {handler_name} ao entregar {event.name} "
        f"(sequência {event.sequence}, tick {event.tick}; "
        f"classe declarada {event.access_class.value}, "
        f"conteúdo {content_class.value})"
    )


def _refusal_message(
    *,
    declared_class: str,
    content_class: str,
    allowed_classes: tuple[str, ...],
) -> str:
    """Mensagem canônica de recusa de conteúdo — só rótulos de classe.

    A mensagem de recusa nunca incluiu conteúdo do evento: é construída
    só de rótulos (classe do conteúdo, classe declarada, conjunto
    permitido). O formato é o mesmo desde o módulo 10 — e é também o
    formato que :meth:`ContentRefusal.from_dict` sabe ler de snapshots
    legados — por isso a reconstrução na restauração é idempotente para
    registros bem formados e sanitiza registros artesanais.
    """
    return (
        f"conteúdo {content_class} excede a autorização do handler: "
        f"classe declarada {declared_class}; "
        f"handler permite {', '.join(allowed_classes)}"
    )


# Forma de um nome de handler seguro (qualname): segmentos identificadores
# ou ``<...>`` sem espaços (``<lambda>``, ``<locals>``), separados por
# ponto, opcionalmente embrulhado em ``partial(...)``. Um repr (ex.:
# ``"functools.partial(<function f at 0x...>, 137, 211)"`` ou
# ``"H(secret=(137, 211))"``) nunca tem essa forma — e é exatamente o que
# um snapshot legado pode trazer no campo ``handler_name``.
_HANDLER_NAME_SEGMENT = r"(?:[A-Za-z_][A-Za-z0-9_]*|<[^<>()\s]+>)"
_HANDLER_NAME_RE = re.compile(
    rf"{_HANDLER_NAME_SEGMENT}(?:\.{_HANDLER_NAME_SEGMENT})*"
)


def _handler_name_from_record(name: Any) -> str:
    """Nome de handler vindo de um snapshot — só vale com forma de qualname.

    A restauração não confia em texto livre do snapshot (módulo 14): um
    registro legado pode trazer no campo ``handler_name`` o repr do
    handler, com estado incorporado (argumentos de um ``partial``,
    atributos de uma instância). Se o nome não tem forma de qualname —
    com o embrulho ``partial(...)`` permitido — ele é substituído por
    ``"unknown"``: o registro perde o nome, não vaza o estado. Nomes
    qualname legítimos (inclusive ``<locals>``/``<lambda>``) são
    preservados, então o retry após restauração continua encontrando o
    handler.
    """
    if not isinstance(name, str):
        return "unknown"
    text = name.strip()
    while text.startswith("partial(") and text.endswith(")"):
        text = text[len("partial("):-1].strip()
    if text and _HANDLER_NAME_RE.fullmatch(text):
        return name.strip()
    return "unknown"


@dataclass(frozen=True, slots=True)
class DispatchFailure:
    """Falha recuperável de um destinatário específico de um evento.

    Guarda o evento inteiro porque o retry precisa reentregá-lo — por
    isso é um registro **interno e transitório** do barramento vivo
    (módulo 13): ele nunca é exposto sem redação. A propriedade
    :attr:`EventBus.failures`, o retorno de
    :meth:`EventBus.retry_failed` e :meth:`EventBus.failures_snapshot`
    só devolvem visões redigidas (conteúdo não-PUBLIC substituído por
    marcador) ou excluem a falha do snapshot; a restauração nunca
    ressuscita um payload secreto.

    A mensagem de erro é estruturada (módulo 14): tipo da exceção,
    handler, evento, sequência, tick e classes — nunca o texto livre da
    exceção (``str(exc)``), que pode incorporar segredo.
    """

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


@dataclass(frozen=True, slots=True)
class ContentRefusal:
    """Recusa de entrega por conteúdo — SÓ METADADOS (módulo 13).

    Ao contrário de :class:`DispatchFailure`, este registro **não tem
    campo de evento**: uma recusa nunca precisa reentregar nada, então
    não há motivo para guardar o payload. Nome do evento, sequência,
    tick, handler, classe declarada, classe do conteúdo, conjunto
    permitido e motivo são tudo o que a auditoria precisa — o payload
    (e a consequence) nunca entram no journal, no snapshot nem na
    restauração.
    """

    event_name: str
    sequence: int
    tick: int
    handler_name: str
    error_type: str
    error_message: str
    declared_class: str
    content_class: str
    allowed_classes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_name": self.event_name,
            "sequence": self.sequence,
            "tick": self.tick,
            "handler_name": self.handler_name,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "declared_class": self.declared_class,
            "content_class": self.content_class,
            "allowed_classes": list(self.allowed_classes),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ContentRefusal":
        """Reconstrói uma recusa a partir de metadados — nunca de payload.

        Aceita o formato novo (só metadados) e o formato legado do
        módulo 10, que embutia o evento inteiro sob ``"event"``: no
        caso legado, extraem-se apenas sequência, tick, nome e classe
        declarada do envelope e o payload/consequence são descartados —
        a restauração nunca ressuscita o segredo.

        A restauração também não confia no texto livre do snapshot
        (módulo 14): a mensagem é reconstruída a partir dos campos
        (classe declarada, classe do conteúdo, conjunto permitido) e o
        nome do handler só é mantido se tiver forma de qualname. Para
        registros bem formados a reconstrução é idempotente — o formato
        é o mesmo desde o módulo 10.
        """
        if not isinstance(data, Mapping):
            raise ValueError("Registro de recusa inválido.")
        try:
            event = data.get("event")
            if isinstance(event, Mapping):
                message = str(data.get("error_message", ""))
                content = re.search(r"conteúdo (\w+)", message)
                allowed = re.search(r"handler permite (.+)$", message)
                declared_class = str(event.get("access_class", "public"))
                content_class = content.group(1) if content else "unknown"
                allowed_classes = tuple(
                    item.strip() for item in allowed.group(1).split(",")
                ) if allowed else ()
                return cls(
                    event_name=str(data.get("event_name") or event.get("name")),
                    sequence=int(event.get("sequence", 0)),
                    tick=int(event.get("tick", 0)),
                    handler_name=_handler_name_from_record(data.get("handler_name", "")),
                    error_type=str(data.get("error_type", "ContentRefused")),
                    error_message=_refusal_message(
                        declared_class=declared_class,
                        content_class=content_class,
                        allowed_classes=allowed_classes,
                    ),
                    declared_class=declared_class,
                    content_class=content_class,
                    allowed_classes=allowed_classes,
                )
            declared_class = str(data["declared_class"])
            content_class = str(data["content_class"])
            allowed_classes = tuple(
                str(item) for item in data.get("allowed_classes", ())
            )
            return cls(
                event_name=str(data["event_name"]),
                sequence=int(data["sequence"]),
                tick=int(data["tick"]),
                handler_name=_handler_name_from_record(data.get("handler_name", "")),
                error_type=str(data.get("error_type", "ContentRefused")),
                error_message=_refusal_message(
                    declared_class=declared_class,
                    content_class=content_class,
                    allowed_classes=allowed_classes,
                ),
                declared_class=declared_class,
                content_class=content_class,
                allowed_classes=allowed_classes,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Registro de recusa inválido.") from exc


def _redacted_event(event: WorldEvent) -> WorldEvent:
    """Visão legível de um evento sem expor conteúdo não-PUBLIC.

    Cada metade (payload, consequence) é redigida **independentemente**:
    só a metade cuja classe própria não é PUBLIC vira o marcador
    ``{"redacted": True}`` — uma metade PUBLIC legítima continua visível.
    Identidade (sequence, tick, nome, ids, classe declarada, provenance)
    é preservada: é metadado, não conteúdo.
    """
    payload = event.payload
    if _content_class(WorldEvent(
        event.sequence, event.tick, event.name, dict(payload),
        access_class=event.access_class,
    )) is not AccessClass.PUBLIC:
        payload = {"redacted": True}
    consequence = event.consequence
    if consequence is not None and _content_class(WorldEvent(
        event.sequence, event.tick, event.name, dict(consequence),
        access_class=event.access_class,
    )) is not AccessClass.PUBLIC:
        consequence = {"redacted": True}
    if payload is event.payload and consequence is event.consequence:
        return event
    return WorldEvent(
        event.sequence, event.tick, event.name, dict(payload),
        experiment_id=event.experiment_id, episode_id=event.episode_id,
        actor_id=event.actor_id, target_id=event.target_id,
        decision_id=event.decision_id, action_id=event.action_id,
        consequence=None if consequence is None else dict(consequence),
        access_class=event.access_class, schema_version=event.schema_version,
        provenance=event.provenance,
    )


def _failure_view(failure: DispatchFailure) -> DispatchFailure:
    """Visão legível de uma falha: mesmo registro, evento redigido."""
    return DispatchFailure(
        event=_redacted_event(failure.event),
        event_name=failure.event_name, handler_name=failure.handler_name,
        error_type=failure.error_type, error_message=failure.error_message,
    )


def _failure_from_dict(item: Any) -> DispatchFailure:
    """Reconstrói um :class:`DispatchFailure` de um registro de journal.

    A restauração não confia no texto livre do snapshot (módulo 14):
    registros legados trazem ``error_message`` com o texto cru da
    exceção (``str(exc)``) e ``handler_name`` com o repr do handler —
    ambos podem carregar segredo. A mensagem é reconstruída a partir dos
    metadados do registro (tipo, handler, evento, classes) e o nome do
    handler só é mantido se tiver forma de qualname; o texto armazenado
    é descartado.
    """
    if not isinstance(item, Mapping):
        raise ValueError("Registro de falha inválido.")
    event = WorldEvent.from_dict(item.get("event", {}))
    handler_name = _handler_name_from_record(item.get("handler_name", ""))
    error_type = str(item["error_type"])
    return DispatchFailure(
        event=event, event_name=str(item["event_name"]),
        handler_name=handler_name, error_type=error_type,
        error_message=_structured_error_message(
            error_type=error_type, handler_name=handler_name, event=event,
            content_class=_content_class(event),
        ),
    )


def _refusal_from_dict(item: Any) -> ContentRefusal:
    """Reconstrói um :class:`ContentRefusal` de um registro de journal."""
    if not isinstance(item, Mapping):
        raise ValueError("Registro de recusa inválido.")
    return ContentRefusal.from_dict(item)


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
        # Recusas de conteúdo (módulo 10, corrigidas no módulo 13): entregas
        # bloqueadas porque a classe do conteúdo excede o conjunto permitido
        # do handler. Não são falhas de handler e nunca entram no journal de
        # retry — ficam num journal próprio de SÓ METADADOS
        # (:class:`ContentRefusal`, sem campo de evento): uma recusa nunca
        # precisa reentregar nada, então não há motivo para guardar o
        # payload. O módulo 10 guardava o WorldEvent inteiro no registro e
        # o serializava no snapshot — o segredo ia parar no journal
        # externo e sobrevivia à restauração.
        self._content_refusals: list[ContentRefusal] = []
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
            # Registro de recusa SÓ METADADOS (módulo 13): nome, sequência,
            # tick, handler, classe declarada, classe do conteúdo, conjunto
            # permitido e motivo — nunca o payload nem a consequence. O
            # módulo 10 appendava aqui um DispatchFailure com o WorldEvent
            # inteiro, e o segredo vazava pelo journal, pelo snapshot e
            # pela restauração.
            self._content_refusals.append(ContentRefusal(
                event_name=event.name,
                sequence=event.sequence,
                tick=event.tick,
                handler_name=_handler_name(handler),
                error_type="ContentRefused",
                error_message=_refusal_message(
                    declared_class=event.access_class.value,
                    content_class=content_class.value,
                    allowed_classes=tuple(sorted(item.value for item in allowed)),
                ),
                declared_class=event.access_class.value,
                content_class=content_class.value,
                allowed_classes=tuple(sorted(item.value for item in allowed)),
            ))
            return
        try:
            handler(event)
        except Exception as exc:  # noqa: BLE001 - falha é registrada para retry explícito
            # Mensagem estruturada (módulo 14): o texto livre da exceção
            # nunca entra no registro — ver
            # :func:`_structured_error_message`.
            handler_name = _handler_name(handler)
            self._failures.append(DispatchFailure(
                event=event,
                event_name=event.name,
                handler_name=handler_name,
                error_type=type(exc).__name__,
                error_message=_structured_error_message(
                    error_type=type(exc).__name__,
                    handler_name=handler_name,
                    event=event,
                    content_class=content_class,
                ),
            ))

    @property
    def failures(self) -> tuple[DispatchFailure, ...]:
        """Falhas de handler pendentes de retry — visão LEGÍVEL (módulo 13).

        A fila interna de retry guarda o evento inteiro (o retry precisa
        reentregá-lo), mas esta propriedade só devolve visões redigidas:
        cada metade do evento (payload, consequence) cuja classe própria
        não é PUBLIC vira o marcador ``{"redacted": True}``. O segredo
        nunca sai pela propriedade — e o retry continua usando a fila
        interna, intacta.
        """
        return tuple(_failure_view(item) for item in self._failures)

    @property
    def content_refusals(self) -> tuple[ContentRefusal, ...]:
        """Recusas de entrega por conteúdo (módulo 10, corrigidas no 13).

        Cada registro é um :class:`ContentRefusal` — SÓ METADADOS, sem
        campo de evento: ``error_type == "ContentRefused"``, com nome,
        sequência, tick, handler, classe declarada, classe do conteúdo e
        conjunto permitido. Não é erro de handler, não gera retry e nunca
        vira exceção — é o journal de auditoria da verificação de
        conteúdo. O módulo 10 registrava aqui o WorldEvent inteiro; o
        módulo 13 removeu o campo de evento do registro.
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
                          if _handler_name(item[0]) == failure.handler_name), None)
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
        # O retorno é a visão LEGÍVEL das falhas restantes (módulo 13):
        # eventos redigidos como na propriedade ``failures`` — o retry
        # devolveu o evento inteiro só ao handler, nunca ao chamador.
        return tuple(_failure_view(item) for item in remaining) + tuple(
            _failure_view(item) for item in self._failures
        )

    def failures_snapshot(self) -> dict[str, Any]:
        """Exporta falhas pendentes para um journal externo e recuperável.

        Inclui também as recusas de conteúdo (módulo 10), sob a chave
        ``content_refusals`` — registros SÓ METADADOS desde o módulo 13,
        sem campo de evento. São registros de auditoria, não entradas de
        retry, e por isso ficam separados de ``failures``.

        Fronteira de confiança (módulo 13): o snapshot é um journal
        externo e persistido, legível sem autorização — por isso só
        carrega o evento inteiro quando o conteúdo é PUBLIC. Falhas cujo
        conteúdo não é PUBLIC são **excluídas** do snapshot e contadas em
        ``excluded_secret_failures``: o retry dessas exige o barramento
        vivo (a fila interna de retry, transitória em memória); um
        snapshot nunca é um canal de retry para conteúdo secreto, e a
        restauração nunca ressuscita um payload secreto.
        """
        public_failures: list[dict[str, Any]] = []
        excluded = 0
        for item in self._failures:
            if _content_class(item.event) is AccessClass.PUBLIC:
                public_failures.append(item.to_dict())
            else:
                excluded += 1
        return {
            "schema_version": 1,
            "failures": public_failures,
            "content_refusals": [item.to_dict() for item in self._content_refusals],
            "excluded_secret_failures": excluded,
        }

    def restore_failures_snapshot(self, data: Mapping[str, Any]) -> None:
        """Restaura falhas sem apagá-las; handlers são resolvidos apenas no retry.

        Restaura também as recusas de conteúdo (módulo 10) quando o snapshot
        as traz; snapshots antigos, sem a chave, continuam válidos.

        Fronteira de confiança (módulo 13): um registro de falha cujo
        conteúdo não é PUBLIC é **descartado** na restauração — snapshots
        legados do módulo 10 (ou artesanais) podem trazer o evento inteiro
        com payload secreto; a restauração nunca o ressuscita num registro
        legível nem numa entrada retryável. O mesmo vale para recusas no
        formato legado: o payload embutido é descartado e só os metadados
        sobrevivem (ver :meth:`ContentRefusal.from_dict`).
        """
        if not isinstance(data, Mapping) or data.get("schema_version") != 1:
            raise ValueError("Journal de falhas do EventBus incompatível.")
        restored: list[DispatchFailure] = []
        for item in data.get("failures", ()):
            failure = _failure_from_dict(item)
            if _content_class(failure.event) is AccessClass.PUBLIC:
                restored.append(failure)
        self._failures.extend(restored)
        restored_refusals: list[ContentRefusal] = []
        for item in data.get("content_refusals", ()):
            restored_refusals.append(_refusal_from_dict(item))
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
