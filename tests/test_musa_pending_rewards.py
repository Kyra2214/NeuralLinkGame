"""Módulo 02 (B) — regressões de ``pending_rewards()``.

A recompensa é contabilidade do avaliador: os consumidores de produção
(``Coordinator.apply_pending_discovery_rewards`` e
``_apply_pending_discovery_rewards``) só usam record_id / individual_id /
episode_id / tick / amount — o discovery_id NÃO viaja no claim (módulo 26,
E2): era a identidade legível que ligava o +100 à descoberta de fase. O
payload de evidência completo
fica no banco (acervo de auditoria); o que ``pending_rewards()`` entrega é
a visão sanitizada do módulo 01 — sem state/action, sem célula/coordenadas,
sem goal_distance/bearing e sem next_observation. A recompensa de vitória
não pode transformar informação secreta do avaliador em conhecimento
transmissível ou herdável (achado F6 da auditoria comparativa).

Fase B (2026-12-09): a phase-solution vale +100 na tabela oficial de
pontuação (``domain/scoring_table.py``) — antes, +2 fixo para toda
descoberta validada.
"""
from __future__ import annotations

import json

from neural_link_game.examples.run_a_to_b_population import (
    _apply_pending_discovery_rewards,
)
from neural_link_game.memory.collective_memory import CollectiveMemory


def _report(memory, individual_id, episode_id, tick, *, metadata):
    return memory.classify_and_record(
        "phase-solution:ph:1",
        phase_id="phase-a",
        phase_revision=1,
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=tick,
        context_id="sector-a",
        metadata=metadata,
        validated=True,
    )


def _victory_metadata():
    """Payload da sonda P2b da auditoria comparativa: a vitória com todos os
    campos privilegiados que atravessavam pending_rewards() na main."""
    return {
        "state": [0.0, 0.0],
        "action": [1.0, 0.0],
        "consequence": {
            "phase_state": "won",
            "cell": {"x": 7, "y": 200},
            "goal_distance": 5,
            "next_observation": [0.1, 0.2, 0.3],
        },
        "lesson": "door-opened",
        "result": "positive",
    }


def _validated_memory(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    assert _report(memory, "agent-a", "life-a", 10, metadata=_victory_metadata())
    # O segundo registro é a confirmação independente: classify_and_record
    # retorna False para ele por desenho (só o primeiro retorna True), mas
    # a confirmação é registrada e promove a descoberta a validada.
    _report(memory, "agent-b", "life-b", 12, metadata=_victory_metadata())
    assert memory.is_validated(
        "phase-solution:ph:1", phase_id="phase-a", phase_revision=1,
        context_id="sector-a",
    )
    return memory


def test_pending_rewards_never_exposes_privileged_fields(tmp_path):
    memory = _validated_memory(tmp_path)
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    reward = rewards[0]
    # Contabilidade do avaliador intacta.
    assert reward["individual_id"] == "agent-a"
    assert reward["episode_id"] == "life-a"
    assert reward["amount"] == 100  # phase-solution na tabela oficial (Fase B)
    # Módulo 26 (E2): o claim não carrega o discovery_id legível.
    assert "discovery_id" not in reward
    # Nada privilegiado atravessa (checagem por chave, não por substring).
    forbidden = {"state", "action", "cell", "goal_distance", "goal", "bearing",
                 "destination", "next_observation", "x", "y"}
    assert not (_all_keys(reward["payload"]) & forbidden)
    # E nenhum valor numérico de coordenada sobrevive na consequência.
    assert reward["payload"].get("consequence", {}) == {"phase_state": "won"}
    assert reward["payload"].get("consequence", {}).get("phase_state") in (None, "won")


def test_pending_rewards_keeps_public_knowledge(tmp_path):
    memory = _validated_memory(tmp_path)
    payload = memory.pending_rewards()[0]["payload"]
    # O payload armazenado embrulha a evidência em {"consequence", "metadata"}.
    assert payload.get("metadata", {}).get("lesson") == "door-opened"
    assert payload.get("metadata", {}).get("result") == "positive"


def test_pending_rewards_sanitizes_unknown_coordinate_fields(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    metadata = {
        "state": {"sensor": [0.1]},
        "action": {"move": [1.0]},
        "consequence": {"event": "safe-passage"},
        "target_location": {"x": 3, "y": 4},
        "hint": [3.0, 0.0],
        "destino": {"x": 9, "y": 9},
    }
    assert _report(memory, "agent-a", "life-a", 10, metadata=metadata)
    _report(memory, "agent-b", "life-b", 12, metadata=metadata)
    dumped = json.dumps(memory.pending_rewards()[0]["payload"])
    assert "target_location" not in dumped
    assert "hint" not in dumped
    assert "destino" not in dumped
    assert "[3.0, 0.0]" not in dumped


def _all_keys(value):
    """Todas as chaves de um payload aninhado (checagem por chave, não por
    substring: 'state' não pode casar com 'phase_state')."""
    if isinstance(value, dict):
        keys = set(value)
        for item in value.values():
            keys |= _all_keys(item)
        return keys
    if isinstance(value, list):
        keys = set()
        for item in value:
            keys |= _all_keys(item)
        return keys
    return set()


def test_pending_rewards_and_query_for_agent_agree(tmp_path):
    """A mesma política sanitiza os dois caminhos de entrega (módulo 01)."""
    memory = _validated_memory(tmp_path)
    reward_payload = memory.pending_rewards()[0]["payload"]
    visible = memory.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )
    assert len(visible) == 1
    agent_payload = visible[0]["payload"]
    forbidden = {"state", "action", "cell", "goal_distance", "next_observation",
                 "goal", "bearing", "destination"}
    assert not (_all_keys(reward_payload) & forbidden)
    assert not (_all_keys(agent_payload) & forbidden)


def test_reward_log_writer_persists_no_cell(tmp_path):
    """O log append-only de recompensas tardias não pode persistir a célula
    da descoberta: o log sobrevive ao episódio e realimentaria gerações."""
    memory = _validated_memory(tmp_path)
    log = tmp_path / "rewards.jsonl"
    record_id = memory.pending_rewards()[0]["record_id"]
    finished = {"episode_id": "life-a", "score": 40}
    applied = _apply_pending_discovery_rewards(memory, [], [finished], log)
    assert applied == (record_id,)
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 1
    # O log carrega só contabilidade: nenhuma chave espacial ou privilegiada.
    assert set(lines[0]) == {
        "event", "record_id", "individual_id", "episode_id", "tick",
        "delta",
    }
    assert lines[0]["delta"] == 100  # phase-solution na tabela oficial (Fase B)
    # Módulo 26 (E2): o log não preserva a ligação com a descoberta.
    assert "discovery_id" not in lines[0]
    assert memory.pending_rewards() == ()


def test_victory_reward_cannot_be_inherited_as_knowledge(tmp_path):
    """A recompensa de vitória é um escalar do avaliador; o payload
    sanitizado que a acompanha não contém nada que um herdeiro possa usar
    para reconstruir onde B estava."""
    memory = _validated_memory(tmp_path)
    reward = memory.pending_rewards()[0]
    assert reward["amount"] == 100  # o escalar do avaliador sobrevive (Fase B: +100)
    # Nenhuma chave do payload entregue aponta para B.
    forbidden = {"cell", "goal", "bearing", "destination", "next_observation",
                 "x", "y", "state", "action"}
    assert not (_all_keys(reward["payload"]) & forbidden)
