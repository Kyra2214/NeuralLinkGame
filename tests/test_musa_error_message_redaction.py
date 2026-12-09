"""Módulo 14 — redação de mensagens de erro do EventBus.

O módulo 13 fechou o journal do payload, mas deixou aberta a outra
metade do registro: ``DispatchFailure.error_message`` recebia
``str(exc)`` direto. Um handler pode lançar uma exceção que inclua
coordenadas, conteúdo do payload, estado próprio ou qualquer dado de
missão — e a propriedade ``failures`` devolvia o evento redigido e ao
mesmo tempo expunha o segredo na mensagem de erro. O mesmo risco valia
para ``handler_name`` (``repr(handler)`` incorpora estado: o repr de um
``functools.partial`` inclui os argumentos vinculados) e para registros
restaurados de snapshots legados, cujo texto livre nunca foi validado.

A política (ver o relatório do módulo): a mensagem de erro exposta é
ESTRUTURADA — só metadados confiáveis (tipo da exceção, handler, nome
do evento, sequência, tick, classe declarada, classe do conteúdo). O
texto livre da exceção nunca entra num registro: as regras de texto do
módulo 01 redigem pares de coordenadas delimitados ou rotulados, mas um
número isolado (``"goal_distance 307"``) ou uma coordenada sem
delimitadores (``"137 211"``) passam como PUBLIC — redigir o texto
seria provar conteúdo com um classificador que não cobre o caso. Não
existe canal restrito seguro para o texto completo no barramento, então
nenhum é inventado: o texto só é observável no ponto do raise.

Os testes provam CONTEÚDO, não rótulos: buscam os valores secretos nas
formas serializadas (``error_message``, ``to_dict()``, JSON do snapshot,
retorno de ``retry_failed()``). Valores secretos distintivos (137, 211,
307) para que a busca não confunda o segredo com sequência, tick ou
outros números do envelope.
"""

import functools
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

SECRET_STRINGS = ("137", "211", "307", "goal_distance")


def _dump(value) -> str:
    return json.dumps(value, default=str, sort_keys=True)


def _assert_no_secret(serialized: str) -> None:
    for secret in SECRET_STRINGS:
        assert secret not in serialized, f"segredo {secret!r} presente em: {serialized}"


def _assert_diagnosis(failure, *, error_type, handler_name, event_name):
    """Diagnóstico legítimo preservado: tipo, handler e evento presentes."""
    assert failure.error_type == error_type
    assert failure.handler_name == handler_name
    assert failure.event_name == event_name
    assert error_type in failure.error_message
    assert handler_name in failure.error_message
    assert event_name in failure.error_message


def test_secret_exception_text_never_reaches_any_surface():
    """Exceção com coordenadas e goal_distance: nenhuma superfície expõe
    os valores — error_message, .failures, to_dict(), snapshot e retorno
    do retry."""
    bus = EventBus()
    calls = []

    def failing(event):
        calls.append(event.name)
        raise RuntimeError("falhou na célula (137, 211); goal_distance 307")

    bus.subscribe("x", failing)  # só PUBLIC; o evento é PUBLIC limpo
    bus.publish(1, "x", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert calls == ["x"]
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    _assert_no_secret(failure.error_message)
    _assert_no_secret(_dump(failure.to_dict()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.failures]))
    _assert_no_secret(_dump(bus.failures_snapshot()))
    _assert_diagnosis(
        failure, error_type="RuntimeError",
        handler_name=failing.__qualname__, event_name="x",
    )
    # O retry também não expõe o segredo no retorno.
    remaining = bus.retry_failed()
    assert len(remaining) == 1
    _assert_no_secret(_dump(remaining[0].to_dict()))
    _assert_no_secret(remaining[0].error_message)


def test_bare_secret_numbers_without_delimiters_are_not_exposed():
    """O caso que a redação de texto NÃO cobre: número isolado e
    coordenada sem delimitadores passam como PUBLIC nas regras do
    módulo 01 — por isso o texto da exceção é descartado, não redigido.
    Se a política fosse só redigir o texto, estes dois testes falhariam."""
    bus = EventBus()

    def bare_distance(event):
        raise ValueError("goal_distance 307")

    def bare_coords(event):
        raise RuntimeError("célula 137 211 sem rumo")

    bus.subscribe("x", bare_distance)
    bus.subscribe("y", bare_coords)
    bus.publish(1, "x", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    bus.publish(2, "y", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 2
    for failure in bus.failures:
        _assert_no_secret(failure.error_message)
        _assert_no_secret(_dump(failure.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))
    _assert_no_secret(_dump([item.to_dict() for item in bus.failures]))


def test_exception_quoting_the_secret_payload_does_not_leak_it():
    """Handler autorizado que lança a exceção com o repr do payload
    secreto: a visão redigida, o snapshot e o retorno do retry não
    contêm o segredo; a falha secreta segue excluída do snapshot."""
    bus = EventBus()

    def failing(event):
        raise RuntimeError(f"não consegui processar {event.payload!r}")

    bus.subscribe("x", failing, allowed_access=ALL, authorization=AUTH)
    bus.publish(
        1, "x",
        {"goal_distance": 307, "cell": {"x": 137, "y": 211}},
        access_class=AccessClass.PUBLIC,
    )
    bus.dispatch_pending()
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    _assert_no_secret(failure.error_message)
    _assert_no_secret(_dump(failure.to_dict()))
    assert failure.event.payload == {"redacted": True}
    snapshot = bus.failures_snapshot()
    _assert_no_secret(_dump(snapshot))
    assert snapshot["failures"] == []
    assert snapshot["excluded_secret_failures"] == 1
    remaining = bus.retry_failed()
    assert len(remaining) == 1
    _assert_no_secret(_dump(remaining[0].to_dict()))
    _assert_no_secret(remaining[0].error_message)


def test_partial_handler_bound_args_do_not_leak_into_handler_name():
    """O repr de um partial inclui os argumentos vinculados — antes, um
    handler parcial com (137, 211) vinculados vazava os valores no
    handler_name. O nome agora é o do chamável embrulhado, e o retry
    continua encontrando o handler por ele."""
    bus = EventBus()
    state = {"fail": True}
    delivered = []

    def flaky(bound_x, bound_y, event):
        if state["fail"]:
            raise RuntimeError("first")
        delivered.append((bound_x, bound_y, event.name))

    handler = functools.partial(flaky, 137, 211)
    bus.subscribe("x", handler)
    bus.publish(1, "x", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    assert failure.handler_name == f"partial({flaky.__qualname__})"
    _assert_no_secret(failure.handler_name)
    _assert_no_secret(_dump(failure.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))
    state["fail"] = False
    assert bus.retry_failed() == ()
    assert delivered == [(137, 211, "x")]
    assert bus.failures == ()


class _SecretStateHandler:
    """Instância chamável cujo repr incorpora estado secreto e cujo
    ``__qualname__`` é bloqueado: o código antigo usaria o repr."""

    def __init__(self):
        self.secret_cell = (137, 211)
        self.secret_distance = 307
        self.calls = []

    def __getattribute__(self, name):
        if name == "__qualname__":
            raise AttributeError("__qualname__")
        return super().__getattribute__(name)

    def __call__(self, event):
        self.calls.append(event.name)
        raise RuntimeError("boom")

    def __repr__(self):
        return (
            f"_SecretStateHandler(secret_cell={self.secret_cell}, "
            f"goal_distance={self.secret_distance})"
        )


def test_callable_instance_repr_state_does_not_leak_into_handler_name():
    bus = EventBus()
    handler = _SecretStateHandler()
    bus.subscribe("x", handler)
    bus.publish(1, "x", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert handler.calls == ["x"]
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    assert failure.handler_name == "_SecretStateHandler"
    _assert_no_secret(failure.handler_name)
    _assert_no_secret(failure.error_message)
    _assert_no_secret(_dump(failure.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))


class _ExplodingReprHandler:
    """Se o repr fosse chamado, o despacho explodiria: o código antigo
    avaliava ``repr(handler)`` ansiosamente como default do getattr."""

    def __call__(self, event):
        raise RuntimeError("boom")

    def __repr__(self):
        raise RuntimeError("repr não deve ser chamado")


def test_handler_repr_is_never_invoked():
    bus = EventBus()
    handler = _ExplodingReprHandler()
    bus.subscribe("x", handler)
    bus.publish(1, "x", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 1
    assert bus.failures[0].handler_name == "_ExplodingReprHandler"
    assert bus.failures[0].error_type == "RuntimeError"


def test_content_refusal_message_holds_no_payload_or_consequence():
    """A mensagem de recusa é só rótulos de classe: payload e consequence
    secretos não entram nela — nem no registro, nem no snapshot."""
    bus = EventBus()
    bus.subscribe("x", lambda event: None, allowed_access=PUBLIC_ONLY)
    bus.publish(
        1, "x",
        {"goal_distance": 307, "cell": {"x": 137, "y": 211}},
        access_class=AccessClass.PUBLIC,
        consequence={"cell": {"x": 137, "y": 211}},
    )
    bus.dispatch_pending()
    assert len(bus.content_refusals) == 1
    refusal = bus.content_refusals[0]
    _assert_no_secret(refusal.error_message)
    _assert_no_secret(_dump(refusal.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))
    assert refusal.error_type == "ContentRefused"
    assert refusal.declared_class == "public"
    assert refusal.content_class == "mission_secret"
    assert refusal.allowed_classes == ("public",)
    assert "mission_secret" in refusal.error_message
    assert "public" in refusal.error_message


def test_partial_handler_refusal_name_is_safe():
    """A recusa de conteúdo de um handler parcial também usa o nome
    seguro — sem os argumentos vinculados."""
    bus = EventBus()

    def handler(bound, event):
        pass

    bus.subscribe("x", functools.partial(handler, 137),
                  allowed_access=PUBLIC_ONLY)
    bus.publish(1, "x", {"goal_distance": 307}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.content_refusals) == 1
    refusal = bus.content_refusals[0]
    assert refusal.handler_name == f"partial({handler.__qualname__})"
    _assert_no_secret(_dump(refusal.to_dict()))


def test_snapshot_restore_round_trip_with_secret_exception_stays_clean():
    """Falha PUBLIC com exceção secreta sobrevive ao snapshot→restore
    sem tornar o segredo acessível — e o retry continua funcionando."""
    source = EventBus()
    state = {"fail": True}
    delivered = []

    def flaky(event):
        if state["fail"]:
            raise RuntimeError("falhou em (137, 211); goal_distance 307")
        delivered.append(event.payload["value"])

    source.subscribe("x", flaky)
    source.publish(1, "x", {"value": 3}, access_class=AccessClass.PUBLIC)
    source.dispatch_pending()
    assert len(source.failures) == 1
    snapshot = source.failures_snapshot()
    _assert_no_secret(_dump(snapshot))
    assert len(snapshot["failures"]) == 1

    # Módulo 27 (F4): o journal pertence ao bus de origem — o restore
    # é no mesmo bus e é aditivo (a falha original + a restaurada).
    source.restore_failures_snapshot(snapshot)
    assert len(source.failures) == 2
    failure = source.failures[0]
    _assert_no_secret(failure.error_message)
    _assert_no_secret(_dump(failure.to_dict()))
    _assert_no_secret(_dump(source.failures_snapshot()))
    _assert_diagnosis(
        failure, error_type="RuntimeError",
        handler_name=flaky.__qualname__, event_name="x",
    )
    state["fail"] = False
    assert source.retry_failed() == ()
    assert delivered == [3, 3]
    assert source.failures == ()


def test_legacy_snapshot_with_secret_error_message_is_sanitized_on_restore():
    """Snapshot legado (ou artesanal) com error_message secreto e
    handler_name com repr: a restauração reconstrói a mensagem a partir
    dos metadados e descarta o nome sem forma de qualname."""
    legacy = {
        "schema_version": 1,
        "failures": [{
            "event": {
                "sequence": 1, "tick": 1, "name": "x",
                "payload": {"value": 3},
                "experiment_id": None, "episode_id": None,
                "actor_id": None, "target_id": None,
                "decision_id": None, "action_id": None,
                "consequence": None,
                "access_class": "public", "schema_version": 1,
                "provenance": [],
            },
            "event_name": "x",
            "handler_name": (
                "functools.partial(<function failing at 0x7f0000000000>, 137, 211)"
            ),
            "error_type": "RuntimeError",
            "error_message": "falhou na célula (137, 211); goal_distance 307",
        }],
        "content_refusals": [{
            "event_name": "x",
            "sequence": 2,
            "tick": 1,
            "handler_name": "public_handler",
            "error_type": "ContentRefused",
            "error_message": "recusado porque goal_distance 307 na célula (137, 211)",
            "declared_class": "public",
            "content_class": "mission_secret",
            "allowed_classes": ["public"],
        }],
    }
    assert "137" in _dump(legacy)  # sanidade: o fixture realmente carrega o segredo

    bus = EventBus()
    bus.restore_failures_snapshot(legacy)
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    assert failure.event.payload == {"value": 3}
    assert failure.handler_name == "unknown"
    assert failure.error_type == "RuntimeError"
    _assert_no_secret(failure.error_message)
    _assert_no_secret(_dump(failure.to_dict()))
    assert len(bus.content_refusals) == 1
    refusal = bus.content_refusals[0]
    assert refusal.content_class == "mission_secret"
    assert refusal.declared_class == "public"
    assert refusal.allowed_classes == ("public",)
    _assert_no_secret(refusal.error_message)
    _assert_no_secret(_dump(refusal.to_dict()))
    _assert_no_secret(_dump(bus.failures_snapshot()))


def test_legitimate_public_failure_stays_diagnosable_and_retryable():
    """Regressão positiva: falha PUBLIC com mensagem limpa continua
    diagnosticável (tipo, handler, evento) e o retry funciona. O texto
    livre da exceção não é preservado nem quando limpo — por desenho:
    o diagnóstico vem dos metadados, não do texto."""
    bus = EventBus()
    state = {"fail": True}
    delivered = []

    def handler(event):
        if state["fail"]:
            raise ValueError("boom")
        delivered.append(event.payload["value"])

    bus.subscribe("x", handler)
    bus.publish(1, "x", {"value": 3}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(bus.failures) == 1
    failure = bus.failures[0]
    _assert_diagnosis(
        failure, error_type="ValueError",
        handler_name=handler.__qualname__, event_name="x",
    )
    assert "boom" not in failure.error_message
    state["fail"] = False
    assert bus.retry_failed() == ()
    assert delivered == [3]
    assert bus.failures == ()
