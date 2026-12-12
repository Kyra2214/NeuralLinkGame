"""Módulo 08 (H) — comunicação cooperativa sem canal opaco para B.

O achado comparativo: o contrato cooperativo verificava versão/largura/
texto livre; nada impedia codificar B nos floats. Fechado em três pontos:

1. O contrato é obrigatório — mensagem sem contrato é recusada no bus, e
   snapshots antigos com mensagem sem contrato não carregam mais.
2. O contrato declara uma dimensão por float, e a igualdade no
   ``encode_observation`` é exata (inclui as dimensões). Rótulos que
   denotam segredo da missão (goal/direction/distance/...) são recusados
   na declaração — um canal não pode declarar que carrega B.
3. As features de oferta de mapa nunca alimentam o cérebro com direção ou
   distância de célula secreta, mesmo com a oferta apenas pendente
   (o módulo 04 tinha guardado só a aceitação explícita).

Limite honesto: o protocolo é aprendido — o cérebro decide o que emitir —
por isso o rótulo padrão é "sinal cooperativo aprendido". Nenhuma checagem
estática impede um cérebro de *aprender* a codificar algo nos floats; o
que o sistema garante é que o canal é declarado, vinculado e auditável, e
que B nunca entra nele por dado privilegiado (módulos 00–07) nem por
declaração. Comunicação legítima é preservada.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.spatial_grid import minicell_to_grid_cell, world_to_cell
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.memory.access_policy import label_denotes_secret
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

PHASE = create_single_goal_400_phase()
CLOSE_PHASE = replace(
    PHASE,
    entities=[
        PHASE.entities[0],
        replace(PHASE.entities[1], transform=Transform2D(position=Vector2(30.0, 200.0))),
    ],
)
GOAL_CELL = world_to_cell(30.0, 200.0)  # (300, 2000) — minicélula de B
GOAL_SEMANTIC = minicell_to_grid_cell(GOAL_CELL)  # (30, 200) — a célula da oferta
LEGIT_CELL = (100, 2000)  # minicélula atravessada no caminho até B
LEGIT_SEMANTIC = minicell_to_grid_cell(LEGIT_CELL)  # (10, 200)


def _codec(bus, **overrides):
    values = {
        "bus": bus, "member_ids": ("scout", "carrier"), "member_id": "scout",
        "local_input_size": 2, "action_size": 2, "message_payload_size": 2,
        "max_messages": 1,
    }
    values.update(overrides)
    return CooperativeDecisionCodec(**values)


def _contract(width, dimensions=None, semantics="saída cooperativa numérica ordenada por dimensão"):
    return {
        "id": "test.cooperative_payload", "version": 1, "width": width,
        "semantics": semantics,
        "dimensions": dimensions if dimensions is not None else [f"test_signal_{i}" for i in range(width)],
    }


def test_publish_without_contract_is_refused():
    bus = TeamCommunicationBus()
    with pytest.raises(ValueError, match="payload_contract é obrigatório"):
        bus.publish(sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4))


def test_contract_with_secret_dimension_label_is_refused():
    bus = TeamCommunicationBus()
    for bad in ("goal_direction", "goalDirection", "target_x", "distance_to_goal", "teammate_direction"):
        with pytest.raises(ValueError, match="denota segredo"):
            bus.publish(
                sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4),
                payload_contract=_contract(2, dimensions=[bad, "test_signal_1"]),
            )
    # A semântica livre também não pode declarar segredo.
    with pytest.raises(ValueError, match="denota segredo"):
        bus.publish(
            sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4),
            payload_contract=_contract(2, semantics="goal direction vector"),
        )


def test_contract_with_wrong_dimensions_is_refused():
    bus = TeamCommunicationBus()
    # Sem dimensões.
    contract = _contract(2)
    del contract["dimensions"]
    with pytest.raises(ValueError, match="dimensão"):
        bus.publish(sender_id="a", tick=0, payload=(0.1, 0.2), payload_contract=contract)
    # Contagem divergente da largura.
    with pytest.raises(ValueError, match="dimensão"):
        bus.publish(
            sender_id="a", tick=0, payload=(0.1, 0.2),
            payload_contract=_contract(2, dimensions=["only_one"]),
        )
    # Rótulo vazio.
    with pytest.raises(ValueError, match="dimensão"):
        bus.publish(
            sender_id="a", tick=0, payload=(0.1, 0.2),
            payload_contract=_contract(2, dimensions=["", "test_signal_1"]),
        )


def test_label_denotes_secret_tokens():
    assert label_denotes_secret("goal_direction")
    assert label_denotes_secret("goalDirection")
    assert label_denotes_secret("target_x")
    assert label_denotes_secret("direction")
    assert not label_denotes_secret("cooperative_signal_0")
    assert not label_denotes_secret("explore")
    assert not label_denotes_secret("teammate_status")


def test_codec_declares_dimensions_and_binds_them_at_encode():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    assert codec.payload_dimensions == ("cooperative_signal_0", "cooperative_signal_1")
    assert codec.payload_contract["dimensions"] == ["cooperative_signal_0", "cooperative_signal_1"]

    codec.publish_outputs((0.1, 0.2, 0.3, 0.4), tick=2)
    message = bus.read(recipient_id="carrier", tick=2)[0]
    assert message.payload_contract == codec.payload_contract

    # Mesma largura, rótulos diferentes: outro protocolo — recusado.
    other = TeamCommunicationBus()
    other.publish(
        sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4),
        payload_contract=_contract(2, dimensions=["other_signal_0", "other_signal_1"]),
    )
    with pytest.raises(ValueError, match="Contrato semântico"):
        _codec(other).encode_observation((0.0, 0.0), tick=2)


def test_codec_refuses_secret_or_mismatched_declared_dimensions():
    bus = TeamCommunicationBus()
    with pytest.raises(ValueError, match="segredo"):
        _codec(bus, payload_dimensions=("goal_direction", "test_signal_1"))
    with pytest.raises(ValueError, match="dimensão"):
        _codec(bus, payload_dimensions=("only_one",))
    # Dimensões legítimas declaradas são aceitas e entram no contrato.
    codec = _codec(bus, payload_dimensions=("teammate_status", "teammate_presence"))
    assert codec.payload_contract["dimensions"] == ["teammate_status", "teammate_presence"]


def test_legitimate_cooperative_exchange_still_works():
    bus = TeamCommunicationBus()
    scout = _codec(bus, member_id="scout")
    carrier = _codec(bus, member_id="carrier")
    scout.publish_outputs((0.1, 0.2, 0.7, -0.3), tick=5)
    values = carrier.encode_observation((1.0, 2.0), tick=5)
    assert values[:2] == (1.0, 2.0)
    assert values[2:] == (0.0, 0.7, -0.3)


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
            experiment_id="musa-module-08", penalty_regime="legacy",
        )


def _offer(message_id: int, x: int, y: int, tick: int = 0) -> dict:
    return {
        "message_id": message_id, "sender_id": "outro", "generation": 0, "episode_id": "e",
        "tick": tick, "message_type": "area-discovery", "payload": {"area": {"x": x, "y": y}},
    }


def test_secret_cell_offer_never_becomes_neural_input(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    # A oferta carrega a célula SEMÂNTICA de B (H-G8): é ela que a
    # guarda compara — a minicélula (300, 2000) nunca casava.
    life._pending_collective_map_messages[1] = _offer(1, GOAL_SEMANTIC[0], GOAL_SEMANTIC[1])
    # Só a oferta secreta pendente: nenhuma direção nem distância para B.
    assert life._spatial_chat_decision_features() == (0.0, 0.0, 0.0)
    distance, *_rest = life._spatial_offer_context_features()
    assert distance == 0.0


def test_legitimate_offer_still_reaches_neural_features(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    # A oferta secreta está pendente junto, mas as features usam a legítima.
    life._pending_collective_map_messages[1] = _offer(1, GOAL_SEMANTIC[0], GOAL_SEMANTIC[1])
    life._pending_collective_map_messages[2] = _offer(2, LEGIT_SEMANTIC[0], LEGIT_SEMANTIC[1])
    present, dx, _dy = life._spatial_chat_decision_features()
    assert present == 1.0
    assert dx != 0.0  # direção para a célula legítima, não para B
    distance, *_rest = life._spatial_offer_context_features()
    assert distance > 0.0
