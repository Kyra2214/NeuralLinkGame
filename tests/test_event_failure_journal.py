"""Regressões do journal durável de falhas de despacho."""

import json
from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    issue_evaluator_authorization,
)

# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()


def test_event_bus_failure_journal_round_trip_and_retry():
    source = EventBus()
    source.publish(1, "runtime", {"value": 3}, access_class=AccessClass.RESTRICTED)
    calls = []

    def failing(_event):
        calls.append("failed")
        raise RuntimeError("transient")

    # Módulo 06 (2026-12-08): o evento é RESTRICTED, então o handler
    # precisa declarar a classe para recebê-lo; sem a declaração, o padrão
    # fechado (só PUBLIC) o excluiria da entrega.
    source.subscribe("runtime", failing, allowed_access={AccessClass.RESTRICTED}, authorization=AUTH)
    source.dispatch_pending()
    journal = source.failures_snapshot()

    # Módulo 27 (F4): o journal pertence ao bus de origem — o round-trip
    # é no mesmo bus (o restore é aditivo: 1 falha original + 1
    # restaurada). O dumps/loads prova que o journal serializa.
    journal = json.loads(json.dumps(journal))
    source.restore_failures_snapshot(journal)
    assert source.failures_snapshot()["failures"][0]["event"]["name"] == "runtime"

    # As duas tentativas falham de novo, mas as falhas permanecem
    # registradas e não somem.
    retry = source.retry_failed()
    assert len(retry) == 2
    assert len(source.failures) == 2
    assert calls == ["failed", "failed", "failed"]


def test_event_bus_restored_failure_can_succeed_after_handler_is_fixed():
    source = EventBus()
    source.publish(1, "runtime", {})
    state = {"fail": True}
    delivered = []

    def handler(event):
        if state["fail"]:
            raise RuntimeError("first")
        delivered.append(event.name)

    source.subscribe("runtime", handler)
    source.dispatch_pending()

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore é
    # no mesmo bus. Primeiro drena a falha original com o handler
    # corrigido; depois restaura o journal e retrya a cópia.
    journal = source.failures_snapshot()
    state["fail"] = False
    assert source.retry_failed() == ()
    assert delivered == ["runtime"]
    source.restore_failures_snapshot(journal)
    assert len(source.failures) == 1
    assert source.retry_failed() == ()
    assert delivered == ["runtime", "runtime"]
    assert source.failures == ()
