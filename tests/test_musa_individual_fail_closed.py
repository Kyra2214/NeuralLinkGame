"""Regressões do módulo 09 — INDIVIDUAL e classes desconhecidas com falha segura.

Cobre os dois vazamentos do sanitizador unificado (módulo 01) apontados na
auditoria comparativa:

1. Conteúdo marcado ``INDIVIDUAL`` atravessava ``sanitize_for_agent``: o
   marcador era removido e o conteúdo entregue a outro agente. Agora o
   sanitizador recebe o contexto de entrega (``recipient_id``/``owner_id``)
   e só entrega conteúdo ``INDIVIDUAL`` ao próprio indivíduo; sem contexto
   (o padrão), bloqueia.
2. Marcador de classe inválido/desconhecido (erro de digitação ou classe
   futura) era tratado como "sem marcador" e caía no padrão ``PUBLIC``.
   Agora o dicionário que o carrega é descartado inteiro (falha fechada) e
   ``classify_field``/``classify_payload`` devolvem ``MISSION_SECRET``.

A mesma regra de entrega (``is_deliverable``) é usada pelo sanitizador e
pelos caminhos de leitura do chat: a checagem de destinatário já existente
em ``WorldKnowledgeMemory`` foi preservada e passou a incluir a classe do
envelope — uma linha legada com classe de envelope ``INDIVIDUAL`` sem
destinatário, ou com classe desconhecida, fica invisível a todos.
"""

from __future__ import annotations

import json
import sqlite3
import time

import pytest

from neural_link_game.engine.events import AccessClass
from neural_link_game.memory.access_policy import (
    classify_field,
    classify_payload,
    is_deliverable,
    sanitize_for_agent,
)
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _insert_chat_row(
    memory: WorldKnowledgeMemory,
    *,
    payload: dict,
    recipient_id: str | None = None,
    access_class: str = "public",
) -> int:
    """Insere uma linha legada direto no SQLite do chat (sem passar pela validação)."""
    with sqlite3.connect(memory.database_path) as db:
        cursor = db.execute(
            """INSERT INTO collective_messages(
                map_id, sender_id, generation, episode_id, tick, message_type,
                payload_json, recipient_id, created_at, access_class
            ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                "map", "old-agent", 1, "old-episode", 4, "experience-note",
                json.dumps(payload), recipient_id, time.time(), access_class,
            ),
        )
        return int(cursor.lastrowid)


def _insert_discovery(memory: CollectiveMemory, payload: dict) -> None:
    """Insere uma descoberta validada legada direto no SQLite coletivo."""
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
                json.dumps(payload), time.time(), time.time(), 2,
            ),
        )


# ---------------------------------------------------------------------------
# A decisão única de entrega (is_deliverable).
# ---------------------------------------------------------------------------

def test_is_deliverable_decision_table():
    # PUBLIC: entregável a qualquer um, com ou sem contexto.
    assert is_deliverable(AccessClass.PUBLIC) is True
    assert is_deliverable(AccessClass.PUBLIC, owner_id="a", recipient_id="b") is True
    # INDIVIDUAL: só ao próprio indivíduo, com prova de propriedade.
    assert is_deliverable(AccessClass.INDIVIDUAL, owner_id="a", recipient_id="a") is True
    assert is_deliverable(AccessClass.INDIVIDUAL, owner_id="a", recipient_id="b") is False
    assert is_deliverable(AccessClass.INDIVIDUAL, owner_id="a") is False
    assert is_deliverable(AccessClass.INDIVIDUAL, recipient_id="a") is False
    assert is_deliverable(AccessClass.INDIVIDUAL) is False
    # Demais classes restritas: nunca entregáveis a um agente, nem ao dono.
    for cls in (AccessClass.RESTRICTED, AccessClass.MISSION_SECRET, AccessClass.DEBUG):
        assert is_deliverable(cls) is False
        assert is_deliverable(cls, owner_id="a", recipient_id="a") is False


# ---------------------------------------------------------------------------
# INDIVIDUAL no sanitizador.
# ---------------------------------------------------------------------------

def test_individual_payload_blocked_without_context():
    # Sem contexto de entrega, o padrão seguro é bloquear.
    assert sanitize_for_agent({"access_class": "individual", "lesson": "x"}) == {}


def test_individual_payload_blocked_for_another_agent():
    payload = {"access_class": "individual", "lesson": "x"}
    assert sanitize_for_agent(payload, recipient_id="b", owner_id="a") == {}
    assert sanitize_for_agent(payload, recipient_id="a", owner_id="b") == {}


def test_individual_payload_passes_for_the_owner():
    payload = {"access_class": "individual", "lesson": "x"}
    assert sanitize_for_agent(payload, recipient_id="a", owner_id="a") == {"lesson": "x"}


def test_nested_individual_content_kept_only_for_the_owner():
    payload = {
        "result": "positive",
        "private": {"access_class": "individual", "lesson": "mine"},
    }
    # Sem contexto e para outro agente: só o conteúdo público sobrevive.
    assert sanitize_for_agent(payload) == {"result": "positive"}
    assert sanitize_for_agent(
        payload, recipient_id="b", owner_id="a"
    ) == {"result": "positive"}
    # Para o dono: o conteúdo individual passa, sem o marcador.
    assert sanitize_for_agent(
        payload, recipient_id="a", owner_id="a"
    ) == {"result": "positive", "private": {"lesson": "mine"}}


# ---------------------------------------------------------------------------
# Marcador inválido/desconhecido: falha fechada.
# ---------------------------------------------------------------------------

def test_typo_marker_is_blocked_and_classified_mission_secret():
    payload = {"lesson": "x", "access_class": "misson_secret"}
    assert sanitize_for_agent(payload) == {}
    assert classify_field("secret", payload) is AccessClass.MISSION_SECRET
    assert classify_payload(payload) is AccessClass.MISSION_SECRET


def test_unknown_future_class_is_blocked_and_classified_mission_secret():
    payload = {"lesson": "x", "access_class": "top_secret_2077"}
    assert sanitize_for_agent(payload) == {}
    assert sanitize_for_agent(payload, recipient_id="a", owner_id="a") == {}
    assert classify_field("secret", payload) is AccessClass.MISSION_SECRET
    assert classify_payload(payload) is AccessClass.MISSION_SECRET


def test_non_string_and_misspelled_key_markers_are_blocked():
    for raw in (7, ["individual"], {"nested": "individual"}):
        payload = {"lesson": "x", "access_class": raw}
        assert sanitize_for_agent(payload) == {}
        assert classify_payload(payload) is AccessClass.MISSION_SECRET
    # A chave do marcador é comparada normalizada: "Access_Class" vale.
    payload = {"lesson": "x", "Access_Class": "mission_secret"}
    assert sanitize_for_agent(payload) == {}
    assert classify_payload(payload) is AccessClass.MISSION_SECRET


def test_invalid_marker_never_classifies_as_public():
    for raw in ("misson_secret", "top_secret_2077", "", "  ", 7, "INDIVIDUAL "):
        # "INDIVIDUAL " com espaço é válido após strip — os demais, não.
        payload = {"lesson": "x", "access_class": raw}
        result = classify_payload(payload)
        if raw == "INDIVIDUAL ":
            assert result is AccessClass.INDIVIDUAL
        else:
            assert result is AccessClass.MISSION_SECRET
            assert classify_field("field", payload) is AccessClass.MISSION_SECRET


# ---------------------------------------------------------------------------
# Conhecimento público legítimo continua passando.
# ---------------------------------------------------------------------------

def test_public_content_still_passes():
    payload = {"lesson": "door-opened", "count": 3, "result": "positive"}
    assert sanitize_for_agent(payload) == payload
    assert sanitize_for_agent(payload, recipient_id="a", owner_id="a") == payload
    assert sanitize_for_agent({"access_class": "public", "lesson": "x"}) == {"lesson": "x"}
    assert classify_payload(payload) is AccessClass.PUBLIC


# ---------------------------------------------------------------------------
# Chat ponta a ponta: envelope + marcador de payload.
# ---------------------------------------------------------------------------

def test_individual_message_with_marked_payload_reaches_only_its_owner(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    message_id = memory.publish_message(
        map_id="map", sender_id="a", generation=0, episode_id="e1", tick=1,
        message_type="private-result",
        payload={
            "result": "ok",
            "private": {"access_class": "individual", "lesson": "mine"},
        },
        recipient_id="b", access_class=AccessClass.INDIVIDUAL,
    )
    # A dona lê o conteúdo individual (sem o marcador) nos dois caminhos
    # de leitura — fora e dentro de rodada (cache).
    messages = memory.read_messages(map_id="map", reader_id="b")
    assert [m["message_id"] for m in messages] == [message_id]
    assert messages[0]["payload"] == {
        "result": "ok", "private": {"lesson": "mine"},
    }
    assert messages[0]["access_class"] == "individual"
    with memory.round():
        cached = memory.read_messages(map_id="map", reader_id="b")
        assert [m["message_id"] for m in cached] == [message_id]
        assert cached[0]["payload"] == {
            "result": "ok", "private": {"lesson": "mine"},
        }
    # Outro agente não vê nada, nem pelo caminho de recentes.
    assert memory.read_messages(map_id="map", reader_id="c") == ()
    assert memory.read_recent_messages(map_id="map", reader_id="c") == ()
    assert [m["message_id"] for m in
            memory.read_recent_messages(map_id="map", reader_id="b")] == [message_id]


def test_broadcast_with_only_individual_content_fails_closed_at_publish(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    # Transmissão de conteúdo só individual: fica vazia após sanitizar.
    with pytest.raises(ValueError, match="ficou vazia"):
        memory.publish_message(
            map_id="map", sender_id="a", generation=0, episode_id="e1", tick=1,
            message_type="experience-note",
            payload={"access_class": "individual", "lesson": "x"},
        )
    # Transmissão mista: publica, mas o conteúdo individual não atravessa.
    memory.publish_message(
        map_id="map", sender_id="a", generation=0, episode_id="e1", tick=2,
        message_type="experience-note",
        payload={
            "result": "ok",
            "private": {"access_class": "individual", "lesson": "x"},
        },
    )
    messages = memory.read_messages(map_id="map", reader_id="anyone")
    assert messages[0]["payload"] == {"result": "ok"}


def test_legacy_individual_broadcast_row_is_hidden_from_everyone(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _insert_chat_row(
        memory, payload={"lesson": "x"},
        recipient_id=None, access_class="individual",
    )
    # Antes deste módulo a linha era visível a todos e o conteúdo entregue.
    assert memory.read_messages(map_id="map", reader_id="a") == ()
    assert memory.read_messages(map_id="map", reader_id="b") == ()
    with memory.round():
        assert memory.read_messages(map_id="map", reader_id="a") == ()


def test_legacy_individual_addressed_row_reaches_only_its_owner(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _insert_chat_row(
        memory,
        payload={"lesson": "x", "private": {"access_class": "individual", "note": "mine"}},
        recipient_id="b", access_class="individual",
    )
    messages = memory.read_messages(map_id="map", reader_id="b")
    assert len(messages) == 1
    assert messages[0]["payload"] == {"lesson": "x", "private": {"note": "mine"}}
    assert memory.read_messages(map_id="map", reader_id="c") == ()
    assert memory.read_recent_messages(map_id="map", reader_id="c") == ()


def test_legacy_row_with_unknown_envelope_class_is_hidden(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _insert_chat_row(
        memory, payload={"lesson": "x"},
        recipient_id=None, access_class="top_secret_2077",
    )
    _insert_chat_row(
        memory, payload={"lesson": "y"},
        recipient_id="b", access_class="top_secret_2077",
    )
    # Classe de envelope desconhecida: falha fechada, nem para o destinatário.
    assert memory.read_messages(map_id="map", reader_id="a") == ()
    assert memory.read_messages(map_id="map", reader_id="b") == ()


# ---------------------------------------------------------------------------
# Memória coletiva sem contexto de destinatário: padrão seguro.
# ---------------------------------------------------------------------------

def test_collective_query_blocks_individual_marked_payload(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _insert_discovery(
        memory,
        {"access_class": "individual", "lesson": "x", "result": "ok"},
    )
    result = memory.query_for_agent(phase_id="phase", phase_revision=1, context_id="ctx")
    assert len(result) == 1
    assert result[0]["payload"] == {}


def test_collective_query_keeps_public_part_of_mixed_payload(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _insert_discovery(
        memory,
        {
            "result": "ok",
            "private": {"access_class": "individual", "lesson": "x"},
        },
    )
    result = memory.query_for_agent(phase_id="phase", phase_revision=1, context_id="ctx")
    assert result[0]["payload"] == {"result": "ok"}
