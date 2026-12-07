from dataclasses import replace

import pytest

from neural_link_game.engine.events import AccessClass, EventBus, WorldEvent


def test_event_envelope_preserves_identity_and_classification():
    event = EventBus().publish(
        4, "door.opened", {"new_extension": {"value": True}},
        experiment_id="exp-1", episode_id="ep-2", actor_id="agent-a", target_id="door-1",
        decision_id="decision-3", action_id="action-4", consequence={"opened": True},
        access_class=AccessClass.INDIVIDUAL,
        provenance=("world-rule", "sensor-contact"),
    )
    assert event.to_dict() == {
        "sequence": 1, "tick": 4, "name": "door.opened",
        "payload": {"new_extension": {"value": True}},
        "experiment_id": "exp-1", "episode_id": "ep-2", "actor_id": "agent-a",
        "target_id": "door-1", "decision_id": "decision-3", "action_id": "action-4",
        "consequence": {"opened": True}, "access_class": "individual",
        "schema_version": 1, "provenance": ["world-rule", "sensor-contact"],
    }


def test_legacy_event_producer_remains_compatible():
    event = EventBus().publish(0, "tick.started", {"extension": "kept"})
    assert event.access_class is AccessClass.PUBLIC
    assert event.payload == {"extension": "kept"}


def test_unknown_metadata_fails_without_silent_loss():
    with pytest.raises(ValueError, match="Metadados de evento desconhecidos"):
        EventBus().publish(0, "x", {}, private_hint="secret")


def test_event_validation_rejects_invalid_classification_and_schema():
    with pytest.raises(ValueError, match="classificação explícita"):
        replace(WorldEvent(1, 0, "x", {}), access_class="public")
    with pytest.raises(ValueError, match="schema_version"):
        replace(WorldEvent(1, 0, "x", {}), schema_version=0)
