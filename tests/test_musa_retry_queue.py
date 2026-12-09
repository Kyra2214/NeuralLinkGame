"""Módulo 15 — fila de retry do EventBus: retenção limitada e reavaliação
de autorização.

O módulo 13 fechou o journal do payload e o 14, o texto da exceção — mas
a fila interna de retry (``EventBus._failures``) ainda guardava o evento
inteiro sem limite e com três vazamentos de superfície:

1. ``__repr__`` do dataclass (``WorldEvent`` e ``DispatchFailure``)
   incluía o payload e a consequence completos: qualquer ``repr``/``str``
   — log, depuração, ``print`` da fila — expunha o segredo.
2. ``DispatchFailure.to_dict()`` serializava o evento inteiro: era a
   última superfície serializável com o segredo.
3. A autorização NÃO era reavaliada de fato no retry: ``subscribe``
   ignorava a re-assinatura do mesmo handler, então re-assinar com um
   conjunto menor não reduzia a autorização e o retry entregava o
   segredo com o conjunto antigo.
4. Retenção sem limite: uma falha secreta ficava na fila para sempre —
   sem handler, com handler que sempre falha, ou com autorização perdida
   (neste último caso, sumia silenciosamente, sem registro).

Este módulo fecha as superfícies (repr e to_dict redigidos), faz a
re-assinatura atualizar a autorização vigente, reavalia a autorização a
cada tentativa de retry e limita a retenção de conteúdo não-PUBLIC:
descarte com registro SÓ METADADOS (``SecretFailureDrop``) quando o
handler some, quando a autorização se perde ou ao atingir 3 tentativas
falhadas. Falhas PUBLIC não têm teto e continuam retryáveis.

Os testes provam CONTEÚDO, não rótulos: buscam os valores secretos nas
formas serializadas (repr, ``to_dict()``, JSON do snapshot, retorno do
retry) em vez de apenas afirmar que um campo foi removido. Valores
secretos distintivos (137, 211, 307) para que a busca não confunda o
segredo com sequência, tick ou outros números do envelope.

Dois testes leem ``bus._failures`` (lista interna) de propósito: a
afirmação do módulo é sobre as superfícies do próprio registro interno
(``to_dict``/``repr``), então a prova precisa do registro interno — as
superfícies públicas já eram redigidas desde o módulo 13.
"""

import json

from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    SecretFailureDrop,
    issue_evaluator_authorization,
)

# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

ALL = frozenset(AccessClass)
PUBLIC_ONLY = frozenset({AccessClass.PUBLIC})

SECRET_PAYLOAD = {"goal_distance": 137, "cell": {"x": 211, "y": 307}}
SECRET_STRINGS = ("137", "211", "307", "goal_distance")


def _dump(value) -> str:
    return json.dumps(value, default=str, sort_keys=True)


def _assert_no_secret(serialized: str) -> None:
    for secret in SECRET_STRINGS:
        assert secret not in serialized, f"segredo {secret!r} presente em: {serialized}"


def _bus_with_secret_failure():
    """Bus com uma falha de handler sobre evento secreto; devolve
    (bus, handler, chamadas). O handler falha sempre."""
    bus = EventBus()
    calls = []

    def failing(event):
        calls.append(event.payload.get("goal_distance"))
        raise RuntimeError("always")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == [137]
    assert len(bus.failures) == 1
    return bus, failing, calls


# ---------------------------------------------------------------------------
# Superfícies: repr e to_dict
# ---------------------------------------------------------------------------

def test_repr_of_secret_event_and_failure_exposes_nothing():
    """O __repr__ gerado pelo dataclass expunha payload e consequence
    completos. O repr agora é a visão redigida — e a identidade
    (nome, sequência) continua visível."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError("boom")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC,
                consequence={"cell": {"x": 211, "y": 307}})
    bus.dispatch_pending()
    internal = bus._failures[0]  # leitura white-box do registro interno
    event = internal.event

    _assert_no_secret(repr(event))
    _assert_no_secret(str(event))
    _assert_no_secret(repr(internal))
    _assert_no_secret(repr(bus.failures[0]))
    _assert_no_secret(repr(bus.failures))
    _assert_no_secret(repr(bus.content_refusals))
    _assert_no_secret(_dump(bus.failures_snapshot()))

    # Identidade preservada no repr: nome, sequência e tick continuam lá.
    assert "name='x'" in repr(event)
    assert "sequence=1" in repr(event)
    assert "tick=1" in repr(event)
    assert "event_name='x'" in repr(internal)
    assert f"handler_name='{failing.__qualname__}'" in repr(internal)

    # O registro interno AINDA guarda o evento inteiro (o retry precisa
    # reentregá-lo): a garantia é sobre as superfícies legíveis, não
    # sobre a memória do processo — ver Limitações no relatório.
    assert event.payload == SECRET_PAYLOAD
    assert event.consequence == {"cell": {"x": 211, "y": 307}}


def test_repr_redacts_each_half_independently():
    """Redação por metade no repr: metade PUBLIC continua visível quando
    só a outra metade é secreta — e vice-versa."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError("transient")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", {"count": 3}, access_class=AccessClass.PUBLIC,
                consequence={"cell": {"x": 211, "y": 307}})
    bus.dispatch_pending()
    view = bus.failures[0].event
    text = repr(view)
    assert "'count': 3" in text
    assert "'redacted': True" in text
    _assert_no_secret(text)

    bus2 = EventBus()
    bus2.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus2.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC,
                 consequence={"status": "ok"})
    bus2.dispatch_pending()
    text2 = repr(bus2.failures[0].event)
    assert "'status': 'ok'" in text2
    assert "'redacted': True" in text2
    _assert_no_secret(text2)


def test_failure_to_dict_is_redacted_even_for_the_internal_record():
    """``DispatchFailure.to_dict()`` serializava o evento inteiro — era a
    última superfície serializável com o segredo. Agora serializa o
    evento redigido, inclusive no registro interno."""
    bus, _, _ = _bus_with_secret_failure()
    internal = bus._failures[0]  # leitura white-box do registro interno
    record = internal.to_dict()
    _assert_no_secret(_dump(record))
    assert record["event"]["payload"] == {"redacted": True}
    assert record["event_name"] == "x"
    assert record["error_type"] == "RuntimeError"
    assert record["attempts"] == 1  # a falha inicial conta como tentativa 1

    # A visão pública também serializa redigida — e o contador viaja com ela.
    view_record = bus.failures[0].to_dict()
    _assert_no_secret(_dump(view_record))
    assert view_record["event"]["payload"] == {"redacted": True}
    assert view_record["attempts"] == 1


# ---------------------------------------------------------------------------
# Reavaliação de autorização no retry
# ---------------------------------------------------------------------------

def test_retry_does_not_deliver_to_handler_re_signed_with_smaller_set():
    """A re-assinatura era ignorada: re-assinar com um conjunto menor não
    reduzia a autorização e o retry entregava o segredo com o conjunto
    antigo. Agora a declaração mais recente é a autorização vigente."""
    bus = EventBus()
    calls = []
    state = {"fail": True}

    def flaky(event):
        calls.append(event.payload.get("goal_distance"))
        if state["fail"]:
            raise RuntimeError("first")

    bus.subscribe("x", flaky, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == [137]
    assert len(bus.failures) == 1

    bus.subscribe("x", flaky, allowed_access=PUBLIC_ONLY)  # re-assina menor
    state["fail"] = False
    remaining = bus.retry_failed()
    assert calls == [137]  # não entregue de novo
    assert remaining == ()
    assert bus.failures == ()
    assert len(bus.content_refusals) == 1
    refusal = bus.content_refusals[0]
    assert refusal.error_type == "ContentRefused"
    assert refusal.content_class == "mission_secret"
    assert refusal.declared_class == "public"
    _assert_no_secret(_dump(bus.failures_snapshot()))

    # A re-assinatura vale também para despachos futuros, não só para o retry.
    bus.publish(2, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == [137]
    assert len(bus.content_refusals) == 2


def test_retry_does_not_deliver_to_recreated_handler_with_same_qualname_and_smaller_access():
    """Handler removido e recriado com o mesmo qualname mas autorização
    menor: o retry casa pelo nome, encontra o conjunto novo e recusa."""
    bus = EventBus()
    calls = []

    def make_handler():
        def handler(event):
            calls.append(event.payload.get("goal_distance"))
            raise RuntimeError("always")
        return handler

    first = make_handler()
    bus.subscribe("x", first, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == [137]
    assert len(bus.failures) == 1

    bus.unsubscribe("x", first)
    second = make_handler()  # mesmo qualname, objeto diferente
    assert second.__qualname__ == first.__qualname__
    bus.subscribe("x", second, allowed_access=PUBLIC_ONLY)
    remaining = bus.retry_failed()
    assert calls == [137]  # o handler recriado nunca recebeu o evento
    assert remaining == ()
    assert bus.failures == ()
    assert len(bus.content_refusals) == 1
    assert bus.content_refusals[0].handler_name == first.__qualname__
    assert bus.content_refusals[0].content_class == "mission_secret"
    _assert_no_secret(_dump(bus.failures_snapshot()))


def test_authorization_change_between_attempts_is_a_recorded_content_refusal():
    """Handler autorizado no momento da falha e desautorizado antes do
    retry (mesmo objeto, desinscrito e re-inscrito com conjunto menor):
    o retry recusa, registra a recusa de conteúdo e não vaza."""
    bus = EventBus()
    calls = []
    state = {"fail": True}

    def flaky(event):
        calls.append(event.payload.get("goal_distance"))
        if state["fail"]:
            raise RuntimeError("first")

    bus.subscribe("x", flaky, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == [137]
    assert len(bus.failures) == 1

    bus.unsubscribe("x", flaky)
    bus.subscribe("x", flaky, allowed_access=PUBLIC_ONLY)
    state["fail"] = False
    remaining = bus.retry_failed()
    assert calls == [137]
    assert remaining == ()
    assert bus.failures == ()
    assert len(bus.content_refusals) == 1
    assert bus.content_refusals[0].content_class == "mission_secret"
    _assert_no_secret(_dump(bus.failures_snapshot()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.content_refusals]))


def test_resubscribe_with_larger_set_restores_delivery_and_keeps_order():
    """A re-assinatura atualiza nos dois sentidos (a declaração mais
    recente vence) e mantém a posição do handler na ordem de entrega."""
    bus = EventBus()
    order = []

    def first(event):
        order.append("first")

    def second(event):
        order.append("second")

    bus.subscribe("x", first, allowed_access=PUBLIC_ONLY)
    bus.subscribe("x", second, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert order == ["second"]  # o primeiro foi recusado (só PUBLIC)
    assert len(bus.content_refusals) == 1

    bus.subscribe("x", first, allowed_access=ALL, authorization=AUTH)  # re-assina maior
    bus.publish(2, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert order == ["second", "first", "second"]  # ordem preservada
    assert len(bus.content_refusals) == 1


def test_declared_class_authorization_loss_on_retry_is_a_recorded_drop():
    """Perda da autorização da classe DECLARADA entre a falha e o retry:
    antes a falha sumia silenciosamente, sem registro. Agora o descarte
    é registrado (SÓ METADADOS) — a recusa por classe declarada continua
    silenciosa por desenho (módulo 06), mas o sumiço não é mais
    invisível quando o conteúdo é secreto."""
    bus = EventBus()
    calls = []
    state = {"fail": True}

    def flaky(event):
        calls.append(event.name)
        if state["fail"]:
            raise RuntimeError("first")

    bus.subscribe("x", flaky, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD),
                access_class=AccessClass.MISSION_SECRET, authorization=AUTH)
    bus.dispatch_pending()
    assert calls == ["x"]
    assert len(bus.failures) == 1

    bus.unsubscribe("x", flaky)
    bus.subscribe("x", flaky, allowed_access=PUBLIC_ONLY)
    state["fail"] = False
    remaining = bus.retry_failed()
    assert calls == ["x"]  # não entregue de novo
    assert remaining == ()
    assert bus.failures == ()
    assert bus.content_refusals == ()  # recusa declarada não gera recusa de conteúdo
    assert len(bus.dropped_secret_failures) == 1
    drop = bus.dropped_secret_failures[0]
    assert isinstance(drop, SecretFailureDrop)
    assert not hasattr(drop, "event")
    assert drop.event_name == "x"
    assert drop.sequence == 1
    assert drop.tick == 1
    assert drop.handler_name == flaky.__qualname__
    assert drop.content_class == "mission_secret"
    assert drop.reason == "authorization_lost"
    assert drop.attempts == 1
    _assert_no_secret(_dump(drop.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))


# ---------------------------------------------------------------------------
# Retenção: descarte de falha secreta, preservação da PUBLIC
# ---------------------------------------------------------------------------

def test_secret_failure_without_authorized_handler_is_dropped_with_a_drop_record():
    """Falha secreta sem handler autorizado: descartada no retry, com
    registro SÓ METADADOS — nada retido, nada no retorno, nada no
    snapshot."""
    bus, failing, calls = _bus_with_secret_failure()
    bus.unsubscribe("x", failing)
    remaining = bus.retry_failed()
    assert remaining == ()
    assert bus.failures == ()
    assert bus._failures == []  # nada retido na fila interna
    assert calls == [137]  # só a entrega inicial, nunca reentregue
    assert len(bus.dropped_secret_failures) == 1
    drop = bus.dropped_secret_failures[0]
    assert drop.event_name == "x"
    assert drop.sequence == 1
    assert drop.reason == "handler_missing"
    assert drop.content_class == "mission_secret"
    assert drop.attempts == 1
    assert not hasattr(drop, "event")
    _assert_no_secret(_dump(drop.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.dropped_secret_failures]))

    # Retries seguintes não ressuscitam nada.
    assert bus.retry_failed() == ()
    assert len(bus.dropped_secret_failures) == 1  # sem duplicar o registro


def test_public_failure_without_handler_stays_retained_and_retryable():
    """Falha PUBLIC sem handler: RETIDA (não carrega segredo) e
    retryável quando o handler voltar — inclusive após várias
    tentativas de retry com o handler ausente."""
    bus = EventBus()
    state = {"fail": True}
    delivered = []

    def flaky(event):
        if state["fail"]:
            raise RuntimeError("first")
        delivered.append(event.payload["value"])

    bus.subscribe("x", flaky)
    bus.publish(1, "x", {"value": 3}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 1

    bus.unsubscribe("x", flaky)
    assert bus.retry_failed() != ()  # devolvida, mas retida
    assert len(bus.failures) == 1
    assert bus.retry_failed() != ()  # segunda tentativa: ainda retida
    assert len(bus.failures) == 1
    assert bus.dropped_secret_failures == ()  # PUBLIC nunca gera descarte

    state["fail"] = False
    bus.subscribe("x", flaky)
    assert bus.retry_failed() == ()
    assert delivered == [3]
    assert bus.failures == ()


def test_secret_failure_is_dropped_after_three_failed_attempts():
    """Teto de retenção: a falha secreta sobrevive à falha inicial e a
    2 retries falhados; na 3ª tentativa falhada é descartada com
    registro de descarte — o handler autorizado que sempre falha não
    retém o segredo para sempre."""
    bus, _, calls = _bus_with_secret_failure()
    assert bus.failures[0].attempts == 1

    bus.retry_failed()
    assert calls == [137, 137]
    assert len(bus.failures) == 1
    assert bus.failures[0].attempts == 2
    assert bus.dropped_secret_failures == ()

    remaining = bus.retry_failed()
    assert calls == [137, 137, 137]  # 3 entregas no total, e só 3
    assert remaining == ()
    assert bus.failures == ()
    assert bus._failures == []
    assert len(bus.dropped_secret_failures) == 1
    drop = bus.dropped_secret_failures[0]
    assert drop.reason == "attempts_exhausted"
    assert drop.attempts == 3
    assert drop.content_class == "mission_secret"
    assert drop.event_name == "x"
    _assert_no_secret(_dump(drop.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))

    # Retries seguintes não ressuscitam nada nem duplicam o registro.
    assert bus.retry_failed() == ()
    assert len(bus.dropped_secret_failures) == 1


def test_public_failure_has_no_attempt_cap():
    """O teto de tentativas vale só para conteúdo não-PUBLIC: a falha
    PUBLIC com handler que sempre falha fica retida — o contador corre,
    mas não descarta."""
    bus = EventBus()
    calls = []

    def failing(event):
        calls.append(event.name)
        raise RuntimeError("always")

    bus.subscribe("x", failing)
    bus.publish(1, "x", {"value": 3}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert bus.failures[0].attempts == 1
    for _ in range(5):
        remaining = bus.retry_failed()
        assert len(remaining) == 1
        assert remaining == bus.failures  # o retorno é a fila restante
    assert calls == ["x"] * 6
    assert len(bus.failures) == 1
    assert bus.failures[0].attempts == 6
    assert bus.dropped_secret_failures == ()


def test_public_retry_still_works_after_restore_and_multiple_attempts():
    """Regressão positiva: falha PUBLIC continua no snapshot com o evento
    inteiro (com o contador de tentativas) e o retry funciona após
    restore, inclusive depois de várias tentativas falhadas."""
    source = EventBus()
    state = {"fail": True}
    delivered = []

    def handler(event):
        if state["fail"]:
            raise RuntimeError("first")
        delivered.append(event.payload["value"])

    source.subscribe("x", handler)
    source.publish(1, "x", {"value": 3}, access_class=AccessClass.PUBLIC)
    source.dispatch_pending()
    source.retry_failed()  # segunda tentativa falhada
    assert source.failures[0].attempts == 2
    snapshot = source.failures_snapshot()
    assert snapshot["failures"][0]["event"]["payload"] == {"value": 3}
    assert snapshot["failures"][0]["attempts"] == 2
    assert snapshot["dropped_secret_failures"] == []

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (a falha original + a restaurada).
    source.restore_failures_snapshot(snapshot)
    assert len(source.failures) == 2
    assert source.failures[0].event.payload == {"value": 3}
    assert source.failures[0].attempts == 2
    state["fail"] = False
    assert source.retry_failed() == ()
    assert delivered == [3, 3]
    assert source.failures == ()


# ---------------------------------------------------------------------------
# Restauração: marcador de redação e registros de descarte
# ---------------------------------------------------------------------------

def test_redacted_marker_record_is_not_resurrected_by_restore():
    """Um registro cuja metade é exatamente o marcador de redação veio da
    serialização de uma visão redigida — não é um evento real: a
    restauração o descarta em vez de transformá-lo numa entrega do
    marcador ao handler."""
    bus, _, _ = _bus_with_secret_failure()
    view_dict = bus.failures[0].to_dict()
    assert view_dict["event"]["payload"] == {"redacted": True}
    crafted = {
        "schema_version": 1,
        "failures": [view_dict],
        "content_refusals": [],
    }
    restored = EventBus()
    delivered = []

    def handler(event):
        delivered.append(event.name)

    restored.restore_failures_snapshot(crafted)
    assert restored.failures == ()
    restored.subscribe("x", handler, allowed_access=ALL, authorization=AUTH)
    assert restored.retry_failed() == ()
    assert delivered == []
    _assert_no_secret(_dump(restored.failures_snapshot()))


def test_drop_records_survive_snapshot_round_trip():
    """Os registros de descarte são SÓ METADADOS e sobrevivem ao
    snapshot/restauração; snapshots antigos, sem a chave, continuam
    válidos."""
    bus, failing, _ = _bus_with_secret_failure()
    bus.unsubscribe("x", failing)
    bus.retry_failed()
    assert len(bus.dropped_secret_failures) == 1
    snapshot = bus.failures_snapshot()
    _assert_no_secret(_dump(snapshot))
    assert len(snapshot["dropped_secret_failures"]) == 1
    assert snapshot["dropped_secret_failures"][0]["reason"] == "handler_missing"
    assert snapshot["dropped_secret_failures"][0]["content_class"] == "mission_secret"
    assert "event" not in snapshot["dropped_secret_failures"][0]

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (o descarte original + o restaurado).
    bus.restore_failures_snapshot(snapshot)
    assert len(bus.dropped_secret_failures) == 2
    drop = bus.dropped_secret_failures[0]
    assert drop.reason == "handler_missing"
    assert drop.event_name == "x"
    assert drop.sequence == 1
    assert drop.attempts == 1
    _assert_no_secret(_dump(bus.failures_snapshot()))

    # Snapshot antigo, sem a chave, continua válido.
    legacy = EventBus()
    legacy.restore_failures_snapshot({"schema_version": 1, "failures": []})
    assert legacy.dropped_secret_failures == ()
    assert legacy.failures == ()
