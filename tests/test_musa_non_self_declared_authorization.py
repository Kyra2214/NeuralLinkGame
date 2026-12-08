"""Módulo 23 — autorização não-autodeclarada nos pontos de acesso total.

Frentes C1/C2 (ABC) + D2/D3 (DEF): até o módulo 22, a "autorização" era um
conjunto autodeclarado — qualquer código em processo que segurasse o bus
ou o mundo montava ``frozenset(AccessClass)`` e recebia o evento secreto
integral (``_dispatch_pending_full``, ``subscribe(FULL)``,
``dispatch_pending_for(FULL)``, ``recent_events_for(FULL)``) ou assinava
DEBUG/MISSION_SECRET (``publish`` com só presença/tipo de contexto).

A correção: o conjunto declarado diz O QUÊ o portador pede; a capability
selada do avaliador (``EvaluatorAuthorization``, emitida só por
``issue_evaluator_authorization``) diz QUEM ele é. Sem ela, o teto efetivo
de qualquer leitura é PUBLIC e assinar DEBUG/MISSION_SECRET é recusado.
O avaliador legítimo (runner, sistemas, gravador, operador) apresenta a
capability e continua funcionando; o sensor de contato continua
funcionando sem ela, porque só consome conteúdo PUBLIC.

Segredo distintivo: B = (137, 211); goal_distance-like = 307.
"""
from __future__ import annotations

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.sensors import ContactSensor
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import (
    AccessClass,
    EvaluatorAuthorization,
    EventBus,
    is_evaluator_authorization,
    issue_evaluator_authorization,
)
from neural_link_game.engine.recording import EpisodeRecorder
from neural_link_game.engine.world import World

FULL = frozenset(AccessClass)
SECRET_PAYLOAD = {"goal_distance": 307, "cell": {"x": 137, "y": 211}}


def _evaluator() -> EvaluatorAuthorization:
    return issue_evaluator_authorization()


def _secret_world() -> World:
    world = World()
    world.emit_event(
        "goal.reached", dict(SECRET_PAYLOAD),
        access_class=AccessClass.MISSION_SECRET, authorization=_evaluator(),
    )
    return world


def _goal_event(events):
    return next(e for e in events if e.name == "goal.reached")


# ---------------------------------------------------------------------------
# A capability em si
# ---------------------------------------------------------------------------

def test_capability_is_sealed_and_only_issued_by_the_issuer():
    auth = _evaluator()
    assert is_evaluator_authorization(auth)
    assert not is_evaluator_authorization(None)
    assert not is_evaluator_authorization(FULL)
    assert not is_evaluator_authorization(object())
    with pytest.raises(ValueError, match="só pode ser emitida"):
        EvaluatorAuthorization(object())
    with pytest.raises(ValueError, match="só pode ser emitida"):
        EvaluatorAuthorization(None)


# ---------------------------------------------------------------------------
# C1 — despacho integral exige o papel de avaliador
# ---------------------------------------------------------------------------

def test_dispatch_pending_full_refuses_an_ordinary_bus_holder():
    world = _secret_world()
    with pytest.raises(ValueError, match="capability do avaliador"):
        world.events._dispatch_pending_full()
    with pytest.raises(ValueError, match="capability do avaliador"):
        world.events._dispatch_pending_full(authorization=None)
    with pytest.raises(ValueError, match="capability do avaliador"):
        world.events._dispatch_pending_full(authorization=FULL)


def test_dispatch_pending_full_still_works_for_the_evaluator():
    world = _secret_world()
    full = world.events._dispatch_pending_full(authorization=_evaluator())
    assert any(e.payload.get("goal_distance") == 307 for e in full)


def test_public_dispatch_still_drains_and_delivers_without_capability():
    bus = EventBus()
    seen = []
    bus.subscribe("probe.event", lambda e: seen.append(e))
    bus.publish(1, "probe.event", {"marker": "publico"},
                access_class=AccessClass.PUBLIC)
    returned = bus.dispatch_pending()
    assert len(seen) == 1
    assert returned[0].payload == {"marker": "publico"}
    assert bus.dispatch_pending() == ()


# ---------------------------------------------------------------------------
# C2 — assinatura FULL exige o papel de avaliador
# ---------------------------------------------------------------------------

def test_subscribe_with_full_set_without_capability_is_refused():
    bus = EventBus()
    with pytest.raises(ValueError, match="capability do avaliador"):
        bus.subscribe("probe.event", lambda e: None, allowed_access=FULL)
    with pytest.raises(ValueError, match="capability do avaliador"):
        bus.subscribe(
            "probe.event", lambda e: None,
            allowed_access={AccessClass.PUBLIC, AccessClass.RESTRICTED},
        )


def test_public_only_subscribe_still_works_without_capability():
    bus = EventBus()
    seen = []
    bus.subscribe("probe.event", lambda e: seen.append(e))
    bus.subscribe(
        "other.event", lambda e: seen.append(e),
        allowed_access={AccessClass.PUBLIC},
    )
    # Nota: o payload não usa a chave "x" — a classificação unificada
    # (módulo 01) trata um campo "x"/"y" numérico como componente de
    # coordenada (MISSION_SECRET), e o handler PUBLIC recusaria a entrega
    # por conteúdo, não por autorização.
    bus.publish(1, "probe.event", {"marker": 1}, access_class=AccessClass.PUBLIC)
    bus.dispatch_pending()
    assert len(seen) == 1


def test_subscribe_with_capability_still_receives_the_secret():
    bus = EventBus()
    seen = []
    bus.subscribe("probe.event", lambda e: seen.append(e),
                  allowed_access=FULL, authorization=_evaluator())
    bus.publish(1, "probe.event", dict(SECRET_PAYLOAD),
                access_class=AccessClass.MISSION_SECRET, authorization=_evaluator())
    bus.dispatch_pending()
    assert len(seen) == 1
    assert seen[0].payload["cell"] == {"x": 137, "y": 211}
    assert seen[0].payload["goal_distance"] == 307


def test_dispatch_pending_for_full_without_capability_returns_redacted_view():
    bus = EventBus()
    bus.publish(1, "probe.event", dict(SECRET_PAYLOAD),
                access_class=AccessClass.MISSION_SECRET, authorization=_evaluator())
    returned = bus.dispatch_pending_for(FULL)
    assert len(returned) == 1
    assert returned[0].payload == {"redacted": True}
    assert "307" not in repr(returned[0])
    assert "137" not in repr(returned[0])


def test_dispatch_pending_for_full_with_capability_returns_the_whole_event():
    bus = EventBus()
    bus.publish(1, "probe.event", dict(SECRET_PAYLOAD),
                access_class=AccessClass.MISSION_SECRET, authorization=_evaluator())
    returned = bus.dispatch_pending_for(FULL, authorization=_evaluator())
    assert returned[0].payload["goal_distance"] == 307


# ---------------------------------------------------------------------------
# D2 — visão integral pelo mundo exige o papel de avaliador
# ---------------------------------------------------------------------------

def test_recent_events_for_full_without_capability_returns_redacted_view():
    world = _secret_world()
    world.finish_step()
    seen = world.recent_events_for(FULL)
    goal = _goal_event(seen)
    assert goal.payload == {"redacted": True}
    assert goal.name == "goal.reached"
    assert not any(
        e.payload.get("goal_distance") == 307 for e in world.recent_events
    )


def test_recent_events_for_full_with_capability_returns_the_whole_event():
    world = _secret_world()
    world.finish_step()
    seen = world.recent_events_for(FULL, authorization=_evaluator())
    goal = _goal_event(seen)
    assert goal.payload["goal_distance"] == 307
    assert goal.payload["cell"] == {"x": 137, "y": 211}


def test_contact_sensor_still_works_without_capability():
    # O sensor é lado do indivíduo e NÃO recebe a capability: ele só
    # consome eventos de conteúdo PUBLIC (entity.died pelo nome e pelo
    # id da entidade). A leitura com o conjunto {RESTRICTED,
    # MISSION_SECRET} continua funcionando — o teto PUBLIC sem
    # capability não muda o que ele consome.
    world = World()
    world.add_entity(WorldEntity("agent", "agent", Transform2D(Vector2(0, 0), 0.0)))
    world.emit_event("entity.died", {"entity_id": "agent"},
                     access_class=AccessClass.RESTRICTED)
    world.finish_step()
    assert ContactSensor().read(world, "agent") == (1.0,)
    assert ContactSensor().read(world, "other") == (0.0,)
    # E um evento secreto no mesmo tick não vira contato falso nem vaza
    # conteúdo para o sensor: a saída continua sendo 1 bit.
    world2 = _secret_world()
    world2.finish_step()
    assert ContactSensor().read(world2, "agent") == (0.0,)


# ---------------------------------------------------------------------------
# D3 — assinar DEBUG/MISSION_SECRET exige o papel de avaliador
# ---------------------------------------------------------------------------

def test_signing_debug_or_mission_secret_without_capability_is_refused():
    bus = EventBus()
    with pytest.raises(ValueError, match="capability do avaliador"):
        bus.publish(1, "fake.debug", {"x": 1}, access_class=AccessClass.DEBUG)
    with pytest.raises(ValueError, match="capability do avaliador"):
        bus.publish(1, "fake.secret", {"cell": {"x": 137, "y": 211}},
                    access_class=AccessClass.MISSION_SECRET)
    strict = EventBus(require_context=True)
    with pytest.raises(ValueError, match="capability do avaliador"):
        strict.publish(1, "fake.secret", {"cell": {"x": 137, "y": 211}},
                       access_class=AccessClass.MISSION_SECRET,
                       experiment_id="exp-x", episode_id="ep-x")
    world = World()
    with pytest.raises(ValueError, match="capability do avaliador"):
        world.emit_event("objective.completed", {"cell": {"x": 137, "y": 211}},
                         access_class=AccessClass.MISSION_SECRET)


def test_signing_debug_or_mission_secret_with_capability_still_works():
    bus = EventBus()
    event = bus.publish(1, "real.debug", {"tick": 1},
                        access_class=AccessClass.DEBUG, authorization=_evaluator())
    assert event.access_class is AccessClass.DEBUG
    event = bus.publish(2, "goal.reached", {"entity_id": "agent"},
                        access_class=AccessClass.MISSION_SECRET,
                        authorization=_evaluator())
    assert event.access_class is AccessClass.MISSION_SECRET


def test_signing_public_individual_restricted_still_needs_no_capability():
    bus = EventBus()
    for cls in (AccessClass.PUBLIC, AccessClass.INDIVIDUAL, AccessClass.RESTRICTED):
        event = bus.publish(1, "probe.event", {"x": 1}, access_class=cls)
        assert event.access_class is cls


# ---------------------------------------------------------------------------
# Reavaliação a cada entrega/retry
# ---------------------------------------------------------------------------

def test_retry_revalidates_the_stored_authorization_each_attempt():
    bus = EventBus()
    calls: list[dict] = []

    def flaky(event):
        calls.append(event.payload)
        raise RuntimeError("falha transitória")

    auth = _evaluator()
    bus.subscribe("probe.event", flaky, allowed_access=FULL, authorization=auth)
    bus.publish(1, "probe.event", dict(SECRET_PAYLOAD),
                access_class=AccessClass.MISSION_SECRET, authorization=auth)
    bus.dispatch_pending()
    assert len(calls) == 1
    assert calls[0]["goal_distance"] == 307
    # O retry usa a assinatura guardada (com capability): entrega de novo.
    bus.retry_failed()
    assert len(calls) == 2
    # Re-assinar com só PUBLIC (sem capability) revoga a entrega secreta:
    # o retry seguinte não entrega — e a falha é descartada com registro.
    bus.subscribe("probe.event", flaky, allowed_access={AccessClass.PUBLIC})
    bus.retry_failed()
    assert len(calls) == 2
    assert bus.dropped_secret_failures
    assert bus.dropped_secret_failures[0].reason == "authorization_lost"


def test_evaluator_recorder_still_audits_with_capability():
    recorder = EpisodeRecorder(
        phase_id="phase-test", phase_version="1", seed=0,
        code_version="0.1.0",
    )
    bus = EventBus()
    recorder.attach(bus, authorization=_evaluator())
    bus.publish(1, "probe.event", dict(SECRET_PAYLOAD),
                access_class=AccessClass.MISSION_SECRET, authorization=_evaluator())
    bus.dispatch_pending()
    assert recorder._events
    # O gravador VÊ tudo para auditar, mas PERSISTE a visão redigida
    # (módulo 16): o arquivo não carrega o segredo.
    assert recorder._events[0]["payload"] == {"redacted": True}


def test_recorder_attach_without_capability_is_refused():
    recorder = EpisodeRecorder(
        phase_id="phase-test", phase_version="1", seed=0,
        code_version="0.1.0",
    )
    with pytest.raises(ValueError, match="capability do avaliador"):
        recorder.attach(EventBus())
