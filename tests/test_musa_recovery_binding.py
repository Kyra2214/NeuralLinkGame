"""Módulo 27 — vínculo de persistência e recuperação a experimento/mapa
(F3, F4, F5 + C-1).

B = (137, 211); goal_distance-like = 307; marker X-7711. Os testes
procuram os valores secretos distintivos nas saídas (nunca só o rótulo).
"""
import json
import tempfile
from pathlib import Path

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.individual_snapshot import IndividualSnapshot
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import (
    AccessClass, EventBus, issue_evaluator_authorization,
)
from neural_link_game.engine.world import World, WorldSnapshot
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)
from neural_link_game.persistence.individual_repository import (
    FileIndividualRepository, PersistenceError,
)

AUTH = issue_evaluator_authorization()
FULL = frozenset(AccessClass)
GOAL = Vector2(137.0, 211.0)


def _goal_world() -> World:
    world = World()
    world.add_entity(WorldEntity(
        entity_id="goal", entity_type="goal",
        transform=Transform2D(position=GOAL),
    ))
    return world


def _other_world() -> World:
    world = World()
    world.add_entity(WorldEntity(
        entity_id="goal", entity_type="goal",
        transform=Transform2D(position=Vector2(1.0, 1.0)),
    ))
    return world


def _make_handler(received):
    def handler_h(event):
        received.append(event)
        raise RuntimeError("falha de propósito")
    return handler_h


# ---------------------------------------------------------------- F3


class TestWorldRestoreBinding:
    def test_cross_world_restore_refused(self):
        source = _goal_world()
        target = _other_world()
        # Módulo 29 (C4): os snapshots restauráveis vêm de snapshot_for.
        with pytest.raises(ValueError):
            target.restore(source.snapshot_for(AUTH))
        goal = target.get_entity_for("goal", FULL)
        assert (goal.transform.position.x, goal.transform.position.y) == (1.0, 1.0)

    def test_same_world_restart_allowed(self):
        world = _goal_world()
        snapshot = world.snapshot_for(AUTH)
        world.restore(snapshot)
        goal = world.get_entity_for("goal", FULL)
        assert (goal.transform.position.x, goal.transform.position.y) == (137.0, 211.0)

    def test_fresh_world_recovery_allowed_and_adopts_scope(self):
        source = _goal_world()
        source.configure_event_context(
            experiment_id="exp-A", episode_id="ep-1",
            phase_id="phase-1", phase_revision=3,
        )
        snapshot = source.snapshot_for(AUTH)
        fresh = World()
        fresh.restore(snapshot)
        goal = fresh.get_entity_for("goal", FULL)
        assert (goal.transform.position.x, goal.transform.position.y) == (137.0, 211.0)
        # O mundo vazio adopta o escopo do snapshot (recuperação).
        assert fresh._experiment_id == "exp-A"
        assert fresh._episode_id == "ep-1"
        assert fresh._phase_id == "phase-1"
        # phase_revision é normalizada para texto no contexto do evento.
        assert fresh._phase_revision == "3"

    def test_scope_divergence_refused(self):
        source = _goal_world()
        source.configure_event_context(
            experiment_id="exp-A", episode_id="ep-1",
            phase_id="phase-1", phase_revision=3,
        )
        snapshot = source.snapshot_for(AUTH)
        target = _other_world()
        target.configure_event_context(
            experiment_id="exp-B", episode_id="ep-1",
            phase_id="phase-1", phase_revision=3,
        )
        with pytest.raises(ValueError):
            target.restore(snapshot)
        goal = target.get_entity_for("goal", FULL)
        assert (goal.transform.position.x, goal.transform.position.y) == (1.0, 1.0)

    def test_tampered_digest_refused(self):
        source = _goal_world()
        snapshot = source.snapshot_for(AUTH)
        tampered = WorldSnapshot(
            tick=snapshot.tick, entities=snapshot.entities,
            event_sequence=snapshot.event_sequence,
            world_id=snapshot.world_id, experiment_id=snapshot.experiment_id,
            episode_id=snapshot.episode_id, phase_id=snapshot.phase_id,
            phase_revision=snapshot.phase_revision,
            entities_digest="0" * 64,
        )
        with pytest.raises(ValueError):
            source.restore(tampered)

    def test_restore_is_logged(self):
        world = _goal_world()
        snapshot = world.snapshot_for(AUTH)
        assert world.restore_log == ()
        world.restore(snapshot)
        assert len(world.restore_log) == 1
        entry = world.restore_log[0]
        assert entry["world_id"] == snapshot.world_id
        assert entry["entities_digest"] == snapshot.entities_digest


# ---------------------------------------------------------------- F4


class TestJournalBinding:
    def _failing_bus(self):
        bus = EventBus()
        received = []
        bus.subscribe("custom.event", _make_handler(received))
        bus.publish(1, "custom.event", {"origin": "exp-A", "marker": "X-7711"},
                    access_class=AccessClass.PUBLIC)
        bus.dispatch_pending()
        assert len(bus.failures) == 1
        return bus, received

    def test_cross_bus_journal_restore_refused(self):
        bus_a, _ = self._failing_bus()
        journal = bus_a.failures_snapshot()
        assert journal["bus_id"] == bus_a._bus_id
        bus_b = EventBus()
        bus_b.subscribe("custom.event", _make_handler([]))
        with pytest.raises(ValueError):
            bus_b.restore_failures_snapshot(journal)
        assert len(bus_b.failures) == 0

    def test_same_bus_journal_restore_and_retry_works(self):
        bus_a, received = self._failing_bus()
        journal = bus_a.failures_snapshot()
        bus_a.restore_failures_snapshot(journal)
        assert len(bus_a.failures) == 2  # 1 existente + 1 restaurada
        bus_a.retry_failed()
        assert any(ev.payload.get("marker") == "X-7711" for ev in received)

    def test_legacy_unstamped_snapshot_still_restores(self):
        bus_a, _ = self._failing_bus()
        journal = bus_a.failures_snapshot()
        legacy = {k: v for k, v in journal.items() if k != "bus_id"}
        bus_b = EventBus()
        bus_b.subscribe("custom.event", _make_handler([]))
        bus_b.restore_failures_snapshot(legacy)
        assert len(bus_b.failures) == 1

    def test_snapshot_carries_experiment_provenance(self):
        bus = EventBus()
        bus.subscribe("custom.event", _make_handler([]))
        bus.publish(1, "custom.event", {"marker": "X-7711"},
                    access_class=AccessClass.PUBLIC,
                    experiment_id="exp-A", episode_id="ep-1")
        bus.dispatch_pending()
        journal = bus.failures_snapshot()
        assert journal["experiment_id"] == "exp-A"
        assert journal["episode_id"] == "ep-1"


# ---------------------------------------------------------------- F5


class TestUnscopedRepositoryFailsClosed:
    def test_individual_repository_refuses_scoped_snapshot(self, tmp_path):
        root = tmp_path / "repo"
        scoped = FileIndividualRepository(
            root, experiment_id="exp-A", namespace="ns-A",
        )
        snap = IndividualSnapshot.capture(
            ModularIndividual.create_circle("ind-1"),
            experiment_id="exp-A", namespace="ns-A",
        )
        scoped.save(snap)
        unscoped = FileIndividualRepository(root)
        with pytest.raises(PersistenceError):
            unscoped.load("ind-1")

    def test_individual_repository_still_loads_legacy_unscoped(self, tmp_path):
        root = tmp_path / "repo"
        repo = FileIndividualRepository(root)
        legacy = IndividualSnapshot.capture(ModularIndividual.create_circle("ind-2"))
        repo.save(legacy)
        assert repo.load("ind-2").entity_id == "ind-2"

    def test_individual_repository_still_refuses_cross_experiment(self, tmp_path):
        root = tmp_path / "repo"
        FileIndividualRepository(root, experiment_id="exp-A", namespace="ns-A").save(
            IndividualSnapshot.capture(
                ModularIndividual.create_circle("ind-1"),
                experiment_id="exp-A", namespace="ns-A",
            )
        )
        other = FileIndividualRepository(root, experiment_id="exp-B", namespace="ns-A")
        with pytest.raises(PersistenceError):
            other.load("ind-1")

    def test_checkpoint_repository_refuses_scoped_checkpoint(self, tmp_path):
        phase = create_simple_route_phase()
        population = PopulationFactory().create(
            phase, population_size=2, seed=5,
            simulation_config=SimulationConfig(seed=5),
        )
        scoped = FileGenerationCheckpointRepository(
            tmp_path, experiment_id="exp-A",
        )
        scoped.save("generation-0000", population)
        unscoped = FileGenerationCheckpointRepository(tmp_path)
        with pytest.raises(PersistenceError):
            unscoped.load("generation-0000", phase)

    def test_checkpoint_repository_still_loads_legacy_unscoped(self, tmp_path):
        phase = create_simple_route_phase()
        population = PopulationFactory().create(
            phase, population_size=2, seed=5,
            simulation_config=SimulationConfig(seed=5),
        )
        repo = FileGenerationCheckpointRepository(tmp_path)
        repo.save("generation-0000", population)
        restored, document = repo.load("generation-0000", phase)
        assert document["checkpoint_id"] == "generation-0000"
        assert restored.generation == population.generation


# ---------------------------------------------------------------- C-1


class TestIndividualEnvelopeRecipient:
    def _bus_with_handlers(self):
        bus = EventBus()
        got_other, got_owner, audited = [], [], []
        bus.subscribe("discovery.new", lambda ev: got_other.append(ev),
                      allowed_access={AccessClass.PUBLIC, AccessClass.INDIVIDUAL},
                      authorization=AUTH, recipient_id="agent-b")
        bus.subscribe("discovery.new", lambda ev: got_owner.append(ev),
                      allowed_access={AccessClass.PUBLIC, AccessClass.INDIVIDUAL},
                      authorization=AUTH, recipient_id="agent-a")
        bus.subscribe("*", lambda ev: audited.append(ev),
                      allowed_access=FULL, authorization=AUTH)
        return bus, got_other, got_owner, audited

    def _publish_individual(self, bus):
        bus.publish(1, "discovery.new",
                    {"individual_id": "agent-a", "discovery_id": "discovery-ref:abc"},
                    actor_id="agent-a", access_class=AccessClass.INDIVIDUAL,
                    recipient_id="agent-a")

    def test_individual_only_reaches_matching_recipient(self):
        bus, got_other, got_owner, audited = self._bus_with_handlers()
        self._publish_individual(bus)
        bus.dispatch_pending()
        assert got_other == []
        assert len(got_owner) == 1
        assert len(audited) == 1  # auditor (capability, sem recipient)

    def test_individual_without_recipient_only_reaches_auditor(self):
        bus, got_other, got_owner, audited = self._bus_with_handlers()
        bus.publish(1, "discovery.new",
                    {"individual_id": "agent-a"},
                    actor_id="agent-a", access_class=AccessClass.INDIVIDUAL)
        bus.dispatch_pending()
        assert got_other == []
        assert got_owner == []
        assert len(audited) == 1

    def test_recipient_check_reapplied_on_retry(self):
        bus = EventBus()
        received = []
        calls = {"n": 0}

        def flaky(event):
            calls["n"] += 1
            received.append(event)
            if calls["n"] == 1:
                raise RuntimeError("falha transitória")

        bus.subscribe("discovery.new", flaky,
                      allowed_access={AccessClass.PUBLIC, AccessClass.INDIVIDUAL},
                      authorization=AUTH, recipient_id="agent-a")
        self._publish_individual(bus)
        bus.dispatch_pending()
        assert len(bus.failures) == 1
        # Re-assinar com outro destinatário: o retry NÃO re-entrega.
        bus.subscribe("discovery.new", flaky,
                      allowed_access={AccessClass.PUBLIC, AccessClass.INDIVIDUAL},
                      authorization=AUTH, recipient_id="agent-b")
        bus.retry_failed()
        assert len(received) == 1
        assert len(bus.failures) == 0
        assert len(bus._dropped_secret_failures) == 1
        assert bus._dropped_secret_failures[0].reason == "authorization_lost"

    def test_subscribe_rejects_blank_recipient(self):
        bus = EventBus()
        with pytest.raises(ValueError):
            bus.subscribe("discovery.new", lambda ev: None,
                          allowed_access={AccessClass.PUBLIC, AccessClass.INDIVIDUAL},
                          authorization=AUTH, recipient_id="  ")

    def test_envelope_round_trip_carries_recipient(self):
        bus = EventBus()
        event = bus.publish(2, "discovery.new",
                            {"individual_id": "agent-a"},
                            actor_id="agent-a", access_class=AccessClass.INDIVIDUAL,
                            recipient_id="agent-a")
        restored = type(event).from_dict(event.to_dict())
        assert restored.recipient_id == "agent-a"
        assert restored.to_dict()["recipient_id"] == "agent-a"
