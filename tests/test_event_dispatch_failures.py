from neural_link_game.engine.events import EventBus


def test_failed_handler_isolated_and_recorded_while_other_handlers_receive_event():
    bus = EventBus()
    received = []

    def broken(event):
        raise RuntimeError("temporarily unavailable")

    def healthy(event):
        received.append(event.name)

    bus.subscribe("x", broken)
    bus.subscribe("x", healthy)
    bus.publish(1, "x", {"value": True})

    dispatched = bus.dispatch_pending()
    assert [event.name for event in dispatched] == ["x"]
    assert received == ["x"]
    assert len(bus.failures) == 1
    assert bus.failures[0].error_type == "RuntimeError"
    assert bus.pending_count == 0


def test_retry_failed_retries_only_failed_delivery():
    bus = EventBus()
    attempts = []
    state = {"fail": True}

    def flaky(event):
        attempts.append("flaky")
        if state["fail"]:
            raise ValueError("retry")

    def healthy(event):
        attempts.append("healthy")

    bus.subscribe("x", flaky)
    bus.subscribe("x", healthy)
    bus.publish(1, "x", {})
    bus.dispatch_pending()
    state["fail"] = False
    assert bus.retry_failed() == ()
    assert attempts == ["flaky", "healthy", "flaky"]
    assert bus.failures == ()
