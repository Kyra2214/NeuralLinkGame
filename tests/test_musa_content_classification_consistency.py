"""Módulo 21 — classificação de conteúdo consistente entre envelope e payload.

A auditoria de consolidação (frente B) reproduziu a inconsistência: a mesma
string "spatial-cell:map:1:137:211" era MISSION_SECRET no envelope
(``classify_identifier``) mas PUBLIC como valor de payload (``discovery_id``,
``note``, ``text``), sobrevivia à sanitização e era entregue a handler
PUBLIC. O mesmo valia para escalares repartidos ({"u": 137, "v": 211}),
nomes de evento ("cell.137.211.entered"), provenance em formas não cobertas
("maps/137/211", "137 211", "sector-137-211") e ticks arbitrários.

A correção usa UMA classificação reutilizada (``memory/access_policy``):
nenhuma segunda classificação foi criada. O produtor validado de
descobertas emite no bus uma referência opaca ("discovery-ref:<digest>")
+ o ``discovery_kind`` — a identidade espacial completa vive só nas
memórias, onde já era classificada como segredo.

Segredo distintivo: B = (137, 211); "goal_distance"-like = 307.
"""
from __future__ import annotations

import hashlib

from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    WorldEvent,
    authorized_event_view,
    envelope_class,
)
from neural_link_game.memory.access_policy import (
    classify_field,
    classify_identifier,
    classify_payload,
    event_name_carries_coordinates,
    sanitize_for_agent,
)

SECRET_CELL = "spatial-cell:map:1:137:211"
SECRET_X, SECRET_Y = 137, 211


def _bus_with(*allowed_sets):
    bus = EventBus()
    received = []
    for index, allowed in enumerate(allowed_sets):
        def _handler(event, _index=index):
            received.append((_index, event))
        bus.subscribe("x", _handler, allowed_access=set(allowed))
        bus.subscribe("discovery.new", _handler, allowed_access=set(allowed))
    return bus, received


PUBLIC_ONLY = (AccessClass.PUBLIC,)


# ---------------------------------------------------------------------------
# B1 — a mesma string, envelope e payload
# ---------------------------------------------------------------------------

def test_spatial_cell_string_is_secret_as_any_payload_value():
    for payload in (
        {"discovery_id": SECRET_CELL, "status": "ok"},
        {"note": SECRET_CELL},
        {"text": SECRET_CELL},
        {"status": SECRET_CELL},
        {"unknown_key": SECRET_CELL},
        {"outer": {"note": SECRET_CELL}},
        {"items": [SECRET_CELL]},
    ):
        assert classify_payload(payload) is AccessClass.MISSION_SECRET, payload
        assert "137" not in str(sanitize_for_agent(payload)), payload


def test_opaque_discovery_ids_stay_public_by_value():
    assert classify_payload({"discovery_id": "door-opened:porta-1"}) is AccessClass.PUBLIC
    assert classify_payload({"discovery_id": "phase-solution:fase-1:1"}) is AccessClass.PUBLIC
    assert classify_payload({"discovery_id": "item-collected:chave-1"}) is AccessClass.PUBLIC
    assert sanitize_for_agent({"discovery_id": "door-opened:porta-1"}) == {
        "discovery_id": "door-opened:porta-1"
    }


def test_spatial_cell_string_is_not_delivered_to_public_handler():
    bus, received = _bus_with(PUBLIC_ONLY)
    bus.publish(1, "discovery.new", {"discovery_id": SECRET_CELL, "status": "ok"})
    bus.dispatch_pending()
    assert received == []
    assert len(bus.content_refusals) == 1


def test_spatial_cell_string_is_redacted_in_envelope_provenance():
    event = WorldEvent(
        1, 1, "x", {"status": "ok"},
        provenance=("world", "maps/137/211"),
    )
    assert envelope_class(event) is AccessClass.MISSION_SECRET
    view = authorized_event_view(event)
    assert "137" not in str(view.provenance)


# ---------------------------------------------------------------------------
# B2d — "137:211" em texto livre; "12:30" continua horário
# ---------------------------------------------------------------------------

def test_non_clock_colon_pair_in_free_text_is_secret():
    assert classify_payload({"text": "encontro em 137:211"}) is AccessClass.MISSION_SECRET
    assert classify_payload({"note": "visto em 7:200"}) is AccessClass.MISSION_SECRET
    assert sanitize_for_agent({"text": "encontro em 137:211"}) == {
        "text": "encontro em [coordenadas removidas]"
    }
    assert sanitize_for_agent({"note": "visto em 7:200"}) == {
        "note": "visto em [coordenadas removidas]"
    }


def test_clock_times_survive_in_free_text():
    assert classify_payload({"note": "encontro às 12:30"}) is AccessClass.PUBLIC
    assert classify_payload({"text": "reunião 12:30 e depois 14:00"}) is AccessClass.PUBLIC
    assert sanitize_for_agent({"note": "encontro às 12:30"}) == {
        "note": "encontro às 12:30"
    }
    assert sanitize_for_agent({"text": "reunião 12:30 e depois 14:00"}) == {
        "text": "reunião 12:30 e depois 14:00"
    }


def test_spatial_cell_token_is_redacted_in_free_text():
    assert sanitize_for_agent({"note": f"ver {SECRET_CELL} depois"}) == {
        "note": "ver [coordenadas removidas] depois"
    }


# ---------------------------------------------------------------------------
# B2 — escalares repartidos entre campos irmãos
# ---------------------------------------------------------------------------

def test_split_coordinate_sibling_pairs_are_secret():
    for payload in (
        {"u": 137, "v": 211},
        {"avg_x": 137.0, "avg_y": 211.0},
        {"mean_x": 137, "mean_y": 211},
        {"center_x": 137.0, "center_y": 211.0},
        {"col": 137, "row": 211},
    ):
        assert classify_payload(payload) is AccessClass.MISSION_SECRET, payload
        cleaned = sanitize_for_agent(payload)
        assert "137" not in str(cleaned) and "211" not in str(cleaned), payload


def test_split_pair_fields_are_removed_together_by_sanitizer():
    assert sanitize_for_agent({"u": 137, "v": 211, "lesson": "ok"}) == {"lesson": "ok"}
    assert sanitize_for_agent({"avg_x": 137.0, "avg_y": 211.0, "count": 2}) == {"count": 2}


def test_single_scalar_under_unknown_key_stays_public():
    # Um escalar isolado, sem o par, não identifica B — limitação
    # documentada do módulo 01, inalterada aqui.
    assert classify_payload({"reading": 307}) is AccessClass.PUBLIC
    assert classify_payload({"u": 137}) is AccessClass.PUBLIC
    assert classify_payload({"avg_x": 137.0}) is AccessClass.PUBLIC


def test_split_pair_is_refused_to_public_handler():
    bus, received = _bus_with(PUBLIC_ONLY)
    bus.publish(1, "x", {"u": 137, "v": 211})
    bus.publish(1, "x", {"avg_x": 137.0, "avg_y": 211.0})
    bus.dispatch_pending()
    assert received == []
    assert len(bus.content_refusals) == 2


# ---------------------------------------------------------------------------
# B3 — nome do evento como canal
# ---------------------------------------------------------------------------

def test_event_name_with_coordinates_is_refused_at_publish():
    bus = EventBus()
    for name in (
        "cell.137.211.entered",
        "spatial-cell:map:1:137:211",
        "goto:137:211",
        "at (137, 211)",
        "x=137, y=211",
    ):
        assert event_name_carries_coordinates(name), name
        try:
            bus.publish(1, name, {"status": "ok"})
        except ValueError:
            pass
        else:
            raise AssertionError(f"nome coordenado aceito: {name}")


def test_legitimate_event_names_are_accepted():
    bus = EventBus()
    for name in (
        "discovery.new", "discovery.known", "goal.reached", "zone.enter",
        "entity.died", "collision.resolved", "world.step", "door.opened",
        "objective-completion", "phase-solution",
    ):
        assert not event_name_carries_coordinates(name), name
        bus.publish(1, name, {"status": "ok"})
    assert bus.dispatch_pending()


def test_legacy_event_with_coordinate_name_still_restores():
    # A validação vive na publicação, não na construção: journals e
    # snapshots legados precisam continuar restauráveis (a restauração
    # redige o que for secreto nas visões).
    event = WorldEvent(1, 1, "cell.137.211.entered", {"status": "ok"})
    restored = WorldEvent.from_dict(event.to_dict())
    assert restored.name == "cell.137.211.entered"


# ---------------------------------------------------------------------------
# B4 — provenance em formas não cobertas
# ---------------------------------------------------------------------------

def test_separated_coordinate_pairs_in_identifiers_are_secret():
    for value in ("maps/137/211", "137 211", "sector-137-211", "137/211", "137-211"):
        assert classify_identifier(value) is AccessClass.MISSION_SECRET, value


def test_dates_and_fractions_stay_public_in_identifiers():
    assert classify_identifier("2026-12-08") is AccessClass.PUBLIC
    assert classify_identifier("1/2/3") is AccessClass.PUBLIC
    assert classify_identifier("agent-1") is AccessClass.PUBLIC
    assert classify_identifier("door-1") is AccessClass.PUBLIC
    assert classify_identifier("world") is AccessClass.PUBLIC


def test_provenance_with_separated_pair_is_redacted_in_view():
    event = WorldEvent(
        1, 1, "x", {"status": "ok"}, provenance=("sector-137-211",)
    )
    view = authorized_event_view(event)
    assert "137" not in str(view.provenance) and "211" not in str(view.provenance)


# ---------------------------------------------------------------------------
# B5 — tick monótono
# ---------------------------------------------------------------------------

def test_tick_must_not_go_backwards_on_a_bus():
    bus = EventBus()
    bus.publish(5, "x", {"status": "ok"})
    bus.publish(5, "x", {"status": "ok"})
    bus.publish(9, "x", {"status": "ok"})
    try:
        bus.publish(3, "x", {"status": "ok"})
    except ValueError:
        pass
    else:
        raise AssertionError("tick em retrocesso aceito")
    assert [event.tick for event in bus.dispatch_pending()] == [5, 5, 9]


def test_world_restore_rewinds_the_tick_baseline():
    # O restore é a única rebobinada legítima do tempo: o snapshot repõe
    # o tick e a sequência, e a primeira publicação após o restart não
    # pode ser recusada pela monotonicidade (regressão do playtest).
    from neural_link_game.core.coordinates import Transform2D, Vector2
    from neural_link_game.engine.entity import WorldEntity
    from neural_link_game.engine.events import issue_evaluator_authorization
    from neural_link_game.engine.world import World

    world = World()
    world.add_entity(WorldEntity("a", "individual", Transform2D(Vector2(0.0, 0.0))))
    world.begin_step()
    world.finish_step()
    world.begin_step()
    world.finish_step()
    assert world.tick == 2
    # Módulo 29 (C4): o snapshot restaurável vem de snapshot_for.
    snapshot = world.snapshot_for(issue_evaluator_authorization())
    world.begin_step()
    world.finish_step()
    assert world.tick == 3
    world.restore(snapshot)
    assert world.tick == 2
    world.begin_step()
    world.emit_event("x", {"status": "ok"})
    assert world.tick == 3
    bus = EventBus()
    bus.publish(9, "x", {"status": "ok"})
    try:
        bus.publish(3, "x", {"status": "ok"})
    except ValueError:
        pass
    else:
        raise AssertionError("tick em retrocesso aceito fora de restore")


# ---------------------------------------------------------------------------
# Produtor validado: bus opaco + discovery_kind
# ---------------------------------------------------------------------------

def test_bus_discovery_id_is_opaque_reference():
    digest = hashlib.sha256(b"spatial-cell:7:200").hexdigest()[:16]
    assert classify_payload({"discovery_id": f"discovery-ref:{digest}"}) is AccessClass.PUBLIC
    assert classify_payload({"discovery_kind": "spatial-cell"}) is AccessClass.PUBLIC
    bus, received = _bus_with(PUBLIC_ONLY)
    bus.publish(1, "discovery.new", {
        "individual_id": "me",
        "discovery_id": f"discovery-ref:{digest}",
        "discovery_kind": "spatial-cell",
        "context_id": "ctx",
        "globally_validated": False,
    })
    bus.dispatch_pending()
    assert len(received) == 1
    assert bus.content_refusals == ()
    assert "137" not in str(received[0][1].payload)
    assert "211" not in str(received[0][1].payload)


def test_classify_field_spatial_cell_under_any_key():
    assert classify_field("note", SECRET_CELL) is AccessClass.MISSION_SECRET
    assert classify_field("mystery", SECRET_CELL) is AccessClass.MISSION_SECRET
    assert classify_field("discovery_id", SECRET_CELL) is AccessClass.MISSION_SECRET
    assert classify_field("discovery_id", "door-opened:porta-1") is AccessClass.PUBLIC
