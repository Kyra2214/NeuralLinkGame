"""Módulo 18 — dispatch_pending devolve a visão autorizada do chamador.

Antes deste módulo, ``EventBus.dispatch_pending()`` devolvia os
``WorldEvent`` inteiros a qualquer chamador que segurasse o barramento:
um evento declarado PUBLIC com ``goal_distance`` ou a célula de B no
payload chegava em claro ao chamador mesmo que nenhum handler estivesse
autorizado a recebê-lo — bypass em processo da regra de entrega dos
módulos 06/10, a mesma fronteira que o módulo 17 fechou em
``World.recent_events`` pelo lado do mundo. Os testes abaixo provam
conteúdo, não rótulos — com valores secretos distintivos (coordenadas
137/211, ``goal_distance`` 307) — buscando os valores no retorno
serializado (repr + ``to_dict()``).
"""

import unittest

import pytest

from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    WorldEvent,
    issue_evaluator_authorization,
)

# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()
from neural_link_game.engine.world import World

FULL = frozenset(AccessClass)
PUBLIC_ONLY = frozenset({AccessClass.PUBLIC})

SECRET_CELL = {"x": 137, "y": 211}
SECRET_DISTANCE = 307


def _dump(events):
    """Tudo o que um chamador poderia inspecionar: repr e dicionários."""
    return repr(events) + repr([event.to_dict() for event in events])


def _bus_with_mixed_events():
    """Barramento com um evento secreto declarado PUBLIC (payload e
    consequence aninhados), um limpo e um declarado MISSION_SECRET de
    conteúdo PUBLIC — sem despacho."""
    bus = EventBus()
    bus.publish(
        1, "custom.secret",
        {"goal_distance": SECRET_DISTANCE, "cell": dict(SECRET_CELL)},
        consequence={"cell": dict(SECRET_CELL)},
        access_class=AccessClass.PUBLIC,
    )
    bus.publish(
        1, "custom.clean",
        {"note": "ok"},
        consequence={"note": "done"},
        access_class=AccessClass.PUBLIC,
    )
    bus.publish(
        1, "goal.reached",
        # Conteúdo PUBLIC (módulo 20: "door-1" é opaco — "goal" aqui
        # classificaria o conteúdo como MISSION_SECRET pela regra 9).
        {"entity_id": "agent", "zone_id": "door-1"},
        access_class=AccessClass.MISSION_SECRET,
        authorization=AUTH,
    )
    return bus


class DefaultCallerTests(unittest.TestCase):
    def test_default_caller_gets_no_secret_content(self) -> None:
        bus = _bus_with_mixed_events()
        dispatched = bus.dispatch_pending()
        by_name = {event.name: event for event in dispatched}
        # O evento nunca some do retorno — só o conteúdo secreto.
        self.assertEqual(len(dispatched), 3)
        self.assertEqual(by_name["custom.secret"].payload, {"redacted": True})
        self.assertEqual(by_name["custom.secret"].consequence, {"redacted": True})
        # Os valores secretos não aparecem em nenhuma saída do chamador.
        self.assertNotIn("137", _dump(dispatched))
        self.assertNotIn("211", _dump(dispatched))
        self.assertNotIn("307", _dump(dispatched))
        self.assertNotIn("goal_distance", _dump(dispatched))

    def test_default_caller_still_sees_names_sequences_and_public_content(self) -> None:
        bus = _bus_with_mixed_events()
        dispatched = bus.dispatch_pending()
        by_name = {event.name: event for event in dispatched}
        self.assertEqual(
            [event.name for event in dispatched],
            ["custom.secret", "custom.clean", "goal.reached"],
        )
        self.assertEqual([event.sequence for event in dispatched], [1, 2, 3])
        self.assertEqual(by_name["custom.clean"].payload, {"note": "ok"})
        self.assertEqual(by_name["custom.clean"].consequence, {"note": "done"})
        self.assertEqual(by_name["custom.secret"].access_class, AccessClass.PUBLIC)
        self.assertEqual(by_name["goal.reached"].access_class, AccessClass.MISSION_SECRET)

    def test_public_only_caller_matches_default(self) -> None:
        explicit = _bus_with_mixed_events().dispatch_pending(allowed_access=PUBLIC_ONLY)
        default = _bus_with_mixed_events().dispatch_pending()
        self.assertEqual(explicit, default)

    def test_content_class_decides_not_the_declared_label(self) -> None:
        bus = _bus_with_mixed_events()
        by_name = {event.name: event for event in bus.dispatch_pending()}
        # Declarado MISSION_SECRET, conteúdo PUBLIC: visível — o conteúdo
        # decide, não o rótulo (módulos 01/09). O zone_id é opaco
        # ("door-1"); "goal" aqui seria conteúdo MISSION_SECRET (módulo 20).
        self.assertEqual(
            by_name["goal.reached"].payload,
            {"entity_id": "agent", "zone_id": "door-1"},
        )
        # Declarado PUBLIC, conteúdo secreto: redigido — o rótulo não
        # abre o conteúdo (módulo 10).
        self.assertEqual(by_name["custom.secret"].payload, {"redacted": True})

    def test_queue_is_drained_and_second_dispatch_is_empty(self) -> None:
        bus = _bus_with_mixed_events()
        self.assertEqual(len(bus.dispatch_pending()), 3)
        self.assertEqual(bus.dispatch_pending(), ())


class HalfRedactionTests(unittest.TestCase):
    def test_secret_payload_public_consequence(self) -> None:
        bus = EventBus()
        bus.publish(
            1, "custom.half",
            {"goal_distance": SECRET_DISTANCE},
            consequence={"note": "ok"},
            access_class=AccessClass.PUBLIC,
        )
        (event,) = bus.dispatch_pending()
        self.assertEqual(event.payload, {"redacted": True})
        self.assertEqual(event.consequence, {"note": "ok"})
        self.assertNotIn("307", _dump((event,)))

    def test_public_payload_secret_consequence(self) -> None:
        bus = EventBus()
        bus.publish(
            1, "custom.half",
            {"note": "ok"},
            consequence={"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        (event,) = bus.dispatch_pending()
        self.assertEqual(event.payload, {"note": "ok"})
        self.assertEqual(event.consequence, {"redacted": True})
        self.assertNotIn("307", _dump((event,)))


class NestedStructureTests(unittest.TestCase):
    def test_nested_secret_values_do_not_leak(self) -> None:
        bus = EventBus()
        bus.publish(
            1, "custom.nested",
            {
                "route": [{"x": 137, "y": 211}, {"x": 138, "y": 212}],
                "meta": {"goal_distance": SECRET_DISTANCE},
            },
            consequence={"path": {"cells": [[137, 211]]}},
            access_class=AccessClass.PUBLIC,
        )
        (event,) = bus.dispatch_pending()
        self.assertEqual(event.payload, {"redacted": True})
        self.assertEqual(event.consequence, {"redacted": True})
        self.assertNotIn("137", _dump((event,)))
        self.assertNotIn("211", _dump((event,)))
        self.assertNotIn("307", _dump((event,)))

    def test_authorized_caller_sees_nested_secret_intact(self) -> None:
        bus = EventBus()
        bus.publish(
            1, "custom.nested",
            {
                "route": [{"x": 137, "y": 211}],
                "meta": {"goal_distance": SECRET_DISTANCE},
            },
            consequence={"path": {"cells": [[137, 211]]}},
            access_class=AccessClass.PUBLIC,
        )
        (event,) = bus.dispatch_pending(allowed_access=FULL, authorization=AUTH)
        self.assertEqual(
            event.payload["route"], [{"x": 137, "y": 211}]
        )
        self.assertEqual(event.payload["meta"], {"goal_distance": 307})
        self.assertEqual(event.consequence, {"path": {"cells": [[137, 211]]}})


class AuthorizedCallerTests(unittest.TestCase):
    def test_authorized_caller_receives_full_event(self) -> None:
        bus = _bus_with_mixed_events()
        dispatched = bus.dispatch_pending(allowed_access=FULL, authorization=AUTH)
        by_name = {event.name: event for event in dispatched}
        secret = by_name["custom.secret"]
        self.assertEqual(
            secret.payload,
            {"goal_distance": 307, "cell": {"x": 137, "y": 211}},
        )
        self.assertEqual(secret.consequence, {"cell": {"x": 137, "y": 211}})
        # Correlação preservada: mesma sequência/tick da visão redigida.
        self.assertEqual(secret.sequence, 1)
        self.assertEqual(secret.tick, 1)
        self.assertEqual(by_name["goal.reached"].access_class, AccessClass.MISSION_SECRET)

    def test_dispatch_pending_for_matches_keyword_form(self) -> None:
        self.assertEqual(
            _bus_with_mixed_events().dispatch_pending_for(FULL, authorization=AUTH),
            _bus_with_mixed_events().dispatch_pending(allowed_access=FULL, authorization=AUTH),
        )
        self.assertEqual(
            _bus_with_mixed_events().dispatch_pending_for(),
            _bus_with_mixed_events().dispatch_pending(),
        )

    def test_handler_delivery_is_unchanged_by_the_return_change(self) -> None:
        # A entrega aos handlers continua pela regra de _deliver
        # (módulos 06/10): o retorno redigido não altera quem recebe o
        # quê — o handler PUBLIC não recebe o segredo, o autorizado sim.
        bus = _bus_with_mixed_events()
        public_received = []
        authorized_received = []
        bus.subscribe("custom.secret", lambda event: public_received.append(event))
        bus.subscribe(
            "custom.secret",
            lambda event: authorized_received.append(event),
            allowed_access=FULL, authorization=AUTH,
        )
        dispatched = bus.dispatch_pending()
        self.assertEqual(public_received, [])
        self.assertEqual(len(authorized_received), 1)
        self.assertEqual(
            authorized_received[0].payload["goal_distance"], SECRET_DISTANCE
        )
        # E o retorno ao chamador sem declaração continua redigido.
        self.assertEqual(
            {e.name: e for e in dispatched}["custom.secret"].payload,
            {"redacted": True},
        )


class InvalidAuthorizationTests(unittest.TestCase):
    def test_invalid_allowed_access_is_rejected_eagerly(self) -> None:
        bus = EventBus()
        # Validação ansiosa: rejeita mesmo com a fila vazia — validar
        # só ao encontrar o primeiro evento aceitaria silenciosamente
        # uma autorização inválida num tick sem eventos (módulo 17).
        with pytest.raises(ValueError):
            bus.dispatch_pending(allowed_access=frozenset())
        with pytest.raises(ValueError):
            bus.dispatch_pending(allowed_access="PUBLIC")  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            bus.dispatch_pending(allowed_access={"PUBLIC"})  # type: ignore[arg-type]
        bus.publish(1, "x", {}, access_class=AccessClass.PUBLIC)
        with pytest.raises(ValueError):
            bus.dispatch_pending(allowed_access=frozenset())
        self.assertEqual(len(bus.dispatch_pending()), 1)


class RetryAndDiagnosisTests(unittest.TestCase):
    def test_public_retry_still_works_after_dispatch(self) -> None:
        # O retorno redigido não toca a fila de retry (módulos 13/15):
        # uma falha PUBLIC continua retryável e o handler recebe o
        # evento inteiro no retry.
        bus = EventBus()
        attempts = {"count": 0}
        received = []

        def flaky(event):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise RuntimeError("boom")
            received.append(event)

        bus.subscribe("custom.clean", flaky)
        bus.publish(1, "custom.clean", {"note": "ok"}, access_class=AccessClass.PUBLIC)
        dispatched = bus.dispatch_pending()
        self.assertEqual(len(dispatched), 1)
        self.assertEqual(dispatched[0].payload, {"note": "ok"})
        self.assertEqual(len(bus.failures), 1)
        bus.retry_failed()
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].payload, {"note": "ok"})

    def test_partial_failures_stay_diagnosable(self) -> None:
        bus = EventBus()
        good_received = []

        def failing(event):
            raise RuntimeError("handler exploded")

        bus.subscribe("custom.secret", failing, allowed_access=FULL, authorization=AUTH)
        bus.subscribe("custom.clean", lambda event: good_received.append(event.name))
        bus.publish(
            1, "custom.secret",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        bus.publish(1, "custom.clean", {"note": "ok"}, access_class=AccessClass.PUBLIC)
        dispatched = bus.dispatch_pending()
        # O retorno traz os dois eventos (o fato nunca some) e o outro
        # handler recebeu o seu — a falha de um não cala o resto.
        self.assertEqual(
            [event.name for event in dispatched],
            ["custom.secret", "custom.clean"],
        )
        self.assertEqual(good_received, ["custom.clean"])
        # A falha continua diagnosticável: tipo estruturado, sem segredo
        # no texto (módulo 14) — e o retorno não vaza o segredo.
        self.assertEqual(len(bus.failures), 1)
        failure = bus.failures[0]
        self.assertEqual(failure.error_type, "RuntimeError")
        self.assertNotIn("307", repr(failure) + repr(failure.to_dict()))
        self.assertNotIn("307", _dump(dispatched))


class ExperimentIsolationTests(unittest.TestCase):
    def test_experiments_do_not_mix_in_the_return(self) -> None:
        bus = EventBus()
        bus.publish(
            1, "custom.secret",
            {"goal_distance": SECRET_DISTANCE, "cell": dict(SECRET_CELL)},
            experiment_id="exp-A", episode_id="ep-A1",
            access_class=AccessClass.PUBLIC,
        )
        bus.publish(
            1, "custom.clean",
            {"note": "b-ok"},
            experiment_id="exp-B", episode_id="ep-B1",
            access_class=AccessClass.PUBLIC,
        )
        dispatched = bus.dispatch_pending()
        by_experiment = {event.experiment_id: event for event in dispatched}
        secret_a = by_experiment["exp-A"]
        self.assertEqual(secret_a.episode_id, "ep-A1")
        self.assertEqual(secret_a.payload, {"redacted": True})
        clean_b = by_experiment["exp-B"]
        self.assertEqual(clean_b.episode_id, "ep-B1")
        self.assertEqual(clean_b.payload, {"note": "b-ok"})
        # O segredo de A não aparece em lugar nenhum do retorno — nem
        # no evento de B, nem no dump conjunto.
        self.assertNotIn("137", _dump(dispatched))
        self.assertNotIn("211", _dump(dispatched))
        self.assertNotIn("307", _dump(dispatched))


class WorldIntegrationTests(unittest.TestCase):
    def test_finish_step_keeps_full_events_for_the_evaluator(self) -> None:
        # Regressão do caminho interno (world.py): ``finish_step`` usa
        # o despacho interno completo para guardar os eventos inteiros
        # em ``_recent_events`` — o avaliador continua vendo o evento
        # inteiro via ``recent_events_for(FULL)`` e o leitor padrão
        # continua vendo a visão redigida (módulo 17).
        world = World()
        world.emit_event(
            "custom.secret",
            {"goal_distance": SECRET_DISTANCE, "cell": dict(SECRET_CELL)},
            access_class=AccessClass.PUBLIC,
        )
        world.finish_step()
        self.assertEqual(
            world.recent_events[0].payload, {"redacted": True}
        )
        full = world.recent_events_for(FULL, authorization=AUTH)
        self.assertEqual(
            full[0].payload,
            {"goal_distance": 307, "cell": {"x": 137, "y": 211}},
        )
        self.assertNotIn("307", _dump(world.recent_events))

    def test_dispatch_reported_events_keeps_evaluator_view(self) -> None:
        world = World()
        world.finish_step()
        world.emit_event(
            "custom.secret",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        default = world.dispatch_reported_events()
        self.assertEqual(default[0].payload, {"redacted": True})
        self.assertNotIn("307", _dump(default))
        world.emit_event(
            "custom.secret",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        authorized = world.dispatch_reported_events(allowed_access=FULL, authorization=AUTH)
        self.assertEqual(authorized[0].payload, {"goal_distance": 307})


if __name__ == "__main__":
    unittest.main()
