"""Módulo 29 — World.snapshot() e retenção em memória (C3/C4).

C4: snapshot() era integral por desenho (a segunda porta do módulo 20) —
agora o padrão é a visão redigida e o integral só sai de snapshot_for com
a capability do avaliador. C3: a retenção em memória (fila, journal de
falhas, _recent_events) é fronteira do processo — documentada aqui com os
seus limites observáveis, não declarada fechada.
"""
import json

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import (
    AccessClass, EventBus, issue_evaluator_authorization,
)
from neural_link_game.engine.runner import SimulationRunner
from neural_link_game.engine.world import World, WorldSnapshot

AUTH = issue_evaluator_authorization()
FULL = frozenset(AccessClass)
GOAL = Vector2(137.0, 211.0)
SECRET_PAYLOAD = {"goal_distance": 307, "cell": {"x": 137, "y": 211}}


def _world_with_goal() -> World:
    world = World()
    world.add_entity(WorldEntity(
        entity_id="goal", entity_type="goal",
        transform=Transform2D(position=GOAL),
    ))
    world.add_entity(WorldEntity(
        entity_id="agent-a", entity_type="agent",
        transform=Transform2D(position=Vector2(1.0, 1.0)),
    ))
    return world


def _assert_no_secret(text: str) -> None:
    for secret in ("137", "211", "307", "goal_distance"):
        assert secret not in text, f"segredo {secret!r} presente em: {text}"


# ------------------------------------------------------------------- C4


class TestSnapshotDefaultIsRedacted:
    def test_default_snapshot_excludes_the_goal_entity(self):
        world = _world_with_goal()
        snapshot = world.snapshot()
        assert snapshot.redacted is True
        assert [item.entity.entity_id for item in snapshot.entities] == ["agent-a"]
        # Integração (2026-12-09): o ``repr`` inclui ``world_id`` (uuid4
        # aleatório, sem relação com B) e o digest determinístico das
        # entidades. Um hex aleatório de 32 dígitos contém as substrings
        # "137"/"211"/"307" em ~2% das execuções — falso positivo, não
        # vazamento (o digest é determinístico e não contém os segredos;
        # as entidades são verificadas separadamente abaixo). Por isso o
        # world_id é removido do texto antes da asserção; todo o resto
        # do repr continua coberto.
        _assert_no_secret(repr(snapshot).replace(snapshot.world_id, ""))
        _assert_no_secret(json.dumps(
            [item.entity.entity_id for item in snapshot.entities]
        ))

    def test_default_snapshot_is_not_restorable(self):
        world = _world_with_goal()
        snapshot = world.snapshot()
        fresh = World()
        with pytest.raises(ValueError, match="redigido"):
            fresh.restore(snapshot)
        # O mundo vazio continua vazio: nada foi reposto.
        assert fresh.entities == ()

    def test_snapshot_for_without_capability_is_refused(self):
        world = _world_with_goal()
        with pytest.raises(ValueError, match="capability do avaliador"):
            world.snapshot_for()
        with pytest.raises(ValueError, match="capability do avaliador"):
            world.snapshot_for(FULL)  # conjunto declarado não é capability

    def test_snapshot_for_with_capability_is_whole_and_restorable(self):
        world = _world_with_goal()
        snapshot = world.snapshot_for(AUTH)
        assert snapshot.redacted is False
        assert sorted(
            item.entity.entity_id for item in snapshot.entities
        ) == ["agent-a", "goal"]
        fresh = World()
        fresh.restore(snapshot)
        goal = fresh.get_entity_for("goal", FULL)
        assert (goal.transform.position.x, goal.transform.position.y) == (137.0, 211.0)

    def test_redacted_snapshot_digest_is_self_consistent(self):
        # O digest da visão redigida casa com a própria visão — a recusa
        # do restore é pelo flag redacted, não por digest adulterado.
        world = _world_with_goal()
        snapshot = world.snapshot()
        from neural_link_game.engine.world import _entities_digest

        assert snapshot.entities_digest == _entities_digest(
            item.entity for item in snapshot.entities
        )

    def test_simulation_runner_restart_still_works(self):
        world = World()
        world.add_entity(WorldEntity(
            "a", "individual", Transform2D(Vector2(1.0, 1.0)),
        ))
        runner = SimulationRunner(world, 0.125, update=lambda _w, _d: None)
        runner.start()
        world.set_transform("a", Transform2D(position=Vector2(8.0, 8.0)))
        runner.reset()
        assert world.get_transform("a").position == Vector2(1.0, 1.0)


# ------------------------------------------------------------------- C3
# Fronteira do processo: os armazenamentos internos guardam o evento
# integral; só as superfícies públicas redigem. Estes testes fixam os
# LIMITES observáveis dessa retenção — não a declaram fechada.


class TestInMemoryRetentionBoundary:
    def _bus_with_secret_failure(self):
        bus = EventBus()

        def failing(event):
            raise RuntimeError("boom")

        bus.subscribe("custom.event", failing, allowed_access=FULL,
                      authorization=AUTH)
        bus.publish(1, "custom.event", dict(SECRET_PAYLOAD),
                    access_class=AccessClass.PUBLIC)
        return bus

    def test_queue_drains_on_dispatch(self):
        bus = self._bus_with_secret_failure()
        assert len(bus._queue) == 1
        assert bus._queue[0].payload.get("goal_distance") == 307
        bus.dispatch_pending()
        assert len(bus._queue) == 0  # a fila é transitória, não um arquivo

    def test_recent_events_hold_only_the_current_tick(self):
        world = World()
        world.configure_event_context(experiment_id="exp-A", episode_id="ep-1")
        world.emit_event("custom.event", dict(SECRET_PAYLOAD),
                         access_class=AccessClass.PUBLIC)
        world.finish_step(allowed_access=FULL, authorization=AUTH)
        # O tuplo guarda os eventos do tick (o evento + world.step DEBUG).
        secret = [e for e in world._recent_events
                  if e.payload.get("goal_distance") == 307]
        assert len(secret) == 1
        # No tick seguinte sem eventos, o tuplo é substituído (não acumula):
        # o evento secreto sai da memória.
        world.finish_step(allowed_access=FULL, authorization=AUTH)
        assert not any(
            e.payload.get("goal_distance") == 307
            for e in world._recent_events
        )

    def test_public_surfaces_redact_while_internals_retain(self):
        bus = self._bus_with_secret_failure()
        bus.dispatch_pending()
        assert bus._failures[0].event.payload.get("goal_distance") == 307
        _assert_no_secret(json.dumps(bus.failures_snapshot()))
        assert bus.failures[0].to_dict()["event"]["payload"] == {"redacted": True}

    def test_secret_failure_leaves_memory_after_max_attempts(self):
        # Limite de retenção do módulo 15: 3 tentativas falhadas e a falha
        # secreta é descartada com registo SÓ METADADOS — o evento
        # integral sai de _failures.
        bus = self._bus_with_secret_failure()
        bus.dispatch_pending()
        assert len(bus._failures) == 1
        bus.retry_failed()  # tentativa 2
        assert len(bus._failures) == 1
        bus.retry_failed()  # tentativa 3: teto atingido → descarte
        assert bus._failures == []
        assert len(bus._dropped_secret_failures) == 1
        drop = bus._dropped_secret_failures[0]
        assert drop.reason == "attempts_exhausted"
        _assert_no_secret(repr(drop))

    def test_event_to_dict_is_no_new_channel(self):
        # C6b: quem segura o objeto já tem .payload — to_dict() não
        # acrescenta um canal. O que se prova aqui é só que o objeto
        # devolvido por publish() é o do produtor (que já conhece o
        # conteúdo que publicou).
        bus = EventBus()
        event = bus.publish(1, "custom.event", dict(SECRET_PAYLOAD),
                            access_class=AccessClass.PUBLIC)
        assert event.to_dict()["payload"] == SECRET_PAYLOAD
        assert event.payload is not None
