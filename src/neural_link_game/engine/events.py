"""Barramento determinístico de eventos do mundo."""

import functools
import re
import uuid
from collections import deque
from dataclasses import dataclass, fields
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


# ---------------------------------------------------------------------------
# Papel de avaliador (módulo 23)
#
# Até o módulo 22, a "autorização" era um conjunto autodeclarado:
# qualquer código em processo que segurasse o bus/o mundo montava
# ``frozenset(AccessClass)`` e recebia o evento secreto integral
# (C1/C2/D2) ou assinava DEBUG/MISSION_SECRET (D3). Um conjunto é um
# valor público — montável por qualquer importador — e por isso era uma
# chave-mestra ao alcance de todos.
#
# A autorização para acesso total passa a ser um PAPEL, não um conjunto:
# :class:`EvaluatorAuthorization` é uma capability selada — só
# :func:`issue_evaluator_authorization` a constrói, e o construtor recusa
# qualquer token que não seja o token privado deste módulo. O conjunto
# declarado (``allowed_access``) continua dizendo O QUÊ o portador pode
# receber; a capability diz QUEM ele é. Sem ela, o teto efetivo de
# qualquer leitura/assinatura é PUBLIC: um detentor comum que declare
# FULL recebe visões redigidas, não o evento integral; assinar
# DEBUG/MISSION_SECRET sem ela é recusado.
#
# Limite honesto: em Python não há privacidade real — um código em
# processo determinado pode importar o emissor e cunhar a capability, ou
# ler atributos privados. O que a capability fecha é a
# AUTO-autorização pela API pública: ela não é mais expressável com
# valores públicos (``frozenset(AccessClass)``), exige importar
# explicitamente o emissor do avaliador, e cada portador é auditável
# (``grep issue_evaluator_authorization`` mostra todos). A fronteira do
# processo (C3) continua documentada nos módulos 13–15/17/20.
# ---------------------------------------------------------------------------
_EVALUATOR_TOKEN = object()


class EvaluatorAuthorization:
    """Capability selada do papel de avaliador (módulo 23).

    Só :func:`issue_evaluator_authorization` constrói uma instância
    válida: o construtor recusa qualquer token que não seja o token
    privado deste módulo. A instância não carrega nenhum dado além do
    próprio papel — não é identidade, não expira e não é revogável
    (a revogação é a re-assinatura com conjunto menor, módulo 15).
    """

    __slots__ = ("_token",)

    def __init__(self, token: object) -> None:
        if token is not _EVALUATOR_TOKEN:
            raise ValueError(
                "EvaluatorAuthorization só pode ser emitida por "
                "issue_evaluator_authorization()."
            )
        self._token = token

    def __copy__(self) -> "EvaluatorAuthorization":
        # A capability é um papel, não um valor: uma cópia do detentor
        # legítimo continua sendo a mesma capability. Sem isto, o
        # ``deepcopy`` de um World/EventBus (retomada de experimento)
        # copiaria o token e a cópia deixaria de ser reconhecida.
        return self

    def __deepcopy__(self, _memo: dict[int, Any]) -> "EvaluatorAuthorization":
        return self

    def __reduce__(self) -> tuple[Any, tuple[()]]:
        # Idem para o pickle: a retomada de experimento serializa a
        # população inteira (mundos e barramentos incluídos). O unpickle
        # re-emite a capability a partir do token do módulo — a mesma
        # identidade, não uma nova autoridade: quem despickla já executa
        # código arbitrário (o pickle não é fronteira de segurança), e
        # só quem já detinha a capability a recupera.
        return (issue_evaluator_authorization, ())


def issue_evaluator_authorization() -> EvaluatorAuthorization:
    """Emite a capability do papel de avaliador.

    Quem emite é o avaliador: o ``World`` (para o seu próprio despacho
    interno), o ``EpisodeRunner`` (para si e para os sistemas que
    constrói) e os serviços do operador (``LiveRun``). Cérebros, sensores
    e plugins NÃO recebem a capability na construção — é por isso que a
    auto-autorização deixa de ser expressável pela API pública.
    """
    return EvaluatorAuthorization(_EVALUATOR_TOKEN)


def is_evaluator_authorization(value: Any) -> bool:
    """True só para uma capability genuína do avaliador."""
    return (
        isinstance(value, EvaluatorAuthorization)
        and value._token is _EVALUATOR_TOKEN
    )


def _requires_evaluator(allowed: frozenset[AccessClass]) -> bool:
    """True quando o conjunto declarado pede alguma classe acima de PUBLIC."""
    return any(
        _CLASS_RANK[item] > _CLASS_RANK[AccessClass.PUBLIC] for item in allowed
    )


# Campos identificadores do envelope (módulo 19): os campos de
# :class:`WorldEvent` que identificam o experimento, o episódio, os
# participantes e a cadeia de decisão/ação — e que, por isso, precisam de
# classificação explícita por VALOR (ver
# :func:`neural_link_game.memory.access_policy.classify_identifier`).
# ``sequence``/``tick``/``name``/``access_class``/``schema_version`` não
# estão aqui: são metadados ordinais ou de controle, PUBLIC por desenho
# (ver :func:`_redacted_event`). ``provenance`` é classificada entrada a
# entrada, não como campo único.
ENVELOPE_IDENTIFIER_FIELDS = (
    "experiment_id",
    "episode_id",
    "actor_id",
    "target_id",
    "decision_id",
    "action_id",
    # Módulo 27 (C-1): o destinatário do conteúdo INDIVIDUAL.
    "recipient_id",
)

# Marcador de uma entrada de provenance redigida (módulo 19): a entrada
# continua presente — a posição e a existência do produtor ficam visíveis
# para correlação — mas o nome do produtor secreto é substituído. O
# marcador classifica como PUBLIC (:func:`classify_identifier`), então a
# redação é idempotente. Identificadores escalares redigidos viram
# ``None`` (o valor de "ausente" que os campos já admitem).
REDACTED_IDENTIFIER = "[redacted]"


# Retenção da fila de retry (módulo 15): um evento de conteúdo não-PUBLIC
# não pode ficar retido indefinidamente na fila interna — o segredo só
# permanece em memória enquanto houver uma entrega autorizada plausível.
# A falha secreta é descartada (com registro SÓ METADADOS, ver
# :class:`SecretFailureDrop`) quando o handler some, quando a autorização
# se perde, ou quando acumula este número de tentativas de entrega
# falhadas (a falha inicial conta como tentativa 1: o handler recebe 3
# entregas no total). Falhas de conteúdo PUBLIC não têm teto: não
# carregam segredo, e o retry após restore/re-assinatura precisa
# continuar funcionando.
_MAX_SECRET_FAILURE_ATTEMPTS = 3

# Módulo 38 (a): teto do registo de descartes de falhas secretas. Cada
# descarte appenda um SecretFailureDrop (só metadados — sem segredo), e a
# lista crescia sem teto ao longo da vida do bus: um registo morto não
# precisa de ser guardado para sempre. O teto é um anel de retenção
# (mantêm-se os 1000 descartes mais recentes); o retry não depende dele
# (a falha já saiu de ``_failures``) e o snapshot/restauração respeitam o
# mesmo teto. Falhas PUBLIC retidas em ``_failures`` continuam sem teto
# de contagem (módulo 29): são retryáveis por desenho.
_MAX_DROPPED_SECRET_FAILURES = 1000

# Motivos de descarte de falha secreta (módulo 15): handler ausente no
# retry, autorização perdida entre a falha e o retry, tentativas
# esgotadas. "unknown" é o valor sanitizado para registros artesanais.
_DROP_HANDLER_MISSING = "handler_missing"
_DROP_AUTHORIZATION_LOST = "authorization_lost"
_DROP_ATTEMPTS_EXHAUSTED = "attempts_exhausted"
_DROP_REASONS = frozenset({
    _DROP_HANDLER_MISSING, _DROP_AUTHORIZATION_LOST, _DROP_ATTEMPTS_EXHAUSTED,
})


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
    # Módulo 27 (C-1): a quem o conteúdo INDIVIDUAL se destina — a regra
    # owner==recipient do módulo 09, agora no envelope do bus. ``None``
    # significa "sem destinatário declarado": o evento INDIVIDUAL só é
    # entregue ao auditor (assinatura com capability e sem recipient).
    # Último campo por compatibilidade: construções posicionais existentes
    # (sequence, tick, name, payload) não mudam.
    recipient_id: str | None = None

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

    def __repr__(self) -> str:
        """Representação legível — nunca expõe conteúdo não-PUBLIC.

        O ``__repr__`` gerado pelo dataclass incluía o payload e a
        consequence completos: qualquer ``repr(event)`` / ``str(event)``
        — log, depuração, ``print`` da fila interna — expunha o segredo
        (módulo 15). A representação agora é a visão redigida
        (:func:`_redacted_event`): cada metade cujo conteúdo não é PUBLIC
        vira o marcador ``{"redacted": True}``; metade PUBLIC, identidade
        e classe declarada continuam visíveis. É a mesma redação por
        metade da propriedade ``failures`` (módulo 13). A redação é
        avaliada no momento da chamada, então um evento reclassificado
        depois (a política do módulo 01 é a mesma aqui) tem o repr
        coerente com a classe atual do conteúdo.
        """
        view = _redacted_event(self)
        parts = ", ".join(
            f"{field.name}={getattr(view, field.name)!r}" for field in fields(view)
        )
        return f"{type(view).__name__}({parts})"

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
            # Módulo 27 (C-1): o destinatário viaja no envelope serializado
            # (journal/snapshot); dicionários legados sem a chave lêem None.
            "recipient_id": self.recipient_id,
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
                recipient_id=data.get("recipient_id"),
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


# Classificador de identificadores (módulo 19): a importação é preguiçosa
# pelo mesmo motivo de ``_classify_payload`` acima (circularidade com
# ``memory.access_policy``). A função é resolvida uma vez e reutilizada.
_classify_identifier: Callable[[Any], AccessClass] | None = None


def _identifier_class(value: Any) -> AccessClass:
    """Classe de um valor de identificador de envelope (módulo 19).

    Reutiliza :func:`neural_link_game.memory.access_policy.classify_identifier`:
    opaco é PUBLIC; valor que codifica coordenadas ou denota o segredo da
    missão é MISSION_SECRET. Não existe segunda classificação aqui.
    """
    global _classify_identifier
    if _classify_identifier is None:
        from neural_link_game.memory.access_policy import classify_identifier

        _classify_identifier = classify_identifier
    return _classify_identifier(value)


def _envelope_class(event: WorldEvent) -> AccessClass:
    """Classe mais restritiva dos identificadores do envelope (módulo 19).

    É o máximo da classe de cada identificador (``experiment_id``,
    ``episode_id``, ``actor_id``, ``target_id``, ``decision_id``,
    ``action_id`` — ver :data:`ENVELOPE_IDENTIFIER_FIELDS`) e de cada
    entrada de ``provenance``: um único identificador que codifique o
    segredo classifica o envelope inteiro. Identificador ausente (``None``)
    é PUBLIC. O nome do evento, a sequência e o tick NÃO entram aqui: são
    PUBLIC por desenho (ver :func:`_redacted_event`).
    """
    classes = [
        _identifier_class(getattr(event, field))
        for field in ENVELOPE_IDENTIFIER_FIELDS
    ]
    classes.extend(_identifier_class(entry) for entry in event.provenance)
    return max(classes, key=_CLASS_RANK.__getitem__)


def envelope_class(event: WorldEvent) -> AccessClass:
    """Classe mais restritiva dos identificadores do envelope (módulo 19).

    Versão pública de :func:`_envelope_class`, para diagnóstico e
    auditoria: a classe do envelope é a que decide, junto com a classe do
    conteúdo, o que um leitor não autorizado pode ver (ver
    :func:`authorized_event_view`).
    """
    return _envelope_class(event)


def _effective_class(event: WorldEvent) -> AccessClass:
    """Classe efetiva de um evento para decisões de entrega e retenção (módulo 19).

    É o máximo entre a classe do CONTEÚDO (payload + consequence, módulos
    01/10) e a classe do ENVELOPE (identificadores + provenance): o
    identificador viaja no mesmo envelope que o conteúdo, então um handler
    — ou um leitor direto — só recebe o evento inteiro quando está
    autorizado para os dois. Antes deste módulo só o conteúdo decidia:
    um evento PUBLIC com ``target_id="cell:137:211"`` era entregue inteiro
    a qualquer handler PUBLIC e aparecia em claro em todas as visões
    redigidas, no journal e na gravação. A classe efetiva é também a
    classe registrada nas recusas de conteúdo e nas mensagens de erro
    estruturadas quando o bloqueio vem do envelope — é a classe que
    excedeu o teto, não um rótulo de onde o segredo mora.
    """
    content = _content_class(event)
    envelope = _envelope_class(event)
    if _CLASS_RANK[content] >= _CLASS_RANK[envelope]:
        return content
    return envelope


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
    evento, sequência, tick, classe declarada e classe efetiva — o máximo
    entre a classe do conteúdo e a classe do envelope (módulo 19): a
    classe registrada é a que governa a entrega, não um rótulo de onde o
    segredo mora. O texto completo da exceção não é guardado em nenhum
    canal do barramento: não existe canal restrito seguro para ele (toda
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

    A serialização e a representação (módulo 15) também são redigidas:
    :meth:`to_dict` e :meth:`__repr__` expõem o evento pela visão
    redigida (:func:`_redacted_event`) — o registro interno era a última
    superfície serializável com o evento inteiro.

    ``attempts`` (módulo 15) conta as tentativas de entrega falhadas
    deste registro (1 na falha inicial, +1 a cada retry falhado): é o
    contador da política de retenção — falhas de conteúdo não-PUBLIC
    são descartadas ao atingir ``_MAX_SECRET_FAILURE_ATTEMPTS``.
    """

    event: WorldEvent
    event_name: str
    handler_name: str
    error_type: str
    error_message: str
    attempts: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialização do registro — o evento é redigido (módulo 15).

        O evento é serializado pela visão redigida
        (:func:`_redacted_event`), a mesma da propriedade ``failures``:
        nenhuma serialização do registro expõe conteúdo não-PUBLIC. Para
        falhas de conteúdo PUBLIC a serialização continua fiel (nada é
        redigido) — o snapshot e a restauração não mudam. O ``to_dict``
        do registro interno era a última superfície serializável com o
        evento inteiro: quem lesse o registro — ou o alimentasse num
        snapshot artesanal — via o segredo.
        """
        return {
            "event": _redacted_event(self.event).to_dict(),
            "event_name": self.event_name,
            "handler_name": self.handler_name,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "attempts": self.attempts,
        }

    def __repr__(self) -> str:
        """Representação legível — o evento aparece redigido (módulo 15).

        O ``__repr__`` gerado pelo dataclass incluía o evento inteiro:
        ``repr(failure)`` expunha o payload secreto. A representação
        agora é a da visão redigida (:func:`_failure_view`), com o mesmo
        formato de campos do dataclass.
        """
        view = _failure_view(self)
        parts = ", ".join(
            f"{field.name}={getattr(view, field.name)!r}" for field in fields(view)
        )
        return f"{type(view).__name__}({parts})"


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


@dataclass(frozen=True, slots=True)
class SecretFailureDrop:
    """Descarte de uma falha de conteúdo não-PUBLIC — SÓ METADADOS (módulo 15).

    Contrapartida diagnóstica da política de retenção da fila de retry:
    quando uma falha secreta é descartada — handler ausente no retry,
    autorização perdida entre a falha e o retry, ou tentativas esgotadas
    — o barramento registra SÓ ISTO: nome do evento, sequência, tick,
    handler, classe do conteúdo, motivo e número de tentativas. O payload
    nunca entra no registro (como :class:`ContentRefusal`, não há campo
    de evento): o descarte é observável sem ressuscitar o segredo. Os
    registros sobrevivem ao snapshot/restauração (chave
    ``dropped_secret_failures``) e snapshots antigos, sem a chave,
    continuam válidos.
    """

    event_name: str
    sequence: int
    tick: int
    handler_name: str
    content_class: str
    reason: str
    attempts: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_name": self.event_name,
            "sequence": self.sequence,
            "tick": self.tick,
            "handler_name": self.handler_name,
            "content_class": self.content_class,
            "reason": self.reason,
            "attempts": self.attempts,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SecretFailureDrop":
        """Reconstrói um registro de descarte — só metadados, sem payload.

        A restauração não confia no texto livre do snapshot (módulo 14):
        o nome do handler só é mantido se tiver forma de qualname e um
        motivo desconhecido vira ``"unknown"`` — o registro é sanitizado,
        não descartado.
        """
        if not isinstance(data, Mapping):
            raise ValueError("Registro de descarte inválido.")
        try:
            reason = str(data.get("reason") or "unknown")
            if reason not in _DROP_REASONS:
                reason = "unknown"
            return cls(
                event_name=str(data["event_name"]),
                sequence=int(data["sequence"]),
                tick=int(data["tick"]),
                handler_name=_handler_name_from_record(data.get("handler_name", "")),
                content_class=str(data["content_class"]),
                reason=reason,
                attempts=max(0, int(data["attempts"])),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Registro de descarte inválido.") from exc


def _redacted_event(event: WorldEvent) -> WorldEvent:
    """Visão legível de um evento sem expor conteúdo nem identidade secreta.

    Cada metade (payload, consequence) é redigida **independentemente**:
    só a metade cuja classe própria não é PUBLIC vira o marcador
    ``{"redacted": True}`` — uma metade PUBLIC legítima continua visível.
    Os identificadores do envelope são redigidos **por valor**
    (módulo 19): um identificador opaco continua visível; um
    identificador que codifica o segredo (coordenadas ou rótulo que
    denota B) vira ``None`` (campos escalares) ou o marcador
    :data:`REDACTED_IDENTIFIER` (entradas de provenance).

    Classificação explícita de cada campo do envelope (módulo 19):

    - ``sequence``, ``tick``: PUBLIC — ordinais de ordem e tempo,
      necessários à correlação e ao diagnóstico; sozinhos não codificam
      posição. Residual documentado: ordem e tempo dos eventos ficam
      visíveis; o *onde* é redigido.
    - ``name``: PUBLIC por desenho — o fluxo de controle decide pelo
      nome (``entity.died`` falha a fase, ``collision.resolved`` conta
      contato); revela *que* algo aconteceu, não *onde* (residual
      aceito desde os módulos 17/18, como o escalar +2 de vitória).
    - ``experiment_id``, ``episode_id``: PUBLIC quando opacos — são os
      rótulos de escopo que permitem verificar o isolamento entre
      experimentos; um valor que codifique o segredo é redigido.
    - ``actor_id``, ``target_id``, ``decision_id``, ``action_id``,
      ``recipient_id``: PUBLIC quando opacos (identidade do indivíduo,
      do alvo, da cadeia decisão→ação e do destinatário, necessárias à
      correlação e à auditoria); MISSION_SECRET quando o valor codifica
      coordenadas ou denota B.
    - ``provenance``: cada entrada é classificada separadamente — uma
      origem opaca (``"world"``, ``"neural-output"``) fica visível; uma
      origem que denota o segredo (``"GoalVectorSensor"``) é substituída
      pelo marcador, sem apagar as demais.
    - ``access_class``, ``schema_version``: PUBLIC — o rótulo declarado
      e a versão do esquema são metadados da política, não conteúdo.

    A redação é avaliada no momento da chamada, então um evento
    reclassificado depois tem a visão coerente com a classe atual.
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
    redacted_ids: dict[str, Any] = {}
    for field in ENVELOPE_IDENTIFIER_FIELDS:
        value = getattr(event, field)
        if value is not None and _identifier_class(value) is not AccessClass.PUBLIC:
            redacted_ids[field] = None
    provenance = tuple(
        REDACTED_IDENTIFIER
        if _identifier_class(entry) is not AccessClass.PUBLIC
        else entry
        for entry in event.provenance
    )
    if (
        payload is event.payload
        and consequence is event.consequence
        and not redacted_ids
        and provenance == event.provenance
    ):
        return event
    return WorldEvent(
        event.sequence, event.tick, event.name, dict(payload),
        experiment_id=redacted_ids.get("experiment_id", event.experiment_id),
        episode_id=redacted_ids.get("episode_id", event.episode_id),
        actor_id=redacted_ids.get("actor_id", event.actor_id),
        target_id=redacted_ids.get("target_id", event.target_id),
        decision_id=redacted_ids.get("decision_id", event.decision_id),
        action_id=redacted_ids.get("action_id", event.action_id),
        consequence=None if consequence is None else dict(consequence),
        access_class=event.access_class, schema_version=event.schema_version,
        provenance=provenance,
        recipient_id=redacted_ids.get("recipient_id", event.recipient_id),
    )


def redacted_event(event: WorldEvent) -> WorldEvent:
    """Visão legível de um evento — redação por metade (módulo 16).

    É a mesma visão que :func:`_redacted_event` já aplicava à propriedade
    ``failures``, ao ``to_dict``/``__repr__`` de ``DispatchFailure`` e ao
    ``__repr__`` de ``WorldEvent`` (módulos 13/15): cada metade (payload,
    consequence) cuja classe de CONTEÚDO não é PUBLIC vira o marcador
    ``{"redacted": True}``; identidade opaca e classe declarada são
    preservadas — e, desde o módulo 19, identificadores que codificam o
    segredo são redigidos (``None`` nos campos escalares, marcador nas
    entradas de provenance). Exposta publicamente para que a gravação de
    episódios (:mod:`neural_link_game.engine.recording`) persista a mesma
    visão que o journal já devolvia — uma só política, sem segunda
    classificação.
    """
    return _redacted_event(event)


def normalize_allowed_access(
    allowed_access: frozenset[AccessClass] | set[AccessClass] | None,
) -> frozenset[AccessClass]:
    """Normaliza e valida um conjunto de autorização declarado.

    ``None`` é o padrão fechado (só PUBLIC, como ``subscribe`` sem
    ``allowed_access``). Qualquer outro valor precisa ser um conjunto
    não vazio de ``AccessClass`` — um conjunto vazio, uma string solta
    ou um membro que não é ``AccessClass`` é erro do chamador, não
    autorização. A validação é ansiosa: quem valida só ao encontrar o
    primeiro evento aceitaria silenciosamente uma autorização inválida
    num tick sem eventos.
    """
    if allowed_access is None:
        return frozenset({AccessClass.PUBLIC})
    allowed = frozenset(allowed_access)
    if not allowed or any(not isinstance(item, AccessClass) for item in allowed):
        raise ValueError("allowed_access deve ser um conjunto não vazio de AccessClass.")
    return allowed


def authorized_event_view(
    event: WorldEvent,
    allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
    authorization: EvaluatorAuthorization | None = None,
) -> WorldEvent:
    """Visão autorizada de um evento no ponto de acesso (módulo 17).

    É a regra de entrega do :meth:`EventBus._deliver` aplicada a um
    leitor direto de eventos — a mesma regra que já decide o que um
    handler do barramento recebe (módulos 06 e 10), reutilizada aqui
    para que ``World.recent_events`` não seja um segundo sistema de
    autorização:

    - sem declaração explícita, o leitor só recebe conteúdo PUBLIC
      (padrão fechado, como ``subscribe`` sem ``allowed_access``);
    - o evento é devolvido inteiro somente quando a classe DECLARADA
      está no conjunto permitido **e** a classe EFETIVA — o máximo
      entre a classe do CONTEÚDO e a classe do ENVELOPE (módulo 19:
      identificadores e provenance) — não excede o teto do conjunto;
    - fora disso, o leitor recebe a visão redigida por metade
      (:func:`redacted_event`): o evento continua visível — nome,
      sequência, tick, ids opacos e classe declarada — mas cada metade
      cujo conteúdo não é PUBLIC vira o marcador ``{"redacted": True}``
      e cada identificador que codifica o segredo vira ``None`` (ou o
      marcador, na provenance).

    Módulo 23 — o conjunto declarado deixou de ser a autorização: ele
    diz O QUÊ o leitor pede, mas só a capability do avaliador
    (``authorization=``) autoriza conteúdo acima de PUBLIC. Sem ela, o
    teto efetivo é PUBLIC — um detentor comum que declare FULL recebe
    visões redigidas, não o evento integral (C2/D2). É por isso que o
    ``ContactSensor`` continua funcionando sem capability: ele só consome
    eventos de conteúdo PUBLIC (``entity.died``/``collision.resolved``
    pelo nome e por ids); o conjunto {RESTRICTED, MISSION_SECRET} que
    ele declara continua valendo como filtro de classe declarada, e o
    conteúdo secreto continua redigido. O avaliador apresenta a
    capability e mantém o teto do conjunto declarado.

    A redação é por CONTEÚDO, não por rótulo: um evento declarado
    MISSION_SECRET com conteúdo PUBLIC continua visível (o conteúdo é
    que decide, módulos 01/09), e um evento declarado PUBLIC com
    conteúdo secreto é redigido (módulo 10). Por isso a visão redigida
    de um evento de conteúdo PUBLIC é o próprio evento — a classe
    declarada barra a entrega INTEGRA, não a visibilidade do conteúdo
    público, exatamente como nas superfícies legíveis dos módulos
    13/15/16 (o snapshot do journal inclui falhas de conteúdo PUBLIC
    com o ``to_dict`` integral). O evento nunca some: leitores que
    decidem fluxo pelo nome (``entity.died`` falha a fase,
    ``collision.resolved`` conta contato) continuam vendo que algo
    aconteceu — o que some é o conteúdo secreto, não o fato.
    """
    allowed = normalize_allowed_access(allowed_access)
    max_allowed = max(allowed, key=_CLASS_RANK.__getitem__)
    effective = _effective_class(event)
    if (
        event.access_class in allowed
        and (
            effective is AccessClass.PUBLIC
            or (
                is_evaluator_authorization(authorization)
                and _CLASS_RANK[effective] <= _CLASS_RANK[max_allowed]
            )
        )
    ):
        return event
    return _redacted_event(event)


def _failure_view(failure: DispatchFailure) -> DispatchFailure:
    """Visão legível de uma falha: mesmo registro, evento redigido."""
    return DispatchFailure(
        event=_redacted_event(failure.event),
        event_name=failure.event_name, handler_name=failure.handler_name,
        error_type=failure.error_type, error_message=failure.error_message,
        attempts=failure.attempts,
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
            # Classe efetiva (módulo 19): a mensagem registra a classe que
            # governa a entrega — conteúdo ou envelope, a mais restritiva.
            content_class=_effective_class(event),
        ),
        # Contador de tentativas (módulo 15): registros legados, sem a
        # chave, voltam com 0 — o teto de retenção passa a contar do
        # restore em diante.
        attempts=max(0, int(item.get("attempts", 0))),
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
        # Por evento: (handler, classes de acesso que o handler pode
        # receber, capability do avaliador apresentada na assinatura).
        # A autorização é decidida no ponto de acesso: um handler só recebe
        # eventos cuja classe declarou explicitamente (módulo 06, 2026-12-08)
        # — e, desde o módulo 23, só recebe conteúdo acima de PUBLIC quando
        # a assinatura apresentou a capability do avaliador (a capability
        # fica guardada com a assinatura e é revalidada a cada entrega e
        # retry, ver :meth:`_deliver`).
        self._handlers: dict[str, list[tuple[EventHandler, frozenset[AccessClass], EvaluatorAuthorization | None, str | None]]] = {}
        # Capability do avaliador para uso INTERNO do bus (módulo 23): o
        # despacho público (:meth:`dispatch_pending`) precisa esvaziar a
        # fila e entregar aos handlers — uma operação do avaliador — sem
        # exigir que o chamador apresente a capability (o retorno continua
        # sendo a visão autorizada do chamador). O atributo é privado e
        # nunca exposto: quem segura o bus não o obtém pela API pública.
        self._evaluator_authorization = issue_evaluator_authorization()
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
        # Descartes de falhas secretas (módulo 15): registros SÓ METADADOS
        # (:class:`SecretFailureDrop`, sem campo de evento) da política de
        # retenção da fila de retry — o que foi descartado, por quê e após
        # quantas tentativas. É a contrapartida diagnóstica do descarte:
        # o segredo some da fila, mas o descarte fica observável.
        self._dropped_secret_failures: list[SecretFailureDrop] = []
        self._sequence = 0
        self.require_context = require_context
        # Identidade do barramento (módulo 27, F4): o journal de falhas é
        # carimbado com o bus de origem; a restauração recusa um journal
        # de outro bus — o retry localiza o handler pelo nome e um
        # __qualname__ é reutilizável entre experimentos. O id sobrevive
        # a pickle/deepcopy (atributo comum); um bus novo tem sempre um
        # id novo.
        # Alfabeto só de letras: o id é opaco e o snapshot do journal é
        # despejado em asserções de ausência de segredo que procuram os
        # trios "137"/"211"/"307" — um hex com dígitos daria falso
        # positivo aleatório (~1,5% dos ids, provado em sonda). A entropia
        # é a mesma (128 bits); só o alfabeto muda.
        self._bus_id: str = uuid.uuid4().hex.translate(
            str.maketrans("0123456789", "abcdefghij")
        )
        # Módulo 21 (B5): o tick do mundo é monótono — um evento com tick
        # anterior ao último publicado é um canal temporal arbitrário
        # (o produtor escolhe o tick para codificar B) ou um evento
        # histórico fora de ordem. Publicar fora de ordem é recusado.
        self._last_tick: int | None = None

    def subscribe(
        self,
        event_name: str,
        handler: EventHandler,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
        authorization: EvaluatorAuthorization | None = None,
        recipient_id: str | None = None,
    ) -> None:
        """Assina eventos declarando as classes de acesso autorizadas.

        Sem declaração explícita, o handler recebe apenas eventos PUBLIC
        (padrão fechado): nenhum consumidor recebe dado INDIVIDUAL,
        RESTRICTED, MISSION_SECRET ou DEBUG por acidente. Quem precisa de
        mais — gravação de auditoria, visão do operador — declara o conjunto
        completo no ponto de assinatura.

        Módulo 23 — o conjunto declarado deixou de ser a autorização:
        assinar qualquer classe acima de PUBLIC exige apresentar a
        capability do avaliador (``authorization=``); sem ela, a
        assinatura é recusada (``ValueError``). Um detentor comum do bus
        não se auto-autoriza mais com ``frozenset(AccessClass)`` (C2/D2).
        A capability fica guardada com a assinatura e é revalidada a cada
        entrega e retry (:meth:`_deliver`).

        Módulo 27 (C-1) — ``recipient_id`` declara para QUEM esta
        assinatura recebe conteúdo INDIVIDUAL (a regra owner==recipient
        do módulo 09, agora no bus): um evento INDIVIDUAL só é entregue
        quando o seu ``recipient_id`` é igual ao da assinatura, ou quando
        a assinatura é de auditoria — capability do avaliador E sem
        ``recipient_id`` (o EpisodeRecorder, que audita tudo). Um coletor
        por membro declara o seu membro. Sem ``recipient_id`` e sem
        capability, a assinatura nunca recebe INDIVIDUAL (o módulo 23 já
        recusa INDIVIDUAL no conjunto sem capability); um evento
        INDIVIDUAL sem ``recipient_id`` no envelope só chega ao auditor.

        Re-assinatura (módulo 15): a declaração mais recente é a
        autorização vigente — re-assinar o mesmo handler com outro
        conjunto SUBSTITUI o conjunto anterior (na mesma posição da
        lista, sem mudar a ordem de entrega). Antes, a primeira
        assinatura vencia em silêncio: re-assinar com um conjunto menor
        não reduzia a autorização, e o retry continuava entregando o
        evento secreto com o conjunto antigo.
        """
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        if recipient_id is not None and (not isinstance(recipient_id, str) or not recipient_id.strip()):
            raise ValueError("recipient_id deve ser texto não vazio ou None.")
        if allowed_access is None:
            allowed = frozenset({AccessClass.PUBLIC})
        else:
            allowed = frozenset(allowed_access)
            if not allowed or any(not isinstance(item, AccessClass) for item in allowed):
                raise ValueError("allowed_access deve ser um conjunto não vazio de AccessClass.")
        if _requires_evaluator(allowed) and not is_evaluator_authorization(authorization):
            raise ValueError(
                "Assinar classes acima de PUBLIC exige a capability do "
                "avaliador (authorization=): o conjunto declarado não é "
                "autorização."
            )
        handlers = self._handlers.setdefault(event_name, [])
        for index, (registered, _, _, _) in enumerate(handlers):
            if registered == handler:
                handlers[index] = (registered, allowed, authorization, recipient_id)
                break
        else:
            handlers.append((handler, allowed, authorization, recipient_id))

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        handlers = self._handlers.get(event_name)
        if handlers:
            self._handlers[event_name] = [
                (registered, allowed, authorization, recipient_id)
                for registered, allowed, authorization, recipient_id in handlers
                if registered != handler
            ]

    def publish(
        self, tick: int, event_name: str, payload: Mapping[str, Any], **metadata: Any
    ) -> WorldEvent:
        if tick < 0:
            raise ValueError("tick não pode ser negativo.")
        if not event_name:
            raise ValueError("event_name não pode ser vazio.")
        # Módulo 21 (B3): o nome do evento é PUBLIC por desenho e viaja
        # intacto em todas as visões — por isso ele não pode codificar
        # coordenadas. Um nome com par coordenado, token spatial-cell ou
        # segmentos numéricos seguidos é recusado na publicação; o fluxo
        # de controle decide pelo nome, e nenhum nome legítimo do sistema
        # usa essas formas. A validação vive aqui, na criação — não em
        # WorldEvent.__post_init__: snapshots e journals legados precisam
        # continuar restauráveis (a restauração redige o que for secreto).
        from neural_link_game.memory.access_policy import (
            event_name_carries_coordinates,
        )

        if event_name_carries_coordinates(event_name):
            raise ValueError(
                "Nome de evento não pode codificar coordenadas: "
                f"{event_name!r}."
            )
        # Módulo 21 (B5): tick monótono por barramento. O caminho mediado
        # (World.emit_event) já usa o tick do mundo, que só avança; um
        # tick arbitrário menor que o último publicado só existe por
        # publicação direta no bus — e é um canal temporal (1 bit por
        # tick pela presença/ausência do marcador, ou o próprio valor).
        if self._last_tick is not None and tick < self._last_tick:
            raise ValueError(
                "tick do evento não pode retroceder: "
                f"{tick} < {self._last_tick}."
            )
        self._last_tick = tick
        allowed = {
            "experiment_id", "episode_id", "actor_id", "target_id", "decision_id",
            "action_id", "consequence", "access_class", "schema_version", "provenance",
            # Módulo 27 (C-1): o destinatário do conteúdo INDIVIDUAL.
            "recipient_id",
            # Módulo 23: a capability do avaliador viaja como metadado de
            # publicação (não é campo do evento — é consumida aqui e
            # descartada antes da construção do WorldEvent).
            "authorization",
        }
        unknown = set(metadata) - allowed
        if unknown:
            raise ValueError(f"Metadados de evento desconhecidos: {sorted(unknown)}")
        # Módulo 23 (D3): assinar DEBUG/MISSION_SECRET exige o papel de
        # avaliador — um produtor arbitrário não forja mais
        # ``objective.completed``/``goal.reached`` nem esconde conteúdo
        # PUBLIC por superclassificação. PUBLIC/INDIVIDUAL/RESTRICTED
        # continuam assináveis por declaração (o conteúdo continua sendo
        # verificado na entrega, módulos 06/10/19).
        access_class = metadata.get("access_class")
        if access_class in {AccessClass.DEBUG, AccessClass.MISSION_SECRET}:
            if not is_evaluator_authorization(metadata.get("authorization")):
                raise ValueError(
                    "Assinar DEBUG/MISSION_SECRET exige a capability do "
                    "avaliador (authorization=): a classe restrita não é "
                    "autodeclarada pelo produtor."
                )
        metadata.pop("authorization", None)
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

    def dispatch_pending(
        self,
        *,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[WorldEvent, ...]:
        """Despacha os eventos pendentes e devolve a visão autorizada do chamador.

        A entrega aos handlers não muda: continua pela regra de
        :meth:`_deliver` (módulos 06/10) — cada handler recebe o evento
        inteiro somente se estiver autorizado para a classe declarada e
        para a classe do conteúdo. O que muda neste módulo (18) é o
        RETORNO: antes, o método devolvia os ``WorldEvent`` inteiros a
        qualquer chamador que segurasse o barramento — um evento
        declarado PUBLIC com ``goal_distance`` ou a célula de B no
        payload chegava em claro ao chamador mesmo que nenhum handler
        estivesse autorizado a recebê-lo. Era um bypass em processo da
        regra de entrega, a mesma fronteira que o módulo 17 fechou em
        ``World.recent_events`` pelo lado do mundo.

        Agora o padrão é fechado, como em ``recent_events``: sem
        declaração explícita, o chamador só recebe conteúdo PUBLIC — o
        retorno é a visão autorizada de cada evento
        (:func:`authorized_event_view`, módulo 17, reutilizada — não há
        segunda classificação nem segunda redação). Cada metade
        (payload, consequence) cujo conteúdo não é PUBLIC vira o
        marcador ``{"redacted": True}``; nome, sequência, tick, ids e
        classe declarada continuam visíveis — o evento nunca some do
        retorno, só o conteúdo secreto. Quem precisa do evento inteiro
        declara o conjunto no ponto de chamada, via
        ``allowed_access=``, e apresenta a capability do avaliador
        (``authorization=``, módulo 23): sem ela, o teto efetivo é
        PUBLIC mesmo com o conjunto FULL — um detentor comum não obtém
        o evento integral (C2/D2).
        """
        allowed = normalize_allowed_access(allowed_access)
        dispatched = self._dispatch_pending_full(
            authorization=self._evaluator_authorization
        )
        return tuple(
            authorized_event_view(event, allowed, authorization=authorization)
            for event in dispatched
        )

    def dispatch_pending_for(
        self,
        allowed_access: frozenset[AccessClass] | set[AccessClass] | None = None,
        authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[WorldEvent, ...]:
        """Despacha os eventos pendentes para um chamador com autorização declarada.

        Espelho de ``World.recent_events_for`` (módulo 17): a autorização
        é declarada no ponto de chamada, nunca implícita. ``None`` é o
        padrão fechado (só conteúdo PUBLIC). Módulo 23: o conjunto
        declarado diz O QUÊ o chamador pede; a capability do avaliador
        (``authorization=``) é o que autoriza conteúdo acima de PUBLIC.
        """
        return self.dispatch_pending(
            allowed_access=allowed_access, authorization=authorization
        )

    def _dispatch_pending_full(
        self, authorization: EvaluatorAuthorization | None = None,
    ) -> tuple[WorldEvent, ...]:
        """Despacho interno: esvazia a fila, entrega aos handlers, devolve os eventos inteiros.

        Módulo 23 (C1): o despacho integral exige a capability do
        avaliador — um detentor comum do bus que o chame diretamente é
        recusado (``ValueError``). O uso interno continua: ``World``
        (``finish_step``/``dispatch_reported_events``) apresenta a sua
        própria capability para guardar os eventos inteiros no tuplo
        interno ``World._recent_events`` — fronteira do processo
        (módulos 13–15/17), nunca superfície legível — e
        :meth:`dispatch_pending` apresenta a capability interna do bus
        para o seu próprio esvaziamento (o retorno continua sendo a
        visão autorizada do chamador). Nada fora de ``engine/world.py``
        e do próprio bus deve chamá-lo: o ponto de acesso público é
        :meth:`dispatch_pending`, que devolve a visão autorizada.
        """
        if not is_evaluator_authorization(authorization):
            raise ValueError(
                "O despacho integral exige a capability do avaliador "
                "(authorization=): use dispatch_pending(), que devolve a "
                "visão autorizada do chamador."
            )
        dispatched: list[WorldEvent] = []
        while self._queue:
            event = self._queue.popleft()
            dispatched.append(event)
            # A classe do conteúdo e a classe do envelope são calculadas uma
            # vez por evento (não por handler): a verificação por entrega
            # compara a classe EFETIVA — o máximo das duas (módulo 19) —
            # com o conjunto permitido de cada handler.
            content_class = _content_class(event)
            envelope = _envelope_class(event)
            for handler, allowed, handler_authorization, recipient_id in tuple(self._handlers.get(event.name, ())):
                self._deliver(
                    event, handler, allowed,
                    authorization=handler_authorization,
                    recipient_id=recipient_id,
                    content_class=content_class, envelope_class=envelope,
                )
            for handler, allowed, handler_authorization, recipient_id in tuple(self._handlers.get("*", ())):
                self._deliver(
                    event, handler, allowed,
                    authorization=handler_authorization,
                    recipient_id=recipient_id,
                    content_class=content_class, envelope_class=envelope,
                )
        return tuple(dispatched)

    def _deliver(
        self,
        event: WorldEvent,
        handler: EventHandler,
        allowed: frozenset[AccessClass],
        *,
        authorization: EvaluatorAuthorization | None = None,
        recipient_id: str | None = None,
        content_class: AccessClass | None = None,
        envelope_class: AccessClass | None = None,
        attempts: int = 0,
    ) -> str:
        """Entrega um evento a um handler; devolve o desfecho.

        Desfechos: ``"delivered"`` (o handler executou sem exceção),
        ``"refused_declared"`` (classe declarada fora do conjunto do
        handler — recusa silenciosa, módulo 06), ``"refused_content"``
        (classe do conteúdo acima do teto do handler — recusa registrada,
        módulo 10), ``"failed"`` (o handler lançou exceção — nova falha
        registrada para retry) ou ``"failed_dropped"`` (o handler lançou
        exceção sobre conteúdo não-PUBLIC e o teto de tentativas foi
        atingido — a falha é descartada com registro de descarte em vez
        de voltar à fila, módulo 15). O desfecho existe para que
        :meth:`retry_failed` saiba o que aconteceu com cada entrada sem
        re-ler a fila — em particular, para registrar o descarte quando
        a autorização se perdeu entre a falha e o retry.

        ``attempts`` é o número de tentativas falhadas já registradas
        para esta entrada (0 na entrega inicial; o contador do registro
        no retry): a falha inicial conta como tentativa 1.
        """
        # Autorização no ponto de acesso: evento fora das classes declaradas
        # pelo handler não é entregue — e não é falha, é recusa silenciosa.
        if event.access_class not in allowed:
            return "refused_declared"
        # Verificação de conteúdo (módulo 10) e de envelope (módulo 19): a
        # classe declarada nunca era confrontada com o conteúdo — um produtor
        # que publica access_class=PUBLIC com goal_distance no payload
        # entregaria o segredo a qualquer handler PUBLIC. A entrega exige
        # que o handler esteja autorizado também para a classe do conteúdo
        # — e a autorização aqui é um teto, não um conjunto exato: quem pode
        # receber RESTRICTED pode receber conteúdo PUBLIC ou INDIVIDUAL,
        # mas não MISSION_SECRET (um handler só RESTRICTED continua
        # recebendo eventos RESTRICTED de conteúdo PUBLIC, como exige o
        # journal de falhas). A classe declarada, acima, continua sendo
        # filtro por conjunto, como no módulo 06. O módulo 19 estende a
        # mesma verificação ao ENVELOPE: um identificador que codifica o
        # segredo (``target_id="cell:137:211"``, provenance com
        # ``"GoalVectorSensor"``) viaja no mesmo envelope que o conteúdo,
        # então a entrega exige autorização também para a classe do
        # envelope — a classe EFETIVA é o máximo das duas, e é ela que é
        # comparada com o teto e registrada na recusa. A recusa é
        # silenciosa como a de autorização, mas é registrada no journal de
        # recusas de conteúdo (distinguível de erro de handler) e nunca
        # vira exceção nem entrada de retry. A autorização é reavaliada A
        # CADA tentativa: o conjunto ``allowed`` aqui é o da assinatura
        # vigente no momento da chamada — um handler re-assinado com um
        # conjunto menor, ou removido e recriado com o mesmo qualname e
        # menor autorização, é recusado no retry (módulo 15).
        if content_class is None:
            content_class = _content_class(event)
        if envelope_class is None:
            envelope_class = _envelope_class(event)
        effective_class = (
            content_class
            if _CLASS_RANK[content_class] >= _CLASS_RANK[envelope_class]
            else envelope_class
        )
        max_allowed = max(allowed, key=_CLASS_RANK.__getitem__)
        # Módulo 27 (C-1) — owner==recipient no bus: uma entrega
        # INDIVIDUAL (declarada ou efetiva) só vai para a assinatura
        # cujo recipient_id é o do evento, ou para a assinatura de
        # auditoria (capability do avaliador e recipient_id None — o
        # EpisodeRecorder). Um evento INDIVIDUAL sem recipient_id no
        # envelope só chega ao auditor. A recusa é silenciosa, como a
        # de classe declarada: o evento não é deste handler, não é um
        # erro — e o retry trata-a como perda de autorização (a falha
        # some da fila com registro de descarte, como em refused_declared).
        if (
            (event.access_class is AccessClass.INDIVIDUAL
             or effective_class is AccessClass.INDIVIDUAL)
            and recipient_id is not None
            and event.recipient_id != recipient_id
        ):
            return "refused_declared"
        # Módulo 23 — revalidação do papel a cada entrega (e retry): o
        # conjunto declarado diz O QUÊ o handler pede, mas conteúdo acima
        # de PUBLIC só é entregue quando a assinatura guardada apresentou
        # a capability do avaliador. ``subscribe`` já recusa criar essa
        # assinatura sem capability; este cheque é a defesa em profundidade
        # no ponto de entrega — uma assinatura adulterada (ou legada, sem
        # capability guardada) nunca entrega conteúdo restrito, e o retry
        # reavalia do mesmo jeito porque passa pela mesma entrega.
        if _CLASS_RANK[effective_class] > _CLASS_RANK[max_allowed] or (
            _CLASS_RANK[effective_class] > _CLASS_RANK[AccessClass.PUBLIC]
            and not is_evaluator_authorization(authorization)
        ):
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
                    content_class=effective_class.value,
                    allowed_classes=tuple(sorted(item.value for item in allowed)),
                ),
                declared_class=event.access_class.value,
                content_class=effective_class.value,
                allowed_classes=tuple(sorted(item.value for item in allowed)),
            ))
            return "refused_content"
        try:
            handler(event)
        except Exception as exc:  # noqa: BLE001 - falha é registrada para retry explícito
            # Mensagem estruturada (módulo 14): o texto livre da exceção
            # nunca entra no registro — ver
            # :func:`_structured_error_message`.
            handler_name = _handler_name(handler)
            new_attempts = attempts + 1
            if (
                _CLASS_RANK[effective_class] > _CLASS_RANK[AccessClass.PUBLIC]
                and new_attempts >= _MAX_SECRET_FAILURE_ATTEMPTS
            ):
                # Teto de retenção (módulo 15): a falha de conteúdo
                # não-PUBLIC já acumulou tentativas demais sem entrega —
                # descartada com registro SÓ METADADOS em vez de voltar
                # à fila. A contrapartida diagnóstica é o registro de
                # descarte (o que, quando, quem, quantas tentativas).
                # A classe que conta para o teto é a efetiva (módulo 19):
                # uma falha de conteúdo PUBLIC com identificador secreto
                # também retém segredo em memória.
                self._record_secret_drop(
                    event_name=event.name, sequence=event.sequence,
                    tick=event.tick, handler_name=handler_name,
                    content_class=effective_class,
                    reason=_DROP_ATTEMPTS_EXHAUSTED, attempts=new_attempts,
                )
                return "failed_dropped"
            self._failures.append(DispatchFailure(
                event=event,
                event_name=event.name,
                handler_name=handler_name,
                error_type=type(exc).__name__,
                error_message=_structured_error_message(
                    error_type=type(exc).__name__,
                    handler_name=handler_name,
                    event=event,
                    content_class=effective_class,
                ),
                attempts=new_attempts,
            ))
            return "failed"
        return "delivered"

    def _record_secret_drop(
        self,
        *,
        event_name: str,
        sequence: int,
        tick: int,
        handler_name: str,
        content_class: AccessClass,
        reason: str,
        attempts: int,
    ) -> None:
        """Registra o descarte de uma falha secreta — SÓ METADADOS (módulo 15).

        O registro (:class:`SecretFailureDrop`) não tem campo de evento:
        o descarte é observável (o que foi descartado, por quê, após
        quantas tentativas) sem ressuscitar o segredo. Módulo 38 (a): o
        registo é um anel com teto (``_MAX_DROPPED_SECRET_FAILURES``) —
        os descartes mais antigos saem quando o teto é atingido.
        """
        self._dropped_secret_failures.append(SecretFailureDrop(
            event_name=event_name, sequence=sequence, tick=tick,
            handler_name=handler_name, content_class=content_class.value,
            reason=reason, attempts=attempts,
        ))
        if len(self._dropped_secret_failures) > _MAX_DROPPED_SECRET_FAILURES:
            del self._dropped_secret_failures[
                : len(self._dropped_secret_failures) - _MAX_DROPPED_SECRET_FAILURES
            ]

    @property
    def failures(self) -> tuple[DispatchFailure, ...]:
        """Falhas de handler pendentes de retry — visão LEGÍVEL (módulo 13).

        A fila interna de retry guarda o evento inteiro (o retry precisa
        reentregá-lo), mas esta propriedade só devolve visões redigidas:
        cada metade do evento (payload, consequence) cuja classe própria
        não é PUBLIC vira o marcador ``{"redacted": True}``. O segredo
        nunca sai pela propriedade — e o retry continua usando a fila
        interna, intacta.

        Retenção (módulo 15): a fila interna não retém conteúdo
        não-PUBLIC indefinidamente — falhas secretas são descartadas
        quando o handler some, quando a autorização se perde ou ao
        atingir o teto de tentativas (ver :meth:`retry_failed` e
        :attr:`dropped_secret_failures`).
        """
        return tuple(_failure_view(item) for item in self._failures)

    @property
    def dropped_secret_failures(self) -> tuple[SecretFailureDrop, ...]:
        """Descartes de falhas de conteúdo não-PUBLIC (módulo 15).

        Cada registro é um :class:`SecretFailureDrop` — SÓ METADADOS, sem
        campo de evento: nome, sequência, tick, handler, classe do
        conteúdo, motivo (``handler_missing``,
        ``authorization_lost``, ``attempts_exhausted``) e tentativas.
        É a contrapartida diagnóstica da política de retenção: o segredo
        some da fila, mas o descarte fica observável — inclusive no
        snapshot (chave ``dropped_secret_failures``).
        """
        return tuple(self._dropped_secret_failures)

    @property
    def content_refusals(self) -> tuple[ContentRefusal, ...]:
        """Recusas de entrega por conteúdo (módulo 10, corrigidas no 13).

        Cada registro é um :class:`ContentRefusal` — SÓ METADADOS, sem
        campo de evento: ``error_type == "ContentRefused"``, com nome,
        sequência, tick, handler, classe declarada, classe efetiva
        (conteúdo ∪ envelope, módulo 19 — a classe que excedeu o teto) e
        conjunto permitido. Não é erro de handler, não gera retry e nunca
        vira exceção — é o journal de auditoria da verificação de
        conteúdo. O módulo 10 registrava aqui o WorldEvent inteiro; o
        módulo 13 removeu o campo de evento do registro.
        """
        return tuple(self._content_refusals)

    def retry_failed(self) -> tuple[DispatchFailure, ...]:
        """Retrya apenas entregas que falharam; sucessos não são repetidos.

        A autorização é reavaliada em CADA tentativa (módulo 15): o
        handler é localizado pelo nome na assinatura vigente e a entrega
        passa de novo pela checagem de classe declarada, de conteúdo e de
        envelope (:meth:`_deliver`) com as classes recalculadas no
        momento do retry — um handler re-assinado com um conjunto menor,
        ou removido e recriado com o mesmo qualname e menor autorização,
        NÃO recebe o evento (a entrega vira recusa de conteúdo, ou
        descarte registrado quando a classe declarada se perdeu). A
        classe que decide é a efetiva (módulo 19): uma falha de conteúdo
        PUBLIC com identificador secreto também é tratada como secreta
        aqui — retida só enquanto houver entrega autorizada plausível.

        Retenção (módulo 15): a fila interna não retém conteúdo
        não-PUBLIC indefinidamente. Uma falha secreta é descartada —
        com registro SÓ METADADOS em :attr:`dropped_secret_failures` —
        quando, no retry, o handler não existe mais
        (``handler_missing``), quando a autorização para a classe
        declarada se perdeu (``authorization_lost``), ou quando acumula
        ``_MAX_SECRET_FAILURE_ATTEMPTS`` tentativas falhadas
        (``attempts_exhausted``). Uma falha de conteúdo PUBLIC sem
        handler fica RETIDA na fila (não carrega segredo) e continua
        retryável quando o handler voltar. O retorno é a visão LEGÍVEL
        das falhas que permanecem na fila (módulo 13): eventos redigidos
        como na propriedade ``failures`` — o retry devolveu o evento
        inteiro só ao handler, nunca ao chamador.
        """
        pending = tuple(self._failures)
        self._failures.clear()
        kept: list[DispatchFailure] = []
        for failure in pending:
            handlers = tuple(self._handlers.get(failure.event_name, ())) + tuple(self._handlers.get("*", ()))
            entry = next((item for item in handlers
                          if _handler_name(item[0]) == failure.handler_name), None)
            if entry is None:
                if _effective_class(failure.event) is AccessClass.PUBLIC:
                    # Sem segredo: a falha fica retida e continua
                    # retryável quando o handler voltar.
                    kept.append(failure)
                else:
                    # Sem handler autorizado para o segredo: descartada
                    # com registro de descarte (não fica retida para
                    # sempre esperando um handler que pode nunca voltar).
                    self._record_secret_drop(
                        event_name=failure.event_name,
                        sequence=failure.event.sequence,
                        tick=failure.event.tick,
                        handler_name=failure.handler_name,
                        content_class=_effective_class(failure.event),
                        reason=_DROP_HANDLER_MISSING,
                        attempts=failure.attempts,
                    )
                continue
            handler, allowed, authorization, recipient_id = entry
            content_class = _content_class(failure.event)
            envelope = _envelope_class(failure.event)
            effective_class = (
                content_class
                if _CLASS_RANK[content_class] >= _CLASS_RANK[envelope]
                else envelope
            )
            before = len(self._failures)
            outcome = self._deliver(
                failure.event, handler, allowed,
                authorization=authorization,
                recipient_id=recipient_id,
                content_class=content_class, envelope_class=envelope,
                attempts=failure.attempts,
            )
            if len(self._failures) > before:
                # O handler falhou de novo: _deliver registrou a nova
                # falha (com attempts incrementado) — ela volta à fila,
                # na ordem original.
                kept.append(self._failures.pop())
            elif (
                outcome == "refused_declared"
                and (
                    effective_class is not AccessClass.PUBLIC
                    or failure.event.access_class is not AccessClass.PUBLIC
                )
            ):
                # O handler perdeu a autorização para a classe declarada
                # entre a falha e o retry: a falha some da fila — mas não
                # silenciosamente; o descarte é registrado. Módulo 27
                # (C-1): a classe DECLARADA também conta — um evento
                # INDIVIDUAL de conteúdo PUBLIC (ex.: discovery.new) não
                # é dado público, e sem este cheque o retry o descartaria
                # sem registro quando o destinatário da assinatura
                # mudasse. A classe registrada no descarte é o máximo
                # entre declarada e efetiva.
                self._record_secret_drop(
                    event_name=failure.event_name,
                    sequence=failure.event.sequence,
                    tick=failure.event.tick,
                    handler_name=failure.handler_name,
                    content_class=max(
                        (effective_class, failure.event.access_class),
                        key=_CLASS_RANK.__getitem__,
                    ),
                    reason=_DROP_AUTHORIZATION_LOST,
                    attempts=failure.attempts,
                )
            # "delivered": entregue, sem falha restante. "refused_content":
            # a recusa já foi registrada por _deliver. "failed_dropped":
            # o descarte por tentativas já foi registrado por _deliver.
        self._failures.extend(kept)
        return tuple(_failure_view(item) for item in self._failures)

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
        restauração nunca ressuscita um payload secreto. As falhas de
        conteúdo PUBLIC incluídas passam pela visão redigida
        (:func:`_redacted_event` via :meth:`DispatchFailure.to_dict`),
        que desde o módulo 19 também redige identificadores do envelope
        que codificam o segredo — o snapshot nunca carrega um
        identificador secreto em claro, mesmo quando o conteúdo é PUBLIC.
        A restauração de um snapshot legado com identificador secreto
        guarda o identificador internamente, mas toda superfície legível
        o redige de novo; o retry só o reentrega a handler autorizado
        para a classe efetiva (ver :meth:`retry_failed`).

        Inclui também os descartes de falhas secretas (módulo 15), sob a
        chave ``dropped_secret_failures`` — registros SÓ METADADOS, sem
        campo de evento: o descarte é observável no journal externo sem
        expor o segredo.
        """
        public_failures: list[dict[str, Any]] = []
        excluded = 0
        for item in self._failures:
            if _content_class(item.event) is AccessClass.PUBLIC:
                public_failures.append(item.to_dict())
            else:
                excluded += 1
        # Módulo 27 (F4): o journal é carimbado com o bus de origem e com
        # o experimento/episódio das falhas (proveniência; o bus não guarda
        # contexto próprio, então o experimento NÃO é verificado no
        # restore — o vínculo verificado é o bus_id). O carimbo usa a
        # VISÃO REDIGIDA do primeiro evento — um experiment_id que
        # denota B ("exp-goal-137-211") vira None no carimbo, como já
        # vira na visão da falha; o journal nunca expõe em claro um
        # identificador que a redação removeu.
        first_view = (
            _redacted_event(self._failures[0].event) if self._failures else None
        )
        return {
            "schema_version": 1,
            "bus_id": self._bus_id,
            "experiment_id": first_view.experiment_id if first_view else None,
            "episode_id": first_view.episode_id if first_view else None,
            "failures": public_failures,
            "content_refusals": [item.to_dict() for item in self._content_refusals],
            "excluded_secret_failures": excluded,
            "dropped_secret_failures": [
                item.to_dict() for item in self._dropped_secret_failures
            ],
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

        Artefato de redação (módulo 15): um registro cuja metade
        (payload ou consequence) é exatamente o marcador
        ``{"redacted": True}`` veio da serialização de uma visão redigida
        — não é um evento real entregável — e é descartado aqui: a
        restauração nunca transforma o marcador numa entrega ao handler.
        (Um produtor que publicasse exatamente esse payload teria a falha
        descartada neste ponto; o marcador é propriedade da redação desde
        o módulo 13.)

        Restaura também os descartes de falhas secretas (módulo 15)
        quando o snapshot os traz; snapshots antigos, sem a chave,
        continuam válidos.

        Módulo 27 (F4): o journal é vinculado ao bus de origem — um
        snapshot carimbado com outro ``bus_id`` é recusado (``ValueError``):
        o retry localiza o handler pelo ``__qualname__`` e o mesmo nome é
        reutilizável entre experimentos, então restaurar o journal noutro
        bus re-entregaria um evento de outro experimento a um handler
        homónimo. Um snapshot SEM ``bus_id`` (legado, construído à mão) é
        aceite como antes — o vínculo protege contra o restauro no bus
        errado, não contra a falsificação do journal (quem segura o
        journal e o adultera já segura o bus). O ``experiment_id`` /
        ``episode_id`` carimbados são proveniência para auditoria; o bus
        não guarda contexto próprio, então não são verificados aqui.
        """
        if not isinstance(data, Mapping) or data.get("schema_version") != 1:
            raise ValueError("Journal de falhas do EventBus incompatível.")
        snapshot_bus_id = data.get("bus_id")
        if (
            isinstance(snapshot_bus_id, str) and snapshot_bus_id
            and snapshot_bus_id != self._bus_id
        ):
            raise ValueError(
                "Journal de falhas pertence a outro barramento "
                f"(bus_id {snapshot_bus_id!r} != bus atual)."
            )
        restored: list[DispatchFailure] = []
        for item in data.get("failures", ()):
            failure = _failure_from_dict(item)
            if (
                failure.event.payload == {"redacted": True}
                or failure.event.consequence == {"redacted": True}
            ):
                continue
            if _content_class(failure.event) is AccessClass.PUBLIC:
                restored.append(failure)
        self._failures.extend(restored)
        restored_refusals: list[ContentRefusal] = []
        for item in data.get("content_refusals", ()):
            restored_refusals.append(_refusal_from_dict(item))
        self._content_refusals.extend(restored_refusals)
        restored_drops: list[SecretFailureDrop] = []
        for item in data.get("dropped_secret_failures", ()):
            restored_drops.append(SecretFailureDrop.from_dict(item))
        self._dropped_secret_failures.extend(restored_drops)
        # Módulo 38 (a): o restauro respeita o mesmo teto do registo vivo.
        if len(self._dropped_secret_failures) > _MAX_DROPPED_SECRET_FAILURES:
            del self._dropped_secret_failures[
                : len(self._dropped_secret_failures) - _MAX_DROPPED_SECRET_FAILURES
            ]

    def clear_pending(self) -> None:
        self._queue.clear()

    @property
    def sequence(self) -> int:
        return self._sequence

    def restore_sequence(self, sequence: int) -> None:
        if sequence < 0 or self._queue:
            raise ValueError("Não é possível restaurar a sequência com fila pendente.")
        self._sequence = sequence

    def _reset_tick_baseline(self, tick: int) -> None:
        """Rebobina a linha de base do tick monótono (módulo 21, B5).

        Só o restore do mundo pode rebobinar o tempo: o snapshot repõe o
        tick e a sequência de eventos, e a fila é esvaziada — o barramento
        volta ao "agora" do snapshot. Não é um ponto de acesso do
        indivíduo: só ``World.restore`` o chama, como já fazia com
        ``restore_sequence``. Publicar fora de ordem fora de um restore
        continua recusado por :meth:`publish`.
        """
        if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
            raise ValueError("tick de restore inválido.")
        self._last_tick = tick

    @property
    def pending_count(self) -> int:
        return len(self._queue)
