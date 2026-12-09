"""Módulo 19 — identificadores e metadados do envelope: classificação explícita.

Antes deste módulo, a redação por metade (:func:`_redacted_event`) cobria
payload e consequence, mas preservava TODOS os identificadores do envelope
em claro em todas as superfícies legíveis — visão autorizada padrão,
``__repr__``, ``to_dict`` de falha, snapshot do journal e gravação de
episódio — e a entrega a handlers só olhava a classe do conteúdo. Um
identificador que codificasse B (``target_id="cell:137:211"``,
``action_id="spatial-cell:map:1:137:211"``, ``decision_id="...:goal"``,
provenance com ``"GoalVectorSensor"``) atravessava todas as fronteiras
que os módulos 01/10/13/15/16/17/18 fecharam para o payload — provado
por sonda antes de implementar (visão padrão e handler PUBLIC recebiam
os valores em claro).

A política agora é explícita por campo e por valor (ver
:func:`_redacted_event`): identificadores opacos continuam visíveis —
correlação e auditoria para consumidores autorizados funcionam — e
identificadores que codificam coordenadas ou denotam B são redigidos
(``None`` nos campos escalares, marcador nas entradas de provenance).
A entrega e a retenção passam a usar a classe EFETIVA (conteúdo ∪
envelope): um handler só recebe o evento inteiro quando está autorizado
para os dois.

Valores secretos distintivos usados nas sondas: coordenadas 137/211,
``goal_distance`` 307 — buscados no repr e nos ``to_dict()`` das saídas.
"""

import json
import unittest

import pytest

from neural_link_game.engine.events import (
    AccessClass, EventBus, WorldEvent, authorized_event_view, envelope_class,
    issue_evaluator_authorization, redacted_event, REDACTED_IDENTIFIER,
)
# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

from neural_link_game.engine.recording import (
    EpisodeRecorder, load_episode_record,
)
from neural_link_game.engine.world import World
from neural_link_game.memory.access_policy import classify_identifier
from neural_link_game.persistence.json_document import encode_document

FULL = frozenset(AccessClass)
PUBLIC_ONLY = frozenset({AccessClass.PUBLIC})

SECRET_X = 137
SECRET_Y = 211
SECRET_DISTANCE = 307

SECRET_CELL_ID = "cell:137:211"
SECRET_SPATIAL_ID = "spatial-cell:map:1:137:211"
SECRET_COLON = "137:211"
SECRET_GOAL_ID = "goal"
SECRET_SENSOR = "GoalVectorSensor"
SECRET_EXPERIMENT = "exp-goal-137-211"
SECRET_DECISION = "ep-1:decision:goal"


def _dump(events):
    """Tudo o que um leitor poderia inspecionar: repr e dicionários."""
    if isinstance(events, WorldEvent):
        events = (events,)
    return repr(events) + repr([event.to_dict() for event in events])


def _secret_envelope(**overrides):
    """Envelope com TODOS os identificadores codificando o segredo."""
    envelope = {
        "experiment_id": SECRET_EXPERIMENT,
        "episode_id": "ep-1",
        "actor_id": "agent-1",
        "target_id": SECRET_CELL_ID,
        "decision_id": SECRET_DECISION,
        "action_id": SECRET_SPATIAL_ID,
        "provenance": (SECRET_SENSOR, "world"),
    }
    envelope.update(overrides)
    return envelope


def _opaque_envelope(**overrides):
    """Envelope com identificadores opacos — correlação legítima."""
    envelope = {
        "experiment_id": "experiment-1",
        "episode_id": "episode-1",
        "actor_id": "agent-1",
        "target_id": "door-1",
        "decision_id": "episode-1:decision:3",
        "action_id": "episode-1:action:5",
        "provenance": ("neural-output", "world"),
    }
    envelope.update(overrides)
    return envelope


def _event(payload=None, **envelope):
    return WorldEvent(
        1, 5, "entity.activated",
        dict(payload) if payload is not None else {"note": "ok"},
        access_class=AccessClass.PUBLIC, **envelope,
    )


def _assert_no_secret(text_or_obj):
    text = text_or_obj if isinstance(text_or_obj, str) else json.dumps(text_or_obj)
    assert "goal_distance" not in text
    assert str(SECRET_DISTANCE) not in text
    assert str(SECRET_X) not in text
    assert str(SECRET_Y) not in text
    assert SECRET_GOAL_ID not in text
    assert SECRET_SENSOR not in text


class ClassificationTests(unittest.TestCase):
    def test_each_secret_identifier_field_classifies_mission_secret(self) -> None:
        # Cada campo, sozinho, classifica o envelope inteiro — a
        # classificação é por valor, não por campo.
        cases = {
            "experiment_id": SECRET_EXPERIMENT,
            "episode_id": "ep-goal-137-211",
            "actor_id": SECRET_CELL_ID,
            "target_id": SECRET_CELL_ID,
            "decision_id": SECRET_DECISION,
            "action_id": SECRET_SPATIAL_ID,
        }
        for field, secret_value in cases.items():
            with self.subTest(field=field):
                event = _event(**_opaque_envelope(**{field: secret_value}))
                self.assertIs(envelope_class(event), AccessClass.MISSION_SECRET)
        # Uma entrada secreta de provenance também classifica o envelope.
        event = _event(**_opaque_envelope(provenance=("world", SECRET_SENSOR)))
        self.assertIs(envelope_class(event), AccessClass.MISSION_SECRET)

    def test_opaque_identifiers_classify_public(self) -> None:
        event = _event(**_opaque_envelope())
        self.assertIs(envelope_class(event), AccessClass.PUBLIC)
        # Ausência de identificadores também é PUBLIC.
        self.assertIs(envelope_class(WorldEvent(1, 0, "tick", {})), AccessClass.PUBLIC)

    def test_identifier_value_forms(self) -> None:
        secret = [
            SECRET_COLON,                    # par "inteiro:inteiro"
            "7:200",                         # outro par, como block_id (mód. 11)
            "12:30",                         # em texto livre é horário (mód. 11);
                                             # como VALOR de identificador não há
                                             # contexto de prosa: o par é coordenada
            SECRET_SPATIAL_ID,               # chave spatial-cell
            "spatial-cell:7:200",
            "(137, 211)",                    # par entre parênteses
            "[137, 211]",                    # par entre colchetes
            "x=137, y=211",                  # par rotulado
            "destino 137, 211",              # par com rótulo de destino
            SECRET_GOAL_ID,                  # denota B
            SECRET_SENSOR,                   # produtor que denota B
            "destination",                   # denota B
            "cell-7",                        # identidade espacial (mód. 11)
        ]
        for value in secret:
            with self.subTest(value=value):
                self.assertIs(
                    classify_identifier(value), AccessClass.MISSION_SECRET,
                )
        public = [
            None, "agent-1", "door-1", "message-a", "episode-1:decision:3",
            "episode-1:action:5", "world", "neural-output", "memory-policy",
            "sensor-contact", "experiment-1", "ep-1", 42, "key-1",
        ]
        for value in public:
            with self.subTest(value=value):
                self.assertIs(classify_identifier(value), AccessClass.PUBLIC)

    def test_non_string_identifiers_classified_as_content(self) -> None:
        # Um número isolado é opaco; uma forma espacial não é.
        self.assertIs(classify_identifier(42), AccessClass.PUBLIC)
        self.assertIs(
            classify_identifier({"x": SECRET_X, "y": SECRET_Y}),
            AccessClass.MISSION_SECRET,
        )


class RedactedViewTests(unittest.TestCase):
    def test_default_view_redacts_secret_identifiers(self) -> None:
        event = _event(**_secret_envelope())
        view = authorized_event_view(event)
        # Identificadores secretos somem; os opacos ficam.
        self.assertIsNone(view.experiment_id)
        self.assertEqual(view.episode_id, "ep-1")
        self.assertEqual(view.actor_id, "agent-1")
        self.assertIsNone(view.target_id)
        self.assertIsNone(view.decision_id)
        self.assertIsNone(view.action_id)
        self.assertEqual(view.provenance, (REDACTED_IDENTIFIER, "world"))
        # O conteúdo PUBLIC continua visível; ordem e controle, idem.
        self.assertEqual(view.payload, {"note": "ok"})
        self.assertEqual(view.sequence, 1)
        self.assertEqual(view.tick, 5)
        self.assertEqual(view.name, "entity.activated")
        # Nenhum valor secreto aparece em nenhuma saída do leitor.
        _assert_no_secret(_dump(view))

    def test_opaque_identifiers_preserved_and_correlatable(self) -> None:
        first = _event(**_opaque_envelope())
        second = WorldEvent(
            2, 6, "door.opened", {"door_id": "door-1"},
            access_class=AccessClass.PUBLIC, **_opaque_envelope(),
        )
        first_view = authorized_event_view(first)
        second_view = authorized_event_view(second)
        # A visão redigida de conteúdo PUBLIC é o próprio evento.
        self.assertIs(first_view, first)
        self.assertIs(second_view, second)
        # Correlação por identificadores opacos funciona na visão pública.
        self.assertEqual(first_view.actor_id, second_view.actor_id)
        self.assertEqual(first_view.decision_id, second_view.decision_id)
        self.assertEqual(first_view.experiment_id, second_view.experiment_id)
        self.assertEqual(first_view.provenance, second_view.provenance)

    def test_authorized_full_view_preserves_identifiers(self) -> None:
        event = _event(**_secret_envelope())
        view = authorized_event_view(event, FULL, authorization=AUTH)
        self.assertIs(view, event)
        self.assertEqual(view.target_id, SECRET_CELL_ID)
        self.assertEqual(view.action_id, SECRET_SPATIAL_ID)
        self.assertEqual(view.decision_id, SECRET_DECISION)
        self.assertEqual(view.experiment_id, SECRET_EXPERIMENT)
        self.assertEqual(view.provenance, (SECRET_SENSOR, "world"))

    def test_secret_target_with_public_content(self) -> None:
        # Identificador e conteúdo são independentes: o payload limpo fica,
        # o alvo secreto some.
        event = _event(**_opaque_envelope(target_id=SECRET_CELL_ID))
        view = authorized_event_view(event)
        self.assertEqual(view.payload, {"note": "ok"})
        self.assertIsNone(view.target_id)
        self.assertEqual(view.actor_id, "agent-1")
        _assert_no_secret(_dump(view))

    def test_opaque_ids_with_secret_content(self) -> None:
        # O inverso também é independente: o payload secreto é redigido e
        # os identificadores opacos ficam.
        event = _event(
            {"goal_distance": SECRET_DISTANCE,
             "cell": {"x": SECRET_X, "y": SECRET_Y}},
            **_opaque_envelope(),
        )
        view = authorized_event_view(event)
        self.assertEqual(view.payload, {"redacted": True})
        self.assertEqual(view.actor_id, "agent-1")
        self.assertEqual(view.target_id, "door-1")
        self.assertEqual(view.decision_id, "episode-1:decision:3")
        _assert_no_secret(_dump(view))

    def test_combined_secret_identifiers_content_and_consequence(self) -> None:
        # Combinação de campos — não só a remoção de uma chave: tudo o que
        # é secreto some na visão padrão e tudo volta na visão autorizada.
        event = WorldEvent(
            1, 5, "entity.activated",
            {"goal_distance": SECRET_DISTANCE,
             "route": {"x": SECRET_X, "y": SECRET_Y}},
            consequence={"cell": {"x": SECRET_X, "y": SECRET_Y}},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        view = authorized_event_view(event)
        self.assertEqual(view.payload, {"redacted": True})
        self.assertEqual(view.consequence, {"redacted": True})
        self.assertIsNone(view.target_id)
        self.assertIsNone(view.action_id)
        self.assertIsNone(view.experiment_id)
        self.assertEqual(view.provenance, (REDACTED_IDENTIFIER, "world"))
        _assert_no_secret(_dump(view))
        full = authorized_event_view(event, FULL, authorization=AUTH)
        self.assertIs(full, event)
        self.assertEqual(full.payload["goal_distance"], SECRET_DISTANCE)
        self.assertEqual(full.target_id, SECRET_CELL_ID)

    def test_secret_experiment_and_episode_ids_redacted(self) -> None:
        event = _event(**_opaque_envelope(
            experiment_id=SECRET_EXPERIMENT, episode_id="ep-goal-137-211",
        ))
        view = authorized_event_view(event)
        self.assertIsNone(view.experiment_id)
        self.assertIsNone(view.episode_id)
        _assert_no_secret(_dump(view))
        self.assertIs(authorized_event_view(event, FULL, authorization=AUTH), event)

    def test_provenance_mixed_entries_only_secret_ones_redacted(self) -> None:
        event = _event(**_opaque_envelope(
            provenance=("world", SECRET_SENSOR, "neural-output"),
        ))
        view = authorized_event_view(event)
        self.assertEqual(
            view.provenance, ("world", REDACTED_IDENTIFIER, "neural-output"),
        )
        _assert_no_secret(_dump(view))

    def test_redacted_event_repr_and_to_dict_hide_secret_identifiers(self) -> None:
        event = _event(**_secret_envelope())
        view = redacted_event(event)
        self.assertNotIn(SECRET_CELL_ID, repr(view))
        self.assertNotIn(SECRET_SPATIAL_ID, repr(view))
        self.assertNotIn(SECRET_SENSOR, repr(view))
        stored = view.to_dict()
        self.assertIsNone(stored["target_id"])
        self.assertIsNone(stored["action_id"])
        self.assertEqual(stored["provenance"], [REDACTED_IDENTIFIER, "world"])


class DeliveryTests(unittest.TestCase):
    def test_public_handler_refused_secret_envelope(self) -> None:
        bus = EventBus()
        seen = []
        bus.subscribe("entity.activated", lambda event: seen.append(event))
        bus.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        bus.dispatch_pending()
        # O handler PUBLIC não recebe o evento: o envelope excede o teto.
        self.assertEqual(seen, [])
        self.assertEqual(len(bus.content_refusals), 1)
        refusal = bus.content_refusals[0]
        self.assertEqual(refusal.content_class, "mission_secret")
        self.assertEqual(refusal.event_name, "entity.activated")
        _assert_no_secret(repr(refusal) + repr(refusal.to_dict()))

    def test_authorized_handler_receives_full_envelope(self) -> None:
        bus = EventBus()
        seen = []
        bus.subscribe(
            "entity.activated", lambda event: seen.append(event),
            allowed_access=FULL, authorization=AUTH,
        )
        bus.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        bus.dispatch_pending()
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].target_id, SECRET_CELL_ID)
        self.assertEqual(seen[0].action_id, SECRET_SPATIAL_ID)
        self.assertEqual(seen[0].provenance, (SECRET_SENSOR, "world"))

    def test_dispatch_pending_default_redacts_identifiers(self) -> None:
        bus = EventBus()
        bus.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        dispatched = bus.dispatch_pending()
        self.assertEqual(len(dispatched), 1)
        self.assertIsNone(dispatched[0].target_id)
        self.assertIsNone(dispatched[0].action_id)
        self.assertEqual(dispatched[0].provenance, (REDACTED_IDENTIFIER, "world"))
        _assert_no_secret(_dump(dispatched))

        bus2 = EventBus()
        bus2.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        dispatched_full = bus2.dispatch_pending_for(FULL, authorization=AUTH)
        self.assertEqual(dispatched_full[0].target_id, SECRET_CELL_ID)
        self.assertEqual(dispatched_full[0].provenance, (SECRET_SENSOR, "world"))

    def test_recent_events_redacts_identifiers(self) -> None:
        world = World()
        world.emit_event(
            "entity.activated", {"note": "ok"},
            actor_id="agent-1", target_id=SECRET_CELL_ID,
            decision_id=SECRET_DECISION, action_id=SECRET_SPATIAL_ID,
            provenance=(SECRET_SENSOR, "world"),
            access_class=AccessClass.PUBLIC,
        )
        world.finish_step()
        events = [e for e in world.recent_events if e.name == "entity.activated"]
        self.assertEqual(len(events), 1)
        self.assertIsNone(events[0].target_id)
        self.assertIsNone(events[0].decision_id)
        self.assertIsNone(events[0].action_id)
        self.assertEqual(events[0].provenance, (REDACTED_IDENTIFIER, "world"))
        self.assertEqual(events[0].actor_id, "agent-1")
        _assert_no_secret(_dump(events))
        full = [e for e in world.recent_events_for(FULL, authorization=AUTH)
                if e.name == "entity.activated"]
        self.assertEqual(full[0].target_id, SECRET_CELL_ID)
        self.assertEqual(full[0].provenance, (SECRET_SENSOR, "world"))


class SnapshotRestoreTests(unittest.TestCase):
    def test_snapshot_does_not_resurrect_redacted_identifiers(self) -> None:
        bus = EventBus()
        calls = []

        def failing(event):
            calls.append(event)
            raise RuntimeError("boom")

        bus.subscribe("entity.activated", failing, allowed_access=FULL, authorization=AUTH)
        bus.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        bus.dispatch_pending()
        self.assertEqual(len(bus.failures), 1)
        snapshot = bus.failures_snapshot()
        _assert_no_secret(json.dumps(snapshot))
        self.assertIsNone(snapshot["failures"][0]["event"]["target_id"])
        self.assertEqual(
            snapshot["failures"][0]["event"]["provenance"],
            [REDACTED_IDENTIFIER, "world"],
        )

        # Módulo 27 (F4): o journal pertence ao bus de origem — o
        # restore é no mesmo bus e é aditivo (a falha original + a
        # restaurada).
        bus.restore_failures_snapshot(snapshot)
        # A restauração não ressuscita o identificador: a visão legível
        # continua redigida e o retry entrega o evento como restaurado.
        self.assertEqual(len(bus.failures), 2)
        self.assertIsNone(bus.failures[0].event.target_id)
        _assert_no_secret(_dump(bus.failures))
        bus.retry_failed()
        # O retry entrega primeiro a falha original (evento integral ao
        # handler autorizado) e depois a cópia restaurada (redigida).
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[2].payload, {"note": "ok"})
        self.assertIsNone(calls[2].target_id)

    def test_restore_does_not_turn_restricted_into_public(self) -> None:
        # Snapshot legado/artesanal com o evento inteiro e identificadores
        # secretos, conteúdo PUBLIC: a restauração aceita a falha (o
        # conteúdo é retryável), mas nenhuma superfície legível expõe os
        # identificadores — e o retry NÃO os entrega a handler PUBLIC.
        calls = []

        def failing(event):
            calls.append(event)
            raise RuntimeError("boom")

        snapshot = {
            "schema_version": 1,
            "failures": [{
                "event": {
                    "sequence": 1, "tick": 5, "name": "entity.activated",
                    "payload": {"note": "ok"},
                    "experiment_id": SECRET_EXPERIMENT, "episode_id": "ep-1",
                    "actor_id": "agent-1", "target_id": SECRET_CELL_ID,
                    "decision_id": SECRET_DECISION,
                    "action_id": SECRET_SPATIAL_ID,
                    "consequence": None, "access_class": "public",
                    "schema_version": 1,
                    "provenance": [SECRET_SENSOR, "world"],
                },
                "event_name": "entity.activated",
                "handler_name": failing.__qualname__,
                "error_type": "RuntimeError",
                "error_message": "legado",
                "attempts": 1,
            }],
            "content_refusals": [],
            "excluded_secret_failures": 0,
            "dropped_secret_failures": [],
        }
        bus = EventBus()
        bus.subscribe("entity.activated", failing)
        bus.restore_failures_snapshot(snapshot)
        self.assertEqual(len(bus.failures), 1)
        self.assertIsNone(bus.failures[0].event.target_id)
        self.assertEqual(
            bus.failures[0].event.provenance, (REDACTED_IDENTIFIER, "world"),
        )
        _assert_no_secret(_dump(bus.failures))
        # O retry com handler PUBLIC recusa — o envelope excede o teto —
        # em vez de entregar o segredo restaurado.
        bus.retry_failed()
        self.assertEqual(calls, [])
        self.assertEqual(len(bus.content_refusals), 1)
        self.assertEqual(bus.content_refusals[0].content_class, "mission_secret")
        _assert_no_secret(
            repr(bus.content_refusals) + repr(bus.failures),
        )


class RetryDiagnosisTests(unittest.TestCase):
    def test_public_retry_still_works(self) -> None:
        bus = EventBus()
        calls = []
        attempts = []

        def flaky(event):
            calls.append(event)
            attempts.append(len(attempts))
            if len(attempts) == 1:
                raise RuntimeError("boom")

        bus.subscribe("entity.activated", flaky)
        bus.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_opaque_envelope(),
        )
        bus.dispatch_pending()
        self.assertEqual(len(bus.failures), 1)
        remaining = bus.retry_failed()
        self.assertEqual(len(calls), 2)
        # O retry reentrega o evento inteiro ao handler — identificadores
        # opacos intactos — e o retorno ao chamador continua legível.
        self.assertEqual(calls[1].target_id, "door-1")
        self.assertEqual(calls[1].decision_id, "episode-1:decision:3")
        self.assertEqual(remaining, ())
        self.assertEqual(len(bus.failures), 0)

    def test_partial_failures_still_diagnosable(self) -> None:
        bus = EventBus()
        received = []

        def failing(event):
            raise RuntimeError("boom")

        def ok(event):
            received.append(event)

        bus.subscribe("entity.activated", failing, allowed_access=FULL, authorization=AUTH)
        bus.subscribe("entity.activated", ok, allowed_access=FULL, authorization=AUTH)
        bus.publish(
            5, "entity.activated", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        bus.dispatch_pending()
        # A falha parcial continua diagnosticável sem expor o segredo.
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].target_id, SECRET_CELL_ID)
        self.assertEqual(len(bus.failures), 1)
        failure = bus.failures[0]
        self.assertEqual(failure.event_name, "entity.activated")
        self.assertEqual(failure.error_type, "RuntimeError")
        self.assertIn("sequência 1", failure.error_message)
        self.assertIn("tick 5", failure.error_message)
        self.assertIn("mission_secret", failure.error_message)
        _assert_no_secret(_dump(bus.failures))


class IsolationRecordingTests(unittest.TestCase):
    def test_experiments_do_not_mix(self) -> None:
        bus = EventBus()
        bus.publish(
            1, "custom.a", {"note": "a"},
            experiment_id="exp-A", episode_id="ep-A",
            actor_id="agent-A", target_id="door-A",
            access_class=AccessClass.PUBLIC,
        )
        bus.publish(
            1, "custom.b", {"note": "b"},
            experiment_id="exp-B", episode_id="ep-B",
            actor_id="agent-B", target_id=SECRET_CELL_ID,
            access_class=AccessClass.PUBLIC,
        )
        dispatched = bus.dispatch_pending()
        by_name = {event.name: event for event in dispatched}
        # Cada evento mantém seu escopo — o isolamento é verificável na
        # visão pública — e o segredo de B não contamina A.
        self.assertEqual(by_name["custom.a"].experiment_id, "exp-A")
        self.assertEqual(by_name["custom.a"].episode_id, "ep-A")
        self.assertEqual(by_name["custom.a"].actor_id, "agent-A")
        self.assertEqual(by_name["custom.b"].experiment_id, "exp-B")
        self.assertEqual(by_name["custom.b"].episode_id, "ep-B")
        self.assertIsNone(by_name["custom.b"].target_id)
        _assert_no_secret(_dump((by_name["custom.a"],)))

    def test_recording_redacts_identifiers_on_write_and_read(self) -> None:
        recorder = EpisodeRecorder(
            phase_id="phase", phase_version="1", seed=1,
            code_version="test", episode_id="episode-1",
        )
        bus = EventBus()
        recorder.attach(bus, authorization=AUTH)
        bus.publish(
            2, "probe.secret", {"note": "ok"},
            access_class=AccessClass.PUBLIC, **_secret_envelope(),
        )
        bus.publish(
            2, "door.opened", {"door_id": "d1"},
            access_class=AccessClass.PUBLIC, **_opaque_envelope(),
        )
        bus.dispatch_pending()
        stored = recorder.to_dict()["events"]
        self.assertEqual(len(stored), 2)
        secret, clean = stored
        self.assertIsNone(secret["target_id"])
        self.assertIsNone(secret["action_id"])
        self.assertIsNone(secret["decision_id"])
        self.assertEqual(secret["provenance"], [REDACTED_IDENTIFIER, "world"])
        self.assertEqual(secret["actor_id"], "agent-1")
        self.assertEqual(clean["target_id"], "door-1")
        self.assertEqual(clean["provenance"], ["neural-output", "world"])
        _assert_no_secret(recorder.to_json())

        # Leitura de arquivo legado (v1, sem redação): os identificadores
        # secretos são redigidos na leitura e o arquivo é marcado.
        legacy = encode_document("episode_record", 1, {
            "metadata": {"episode_id": "episode-1", "phase_id": "phase",
                         "phase_version": "1", "seed": 1, "code_version": "test"},
            "events": [{
                "sequence": 1, "tick": 2, "name": "probe.secret",
                "payload": {"note": "ok"},
                "experiment_id": SECRET_EXPERIMENT, "episode_id": "episode-1",
                "actor_id": "agent-1", "target_id": SECRET_CELL_ID,
                "decision_id": SECRET_DECISION, "action_id": SECRET_SPATIAL_ID,
                "access_class": "public",
                "provenance": [SECRET_SENSOR, "world"],
            }],
            "observations": [], "actions": [], "network_traces": [],
            "trajectory": [], "outcome": "completed", "final_tick": 2,
            "individual_state": {"initial": None, "final": None},
        })
        payload = load_episode_record(legacy)
        event = payload["events"][0]
        self.assertIsNone(event["target_id"])
        self.assertIsNone(event["action_id"])
        self.assertIsNone(event["decision_id"])
        self.assertIsNone(event["experiment_id"])
        self.assertEqual(event["provenance"], [REDACTED_IDENTIFIER, "world"])
        self.assertEqual(event["actor_id"], "agent-1")
        self.assertTrue(payload["redaction"]["legacy_unredacted"])
        _assert_no_secret(payload)


if __name__ == "__main__":
    unittest.main()
