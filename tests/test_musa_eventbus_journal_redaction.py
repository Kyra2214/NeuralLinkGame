"""Módulo 13 — redação do payload secreto no journal do EventBus.

O módulo 10 verificava o conteúdo na entrega, mas o journal vazava o
segredo por outro caminho: a recusa appendava um ``DispatchFailure`` com
o ``WorldEvent`` INTEIRO (payload secreto incluído), ``content_refusals``
o expunha sem checagem de autorização, ``failures_snapshot()`` o
serializava via ``WorldEvent.to_dict()`` e ``restore_failures_snapshot()``
o ressuscitava. A afirmação do relatório do módulo 10 ("nunca incluir
conteúdo do payload no registro") valia só para ``error_message``.

Este módulo corrige o journal: recusas de conteúdo são SÓ METADADOS
(:class:`ContentRefusal`, sem campo de evento); a propriedade
``failures``, o retorno de ``retry_failed()`` e o snapshot só expõem
visões redigidas ou excluem falhas de conteúdo não-PUBLIC (o retry
dessas exige o barramento vivo); a restauração descarta payload secreto
inclusive de snapshots legados do módulo 10.

Os testes provam CONTEÚDO, não rótulos: buscam os valores secretos nas
formas serializadas (JSON do snapshot, ``to_dict()`` dos registros, texto
das propriedades) em vez de apenas afirmar que um campo foi removido.
Valores secretos distintivos (137, 211, 307) para que a busca não
confunda o segredo com sequência, tick ou outros números do envelope.
"""

import json

from neural_link_game.engine.events import (
    AccessClass,
    ContentRefusal,
    EventBus,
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


def _bus_with_secret_refusal():
    """Bus com uma recusa de conteúdo secreta; devolve (bus, recebidos)."""
    bus = EventBus()
    received = []
    bus.subscribe("x", lambda event: received.append(event.name),
                  allowed_access=PUBLIC_ONLY)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == []
    assert len(bus.content_refusals) == 1
    return bus, received


def test_secret_refusal_record_holds_no_payload():
    bus, _ = _bus_with_secret_refusal()
    refusal = bus.content_refusals[0]
    assert isinstance(refusal, ContentRefusal)
    assert not hasattr(refusal, "event")
    assert refusal.error_type == "ContentRefused"
    assert refusal.event_name == "x"
    assert refusal.sequence == 1
    assert refusal.tick == 1
    assert refusal.declared_class == "public"
    assert refusal.content_class == "mission_secret"
    assert refusal.allowed_classes == ("public",)
    _assert_no_secret(_dump(refusal.to_dict()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.content_refusals]))
    assert "event" not in refusal.to_dict()


def test_secret_refusal_never_reaches_the_snapshot_json():
    bus, _ = _bus_with_secret_refusal()
    snapshot = bus.failures_snapshot()
    _assert_no_secret(_dump(snapshot))
    assert snapshot["failures"] == []
    assert len(snapshot["content_refusals"]) == 1
    assert "event" not in snapshot["content_refusals"][0]
    assert snapshot["excluded_secret_failures"] == 0


def test_secret_refusal_round_trip_does_not_resurrect_the_payload():
    bus, _ = _bus_with_secret_refusal()
    snapshot = bus.failures_snapshot()
    _assert_no_secret(_dump(snapshot))

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (a recusa original + a restaurada).
    snapshot = json.loads(json.dumps(snapshot))
    bus.restore_failures_snapshot(snapshot)
    assert len(bus.content_refusals) == 2
    refusal = bus.content_refusals[0]
    assert not hasattr(refusal, "event")
    assert refusal.event_name == "x"
    assert refusal.content_class == "mission_secret"
    assert bus.failures == ()
    # O snapshot do bus restaurado também não contém o segredo.
    _assert_no_secret(_dump(bus.failures_snapshot()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.content_refusals]))


def test_legacy_snapshot_with_embedded_secret_event_is_restored_metadata_only():
    """Snapshot do módulo 10 (recusa com o evento inteiro embutido): a
    restauração extrai só os metadados e descarta o payload secreto."""
    legacy = {
        "schema_version": 1,
        "failures": [],
        "content_refusals": [{
            "event": {
                "sequence": 1, "tick": 1, "name": "x",
                "payload": dict(SECRET_PAYLOAD),
                "experiment_id": None, "episode_id": None,
                "actor_id": None, "target_id": None,
                "decision_id": None, "action_id": None,
                "consequence": {"cell": {"x": 211, "y": 307}},
                "access_class": "public", "schema_version": 1,
                "provenance": [],
            },
            "event_name": "x",
            "handler_name": "public_handler",
            "error_type": "ContentRefused",
            "error_message": (
                "conteúdo mission_secret excede a autorização do handler: "
                "classe declarada public; handler permite public"
            ),
        }],
    }
    assert "137" in _dump(legacy)  # sanidade: o fixture realmente carrega o segredo

    bus = EventBus()
    bus.restore_failures_snapshot(legacy)
    assert len(bus.content_refusals) == 1
    refusal = bus.content_refusals[0]
    assert not hasattr(refusal, "event")
    assert refusal.event_name == "x"
    assert refusal.sequence == 1
    assert refusal.declared_class == "public"
    assert refusal.content_class == "mission_secret"
    _assert_no_secret(_dump(bus.failures_snapshot()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.content_refusals]))


def test_secret_handler_failure_is_redacted_in_the_failures_property():
    """Agravante pré-existente: um handler que lança exceção sobre um
    evento secreto deixava o payload completo no journal de retry. A
    propriedade ``failures`` agora devolve a visão redigida."""
    bus = EventBus()
    calls = []

    def failing(event):
        calls.append(event.name)
        raise RuntimeError("transient")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == ["x"]
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    assert failure.error_type == "RuntimeError"
    assert failure.event_name == "x"
    assert failure.event.sequence == 1
    _assert_no_secret(_dump(failure.event.to_dict()))
    assert failure.event.payload == {"redacted": True}
    assert failure.event.consequence is None


def test_secret_handler_failure_is_excluded_from_the_snapshot():
    """O snapshot exclui a falha de conteúdo secreto (e conta a exclusão):
    o retry dela exige o barramento vivo — o snapshot nunca é um canal
    de retry para conteúdo secreto."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError("transient")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    snapshot = bus.failures_snapshot()
    _assert_no_secret(_dump(snapshot))
    assert snapshot["failures"] == []
    assert snapshot["excluded_secret_failures"] == 1


def test_legacy_snapshot_with_secret_failure_does_not_resurrect_it():
    """Snapshot legado (ou artesanal) com falha secreta em ``failures``:
    a restauração descarta a entrada — nada retryável com o segredo."""
    legacy = {
        "schema_version": 1,
        "failures": [{
            "event": {
                "sequence": 1, "tick": 1, "name": "x",
                "payload": dict(SECRET_PAYLOAD),
                "experiment_id": None, "episode_id": None,
                "actor_id": None, "target_id": None,
                "decision_id": None, "action_id": None,
                "consequence": None,
                "access_class": "public", "schema_version": 1,
                "provenance": [],
            },
            "event_name": "x",
            "handler_name": "failing",
            "error_type": "RuntimeError",
            "error_message": "transient",
        }],
        "content_refusals": [],
    }
    bus = EventBus()
    bus.restore_failures_snapshot(legacy)
    assert bus.failures == ()
    _assert_no_secret(_dump(bus.failures_snapshot()))


def test_retry_of_secret_failure_delivers_only_to_the_authorized_handler():
    """Retry de entrega falha de conteúdo secreto: reentrega ao handler
    autorizado (fila interna intacta), nunca ao handler PUBLIC, e não
    deixa o payload no journal — nem no retorno do retry."""
    bus = EventBus()
    state = {"fail": True}
    calls = []

    def flaky(event):
        calls.append(("all", event.payload.get("goal_distance")))
        if state["fail"]:
            raise RuntimeError("first")

    def public_handler(event):
        calls.append(("public", event.name))

    bus.subscribe("x", flaky, allowed_access=ALL, authorization=AUTH)
    bus.subscribe("x", public_handler)  # só PUBLIC
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == [("all", 137)]  # o handler PUBLIC foi recusado, não chamado
    assert len(bus.failures) == 1
    assert len(bus.content_refusals) == 1
    _assert_no_secret(_dump([item.to_dict() for item in bus.content_refusals]))
    _assert_no_secret(_dump(bus.failures_snapshot()))

    state["fail"] = False
    remaining = bus.retry_failed()
    assert remaining == ()
    assert calls == [("all", 137), ("all", 137)]
    assert bus.failures == ()
    assert len(bus.content_refusals) == 1  # o retry não duplica a recusa
    _assert_no_secret(_dump(bus.failures_snapshot()))


def test_retry_failed_return_value_is_redacted():
    """O retorno de ``retry_failed()`` (falhas restantes) também é visão
    legível: o evento redigido, nunca o payload secreto."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError("always")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    remaining = bus.retry_failed()
    assert len(remaining) == 1
    assert remaining[0].error_type == "RuntimeError"
    _assert_no_secret(_dump(remaining[0].event.to_dict()))
    assert remaining[0].event.payload == {"redacted": True}
    assert len(bus.failures) == 1  # a falha permanece no journal de retry


def test_public_half_of_a_failure_stays_visible():
    """Redação por metade: payload PUBLIC continua visível quando só a
    consequence é secreta — e vice-versa."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError("transient")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", {"count": 3}, access_class=AccessClass.PUBLIC,
                consequence={"cell": {"x": 211, "y": 307}})
    bus.dispatch_pending()
    assert len(bus.failures) == 1
    view = bus.failures[0].event
    assert view.payload == {"count": 3}
    assert view.consequence == {"redacted": True}

    bus2 = EventBus()
    bus2.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus2.publish(1, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC,
                 consequence={"status": "ok"})
    bus2.dispatch_pending()
    view2 = bus2.failures[0].event
    assert view2.payload == {"redacted": True}
    assert view2.consequence == {"status": "ok"}


def test_legitimate_public_failure_still_round_trips_and_retries():
    """Regressão positiva: falha PUBLIC legítima continua no snapshot,
    com o evento inteiro, e o retry continua funcionando após restore."""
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
    assert len(source.failures) == 1
    snapshot = source.failures_snapshot()
    assert snapshot["excluded_secret_failures"] == 0
    assert snapshot["failures"][0]["event"]["payload"] == {"value": 3}

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (a falha original + a restaurada).
    snapshot = json.loads(json.dumps(snapshot))
    source.restore_failures_snapshot(snapshot)
    assert len(source.failures) == 2
    assert source.failures[0].event.payload == {"value": 3}
    state["fail"] = False
    assert source.retry_failed() == ()
    assert delivered == [3, 3]
    assert source.failures == ()


def test_mixed_snapshot_keeps_public_and_excludes_secret():
    """Snapshot com uma falha PUBLIC e uma secreta: a PUBLIC fica com o
    evento inteiro; a secreta é excluída e contada."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError("transient")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", {"value": 3}, access_class=AccessClass.PUBLIC)
    bus.publish(2, "x", dict(SECRET_PAYLOAD), access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 2
    snapshot = bus.failures_snapshot()
    _assert_no_secret(_dump(snapshot))
    assert len(snapshot["failures"]) == 1
    assert snapshot["failures"][0]["event"]["payload"] == {"value": 3}
    assert snapshot["excluded_secret_failures"] == 1

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (2 falhas originais + 1 PUBLIC
    # restaurada; a secreta continua excluída do snapshot).
    snapshot = json.loads(json.dumps(snapshot))
    bus.restore_failures_snapshot(snapshot)
    assert len(bus.failures) == 3
    assert bus.failures[-1].event.payload == {"value": 3}
    _assert_no_secret(_dump(bus.failures_snapshot()))
