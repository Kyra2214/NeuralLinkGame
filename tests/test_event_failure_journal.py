"""Regressões do journal durável de falhas de despacho."""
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

    restored = EventBus()
    restored.restore_failures_snapshot(journal)
    restored.subscribe("runtime", failing, allowed_access={AccessClass.RESTRICTED}, authorization=AUTH)
    assert restored.failures_snapshot()["failures"][0]["event"]["name"] == "runtime"

    # A segunda tentativa ainda falha, mas a falha permanece registrada e não some.
    retry = restored.retry_failed()
    assert len(retry) == 1
    assert len(restored.failures) == 1
    assert calls == ["failed", "failed"]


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

    restored = EventBus()
    restored.restore_failures_snapshot(source.failures_snapshot())
    state["fail"] = False
    restored.subscribe("runtime", handler)
    assert restored.retry_failed() == ()
    assert delivered == ["runtime"]
    assert restored.failures == ()
