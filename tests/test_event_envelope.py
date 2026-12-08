import json
from dataclasses import replace

import pytest

from neural_link_game.engine.events import (
    AccessClass, EventBus, WorldEvent, issue_evaluator_authorization,
)

# Módulo 23: o recorder é auditor — o attach assina FULL e apresenta
# a capability do avaliador.
AUTH = issue_evaluator_authorization()
from neural_link_game.engine.recording import EpisodeRecorder
from neural_link_game.engine.world import World
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository


def test_event_envelope_preserves_identity_and_classification():
    event = EventBus().publish(
        4, "door.opened", {"new_extension": {"value": True}},
        experiment_id="experiment-one", episode_id="ep-2", actor_id="agent-a", target_id="door-1",
        decision_id="decision-3", action_id="action-4", consequence={"opened": True},
        access_class=AccessClass.INDIVIDUAL,
        provenance=("world-rule", "sensor-contact"),
    )
    assert event.to_dict() == {
        "sequence": 1, "tick": 4, "name": "door.opened",
        "payload": {"new_extension": {"value": True}},
        "experiment_id": "experiment-one", "episode_id": "ep-2", "actor_id": "agent-a",
        "target_id": "door-1", "decision_id": "decision-3", "action_id": "action-4",
        "consequence": {"opened": True}, "access_class": "individual",
        "schema_version": 1, "provenance": ["world-rule", "sensor-contact"],
        # Módulo 27 (C-1): o envelope ganhou o destinatário do conteúdo
        # INDIVIDUAL; sem destinatário declarado, é None.
        "recipient_id": None,
    }


def test_legacy_event_producer_remains_compatible():
    event = EventBus().publish(0, "tick.started", {"extension": "kept"})
    assert event.access_class is AccessClass.PUBLIC
    assert event.payload == {"extension": "kept"}


def test_normative_event_bus_requires_context_and_explicit_classification():
    bus = EventBus(require_context=True)
    with pytest.raises(ValueError, match="contexto e classificação explícitos"):
        bus.publish(0, "runtime", {})
    assert bus.sequence == 0

    with pytest.raises(ValueError, match="contexto e classificação explícitos"):
        bus.publish(0, "runtime", {}, experiment_id="exp-a", episode_id="ep-a")
    assert bus.sequence == 0

    event = bus.publish(
        0,
        "runtime",
        {"ok": True},
        experiment_id="exp-a",
        episode_id="ep-a",
        access_class=AccessClass.PUBLIC,
    )
    assert event.sequence == 1
    assert event.experiment_id == "exp-a"


def test_normative_event_bus_rejects_blank_identity():
    bus = EventBus(require_context=True)
    with pytest.raises(ValueError, match="experiment_id"):
        bus.publish(
            0,
            "runtime",
            {},
            experiment_id=" ",
            episode_id="ep-a",
            access_class=AccessClass.PUBLIC,
        )


def test_unknown_metadata_fails_without_silent_loss():
    with pytest.raises(ValueError, match="Metadados de evento desconhecidos"):
        EventBus().publish(0, "x", {}, private_hint="secret")


def test_event_validation_rejects_invalid_classification_and_schema():
    with pytest.raises(ValueError, match="classificação explícita"):
        replace(WorldEvent(1, 0, "x", {}), access_class="public")
    with pytest.raises(ValueError, match="schema_version"):
        replace(WorldEvent(1, 0, "x", {}), schema_version=0)


def test_world_propagates_event_context_without_rewriting_bootstrap_history():
    world = World()
    bootstrap = world.emit_event("bootstrap", {})
    world.configure_event_context(episode_id="episode-1")
    current = world.emit_event("runtime", {})
    assert bootstrap.episode_id is None
    assert current.episode_id == "episode-1"
    assert bootstrap.access_class is AccessClass.PUBLIC
    assert current.access_class is AccessClass.PUBLIC


def test_managed_world_rejects_omitted_access_class_without_advancing_sequence():
    world = World(EventBus(require_context=True))
    world.configure_event_context(experiment_id="exp-a", episode_id="ep-a")

    with pytest.raises(ValueError, match="access_class explícita"):
        world.emit_event("runtime.marker", {"ok": True})
    assert world.events.sequence == 0

    event = world.emit_event(
        "runtime.marker", {"ok": True}, access_class=AccessClass.INDIVIDUAL
    )
    assert event.sequence == 1
    assert event.access_class is AccessClass.INDIVIDUAL


def test_world_forwards_explicit_identity_and_observed_consequence():
    world = World()
    world.configure_event_context(experiment_id="experiment-a", episode_id="episode-a")
    event = world.emit_event(
        "interaction.result",
        {"result": "accepted"},
        actor_id="agent-a",
        target_id="message-a",
        decision_id="episode-a:decision:1",
        action_id="episode-a:action:1",
        consequence={"status": "accepted"},
        provenance=("neural-output",),
    )

    assert event.experiment_id == "experiment-a"
    assert event.episode_id == "episode-a"
    assert event.actor_id == "agent-a"
    assert event.target_id == "message-a"
    assert event.decision_id == "episode-a:decision:1"
    assert event.action_id == "episode-a:action:1"
    assert event.consequence == {"status": "accepted"}
    assert event.provenance == ("neural-output",)


def test_episode_runner_runtime_events_carry_episode_identity():
    runner = EpisodeRunner(create_simple_route_phase(), individual_id="event-agent")
    event = runner.world.emit_event("runtime.marker", {"ok": True})
    assert event.episode_id == runner.episode_id


def test_managed_episode_propagates_experiment_identity_and_enforces_context():
    runner = EpisodeRunner(
        create_simple_route_phase(), individual_id="managed-agent", experiment_id="experiment-a"
    )
    assert runner.world.events.require_context is True
    event = runner.world.emit_event(
        "runtime.marker", {"ok": True}, access_class=AccessClass.PUBLIC
    )
    assert event.experiment_id == "experiment-a"
    assert event.episode_id == runner.episode_id


def test_episode_recorder_persists_the_full_event_envelope():
    recorder = EpisodeRecorder(
        phase_id="phase", phase_version="1", seed=1, code_version="test",
        episode_id="episode-1",
    )
    bus = EventBus()
    recorder.attach(bus, authorization=AUTH)
    bus.publish(
        2, "interaction.result", {"extension": {"kept": True}},
        experiment_id="experiment-1", episode_id="episode-1", actor_id="agent-a",
        target_id="door-1", decision_id="decision-1", action_id="action-1",
        consequence={"opened": True}, access_class=AccessClass.INDIVIDUAL,
        provenance=("world", "interaction"),
    )
    bus.dispatch_pending()
    stored = recorder.to_dict()["events"][0]
    assert stored["actor_id"] == "agent-a"
    assert stored["decision_id"] == "decision-1"
    assert stored["consequence"] == {"opened": True}
    assert stored["access_class"] == "individual"
    assert stored["provenance"] == ["world", "interaction"]
    round_trip = json.loads(recorder.to_json())["payload"]
    assert round_trip["events"][0] == stored


def test_episode_recorder_links_action_and_network_trace_to_decision():
    recorder = EpisodeRecorder(
        phase_id="phase", phase_version="1", seed=1, code_version="test",
        episode_id="episode-1",
    )
    recorder.record_network_trace(
        tick=1,
        individual_id="agent-a",
        trace={"outputs": [0.1, 0.2]},
        decision_id="episode-1:decision:1",
    )
    recorder.record_action(
        tick=1,
        individual_id="agent-a",
        values=(0.1, 0.2),
        decision_id="episode-1:decision:1",
        action_id="episode-1:action:1",
        source="neural",
    )

    record = recorder.to_dict()
    assert record["network_traces"][0]["decision_id"] == "episode-1:decision:1"
    assert record["actions"][0]["decision_id"] == "episode-1:decision:1"
    assert record["actions"][0]["action_id"] == "episode-1:action:1"
    assert record["actions"][0]["source"] == "neural"

    legacy = EpisodeRecorder(
        phase_id="phase", phase_version="1", seed=1, code_version="test",
    )
    legacy.record_action(tick=1, individual_id="agent-a", values=(0.0, 0.0))
    assert legacy.to_dict()["actions"] == [
        {"tick": 1, "individual_id": "agent-a", "values": [0.0, 0.0]}
    ]


def test_episode_repository_preserves_legacy_record_json_without_event_metadata(tmp_path):
    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite")
    exported = {
        "kind": "individual_episodic_memory",
        "schema_version": 1,
        "episodes": [{
            "episode_id": "legacy-episode",
            "individual_id": "legacy-agent",
            "generation": 0,
            "phase_id": "phase",
            "phase_revision": "1",
            "outcome": "success",
            "score": 1,
            "final_tick": 2,
            "metrics": {},
            "experience": {},
            "record_json": json.dumps({
                "kind": "episode_record", "schema_version": 1,
                "payload": {"events": [{
                    "sequence": 1, "tick": 1, "name": "legacy.event",
                    "payload": {"value": True},
                }]},
            }),
            "initial_state": {},
            "final_state": {},
            "recorded_at": 1.0,
        }],
    }
    assert repository.import_json(json.dumps(exported)) == 1
    result = repository.search(individual_id="legacy-agent")[0]
    assert json.loads(result["record_json"])["payload"]["events"][0]["name"] == "legacy.event"
