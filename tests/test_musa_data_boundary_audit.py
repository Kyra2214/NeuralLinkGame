"""Módulo 20 — Auditoria de todas as fronteiras de dados.

Último módulo da missão de fechamento integral: varredura recursiva por
todos os caminhos de publicação/entrega de eventos, filas e retries,
recusas e falhas, snapshots e checkpoints, exportação e importação,
recuperação após falha, logs e arquivos de auditoria, memória individual
e coletiva, comunicação entre indivíduos, conhecimento herdado, mapas
espaciais e células, sensores e observabilidade, interfaces de operador
e ferramentas de depuração.

Duas fronteiras estavam abertas e são CORRIGIDAS aqui:

1. ``World.entities`` / ``get_entity()`` / ``get_transform()`` (e as
   mutações ``set_transform``/``remove_entity``) devolviam a posição de
   TODAS as entidades, inclusive B — a exclusão existia só nos sensores.
   Agora a visão padrão exclui a entidade de objetivo e cada leitor
   legítimo (física, objetivos, cenário) declara a autorização.
2. Identificadores de payload (``entity_id: "goal"``,
   ``zone_id: "goal"``) classificavam PUBLIC pela política de conteúdo,
   enquanto o mesmo valor no envelope era MISSION_SECRET (módulo 19).
   Agora chaves de identidade são classificadas POR VALOR
   (``classify_identifier``), como o envelope.

Todo o resto foi auditado e é provado aqui por teste (tipos de eventos
desconhecidos, memória coletiva indireta, mapas/herança, exportação/
importação, recuperação, conhecimento público, isolamento entre
experimentos, retry público, falhas parciais) ou registrado como
limitação explícita no relatório do módulo (``world.events`` direto,
fila interna em memória, arquivos legados, F3.17, nome/sequência/tick
visíveis).

Valores secretos distintivos: coordenadas 137/211, ``goal_distance``
307 — buscados no repr e nos ``to_dict()`` das saídas.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace

import pytest

from neural_link_game.contracts import WorldPort
from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.domain.sensors import (
    ProximitySensor,
    RaySensor,
    build_sensors_from_config,
)
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.entity import WorldEntity, is_goal_entity
from neural_link_game.engine.episode import _extract_cell_coordinates
from neural_link_game.engine.events import (
    AccessClass,
    EventBus,
    REDACTED_IDENTIFIER,
    authorized_event_view,
    issue_evaluator_authorization,
)
# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.spatial_grid import world_to_cell
from neural_link_game.engine.world import World
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.memory.access_policy import (
    classify_field,
    classify_identifier,
    classify_payload,
    sanitize_for_agent,
)
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.experience_repository import (
    EpisodeMemoryRepository,
)

FULL = frozenset(AccessClass)
PUBLIC_ONLY = frozenset({AccessClass.PUBLIC})

SECRET_X = 137
SECRET_Y = 211
SECRET_DISTANCE = 307
GOAL_POSITION = (137.0, 211.0)


def _dump(values) -> str:
    """Tudo o que um leitor poderia inspecionar: repr e dicionários."""
    try:
        dicts = [item.to_dict() for item in values]
    except AttributeError:
        dicts = [values]
    return repr(values) + repr(dicts)


def _assert_no_secret(text: str) -> None:
    assert "137" not in text
    assert "211" not in text
    assert "307" not in text
    assert "goal_distance" not in text


def _tmp_path() -> Path:
    """Diretório temporário por teste (as classes usam ``unittest.TestCase``,
    que não recebe a fixture ``tmp_path`` do pytest)."""
    return Path(tempfile.mkdtemp())


def _world_with_goal() -> World:
    """Mundo com agente, porta e B — B em (137, 211), fora do caminho."""
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0, 0))
    )
    door = WorldEntity("door-1", "door", Transform2D(position=Vector2(2, 0)))
    goal = WorldEntity("goal", "goal", Transform2D(position=Vector2(*GOAL_POSITION)))
    goal.add_component(CircularZone(0.5, ZoneKind.GOAL))
    world.add_entity(agent)
    world.add_entity(door)
    world.add_entity(goal)
    return world


def _world_with_overlapping_goal() -> World:
    """Agente sobre a zona de B: a física deve detectar a chegada."""
    world = World()
    agent = ModularIndividual.create_circle(
        "agent", transform=Transform2D(position=Vector2(0, 0))
    )
    goal = WorldEntity("goal", "zone", Transform2D(position=Vector2(0, 0)))
    goal.add_component(CircularZone(0.5, ZoneKind.GOAL))
    world.add_entity(agent)
    world.add_entity(goal)
    return world


# ---------------------------------------------------------------------------
# (1) Fronteira corrigida: entidades / get_entity / get_transform.
# ---------------------------------------------------------------------------


class EntityAccessTests(unittest.TestCase):
    def test_default_entities_view_excludes_the_goal_entity(self) -> None:
        world = _world_with_goal()
        ids = [entity.entity_id for entity in world.entities]
        assert ids == ["agent", "door-1"]
        assert "goal" not in ids
        _assert_no_secret(_dump(world.entities))

    def test_entities_for_full_includes_the_goal_entity(self) -> None:
        world = _world_with_goal()
        ids = [entity.entity_id for entity in world.entities_for(FULL)]
        assert ids == ["agent", "door-1", "goal"]
        goal = next(e for e in world.entities_for(FULL) if e.entity_id == "goal")
        assert (goal.transform.position.x, goal.transform.position.y) == GOAL_POSITION

    def test_entities_for_without_mission_secret_excludes_goal(self) -> None:
        world = _world_with_goal()
        for allowed in (
            None,
            PUBLIC_ONLY,
            frozenset({AccessClass.PUBLIC, AccessClass.RESTRICTED}),
            frozenset({AccessClass.DEBUG}),
        ):
            ids = [e.entity_id for e in world.entities_for(allowed)]
            assert "goal" not in ids, allowed

    def test_entities_for_with_mission_secret_only_includes_goal(self) -> None:
        world = _world_with_goal()
        ids = [e.entity_id for e in world.entities_for(frozenset({AccessClass.MISSION_SECRET}))]
        assert "goal" in ids

    def test_entities_for_rejects_invalid_authorization_eagerly(self) -> None:
        world = _world_with_goal()
        for bad in (set(), "public", {1}, {AccessClass.PUBLIC, "x"}):
            with pytest.raises(ValueError):
                world.entities_for(bad)  # type: ignore[arg-type]

    def test_get_entity_refuses_the_goal_observably(self) -> None:
        world = _world_with_goal()
        with pytest.raises(ValueError, match="autorização declarada"):
            world.get_entity("goal")
        # A mensagem de recusa não carrega a posição.
        try:
            world.get_entity("goal")
        except ValueError as exc:
            _assert_no_secret(str(exc))

    def test_get_entity_for_full_returns_the_goal_entity(self) -> None:
        world = _world_with_goal()
        goal = world.get_entity_for("goal", FULL)
        assert (goal.transform.position.x, goal.transform.position.y) == GOAL_POSITION

    def test_get_entity_still_serves_legitimate_entities(self) -> None:
        world = _world_with_goal()
        assert world.get_entity("agent").entity_id == "agent"
        assert world.get_entity("door-1").entity_id == "door-1"
        assert world.get_entity_for("door-1", PUBLIC_ONLY).entity_id == "door-1"

    def test_get_entity_missing_still_raises_key_error(self) -> None:
        world = _world_with_goal()
        with pytest.raises(KeyError):
            world.get_entity("missing")
        with pytest.raises(KeyError):
            world.get_entity_for("missing", FULL)

    def test_get_transform_refuses_the_goal(self) -> None:
        world = _world_with_goal()
        with pytest.raises(ValueError, match="autorização declarada"):
            world.get_transform("goal")
        transform = world.get_transform_for("goal", FULL)
        assert (transform.position.x, transform.position.y) == GOAL_POSITION
        assert world.get_transform("agent").position == Vector2(0, 0)

    def test_set_transform_refuses_the_goal_without_authorization(self) -> None:
        world = _world_with_goal()
        with pytest.raises(ValueError, match="autorização declarada"):
            world.set_transform("goal", Transform2D(position=Vector2(1, 1)))
        world.set_transform_for("goal", Transform2D(position=Vector2(1, 1)), FULL)
        assert world.get_transform_for("goal", FULL).position == Vector2(1, 1)
        # Mover o agente continua livre.
        world.set_transform("agent", Transform2D(position=Vector2(9, 9)))
        assert world.get_entity("agent").transform.position == Vector2(9, 9)

    def test_remove_entity_refuses_the_goal_without_authorization(self) -> None:
        world = _world_with_goal()
        with pytest.raises(ValueError, match="autorização declarada"):
            world.remove_entity("goal")
        assert "goal" in [e.entity_id for e in world.entities_for(FULL)]
        removed = world.remove_entity_for("goal", FULL)
        assert removed.entity_id == "goal"
        assert "goal" not in [e.entity_id for e in world.entities_for(FULL)]

    def test_goal_recognized_by_zone_kind_not_only_by_type(self) -> None:
        world = _world_with_overlapping_goal()
        assert is_goal_entity(world.get_entity_for("goal", FULL)) is True
        with pytest.raises(ValueError, match="autorização declarada"):
            world.get_entity("goal")
        assert "goal" not in [e.entity_id for e in world.entities]

    def test_physics_still_detects_the_goal_zone(self) -> None:
        # A física é avaliador: declara a autorização e continua vendo B —
        # sem ela, nenhuma fase seria vencível.
        world = _world_with_overlapping_goal()
        PhysicsSystem(authorization=AUTH).update(world, 0.1)
        events = world.finish_step()
        names = {event.name for event in events}
        assert "zone.enter" in names
        assert "goal.reached" in names
        full = {e.name: e for e in world.recent_events_for(FULL, authorization=AUTH)}
        assert full["goal.reached"].payload["zone_id"] == "goal"
        # ...mas a visão padrão não entrega o identificador secreto.
        default = {e.name: e for e in world.recent_events}
        assert default["goal.reached"].payload == {"redacted": True}

    def test_sensors_still_cannot_see_the_goal(self) -> None:
        world = _world_with_goal()
        # Mesmo configurado explicitamente para "goal", o sensor não resolve B.
        assert ProximitySensor(("goal",)).read(world, "agent") == (1.0, 0.0)
        assert ProximitySensor(("goal",)).nearest_target(world, "agent") is None
        assert ProximitySensor(("door",)).nearest_target(world, "agent").entity_id == "door-1"
        # Um único raio para frente (+x): B está no caminho e o raio não o vê.
        goal_ahead = World()
        goal_ahead.add_entity(ModularIndividual.create_circle(
            "agent", transform=Transform2D(position=Vector2(0, 0))
        ))
        ahead = WorldEntity("goal", "goal", Transform2D(position=Vector2(3, 0)))
        ahead.add_component(CircularZone(0.5, ZoneKind.GOAL))
        goal_ahead.add_entity(ahead)
        assert RaySensor(ray_count=1, max_distance=6.0).read(goal_ahead, "agent") == (1.0, 0.0)
        # Controle: uma zona de armadilha no mesmo lugar É detectada.
        trap_world = World()
        trap_world.add_entity(ModularIndividual.create_circle(
            "agent", transform=Transform2D(position=Vector2(0, 0))
        ))
        trap = WorldEntity("trap-1", "trap", Transform2D(position=Vector2(3, 0)))
        trap.add_component(CircularZone(0.5, ZoneKind.DANGER))
        trap_world.add_entity(trap)
        distance, category = RaySensor(ray_count=1, max_distance=6.0).read(trap_world, "agent")
        assert distance == pytest.approx(2.5 / 6.0)
        # Fase E: a escala de categorias passa de 6 para 7 (teleporte = 7).
        # Onda 2 (D5.5): a escala passa de 7 para 8 (porta = 8).
        assert category == pytest.approx(5 / 8.0)

    def test_world_still_satisfies_the_world_port(self) -> None:
        assert isinstance(_world_with_goal(), WorldPort)

    def test_world_snapshot_restore_keeps_the_gate(self) -> None:
        world = _world_with_goal()
        # Módulo 29 (C4): o snapshot restaurável vem de snapshot_for.
        snapshot = world.snapshot_for(AUTH)
        restored = World()
        restored.restore(snapshot)
        # A recuperação repõe o mundo inteiro (inclusive B, para o avaliador)...
        assert restored.get_entity_for("goal", FULL).transform.position == Vector2(*GOAL_POSITION)
        # ...mas o portão continua valendo depois dela.
        with pytest.raises(ValueError, match="autorização declarada"):
            restored.get_entity("goal")
        assert "goal" not in [e.entity_id for e in restored.entities]
        assert restored.get_entity("agent").entity_id == "agent"


# ---------------------------------------------------------------------------
# (2) Fronteira corrigida: identificadores de payload por valor.
# ---------------------------------------------------------------------------


class PayloadIdentifierPolicyTests(unittest.TestCase):
    def test_identity_values_classify_by_value(self) -> None:
        cases = [
            ({"entity_id": "goal"}, AccessClass.MISSION_SECRET),
            ({"entity_id": "door-1"}, AccessClass.PUBLIC),
            ({"entity_id": "agent"}, AccessClass.PUBLIC),
            ({"zone_id": "goal"}, AccessClass.MISSION_SECRET),
            ({"zone_id": "danger-1"}, AccessClass.PUBLIC),
            ({"entity_type": "goal"}, AccessClass.MISSION_SECRET),
            ({"entity_type": "door"}, AccessClass.PUBLIC),
            ({"entity_type": "individual"}, AccessClass.PUBLIC),
            ({"zone_kind": "goal"}, AccessClass.MISSION_SECRET),
            ({"zone_kind": "danger"}, AccessClass.PUBLIC),
            ({"target_id": "cell:137:211"}, AccessClass.MISSION_SECRET),
            ({"target_id": "door-1"}, AccessClass.PUBLIC),
            ({"actor_id": "agent-1"}, AccessClass.PUBLIC),
            ({"target_entity_id": "goal"}, AccessClass.MISSION_SECRET),
            ({"agent_id": "agent-1"}, AccessClass.PUBLIC),
            ({"individual_id": "agent-1"}, AccessClass.PUBLIC),
            ({"item_id": "red-key"}, AccessClass.PUBLIC),
            ({"key_id": "red-key"}, AccessClass.PUBLIC),
            ({"entity_id": "137:211"}, AccessClass.MISSION_SECRET),
            ({"entity_id": "spatial-cell:map:1:137:211"}, AccessClass.MISSION_SECRET),
            ({"entity_id": 42}, AccessClass.PUBLIC),
        ]
        for payload, expected in cases:
            assert classify_payload(payload) is expected, payload
        # A mesma decisão por valor vale no envelope (módulo 19).
        assert classify_identifier("goal") is AccessClass.MISSION_SECRET
        assert classify_identifier("door-1") is AccessClass.PUBLIC
        assert classify_identifier("cell:137:211") is AccessClass.MISSION_SECRET

    def test_identity_values_nested_and_combined(self) -> None:
        assert classify_payload({"target": {"entity_id": "goal"}}) is AccessClass.MISSION_SECRET
        assert classify_payload({"events": [{"zone_id": "goal"}]}) is AccessClass.MISSION_SECRET
        assert classify_payload({"entity_id": ["door-1", "goal"]}) is AccessClass.MISSION_SECRET
        assert classify_payload({"entity_id": ["door-1", "door-2"]}) is AccessClass.PUBLIC
        assert classify_payload({"outer": {"zone_id": "goal", "count": 3}}) is AccessClass.MISSION_SECRET
        assert classify_payload(
            {"entity_id": "goal", "cell": {"x": SECRET_X, "y": SECRET_Y}}
        ) is AccessClass.MISSION_SECRET
        # Combinação secreta + pública: o segredo vence, o público sobrevive à parte.
        assert classify_payload({"entity_id": "door-1", "lesson": "ok"}) is AccessClass.PUBLIC

    def test_scope_and_definition_ids_are_not_identity_keys(self) -> None:
        # Fronteira documentada: estes identificam corridas, registros e
        # definições de fase — não entidades do mundo — e não são cobertos
        # pela regra 9. Módulo 21: "discovery_id" ENTROU nas chaves de
        # identidade — a mesma string "spatial-cell:..." não pode ser
        # MISSION_SECRET no envelope e PUBLIC no payload (frente B1); o
        # valor opaco continua PUBLIC, e o bus carrega a referência opaca.
        assert classify_payload({"objective_id": "reach-goal"}) is AccessClass.PUBLIC
        assert classify_payload({"discovery_id": "door-opened:porta-1"}) is AccessClass.PUBLIC
        assert classify_payload({"discovery_id": "spatial-cell:7:200"}) is AccessClass.MISSION_SECRET
        assert classify_payload({"episode_id": "ep-1"}) is AccessClass.PUBLIC
        assert classify_payload({"map_id": "map-1"}) is AccessClass.PUBLIC
        # Um escalar secreto sob chave que não é de identidade continua
        # PUBLIC — mesma limitação documentada do módulo 01.
        assert classify_payload({"note": "goal"}) is AccessClass.PUBLIC

    def test_sanitize_drops_secret_identifiers_keeps_opaque_ones(self) -> None:
        cleaned = sanitize_for_agent({
            "entity_id": "goal", "zone_id": "door-1", "lesson": "door opened",
        })
        assert cleaned == {"zone_id": "door-1", "lesson": "door opened"}
        nested = sanitize_for_agent({
            "outer": {"zone_id": "goal", "count": 3},
            "entity_id": "137:211",
            "target": {"entity_id": "agent"},
        })
        assert nested == {"outer": {"count": 3}, "target": {"entity_id": "agent"}}
        assert sanitize_for_agent({"entity_id": ["door-1", "goal"], "count": 1}) == {"count": 1}

    def test_classify_field_identity_keys(self) -> None:
        assert classify_field("entity_id", "goal") is AccessClass.MISSION_SECRET
        assert classify_field("zone_id", "door-1") is AccessClass.PUBLIC
        assert classify_field("entity_type", "goal") is AccessClass.MISSION_SECRET
        assert classify_field("entity_id", {"x": SECRET_X, "y": SECRET_Y}) is AccessClass.MISSION_SECRET

    def test_entity_created_for_goal_is_secret_content(self) -> None:
        # Produtor real: add_entity emite entity.created RESTRICTED com
        # entity_id/entity_type — para B, o conteúdo agora é MISSION_SECRET.
        world = _world_with_goal()
        world.finish_step()
        created = next(
            e for e in world.recent_events_for(FULL, authorization=AUTH)
            if e.name == "entity.created" and e.payload.get("entity_id") == "goal"
        )
        assert created.payload == {"entity_id": "goal", "entity_type": "goal"}
        assert classify_payload(dict(created.payload)) is AccessClass.MISSION_SECRET
        # ...e a visão padrão redige a metade (só o evento de B some em conteúdo).
        default_created = [e for e in world.recent_events if e.name == "entity.created"]
        assert any(e.payload == {"redacted": True} for e in default_created)
        assert all(e.payload.get("entity_id") != "goal" for e in default_created)
        _assert_no_secret(_dump(world.recent_events))

    def test_public_handler_refused_for_secret_identifier_payload(self) -> None:
        bus = EventBus()
        received = []
        bus.subscribe("custom.event", received.append)  # só PUBLIC por padrão
        bus.publish(
            1, "custom.event",
            {"entity_id": "goal", "status": "ok"},
            access_class=AccessClass.PUBLIC,
        )
        bus.dispatch_pending()
        assert received == []
        assert len(bus.content_refusals) == 1
        refusal = bus.content_refusals[0]
        assert refusal.event_name == "custom.event"
        assert refusal.content_class == "mission_secret"
        _assert_no_secret(repr(bus.content_refusals))

    def test_authorized_handler_receives_identifier_payload_whole(self) -> None:
        bus = EventBus()
        received = []
        bus.subscribe("custom.event", received.append, allowed_access=FULL, authorization=AUTH)
        bus.publish(
            1, "custom.event",
            {"entity_id": "goal", "status": "ok"},
            access_class=AccessClass.PUBLIC,
        )
        bus.dispatch_pending()
        assert len(received) == 1
        assert received[0].payload == {"entity_id": "goal", "status": "ok"}


# ---------------------------------------------------------------------------
# (3) Tipos de eventos desconhecidos: falha observável e segura.
# ---------------------------------------------------------------------------


class UnknownEventTypeTests(unittest.TestCase):
    def test_new_event_type_with_secret_content_is_refused_observably(self) -> None:
        bus = EventBus()
        received = []
        bus.subscribe("telemetry.beacon", received.append)  # PUBLIC por padrão
        bus.publish(
            1, "telemetry.beacon",
            {"goal_distance": SECRET_DISTANCE, "cell": {"x": SECRET_X, "y": SECRET_Y}},
            access_class=AccessClass.PUBLIC,
        )
        dispatched = bus.dispatch_pending()
        assert received == []
        # O evento não some: está no retorno (redigido) e no journal de recusas.
        assert [e.name for e in dispatched] == ["telemetry.beacon"]
        assert dispatched[0].payload == {"redacted": True}
        assert len(bus.content_refusals) == 1
        assert bus.content_refusals[0].event_name == "telemetry.beacon"
        assert bus.content_refusals[0].content_class == "mission_secret"
        _assert_no_secret(_dump(dispatched) + repr(bus.content_refusals))

    def test_new_event_type_with_public_content_still_flows(self) -> None:
        # Tipos novos não são bloqueados em bloco: só o conteúdo secreto é.
        bus = EventBus()
        received = []
        bus.subscribe("telemetry.beacon", received.append)
        bus.publish(1, "telemetry.beacon", {"note": "ok"}, access_class=AccessClass.PUBLIC)
        bus.dispatch_pending()
        assert len(received) == 1
        assert received[0].payload == {"note": "ok"}

    def test_new_event_type_with_secret_identifier_is_refused(self) -> None:
        bus = EventBus()
        received = []
        bus.subscribe("telemetry.beacon", received.append)
        bus.publish(
            1, "telemetry.beacon",
            {"zone_id": "goal", "status": "ok"},
            access_class=AccessClass.PUBLIC,
        )
        bus.dispatch_pending()
        assert received == []
        assert len(bus.content_refusals) == 1

    def test_unknown_event_metadata_key_is_rejected(self) -> None:
        bus = EventBus()
        with pytest.raises(ValueError, match="desconhecidos"):
            bus.publish(1, "telemetry.beacon", {"note": "ok"}, future_field="x")

    def test_unknown_sensor_type_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="desconhecido"):
            build_sensors_from_config([{"type": "sonar"}])

    def test_unknown_event_names_do_not_change_score(self) -> None:
        world = World()
        world.add_entity(ModularIndividual.create_circle(
            "agent", transform=Transform2D(position=Vector2(0, 0))
        ))
        world.emit_event(
            "discovery.new",
            {"individual_id": "agent", "record_id": "r1", "discovery_id": "door-opened"},
            access_class=AccessClass.PUBLIC,
        )
        world.emit_event(
            "telemetry.beacon",
            {"goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        world.emit_event("something.else", {"note": "ok"}, access_class=AccessClass.PUBLIC)
        world.finish_step()
        tracker = ScoreTracker("agent")
        tracker.consume(world.recent_events_for(FULL, authorization=AUTH), world)
        # Só a descoberta conhecida pontua; o tipo desconhecido é ignorado
        # (não pontua, não quebra) — e não autoriza nada por si só.
        assert tracker.score == 2


# ---------------------------------------------------------------------------
# (4) Memória coletiva: nenhum caminho indireto entrega B.
# ---------------------------------------------------------------------------


class CollectiveMemoryIndirectTests(unittest.TestCase):
    def _memory(self, tmp_path):
        return CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)

    def _validate(self, memory, metadata, *, discovery="test-discovery"):
        for individual_id, episode_id, tick in (
            ("agent-a", "episode-a", 20),
            ("agent-b", "episode-b", 21),
        ):
            memory.classify_and_record(
                discovery,
                phase_id="phase", phase_revision=1, context_id="ctx",
                individual_id=individual_id, generation=1,
                episode_id=episode_id, tick=tick,
                metadata=metadata, validated=True,
            )

    def test_discovery_with_secret_identifier_is_sanitized_for_agents(self):
        tmp_path = _tmp_path()
        memory = self._memory(tmp_path)
        self._validate(memory, {
            "state": {"x": 1, "y": 2},
            "action": {"move": [0.0, 1.0]},
            "consequence": {"event": "door.opened", "entity_id": "goal"},
            "lesson": "the key opened this door",
        })
        (record,) = memory.query_for_agent(phase_id="phase", phase_revision=1, context_id="ctx")
        assert record["payload"]["consequence"] == {"event": "door.opened"}
        assert record["payload"]["metadata"]["lesson"] == "the key opened this door"
        # Módulo 26 (correção de flake pré-existente, sem relação com a
        # produção): a asserção cobria o registro inteiro, cujo
        # last_seen_at é um relógio de parede — os dígitos de "137"/"211"/
        # "307" aparecem aleatoriamente no timestamp (e o record_id é um
        # digest hexadecimal, que também pode contê-los). O que não pode
        # conter o segredo é o conteúdo entregue: o payload.
        _assert_no_secret(json.dumps(record["payload"]))

    def test_discovery_with_opaque_identifier_survives(self):
        tmp_path = _tmp_path()
        memory = self._memory(tmp_path)
        self._validate(memory, {
            "state": {"x": 1, "y": 2},
            "action": {"move": [0.0, 1.0]},
            "consequence": {"event": "door.opened", "entity_id": "door-1"},
            "lesson": "the key opened this door",
        })
        (record,) = memory.query_for_agent(phase_id="phase", phase_revision=1, context_id="ctx")
        assert record["payload"]["consequence"]["entity_id"] == "door-1"

    def test_chat_with_secret_identifier_is_sanitized_for_other_agents(self):
        tmp_path = _tmp_path()
        chat = WorldKnowledgeMemory(tmp_path / "chat.sqlite3")
        chat.publish_message(
            map_id="map", sender_id="agent-a", generation=1,
            episode_id="episode-a", tick=12, message_type="experience-note",
            payload={"entity_id": "goal", "lesson": "door opened"},
        )
        (message,) = chat.read_messages(map_id="map", reader_id="agent-b")
        assert "entity_id" not in message["payload"]
        assert message["payload"]["lesson"] == "door opened"
        # Módulo 26 (correção de flake pré-existente): a asserção cobria a
        # mensagem inteira, cujo created_at é um relógio de parede —
        # "307" apareceu em 1796769316.307589 e reprovou o teste sem nenhum
        # segredo no conteúdo. O que não pode conter o segredo é o payload
        # entregue.
        _assert_no_secret(json.dumps(message["payload"]))

    def test_chat_opaque_identifier_survives(self):
        tmp_path = _tmp_path()
        chat = WorldKnowledgeMemory(tmp_path / "chat.sqlite3")
        chat.publish_message(
            map_id="map", sender_id="agent-a", generation=1,
            episode_id="episode-a", tick=12, message_type="experience-note",
            payload={"entity_id": "door-1", "lesson": "door opened"},
        )
        (message,) = chat.read_messages(map_id="map", reader_id="agent-b")
        assert message["payload"]["entity_id"] == "door-1"

    def test_directed_individual_message_is_not_visible_to_others(self):
        tmp_path = _tmp_path()
        chat = WorldKnowledgeMemory(tmp_path / "chat.sqlite3")
        chat.publish_message(
            map_id="map", sender_id="agent-a", generation=1,
            episode_id="episode-a", tick=12, message_type="experience-note",
            payload={"lesson": "for agent-a only"},
            recipient_id="agent-a", access_class=AccessClass.INDIVIDUAL,
        )
        assert chat.read_messages(map_id="map", reader_id="agent-b") == ()
        assert len(chat.read_messages(map_id="map", reader_id="agent-a")) == 1

    def test_read_all_messages_is_sanitized_but_operator_only(self):
        tmp_path = _tmp_path()
        # Módulo 24 — mudança intencional: a leitura coletiva pública
        # agora aplica visibilidade por envelope (a pinagem do módulo 20
        # documentava a ausência dela). Um terceiro não vê a linha
        # INDIVIDUAL dirigida — nem o envelope; o operador vê só o que é
        # transmitido PUBLIC; a própria destinatária continua a ver a sua
        # linha (com o payload sanitizado por conteúdo: "entity_id" some
        # porque denota B, mesmo para ela).
        chat = WorldKnowledgeMemory(tmp_path / "chat.sqlite3")
        chat.publish_message(
            map_id="map", sender_id="agent-a", generation=1,
            episode_id="episode-a", tick=12, message_type="experience-note",
            payload={"entity_id": "goal", "lesson": "archived"},
            recipient_id="agent-a", access_class=AccessClass.INDIVIDUAL,
        )
        assert chat.read_all_messages(map_id="map", reader_id="agent-b") == ()
        assert chat.read_all_messages(map_id="map", reader_id="operator") == ()
        (row,) = chat.read_all_messages(map_id="map", reader_id="agent-a")
        assert "entity_id" not in row["payload"]
        assert row["payload"]["lesson"] == "archived"
        assert row["recipient_id"] == "agent-a"
        # ...mas a linha dirigida está no arquivo (o arquivador precisa dela).
        (archived,) = chat._read_all_messages_unfiltered(map_id="map")
        assert archived["recipient_id"] == "agent-a"
        assert archived["payload"]["lesson"] == "archived"


# ---------------------------------------------------------------------------
# (5) Mapas e herança não transmitem a localização de B.
# ---------------------------------------------------------------------------

PHASE = create_single_goal_400_phase()
CLOSE_PHASE = replace(
    PHASE,
    entities=[
        PHASE.entities[0],
        replace(PHASE.entities[1], transform=Transform2D(position=Vector2(30.0, 200.0))),
    ],
)
GOAL_CELL = world_to_cell(30.0, 200.0)


class _Env:
    def __init__(self, root):
        self.phase = CLOSE_PHASE
        self.population_memory = PopulationMemoryManager(root / "memory")
        self.collective_memory = CollectiveMemory(self.population_memory.heritage_path, allow_unscoped=True)
        self.world_knowledge = WorldKnowledgeMemory(
            self.population_memory.heritage_path,
            chat_database_path=self.population_memory.chat_path,
        )
        self.deposit = CollectiveExperienceDeposit(
            self.population_memory.root / "experience-deposit.sqlite3"
        )
        self.config = SimulationConfig(seed=7, max_steps_per_episode=400)

    def life(self, serial):
        return _make_life(
            phase=self.phase, config=self.config, serial=serial, seed=7,
            collective_memory=self.collective_memory, world_knowledge=self.world_knowledge,
            semantic_memory=None, learning_memory=None, semantic_knowledge=None,
            population_memory=self.population_memory, experience_deposit=self.deposit,
            experiment_id="musa-module-20", penalty_regime="legacy",
        )


class MapInheritanceTests(unittest.TestCase):
    def _legacy(self, key, payload):
        return SimpleNamespace(
            kind="spatial-cell", knowledge_key=key, payload=payload,
            original_source_id="ancestor", evidence=(),
        )

    def test_legacy_goal_cell_in_alternate_formats_is_filtered(self):
        tmp_path = _tmp_path()
        env = _Env(tmp_path)
        life = env.life(0)
        legit = self._legacy(
            "spatial-cell:map:default:100:2000",
            {"map_id": None, "cell": {"x": 100, "y": 2000}},
        )
        variants = [
            # dicionário {x, y} (formato do módulo 04)
            self._legacy(
                f"spatial-cell:map:default:{GOAL_CELL[0]}:{GOAL_CELL[1]}",
                {"map_id": None, "cell": {"x": GOAL_CELL[0], "y": GOAL_CELL[1]}},
            ),
            # block_id "x:y" (módulo 11)
            self._legacy(
                "spatial-cell:map:default:900:900",
                {"map_id": None, "block_id": f"{GOAL_CELL[0]}:{GOAL_CELL[1]}"},
            ),
            # cell como lista
            self._legacy(
                "spatial-cell:map:default:901:901",
                {"map_id": None, "cell": [GOAL_CELL[0], GOAL_CELL[1]]},
            ),
            # só a knowledge_key codifica a célula (payload sem coordenadas)
            self._legacy(
                f"spatial-cell:map:default:{GOAL_CELL[0]}:{GOAL_CELL[1]}",
                {"map_id": None, "note": "visited"},
            ),
        ]
        life.inherited_knowledge = (legit, *variants)
        visible = life.spatial_map_knowledge
        assert life.individual_map.knows((100, 2000))
        assert not life.individual_map.knows(GOAL_CELL)
        for record in visible:
            assert GOAL_CELL not in _extract_cell_coordinates(record.get("payload"))
            assert GOAL_CELL not in _extract_cell_coordinates(record.get("knowledge_key"))
        assert life.query_world_cell_knowledge(cell_x=GOAL_CELL[0], cell_y=GOAL_CELL[1]) is None
        assert life.query_world_cell_knowledge(cell_x=100, cell_y=2000) is not None

    def test_winning_run_still_never_records_the_goal_cell(self):
        tmp_path = _tmp_path()
        env = _Env(tmp_path)
        life = env.life(0)
        steps = 0
        while life.status == "running" and steps < 400:
            life.step((1.0, 0.0))
            steps += 1
        assert life.status == "success", life.status
        assert not life.individual_map.knows(GOAL_CELL)
        assert life.individual_map.knows((100, 2000))


# ---------------------------------------------------------------------------
# (6) Exportação/importação preservam a classificação; isolamento intacto.
# ---------------------------------------------------------------------------


class ExportImportTests(unittest.TestCase):
    def _discovery_document(self, memory):
        return memory.export_json(authorization=AUTH)

    def test_collective_export_import_preserves_classification(self):
        tmp_path = _tmp_path()
        source = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="exp-a")
        for individual_id, episode_id, tick in (
            ("agent-a", "episode-a", 20),
            ("agent-b", "episode-b", 21),
        ):
            source.classify_and_record(
                "door-discovery",
                phase_id="phase", phase_revision=1, context_id="ctx",
                individual_id=individual_id, generation=1,
                episode_id=episode_id, tick=tick,
                metadata={
                    "state": {"x": 1, "y": 2},
                    "action": {"move": [0.0, 1.0]},
                    "consequence": {"event": "door.opened", "entity_id": "goal"},
                    "lesson": "door opened",
                },
                validated=True,
            )
        document = self._discovery_document(source)
        target = CollectiveMemory(tmp_path / "b.sqlite3", experiment_id="exp-a")
        assert target.import_json(document) == 1
        # A classificação sobrevive à viagem: o registro importado continua
        # secreto por conteúdo — não virou público na importação.
        (raw,) = target.search(phase_id="phase", phase_revision=1, authorization=AUTH)
        assert classify_payload(raw["payload"]) is AccessClass.MISSION_SECRET
        # ...e a visão do agente continua sanitizada depois de importar.
        (record,) = target.query_for_agent(phase_id="phase", phase_revision=1, context_id="ctx")
        assert "entity_id" not in record["payload"]["consequence"]
        assert record["payload"]["metadata"]["lesson"] == "door opened"

    def test_collective_import_across_experiments_still_refused(self):
        tmp_path = _tmp_path()
        source = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="exp-a")
        other = CollectiveMemory(tmp_path / "b.sqlite3", experiment_id="exp-b")
        with pytest.raises(ValueError):
            other.import_json(source.export_json(authorization=AUTH))

    def test_episodic_export_import_preserves_classification(self):
        tmp_path = _tmp_path()
        document = json.dumps({
            "kind": "individual_episodic_memory", "schema_version": 2,
            "episodes": [{
                "episode_id": "ep-1", "individual_id": "agent", "generation": 0,
                "phase_id": "phase", "phase_revision": "1", "outcome": "success",
                "score": 3, "final_tick": 10, "metrics": {},
                "experience": {"entity_id": "goal", "lesson": "door opened"},
                "record_json": json.dumps({"note": "legacy-opaque"}),
                "initial_state": {}, "final_state": {}, "recorded_at": 1.0,
                "experiment_id": "exp-a",
            }],
        })
        target = EpisodeMemoryRepository(tmp_path / "b.sqlite3", experiment_id="exp-a")
        assert target.import_json(document) == 1
        (row,) = target.search()
        assert row["experience"] == {"entity_id": "goal", "lesson": "door opened"}
        assert classify_payload(row["experience"]) is AccessClass.MISSION_SECRET
        # A re-exportação preserva o conteúdo e a classificação.
        reexported = json.loads(target.export_json())
        assert classify_payload(reexported["episodes"][0]["experience"]) is AccessClass.MISSION_SECRET
        # Outro experimento não importa.
        other = EpisodeMemoryRepository(tmp_path / "c.sqlite3", experiment_id="exp-b")
        with pytest.raises(ValueError):
            other.import_json(document)


# ---------------------------------------------------------------------------
# (7) Recuperação não transforma dados restritos em públicos.
# ---------------------------------------------------------------------------


class RecoveryTests(unittest.TestCase):
    def test_secret_content_failure_is_excluded_from_snapshot(self) -> None:
        bus = EventBus()
        calls = []

        def failing(event):
            calls.append(event)
            raise RuntimeError("boom")

        bus.subscribe("custom.event", failing, allowed_access=FULL, authorization=AUTH)
        bus.publish(
            1, "custom.event",
            {"entity_id": "goal", "goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        bus.dispatch_pending()
        assert len(bus.failures) == 1
        snapshot = bus.failures_snapshot()
        # Observável sem expor: a falha secreta é contada, não serializada.
        assert snapshot["failures"] == []
        assert snapshot["excluded_secret_failures"] == 1
        _assert_no_secret(json.dumps(snapshot))
        # Módulo 27 (F4): o journal pertence ao bus de origem — o
        # restore é no mesmo bus; o snapshot não traz a falha secreta,
        # então nada é ressuscitado. Sem o handler, o retry descarta a
        # falha original com registro (não a re-entrega).
        bus.restore_failures_snapshot(snapshot)
        assert len(bus.failures) == 1  # só a original; nada restaurado
        bus.unsubscribe("custom.event", failing)
        assert bus.retry_failed() == ()
        assert len(calls) == 1  # nenhum retry ressuscitado

    def test_legacy_snapshot_with_secret_payload_identifier_is_discarded(self) -> None:
        snapshot = {
            "schema_version": 1,
            "failures": [{
                "event": {
                    "sequence": 1, "tick": 5, "name": "custom.event",
                    "payload": {"note": "ok", "zone_id": "goal"},
                    "experiment_id": "exp-legacy", "episode_id": "ep-1",
                    "actor_id": "agent-1", "target_id": "door-1",
                    "decision_id": "ep-1:decision:1", "action_id": "ep-1:action:1",
                    "consequence": None, "access_class": "public",
                    "schema_version": 1, "provenance": ["world"],
                },
                "event_name": "custom.event",
                "handler_name": "failing",
                "error_type": "RuntimeError",
                "error_message": "legado",
                "attempts": 1,
            }],
            "content_refusals": [],
            "excluded_secret_failures": 0,
            "dropped_secret_failures": [],
        }
        bus = EventBus()
        bus.subscribe("custom.event", lambda event: None)
        bus.restore_failures_snapshot(snapshot)
        # O conteúdo é MISSION_SECRET pela regra 9: a restauração descarta
        # — nunca transforma restrito em público nem em retryável.
        assert len(bus.failures) == 0
        _assert_no_secret(repr(bus.failures))

    def test_legacy_snapshot_with_secret_envelope_is_refused_on_retry(self) -> None:
        # Snapshot legado: conteúdo PUBLIC, envelope secreto, handler_name
        # como qualname (módulo 19) — o retry resolve o handler pelo nome.
        def failing(event):  # handler nomeado: o retry resolve pelo nome
            raise RuntimeError("boom")

        snapshot = {
            "schema_version": 1,
            "failures": [{
                "event": {
                    "sequence": 1, "tick": 5, "name": "entity.activated",
                    "payload": {"note": "ok"},
                    "experiment_id": "exp-legacy", "episode_id": "ep-1",
                    "actor_id": "agent-1", "target_id": "cell:137:211",
                    "decision_id": "ep-1:decision:goal",
                    "action_id": "spatial-cell:map:1:137:211",
                    "consequence": None, "access_class": "public",
                    "schema_version": 1,
                    "provenance": ["GoalVectorSensor", "world"],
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
        bus.subscribe("entity.activated", failing)  # só PUBLIC
        bus.restore_failures_snapshot(snapshot)
        assert len(bus.failures) == 1
        assert bus.failures[0].event.target_id is None
        assert bus.failures[0].event.provenance == (REDACTED_IDENTIFIER, "world")
        remaining = bus.retry_failed()
        # O retry com handler PUBLIC recusa (não entrega) e registra a recusa.
        assert remaining == ()
        assert len(bus.content_refusals) == 1
        assert bus.content_refusals[0].content_class == "mission_secret"
        _assert_no_secret(_dump(bus.failures) + repr(bus.content_refusals))


# ---------------------------------------------------------------------------
# (8) Conhecimento público, retry público e falhas parciais.
# ---------------------------------------------------------------------------


class PublicKnowledgeAndRetryTests(unittest.TestCase):
    def test_public_event_retry_still_works_with_opaque_ids(self) -> None:
        bus = EventBus()
        calls = []
        attempts = []

        def flaky(event):
            calls.append(event)
            attempts.append(1)
            if len(attempts) == 1:
                raise RuntimeError("boom")

        bus.subscribe("entity.activated", flaky)
        bus.publish(
            5, "entity.activated",
            {"entity_id": "door-1", "note": "ok"},
            access_class=AccessClass.PUBLIC,
            target_id="door-1", decision_id="episode-1:decision:3",
        )
        bus.dispatch_pending()
        assert len(bus.failures) == 1
        remaining = bus.retry_failed()
        assert len(calls) == 2
        assert calls[1].payload == {"entity_id": "door-1", "note": "ok"}
        assert calls[1].target_id == "door-1"
        assert remaining == ()
        assert len(bus.failures) == 0

    def test_partial_failures_still_diagnosable(self) -> None:
        bus = EventBus()
        received = []

        def failing(event):
            raise RuntimeError("boom")

        def ok(event):
            received.append(event)

        bus.subscribe("custom.event", failing, allowed_access=FULL, authorization=AUTH)
        bus.subscribe("custom.event", ok, allowed_access=FULL, authorization=AUTH)
        bus.publish(
            5, "custom.event",
            {"entity_id": "door-1", "goal_distance": SECRET_DISTANCE},
            access_class=AccessClass.PUBLIC,
        )
        bus.dispatch_pending()
        # O handler bom recebeu o evento inteiro; o que falhou deixou
        # diagnóstico estruturado — sem expor o segredo.
        assert len(received) == 1
        assert received[0].payload == {"entity_id": "door-1", "goal_distance": SECRET_DISTANCE}
        assert len(bus.failures) == 1
        failure = bus.failures[0]
        assert failure.event_name == "custom.event"
        assert failure.error_type == "RuntimeError"
        assert "sequência 1" in failure.error_message
        assert "tick 5" in failure.error_message
        assert "mission_secret" in failure.error_message
        _assert_no_secret(repr(failure) + json.dumps(failure.to_dict()))

    def test_public_knowledge_still_available(self) -> None:
        world = World()
        world.emit_event(
            "door.opened",
            {"entity_id": "door-1", "actor_entity_id": "agent"},
            access_class=AccessClass.RESTRICTED,
        )
        world.finish_step()
        (event,) = [e for e in world.recent_events if e.name == "door.opened"]
        assert event.payload == {"entity_id": "door-1", "actor_entity_id": "agent"}
        assert authorized_event_view(event) is event

    def test_authorized_views_agree_with_delivery(self) -> None:
        # A mesma regra em todos os pontos: visão autorizada FULL é o
        # evento; a padrão redige o conteúdo secreto (módulos 17/18/19/20).
        world = _world_with_goal()
        world.emit_event(
            "custom.secret",
            {"zone_id": "goal"},
            access_class=AccessClass.PUBLIC,
        )
        world.finish_step()
        full = {e.name: e for e in world.recent_events_for(FULL, authorization=AUTH)}
        assert full["custom.secret"].payload == {"zone_id": "goal"}
        default = {e.name: e for e in world.recent_events}
        assert default["custom.secret"].payload == {"redacted": True}
        assert authorized_event_view(full["custom.secret"], FULL, authorization=AUTH) is full["custom.secret"]
