"""Módulo 10 — EventBus verifica o conteúdo na entrega.

Antes deste módulo, ``EventBus._deliver`` só testava
``event.access_class in allowed``: a classificação declarada nunca era
confrontada com o conteúdo. Um produtor que publicava
``access_class=PUBLIC`` com ``goal_distance`` ou a localização de B no
payload entregava o segredo a qualquer handler autorizado a PUBLIC.

A entrega agora exige as duas autorizações: a classe declarada do evento
(módulo 06, filtro por conjunto) **e** a classe do conteúdo, calculada
pela política unificada do módulo 01 (:func:`classify_payload`, em
``memory.access_policy`` — não existe segunda classificação aqui). A
autorização de conteúdo é um teto: o handler recebe o evento quando a
classe do conteúdo não excede a sua autorização máxima (quem pode receber
RESTRICTED pode receber conteúdo PUBLIC ou INDIVIDUAL, mas não
MISSION_SECRET). A recusa por conteúdo é silenciosa como a de
autorização — não é falha, não vira exceção — mas é registrada no journal
de recusas de conteúdo (``bus.content_refusals``, registros
``DispatchFailure`` com ``error_type == "ContentRefused"``), distinguível
de erro de handler, e nunca entra no journal de retry.

Adendo (módulo 13, 2026-12-08): os registros de recusa **não** guardam
mais o evento — são SÓ METADADOS (:class:`ContentRefusal`, sem campo
``event``). O módulo 10 afirmava que o registro nunca incluía conteúdo
do payload, mas isso valia só para ``error_message``: o campo ``event``
do registro carregava o payload inteiro, e o snapshot/restore o
ressuscitava. O teste 10 abaixo foi atualizado como mudança intencional
de comportamento: a asserção de presença do payload no registro virou
asserção de ausência (metadados + ``not hasattr(refusal, "event")``).
"""

import json
from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    issue_evaluator_authorization,
)

# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

ALL = frozenset(AccessClass)
PUBLIC_ONLY = frozenset({AccessClass.PUBLIC})
OPERATOR = frozenset({AccessClass.PUBLIC, AccessClass.INDIVIDUAL, AccessClass.RESTRICTED})


def _bus_with(*allowed_sets):
    """Bus com um handler por conjunto permitido; devolve (bus, recebidos)."""
    bus = EventBus()
    received = []

    for index, allowed in enumerate(allowed_sets):
        def handler(event, index=index):
            received.append((index, event.name))

        bus.subscribe("*", handler, allowed_access=allowed, authorization=AUTH)
    return bus, received


def test_public_event_with_goal_distance_is_not_delivered_to_public_handler():
    bus, received = _bus_with(PUBLIC_ONLY, ALL)
    bus.publish(1, "x", {"goal_distance": 5}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == [(1, "x")]  # só o handler de todas as classes recebe
    assert bus.failures == ()
    assert len(bus.content_refusals) == 1
    refusal = bus.content_refusals[0]
    assert refusal.error_type == "ContentRefused"
    assert refusal.event_name == "x"
    assert "mission_secret" in refusal.error_message
    assert "public" in refusal.error_message


def test_public_event_with_clean_payload_is_delivered():
    bus, received = _bus_with(PUBLIC_ONLY)
    bus.publish(1, "x", {"count": 3, "status": "ok", "individual_id": "a"},
                access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == [(0, "x")]
    assert bus.content_refusals == ()
    assert bus.failures == ()


def test_accounting_scalars_are_not_reclassified_as_secret():
    """Campos contábeis seguros de um evento PUBLIC continuam PUBLIC."""
    bus, received = _bus_with(PUBLIC_ONLY)
    bus.publish(1, "x", {
        "individual_id": "a", "discovery_id": "door-opened:porta-1",
        "context_id": "ctx", "globally_validated": True,
        "count": 2, "score": 2, "tick": 5, "items": [1],
    }, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == [(0, "x")]
    assert bus.content_refusals == ()


def test_mission_secret_event_is_not_delivered_to_public_handler():
    bus, received = _bus_with(PUBLIC_ONLY, ALL)
    bus.publish(1, "x", {"entity_id": "a", "zone_id": "z"},
                access_class=AccessClass.MISSION_SECRET, authorization=AUTH)
    bus.dispatch_pending()
    # Recusa pela classe declarada (módulo 06): não é recusa de conteúdo.
    assert received == [(1, "x")]
    assert bus.content_refusals == ()
    assert bus.failures == ()


def test_misclassified_producer_does_not_leak_to_any_handler():
    """Produtor declara PUBLIC mas carrega célula/coordenadas no payload:
    nenhum handler sem MISSION_SECRET recebe — nem o de operador."""
    bus, received = _bus_with(PUBLIC_ONLY, OPERATOR, ALL)
    bus.publish(1, "x", {"cell": {"x": 3, "y": 4}}, access_class=AccessClass.PUBLIC)
    bus.publish(1, "x", {"location": {"x": 3, "y": 4}}, access_class=AccessClass.PUBLIC)
    bus.publish(1, "x", {"hint": [3.0, 0.0]}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == [(2, "x"), (2, "x"), (2, "x")]
    assert len(bus.content_refusals) == 6  # 3 eventos x 2 handlers recusados
    assert all(r.error_type == "ContentRefused" for r in bus.content_refusals)
    assert bus.failures == ()


def test_discovery_like_event_is_refused_to_operator_view():
    """Caso de produção: discovery INDIVIDUAL com metadata/célula tem
    conteúdo MISSION_SECRET — a visão do operador (PUBLIC+INDIVIDUAL+
    RESTRICTED) não o recebe; só o arquivo de auditoria recebe."""
    bus, received = _bus_with(OPERATOR, ALL)
    bus.publish(1, "discovery.new", {
        "individual_id": "me", "discovery_id": "spatial-cell:3:7",
        "context_id": "ctx", "globally_validated": True,
        "metadata": {"consequence": {"cell": {"x": 3, "y": 7}},
                     "state": [0.1], "action": [1.0]},
    }, access_class=AccessClass.INDIVIDUAL)
    bus.dispatch_pending()
    assert received == [(1, "discovery.new")]
    assert len(bus.content_refusals) == 1
    assert bus.content_refusals[0].error_type == "ContentRefused"
    assert bus.failures == ()


def test_event_with_invalid_access_marker_is_not_delivered_to_public_handler():
    """Marcador inválido no conteúdo classifica como MISSION_SECRET
    (módulo 09, falha fechada), nunca PUBLIC."""
    bus, received = _bus_with(PUBLIC_ONLY, ALL)
    bus.publish(1, "x", {"access_class": "misson_secret", "lesson": "ok"},
                access_class=AccessClass.PUBLIC)
    bus.publish(1, "x", {"access_class": "top_secret_2077", "lesson": "ok"},
                access_class=AccessClass.PUBLIC)
    bus.publish(1, "x", {"data": {"access_class": "misson_secret",
                                  "cell": {"x": 1, "y": 2}}},
                access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == [(1, "x"), (1, "x"), (1, "x")]
    assert len(bus.content_refusals) == 3
    assert bus.failures == ()


def test_free_text_with_coordinates_is_not_delivered_to_public_handler():
    bus, received = _bus_with(PUBLIC_ONLY, ALL)
    bus.publish(1, "x", {"note": "chegou ao destino (3, 4)"},
                access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert received == [(1, "x")]
    assert len(bus.content_refusals) == 1
    assert bus.failures == ()


def test_secret_in_consequence_is_not_delivered_to_public_handler():
    """A consequence do envelope também é conteúdo: segredo nela não vaza
    por um payload limpo."""
    bus, received = _bus_with(PUBLIC_ONLY, ALL)
    bus.publish(1, "x", {"status": "accepted"}, access_class=AccessClass.PUBLIC,
                consequence={"cell": {"x": 3, "y": 4}})
    bus.dispatch_pending()
    assert received == [(1, "x")]
    assert len(bus.content_refusals) == 1
    assert bus.failures == ()


def test_content_refusal_is_distinguishable_from_handler_error():
    bus = EventBus()
    calls = []

    def failing(event):
        calls.append("failed")
        raise RuntimeError("transient")

    def public_handler(event):
        calls.append("public")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.subscribe("x", public_handler)  # só PUBLIC
    bus.publish(1, "x", {"goal_distance": 5}, access_class=AccessClass.PUBLIC)
    bus.publish(1, "x", {"count": 1}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    # O evento com segredo: recusa de conteúdo para o handler PUBLIC, erro
    # de handler para o handler de todas as classes. O evento limpo chega
    # aos dois (e falha no primeiro).
    assert calls == ["failed", "failed", "public"]
    assert len(bus.failures) == 2
    assert all(f.error_type == "RuntimeError" for f in bus.failures)
    assert len(bus.content_refusals) == 1
    assert bus.content_refusals[0].error_type == "ContentRefused"
    # Módulo 13 (mudança intencional): a recusa é SÓ METADADOS — não há
    # campo ``event`` no registro, então o payload secreto não está nele.
    refusal = bus.content_refusals[0]
    assert not hasattr(refusal, "event")
    assert refusal.event_name == "x"
    assert refusal.sequence == 1
    assert refusal.content_class == "mission_secret"
    assert refusal.declared_class == "public"


def test_content_refusal_never_creates_a_retryable_failure():
    bus = EventBus()
    calls = []
    bus.subscribe("x", lambda event: calls.append(event.name))
    bus.publish(1, "x", {"goal_distance": 5}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == []
    assert bus.failures == ()
    assert bus.retry_failed() == ()
    assert calls == []  # o retry não tenta a entrega recusada
    assert len(bus.content_refusals) == 1  # e não duplica o registro


def test_content_refusals_survive_the_failure_journal_round_trip():
    source = EventBus()
    source.subscribe("x", lambda event: None)
    source.publish(1, "x", {"goal_distance": 5}, access_class=AccessClass.PUBLIC)
    source.dispatch_pending()
    assert len(source.content_refusals) == 1

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (a recusa original + a restaurada).
    restored_snapshot = json.loads(json.dumps(source.failures_snapshot()))
    source.restore_failures_snapshot(restored_snapshot)
    assert len(source.content_refusals) == 2
    assert source.content_refusals[0].error_type == "ContentRefused"
    assert source.failures == ()
    # Snapshot antigo, sem a chave, continua válido.
    legacy = EventBus()
    legacy.restore_failures_snapshot({"schema_version": 1, "failures": []})
    assert legacy.content_refusals == ()


def test_retry_of_a_handler_error_still_respects_the_content_check():
    """Um erro de handler é retryado (comportamento existente); mas se o
    handler passa a não estar autorizado para o conteúdo, o retry recusa
    em vez de falhar de novo — e a falha some do journal de retry."""
    bus = EventBus()
    state = {"fail": True}
    calls = []

    def handler(event):
        calls.append(event.name)
        if state["fail"]:
            raise RuntimeError("first")

    bus.subscribe("x", handler, allowed_access=ALL, authorization=AUTH)
    bus.publish(1, "x", {"goal_distance": 5}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 1
    state["fail"] = False
    assert bus.retry_failed() == ()
    assert calls == ["x", "x"]
    assert bus.failures == ()
    assert bus.content_refusals == ()


def test_restricted_vector_payload_is_refused_to_restricted_handler():
    """Caso de produção (collision.resolved): vetor numérico no payload é
    forma sensível (módulo 01) — conteúdo MISSION_SECRET, recusado a um
    handler só RESTRICTED, entregue ao arquivo de auditoria."""
    bus, received = _bus_with(
        frozenset({AccessClass.RESTRICTED}), ALL)
    bus.publish(1, "collision.resolved", {
        "entity_a": "a", "entity_b": "b",
        "normal": [0.0, 1.0], "penetration": 0.01, "cause": "contact",
    }, access_class=AccessClass.RESTRICTED)
    bus.dispatch_pending()
    assert received == [(1, "collision.resolved")]
    assert len(bus.content_refusals) == 1
    assert bus.failures == ()
