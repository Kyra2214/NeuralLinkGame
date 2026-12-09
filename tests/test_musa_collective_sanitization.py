"""Regressões do módulo 01 — sanitização unificada da memória coletiva.

Cobre a sonda P2/P1b da auditoria comparativa (aliases de B atravessando
``query_for_agent`` e apelidos novos fora de qualquer lista), a concordância
entre os dois sanitizadores (chat e memória coletiva) e a sanitização de
registros antigos sem classificação. ``pending_rewards()`` fica
deliberadamente fora deste módulo (dependência do módulo B): nenhum teste
aqui afirma o comportamento dele.
"""

from __future__ import annotations

import json
import sqlite3
import time

import pytest

from neural_link_game.engine.events import AccessClass
from neural_link_game.memory.access_policy import (
    PUBLIC_SCALAR_KEYS,
    classify_field,
    classify_payload,
    sanitize_for_agent,
)
from neural_link_game.memory.collective_memory import (
    CollectiveMemory,
    _agent_safe_payload,
)
from neural_link_game.memory.world_knowledge import (
    WorldKnowledgeMemory,
    _sanitize_collective_payload,
)


def _all_keys(value):
    """Todas as chaves de um valor, recursivamente, normalizadas como o sanitizador."""
    if isinstance(value, dict):
        keys = set()
        for key, item in value.items():
            keys.add(str(key).strip().casefold().replace("-", "_").replace(" ", "_"))
            keys |= _all_keys(item)
        return keys
    if isinstance(value, (list, tuple)):
        keys = set()
        for item in value:
            keys |= _all_keys(item)
        return keys
    return set()


def _validate_discovery(memory, metadata, *, discovery="test-discovery"):
    """Registra a mesma descoberta por dois indivíduos distintos (validação)."""
    for individual_id, episode_id, tick in (
        ("agent-a", "episode-a", 20),
        ("agent-b", "episode-b", 21),
    ):
        memory.classify_and_record(
            discovery,
            phase_id="phase",
            phase_revision=1,
            context_id="ctx",
            individual_id=individual_id,
            generation=1,
            episode_id=episode_id,
            tick=tick,
            metadata=metadata,
            validated=True,
        )


def _query_payload(memory):
    result = memory.query_for_agent(
        phase_id="phase", phase_revision=1, context_id="ctx"
    )
    assert len(result) == 1
    return result[0]["payload"]


def _chat_payload(memory, payload):
    memory.publish_message(
        map_id="map",
        sender_id="agent-a",
        generation=1,
        episode_id="episode-a",
        tick=12,
        message_type="experience-note",
        payload=payload,
    )
    messages = memory.read_messages(map_id="map", reader_id="agent-b", after_message_id=0)
    assert len(messages) == 1
    return messages[0]["payload"]


# ---------------------------------------------------------------------------
# (1) Aliases conhecidos não atravessam query_for_agent (sonda P2).
# ---------------------------------------------------------------------------

KNOWN_ALIASES = (
    "goal_distance", "bearing", "destination", "goal", "goal_vector",
    "goal_position", "goal_direction", "target_position", "target_location",
    "objective", "objective_location", "distance_to_goal", "waypoint",
    "destino", "objetivo",
)


def test_query_for_agent_strips_known_goal_aliases(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _validate_discovery(memory, {
        "state": {"x": 12, "y": 8, "sensor": [0.1, 0.2]},
        "action": {"move": [0.0, 1.0]},
        "consequence": {
            "event": "door.opened",
            "goal_distance": 5,
            "bearing": 1.2,
            "destination": {"x": 3, "y": 4},
            "goal": 5,
            "target_location": {"x": 3, "y": 4},
            "objective": {"x": 3, "y": 4},
            "destino": {"x": 3, "y": 4},
            "nested": {"waypoint": {"x": 1, "y": 2}, "kept": "yes"},
        },
        "lesson": "the key opened this door",
        "result": "positive",
    })

    payload = _query_payload(memory)

    assert payload["consequence"] == {"event": "door.opened", "nested": {"kept": "yes"}}
    assert payload["metadata"]["lesson"] == "the key opened this door"
    assert payload["metadata"]["result"] == "positive"
    assert "state" not in payload
    assert "action" not in payload
    assert not (_all_keys(payload) & set(KNOWN_ALIASES))


# ---------------------------------------------------------------------------
# (2) Campos desconhecidos com coordenadas/vetores não atravessam.
# ---------------------------------------------------------------------------

def test_query_for_agent_strips_unknown_coordinate_dicts_and_vectors(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _validate_discovery(memory, {
        "state": {"sensor": [0.1]},
        "action": {"move": [0.0, 1.0]},
        "consequence": {
            "event": "safe-passage",
            "mystery_spot": {"x": 3, "y": 4},
            "hint": [3.0, 0.0],
            "weird_vec": [1, 2, 3],
            "latlon": {"latitude": 1.0, "longitude": 2.0},
        },
        "lesson": "verified safe passage",
    })

    payload = _query_payload(memory)

    assert payload["consequence"] == {"event": "safe-passage"}
    assert payload["metadata"]["lesson"] == "verified safe passage"
    assert "mystery_spot" not in payload["consequence"]
    assert "hint" not in payload["consequence"]
    assert "weird_vec" not in payload["consequence"]
    assert "latlon" not in payload["consequence"]


# ---------------------------------------------------------------------------
# (3) Estruturas aninhadas e listas numéricas não atravessam.
# ---------------------------------------------------------------------------

def test_query_for_agent_strips_nested_structures_and_numeric_lists(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _validate_discovery(memory, {
        "state": {"sensor": [0.1]},
        "action": {"move": [0.0, 1.0]},
        "consequence": {
            "event": "door.opened",
            "outer": {"inner": {"goal_distance": 5, "kept": "yes"}},
            "readings": [[1.0, 2.0], [3.0, 4.0]],
            "sightings": [{"x": 1, "y": 2}],
            "tags": ["door", "key"],
            "deep": {"deeper": {"deepest": {"x": 9, "y": 9}}},
        },
    })

    payload = _query_payload(memory)

    assert payload["consequence"]["outer"] == {"inner": {"kept": "yes"}}
    assert payload["consequence"]["tags"] == ["door", "key"]
    assert "readings" not in payload["consequence"]
    assert "sightings" not in payload["consequence"]
    assert payload["consequence"]["deep"] == {"deeper": {}}


# ---------------------------------------------------------------------------
# (4) next_observation/state/action não atravessam via caminho coletivo (F7).
# ---------------------------------------------------------------------------

def test_phase_solution_next_observation_does_not_cross_collective_path(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    # Mesma forma registrada por engine/episode.py ao vencer a fase.
    _validate_discovery(
        memory,
        {
            "state": [0.1, 0.2, 0.3],
            "action": [0, 1],
            "consequence": {
                "phase_state": "won",
                "next_observation": [0.1, 0.2, 0.3],
                "tick": 7,
            },
        },
        discovery="phase-solution:phase:1",
    )

    payload = _query_payload(memory)

    assert "state" not in payload
    assert "action" not in payload
    assert "next_observation" not in payload["consequence"]
    # O rótulo de resultado é conhecimento público e sobrevive; o instante
    # não (módulo 26, E2): o tick da vitória é granularidade temporal do
    # avaliador e alimenta a correlação temporal.
    assert payload["consequence"] == {"phase_state": "won"}


# ---------------------------------------------------------------------------
# (5) Conhecimento público válido sobrevive (escalares e contagens).
# ---------------------------------------------------------------------------

def test_public_knowledge_survives_collective_query(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _validate_discovery(memory, {
        "state": {"sensor": [0.1]},
        "action": {"move": [0.0, 1.0]},
        "consequence": {"event": "door.opened", "count": 4, "moved": 2},
        "lesson": "the key opened this door",
        "result": "positive",
        "count": 3,
        "moved": 2,
        "note": "tried twice before succeeding",
    })

    payload = _query_payload(memory)

    assert payload["consequence"] == {"event": "door.opened", "count": 4, "moved": 2}
    assert payload["metadata"]["lesson"] == "the key opened this door"
    assert payload["metadata"]["result"] == "positive"
    assert payload["metadata"]["count"] == 3
    assert payload["metadata"]["moved"] == 2
    assert payload["metadata"]["note"] == "tried twice before succeeding"


def test_single_number_list_is_not_a_vector(tmp_path):
    # Fronteira documentada: uma lista de um único número não codifica par de
    # coordenadas nem direção e sobrevive como escalar. (Um teste de cache
    # existente publica {"items": [1]} como payload legítimo.)
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _validate_discovery(memory, {
        "state": {"sensor": [0.1]},
        "action": {"move": [0.0, 1.0]},
        "consequence": {"event": "door.opened", "items": [1], "pair": [1.0, 2.0]},
    })

    payload = _query_payload(memory)

    assert payload["consequence"]["items"] == [1]
    assert "pair" not in payload["consequence"]


def test_allowlisted_scalar_keys_are_in_the_public_allowlist():
    for key in ("lesson", "result", "moved", "count"):
        assert key in PUBLIC_SCALAR_KEYS


# ---------------------------------------------------------------------------
# (6) Os dois sanitizadores concordam nos mesmos payloads.
# ---------------------------------------------------------------------------

AGREEMENT_PAYLOADS = (
    {
        "result": "positive",
        "lesson": "door-opened",
        "goal_distance": 5,
        "bearing": 1.2,
        "destination": {"x": 3, "y": 4},
    },
    {
        "result": "positive",
        "mystery_spot": {"x": 3, "y": 4},
        "hint": [3.0, 0.0],
        "count": 2,
        "tags": ["door", "key"],
    },
    {
        "result": "positive",
        "nested": {"deep": {"next_observation": [0.1], "kept": "yes"}},
        "readings": [[1.0, 2.0]],
    },
    {
        "result": "positive",
        "lesson_text": "vá para (3, 4)",
        "event": "door.opened",
    },
    {
        "result": "positive",
        "goal": 5,
        "target_location": {"x": 3, "y": 4},
        "destino": {"x": 3, "y": 4},
        "count": 7,
    },
)


@pytest.mark.parametrize("payload", AGREEMENT_PAYLOADS)
def test_both_sanitizers_agree_on_the_same_payload(payload):
    assert _sanitize_collective_payload(payload) == _agent_safe_payload(payload)
    assert _sanitize_collective_payload(payload) == sanitize_for_agent(payload)


@pytest.mark.parametrize("payload", AGREEMENT_PAYLOADS)
def test_chat_and_collective_paths_agree_end_to_end(tmp_path, payload):
    chat = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    chat_payload = _chat_payload(chat, payload)

    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _validate_discovery(collective, {
        "state": {"sensor": [0.1]},
        "action": {"move": [0.0, 1.0]},
        "consequence": dict(payload),
        "lesson": "context",
    })
    collective_payload = _query_payload(collective)["consequence"]

    assert chat_payload == collective_payload == sanitize_for_agent(payload)


# ---------------------------------------------------------------------------
# (7) Registros antigos sem classificação são sanitizados da mesma forma.
# ---------------------------------------------------------------------------

LEGACY_PAYLOAD = {
    "result": "positive",
    "lesson": "door-opened",
    "goal_distance": 5,
    "bearing": 1.2,
    "destination": {"x": 3, "y": 4},
    "mystery_spot": {"x": 3, "y": 4},
    "hint": [3.0, 0.0],
    "action": {"vector": [0.0, 1.0]},
    "position": {"x": 5, "y": 8},
    "evidence": {"event": "door.opened"},
}


def test_legacy_unclassified_chat_row_is_sanitized_when_read(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    with sqlite3.connect(memory.database_path) as db:
        db.execute(
            """INSERT INTO collective_messages(
                map_id, sender_id, generation, episode_id, tick, message_type,
                payload_json, recipient_id, created_at
            ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                "map", "old-agent", 1, "old-episode", 4, "experience-note",
                json.dumps(LEGACY_PAYLOAD), None, time.time(),
            ),
        )

    messages = memory.read_messages(
        map_id="map", reader_id="new-agent", after_message_id=0
    )

    assert messages[0]["payload"] == {
        "result": "positive",
        "lesson": "door-opened",
        "evidence": {"event": "door.opened"},
    }


def test_legacy_unclassified_collective_row_is_sanitized_when_queried(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    legacy_payload = {
        "state": {"x": 12, "y": 8},
        "action": {"move": [0.0, 1.0]},
        "consequence": dict(LEGACY_PAYLOAD),
        "metadata": {"lesson": "door-opened", "goal_distance": 5},
    }
    with sqlite3.connect(memory.database_path) as db:
        db.execute(
            """INSERT INTO discoveries(
                record_id, discovery_id, context_key, phase_id, phase_revision,
                context_id, status, confidence, payload_json,
                first_seen_at, last_seen_at, observation_count
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                "legacy-record", "legacy-discovery", "legacy-context",
                "phase", "1", "ctx", "validated", 1.0,
                json.dumps(legacy_payload), time.time(), time.time(), 2,
            ),
        )

    payload = _query_payload(memory)

    assert payload["consequence"] == {
        "result": "positive",
        "lesson": "door-opened",
        "evidence": {"event": "door.opened"},
    }
    assert payload["metadata"] == {"lesson": "door-opened"}
    assert "state" not in payload
    assert "action" not in payload


# ---------------------------------------------------------------------------
# Classificação por AccessClass e texto livre.
# ---------------------------------------------------------------------------

def test_classify_field_maps_to_access_class():
    assert classify_field("goal_distance", 5) is AccessClass.MISSION_SECRET
    assert classify_field("destination", {"x": 3, "y": 4}) is AccessClass.MISSION_SECRET
    assert classify_field("mystery_spot", {"x": 3, "y": 4}) is AccessClass.MISSION_SECRET
    assert classify_field("hint", [3.0, 0.0]) is AccessClass.MISSION_SECRET
    assert classify_field("state", [0.1]) is AccessClass.RESTRICTED
    assert classify_field("action", [0, 1]) is AccessClass.RESTRICTED
    assert classify_field("next_observation", [0.1]) is AccessClass.RESTRICTED
    assert classify_field("lesson", "door-opened") is AccessClass.PUBLIC
    assert classify_field("count", 3) is AccessClass.PUBLIC
    assert classify_field("unknown_note", "plain text") is AccessClass.PUBLIC


def test_classify_payload_is_the_most_restrictive_class_present():
    assert classify_payload({"lesson": "x"}) is AccessClass.PUBLIC
    assert classify_payload({"lesson": "x", "goal_distance": 5}) is AccessClass.MISSION_SECRET
    assert classify_payload({"lesson": "x", "state": [0.1]}) is AccessClass.RESTRICTED


def test_explicit_restricted_access_class_drops_the_whole_subtree():
    payload = {
        "result": "positive",
        "secret": {"lesson": "x", "access_class": "mission_secret"},
        "open": {"lesson": "y", "access_class": "public"},
    }
    assert sanitize_for_agent(payload) == {
        "result": "positive",
        "open": {"lesson": "y"},
    }


def test_free_text_with_coordinates_is_redacted(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    payload = _chat_payload(memory, {
        "result": "positive",
        "lesson_text": "vá para (3, 4) depois da porta",
        "note": "destino 3, 4 e também x=3, y=4",
        "hint_text": "caminho [3.0, 0.0] marcado",
    })

    assert payload["lesson_text"] == "vá para [coordenadas removidas] depois da porta"
    assert payload["note"] == "destino [coordenadas removidas] e também [coordenadas removidas]"
    assert payload["hint_text"] == "caminho [coordenadas removidas] marcado"


def test_free_text_redaction_limits_are_documented(tmp_path):
    # Limitação conhecida: coordenadas sem delimitadores nem rótulo, ou por
    # extenso, NÃO são redigidas. O teste fixa o limite, não o aprova como ideal.
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    payload = _chat_payload(memory, {
        "result": "positive",
        "lesson_text": "vá para 3 4 sem delimitadores",
    })

    assert payload["lesson_text"] == "vá para 3 4 sem delimitadores"


def test_alias_only_publication_still_fails_closed(tmp_path):
    # Aresta F20 preservada: publicar só aliases continua sendo rejeitado em
    # vez de entregar mensagem vazia.
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    with pytest.raises(ValueError, match="ficou vazia"):
        memory.publish_message(
            map_id="map",
            sender_id="agent-a",
            generation=1,
            episode_id="episode-a",
            tick=1,
            message_type="experience-note",
            payload={"goal_distance": 5, "hint": [3.0, 0.0]},
        )
