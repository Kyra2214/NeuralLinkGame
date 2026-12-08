"""Módulo 17 — World.recent_events com autorização no ponto de acesso.

Antes deste módulo, ``World.recent_events`` (e os retornos de
``finish_step``/``step``/``dispatch_reported_events``) devolviam os
``WorldEvent`` inteiros a qualquer leitor direto: um evento declarado
PUBLIC com ``goal_distance`` ou a célula de B no payload chegava em
claro, sem nenhuma declaração de autorização. Os testes abaixo provam
conteúdo, não rótulos — com valores secretos distintivos (coordenadas
137/211, ``goal_distance`` 307) — buscando os valores nas saídas.
"""

import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import (
    ObjectiveDefinition, ObjectiveGraph, ObjectiveKind,
)
from neural_link_game.domain.scenario_components import (
    ScenarioState, ScenarioStateComponent,
)
from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.domain.sensors import ContactSensor
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import AccessClass, issue_evaluator_authorization
# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

from neural_link_game.engine.objectives import ObjectiveSystem
from neural_link_game.engine.scenario import EventCondition, ScenarioSystem
from neural_link_game.engine.world import World

FULL = frozenset(AccessClass)
PUBLIC_ONLY = frozenset({AccessClass.PUBLIC})

SECRET_CELL = {"x": 137, "y": 211}
SECRET_DISTANCE = 307


def _dump(events):
    """Tudo o que um leitor poderia inspecionar: repr e dicionários."""
    return repr(events) + repr([event.to_dict() for event in events])


def _world_with_mixed_events():
    """Mundo com um evento secreto declarado PUBLIC, um limpo e um
    declarado MISSION_SECRET de conteúdo PUBLIC — um passo dado."""
    world = World()
    world.emit_event(
        "custom.secret",
        {"goal_distance": SECRET_DISTANCE, "cell": dict(SECRET_CELL)},
        access_class=AccessClass.PUBLIC,
    )
    world.emit_event("custom.clean", {"note": "ok"}, access_class=AccessClass.PUBLIC)
    # Declarado MISSION_SECRET, conteúdo PUBLIC (módulo 20: "door-1" é
    # opaco — "goal" aqui classificaria o conteúdo como MISSION_SECRET
    # pela regra 9 da política, e o evento sumiria da visão padrão).
    world.emit_event(
        "goal.reached",
        {"entity_id": "agent", "zone_id": "door-1"},
        access_class=AccessClass.MISSION_SECRET,
        authorization=AUTH,
    )
    world.finish_step()
    return world


class DefaultReaderTests(unittest.TestCase):
    def test_default_reader_gets_no_secret_content(self) -> None:
        world = _world_with_mixed_events()
        events = world.recent_events
        by_name = {event.name: event for event in events}
        self.assertEqual(by_name["custom.secret"].payload, {"redacted": True})
        # Os valores secretos não aparecem em nenhuma saída do leitor.
        self.assertNotIn("137", _dump(events))
        self.assertNotIn("211", _dump(events))
        self.assertNotIn("307", _dump(events))
        self.assertNotIn("goal_distance", _dump(events))

    def test_default_reader_still_sees_public_content_and_metadata(self) -> None:
        world = _world_with_mixed_events()
        events = world.recent_events
        by_name = {event.name: event for event in events}
        self.assertEqual(by_name["custom.clean"].payload, {"note": "ok"})
        # Correlação preservada: nome, sequência, tick e classe declarada.
        secret = by_name["custom.secret"]
        self.assertEqual(secret.sequence, 1)
        self.assertEqual(secret.tick, 0)
        self.assertIs(secret.access_class, AccessClass.PUBLIC)
        self.assertEqual(by_name["goal.reached"].access_class, AccessClass.MISSION_SECRET)

    def test_public_only_reader_matches_default(self) -> None:
        world = _world_with_mixed_events()
        self.assertEqual(
            world.recent_events_for(PUBLIC_ONLY), world.recent_events
        )

    def test_content_class_decides_not_the_declared_label(self) -> None:
        world = _world_with_mixed_events()
        by_name = {event.name: event for event in world.recent_events}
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


class HalfRedactionTests(unittest.TestCase):
    def test_secret_payload_public_consequence(self) -> None:
        world = World()
        world.emit_event(
            "custom.half",
            {"goal_distance": SECRET_DISTANCE},
            consequence={"note": "ok"},
            access_class=AccessClass.PUBLIC,
        )
        world.finish_step()
        (event,) = [e for e in world.recent_events if e.name == "custom.half"]
        self.assertEqual(event.payload, {"redacted": True})
        self.assertEqual(event.consequence, {"note": "ok"})
        self.assertNotIn("307", _dump(world.recent_events))

    def test_public_payload_secret_consequence(self) -> None:
        world = World()
        world.emit_event(
            "custom.half",
            {"note": "ok"},
            consequence={"cell": dict(SECRET_CELL)},
            access_class=AccessClass.PUBLIC,
        )
        world.finish_step()
        (event,) = [e for e in world.recent_events if e.name == "custom.half"]
        self.assertEqual(event.payload, {"note": "ok"})
        self.assertEqual(event.consequence, {"redacted": True})
        self.assertNotIn("137", _dump(world.recent_events))
        self.assertNotIn("211", _dump(world.recent_events))

    def test_authorized_reader_sees_both_halves_and_correlation(self) -> None:
        world = World()
        world.emit_event(
            "custom.half",
            {"goal_distance": SECRET_DISTANCE},
            consequence={"cell": dict(SECRET_CELL)},
            access_class=AccessClass.PUBLIC,
        )
        world.finish_step()
        default = [e for e in world.recent_events if e.name == "custom.half"][0]
        (whole,) = [
            e for e in world.recent_events_for(FULL, authorization=AUTH) if e.name == "custom.half"
        ]
        self.assertEqual(whole.payload["goal_distance"], SECRET_DISTANCE)
        self.assertEqual(whole.consequence["cell"], SECRET_CELL)
        # Mesma correlação nas duas visões: sequência e tick idênticos.
        self.assertEqual(whole.sequence, default.sequence)
        self.assertEqual(whole.tick, default.tick)
        self.assertEqual(whole.name, default.name)


class StepReturnTests(unittest.TestCase):
    def test_finish_step_step_and_dispatch_reported_default_to_redacted(self) -> None:
        world = World()
        world.begin_step()
        world.emit_event(
            "custom.secret",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        returned = world.finish_step()
        self.assertNotIn("307", _dump(returned))
        self.assertEqual(
            [e for e in returned if e.name == "custom.secret"][0].payload,
            {"redacted": True},
        )
        # step() com autorização explícita devolve o evento inteiro.
        world.emit_event(
            "custom.secret",
            {"cell": dict(SECRET_CELL)},
            access_class=AccessClass.PUBLIC,
        )
        stepped = world.step(allowed_access=FULL, authorization=AUTH)
        whole = [e for e in stepped if e.name == "custom.secret"][0]
        self.assertEqual(whole.payload["cell"], SECRET_CELL)
        # dispatch_reported_events: padrão redigido, autorizado inteiro.
        world.emit_event(
            "custom.secret",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        reported = world.dispatch_reported_events()
        self.assertNotIn("307", _dump(reported))
        world.emit_event(
            "custom.secret",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        reported_full = world.dispatch_reported_events(allowed_access=FULL, authorization=AUTH)
        self.assertEqual(
            [e for e in reported_full if e.name == "custom.secret"][0].payload,
            {"goal_distance": SECRET_DISTANCE},
        )

    def test_invalid_authorization_is_rejected(self) -> None:
        world = World()
        world.emit_event("custom.clean", {"note": "ok"})
        world.finish_step()
        for bad in (set(), frozenset(), {"public"}, (AccessClass.PUBLIC, "x")):
            with self.assertRaises(ValueError, msg=repr(bad)):
                world.recent_events_for(bad)
        with self.assertRaises(ValueError):
            world.finish_step(allowed_access=set())
        with self.assertRaises(ValueError):
            world.dispatch_reported_events(allowed_access={"public"})


class LegitimateConsumerTests(unittest.TestCase):
    def _world_with_collision_and_discovery(self):
        world = World()
        # Forma do produtor (physics.py, módulo 23): participantes no
        # payload (PUBLIC), geometria ("normal") na consequence.
        world.emit_event(
            "collision.resolved",
            {
                "entity_a": "agent",
                "entity_b": "wall",
                "penetration": 0.1,
                "cause": "overlap",
            },
            consequence={"normal": [0.0, 1.0]},
            access_class=AccessClass.RESTRICTED,
        )
        world.emit_event(
            "discovery.new",
            {"individual_id": "agent", "discovery_id": "item-collected:key-1"},
            access_class=AccessClass.INDIVIDUAL,
        )
        world.finish_step()
        return world

    def test_score_tracker_with_authorized_view_still_scores(self) -> None:
        world = self._world_with_collision_and_discovery()
        tracker = ScoreTracker("agent")
        tracker.consume(world.recent_events_for(FULL, authorization=AUTH), world)
        self.assertEqual(tracker.metrics.collisions, 1)
        self.assertEqual(tracker.score, 2)  # discovery.new +2
        # Módulo 23 — mudança intencional: a visão padrão AGORA conta a
        # colisão. Os participantes (entity_a/entity_b) são conteúdo
        # PUBLIC e viajam no payload (a geometria "normal" vive na
        # consequence, redigida por padrão) — por isso o contador de
        # colisões, que só lê os participantes, funciona sem capability.
        # O que a visão padrão NÃO vê é a geometria: a consequence chega
        # redigida. O score da descoberta, de conteúdo PUBLIC, fica.
        tracker_default = ScoreTracker("agent")
        tracker_default.consume(world.recent_events, world)
        self.assertEqual(tracker_default.metrics.collisions, 1)
        self.assertEqual(tracker_default.score, 2)
        default_collision = [
            e for e in world.recent_events if e.name == "collision.resolved"
        ][0]
        self.assertEqual(default_collision.consequence, {"redacted": True})

    def test_contact_sensor_still_detects_collision_and_death(self) -> None:
        world = World()
        world.add_entity(WorldEntity(
            "agent", "individual", Transform2D(position=Vector2(0, 0))
        ))
        world.emit_event(
            "collision.resolved",
            {"entity_a": "agent", "entity_b": "wall",
             "penetration": 0.1, "cause": "overlap"},
            consequence={"normal": [0.0, 1.0]},
            access_class=AccessClass.RESTRICTED,
        )
        world.finish_step()
        self.assertEqual(ContactSensor().read(world, "agent"), (1.0,))
        # Colisão de outro agente não é contato do observador.
        world2 = World()
        world2.emit_event(
            "collision.resolved",
            {"entity_a": "other", "entity_b": "wall",
             "penetration": 0.1, "cause": "overlap"},
            consequence={"normal": [0.0, 1.0]},
            access_class=AccessClass.RESTRICTED,
        )
        world2.finish_step()
        self.assertEqual(ContactSensor().read(world2, "agent"), (0.0,))
        # Morte do observador continua detectada.
        world3 = World()
        world3.emit_event(
            "entity.died",
            {"entity_id": "agent", "cause": "trap"},
            access_class=AccessClass.RESTRICTED,
        )
        world3.finish_step()
        self.assertEqual(ContactSensor().read(world3, "agent"), (1.0,))

    def test_objective_system_still_fails_on_agent_death(self) -> None:
        world = World()
        world.add_entity(WorldEntity(
            "agent", "individual", Transform2D(position=Vector2(0, 0))
        ))
        world.add_entity(WorldEntity(
            "goal", "goal", Transform2D(position=Vector2(5, 5))
        ))
        system = ObjectiveSystem(
            ObjectiveGraph(objectives=[
                ObjectiveDefinition("reach", ObjectiveKind.REACH,
                                    target_entity_id="goal"),
            ]),
            "agent",
            authorization=AUTH,
        )
        world.begin_step()
        world.emit_event(
            "entity.died",
            {"entity_id": "agent", "cause": "trap"},
            access_class=AccessClass.RESTRICTED,
        )
        world.finish_step()
        system.update(world, 0.1)
        self.assertEqual(system.phase_state, "failed")

    def test_scenario_condition_and_transition_still_work(self) -> None:
        world = World()
        agent = WorldEntity(
            "agent", "individual", Transform2D(position=Vector2(0, 0))
        )
        agent.add_component(ScenarioStateComponent(ScenarioState.ACTIVE))
        door = WorldEntity(
            "door-1", "prop", Transform2D(position=Vector2(1, 0))
        )
        door.add_component(ScenarioStateComponent(ScenarioState.ACTIVE))
        world.add_entity(agent)
        world.add_entity(door)
        world.emit_event(
            "door.opened",
            {"entity_id": "door-1", "actor_entity_id": "agent"},
            access_class=AccessClass.RESTRICTED,
        )
        world.emit_event(
            "entity.died",
            {"entity_id": "agent", "cause": "trap"},
            access_class=AccessClass.RESTRICTED,
        )
        world.finish_step()
        condition = EventCondition("door.opened", source_entity_id="door-1")
        self.assertTrue(condition.evaluate(world, agent))
        ScenarioSystem._apply_event_transitions(world)
        state = agent.components.try_get(ScenarioStateComponent)
        self.assertIs(state.state, ScenarioState.DEFEATED)
