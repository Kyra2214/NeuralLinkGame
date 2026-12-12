"""Regressão B2 — guarda dimensional do codec cooperativo no PopulationRunner.

Causa raiz (auditoria docs/experiments/chat-vivos-fase1/
AUDITORIA-GRUPOS-B-C-2026-12-11.md §2): a guarda comparava
``brain.input_size`` (47, entrada completa: 32 sensores + 12 rota + 3
cooperativo) com ``codec.input_size`` (35, largura intermédia do codec),
sem somar ``episode.extra_input_size`` (12, rota sempre ligada desde
``31a5e21e``). A correção compara o cérebro com a entrada completa
(``codec.input_size + extra_input_size``) e a saída completa
(``codec.output_size + extra_output_size``), no construtor e em
``add_member``.

Estes testes fixam o contrato: população real da fábrica é aceite, cérebro
genuinamente errado continua recusado com os valores na mensagem, e a
matriz dimensional (``max_messages``, papéis, aprendizagem individual) é
aceite.
"""
from __future__ import annotations

import pytest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.decision import MemoryReplayPolicy

BASE_PHASE = create_single_goal_400_phase()
PAYLOAD_WIDTH = 2


def _population(**overrides):
    values = {
        "population_size": 2,
        "seed": 11,
        "simulation_config": SimulationConfig(seed=11, max_steps_per_episode=400),
        "cooperative_message_payload_size": PAYLOAD_WIDTH,
        "cooperative_max_messages": 1,
    }
    values.update(overrides)
    return PopulationFactory().create(BASE_PHASE, **values)


def _codecs(population, bus, **overrides):
    member_ids = tuple(member.member_id for member in population.members)
    codecs = {}
    for member in population.members:
        values = {
            "bus": bus,
            "member_ids": member_ids,
            "member_id": member.member_id,
            "local_input_size": member.episode.agent.get_component(SensorSuite).input_size,
            "action_size": member.episode.agent.action_size,
            "message_payload_size": PAYLOAD_WIDTH,
            "max_messages": 1,
        }
        role_id = getattr(member, "role_id", None)
        if role_id is not None:
            values["role_id"] = role_id
        values.update(overrides)
        codecs[member.member_id] = CooperativeDecisionCodec(**values)
    return codecs


def _swap_brain(member, *, input_size, output_size):
    """Substitui o cérebro por um de dimensão errada, sem passar por
    ``attach_brain`` — o objetivo é testar a guarda do runner, não a do
    ``attach_brain`` (que recusaria o cérebro antes)."""
    wrong = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=input_size, hidden_layers=(16, 12), output_size=output_size
        ),
        seed=1,
    )
    member.episode.agent.brain = wrong
    return wrong


def _messages_by_sequence(bus, members, tick):
    """Mensagens visíveis no tick, sem duplicar por destinatário."""
    seen = {}
    for member in members:
        for message in bus.read(recipient_id=member.member_id, tick=tick):
            seen[message.sequence] = (message.sender_id, message.payload)
    return seen


# ---------------------------------------------------------------------------
# 2. Regressão direta: população real da fábrica, cérebro 47 + codec 35
# ---------------------------------------------------------------------------

def test_runner_accepts_real_factory_population_with_route_on():
    population = _population()
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    codecs = _codecs(population, bus)
    for member in population.members:
        assert member.brain.input_size == 47
        assert member.brain.output_size == 4
        assert member.episode.extra_input_size == 12  # rota, sempre ligada
        assert member.episode.extra_output_size == 0
        assert codecs[member.member_id].input_size == 35
        assert codecs[member.member_id].output_size == 4
        assert (
            member.brain.input_size
            == codecs[member.member_id].input_size + member.episode.extra_input_size
        )
    runner = PopulationRunner(population, cooperative_codecs=codecs)
    try:
        for _ in range(3):
            runner.step_all()
        tick = population.members[0].episode.world.tick
        assert tick == 3
        seen = _messages_by_sequence(bus, population.members, tick)
        senders = {sender for sender, _ in seen.values()}
        assert senders == {member.member_id for member in population.members}
    finally:
        runner.close()


# ---------------------------------------------------------------------------
# 3. A guarda continua a morder: cérebro genuinamente errado é recusado
# ---------------------------------------------------------------------------

def test_runner_refuses_brain_without_route():
    population = _population()
    _swap_brain(population.members[0], input_size=35, output_size=4)
    with pytest.raises(ValueError) as excinfo:
        PopulationRunner(population, cooperative_codecs=_codecs(population, TeamCommunicationBus()))
    message = str(excinfo.value)
    assert "35" in message and "47" in message


def test_runner_refuses_brain_without_cooperation():
    population = _population()
    _swap_brain(population.members[1], input_size=44, output_size=4)
    with pytest.raises(ValueError) as excinfo:
        PopulationRunner(population, cooperative_codecs=_codecs(population, TeamCommunicationBus()))
    message = str(excinfo.value)
    assert "44" in message and "47" in message


def test_runner_refuses_brain_with_wrong_output_size():
    population = _population()
    _swap_brain(population.members[0], input_size=47, output_size=2)
    with pytest.raises(ValueError) as excinfo:
        PopulationRunner(population, cooperative_codecs=_codecs(population, TeamCommunicationBus()))
    message = str(excinfo.value)
    assert "2" in message and "4" in message


# ---------------------------------------------------------------------------
# 4. Paridade add_member: a mesma verificação no nascimento temporal
# ---------------------------------------------------------------------------

def test_add_member_accepts_cooperative_member_with_full_input():
    first = _population(population_size=1, seed=11)
    second = _population(population_size=1, seed=23)
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    member_ids = (
        first.members[0].member_id,
        second.members[0].member_id,
    )
    codecs_first = {
        first.members[0].member_id: CooperativeDecisionCodec(
            bus, member_ids, first.members[0].member_id,
            first.members[0].episode.agent.get_component(SensorSuite).input_size,
            first.members[0].episode.agent.action_size, PAYLOAD_WIDTH, 1,
        )
    }
    runner = PopulationRunner(first, cooperative_codecs=codecs_first)
    try:
        codec_second = CooperativeDecisionCodec(
            bus, member_ids, second.members[0].member_id,
            second.members[0].episode.agent.get_component(SensorSuite).input_size,
            second.members[0].episode.agent.action_size, PAYLOAD_WIDTH, 1,
        )
        runner.add_member(second.members[0], cooperative_codec=codec_second)
        assert len(runner.population.members) == 2
        runner.step_all()
        tick = first.members[0].episode.world.tick
        seen = _messages_by_sequence(bus, runner.population.members, tick)
        assert {sender for sender, _ in seen.values()} == set(member_ids)
    finally:
        runner.close()


def test_add_member_refuses_wrong_brain():
    first = _population(population_size=1, seed=11)
    second = _population(population_size=1, seed=23)
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    member_ids = (
        first.members[0].member_id,
        second.members[0].member_id,
    )
    codecs_first = {
        first.members[0].member_id: CooperativeDecisionCodec(
            bus, member_ids, first.members[0].member_id,
            first.members[0].episode.agent.get_component(SensorSuite).input_size,
            first.members[0].episode.agent.action_size, PAYLOAD_WIDTH, 1,
        )
    }
    runner = PopulationRunner(first, cooperative_codecs=codecs_first)
    try:
        _swap_brain(second.members[0], input_size=35, output_size=4)
        codec_second = CooperativeDecisionCodec(
            bus, member_ids, second.members[0].member_id,
            second.members[0].episode.agent.get_component(SensorSuite).input_size,
            second.members[0].episode.agent.action_size, PAYLOAD_WIDTH, 1,
        )
        with pytest.raises(ValueError) as excinfo:
            runner.add_member(second.members[0], cooperative_codec=codec_second)
        message = str(excinfo.value)
        assert "35" in message and "47" in message
        assert len(runner.population.members) == 1
    finally:
        runner.close()


# ---------------------------------------------------------------------------
# 5. Matriz dimensional
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("max_messages", [1, 4])
@pytest.mark.parametrize("role_vocabulary", [(), ("scout", "carrier")])
def test_runner_accepts_dimension_matrix(max_messages, role_vocabulary):
    overrides = {"cooperative_max_messages": max_messages}
    if role_vocabulary:
        overrides["cooperative_role_vocabulary"] = role_vocabulary
        overrides["cooperative_role_ids"] = role_vocabulary
    population = _population(**overrides)
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    codec_overrides = {"max_messages": max_messages}
    if role_vocabulary:
        codec_overrides["role_vocabulary"] = role_vocabulary
    codecs = _codecs(population, bus, **codec_overrides)
    if role_vocabulary:
        for member, role in zip(population.members, role_vocabulary):
            assert member.role_id == role
            assert codecs[member.member_id].role_id == role
    for member in population.members:
        codec = codecs[member.member_id]
        assert member.brain.input_size == codec.input_size + member.episode.extra_input_size
        assert member.brain.output_size == codec.output_size + member.episode.extra_output_size
    runner = PopulationRunner(population, cooperative_codecs=codecs)
    try:
        runner.step_all()
        tick = population.members[0].episode.world.tick
        assert _messages_by_sequence(bus, population.members, tick)
    finally:
        runner.close()


def test_cooperative_with_individual_learning_steps_and_publishes():
    """Correção do decide() (etapa B2 — integração com blocos extras).

    Com cooperação + aprendizagem individual o cérebro emite 5 saídas
    (2 ação + 2 payload + 1 plano), mas ``decide()`` (episode.py:2982)
    verificava ``len(saídas) == ação + extra_output_size`` (3) e ignorava
    ``cooperative_output_size`` — antes da correção B2 a corrida morria na
    construção do runner; depois da guarda, morria aqui com RuntimeError.
    A correção lê as decisões extras depois do payload (ordem da fábrica:
    ação + payload + extras) e devolve ação + payload ao runner, que
    publica o payload. Este teste substitui o teste que fixava o
    RuntimeError (``test_cooperative_with_individual_learning_stepping_
    blocked_by_decide``).
    """
    import tempfile

    with tempfile.TemporaryDirectory() as learning_dir:
        population = _population(
            individual_learning=True, learning_memory_dir=learning_dir
        )
        bus = TeamCommunicationBus(default_ttl_ticks=1)
        runner = PopulationRunner(population, cooperative_codecs=_codecs(population, bus))
        try:
            runner.step_all()
            tick = population.members[0].episode.world.tick
            assert tick == 1
            seen = _messages_by_sequence(bus, population.members, tick)
            senders = {sender for sender, _ in seen.values()}
            assert senders == {member.member_id for member in population.members}
            runner.step_all()
            assert population.members[0].episode.world.tick == 2
        finally:
            runner.close()


def test_runner_accepts_individual_learning_with_route(tmp_path):
    # Aprendizagem individual muda a interface nos dois lados: os sensores
    # passam de 32 para 35 (+3 da aprendizagem) e os extras são 36 = 20
    # (mapa) + 4 (estagnação) + 12 (rota). Cérebro 74 = 35 + 3 coop + 36;
    # saída 5 = 2 ação + 2 payload + 1 extra (planeamento contextual).
    population = _population(
        individual_learning=True, learning_memory_dir=tmp_path / "learning"
    )
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    codecs = _codecs(population, bus)
    for member in population.members:
        assert member.episode.agent.get_component(SensorSuite).input_size == 35
        assert member.episode.extra_input_size == 36
        assert member.episode.extra_output_size == 1
        assert codecs[member.member_id].input_size == 38
        assert member.brain.input_size == 74
        assert member.brain.output_size == 5
        assert member.brain.input_size == codecs[member.member_id].input_size + 36
        assert member.brain.output_size == codecs[member.member_id].output_size + 1
    runner = PopulationRunner(population, cooperative_codecs=codecs)
    try:
        # A guarda aceita: a identidade dimensional vale. O passo também
        # funciona desde a correção do decide() (ação + payload + plano):
        # os dois membros trocam mensagens no tick 1 e o tick avança.
        runner.step_all()
        tick = population.members[0].episode.world.tick
        assert tick == 1
        seen = _messages_by_sequence(bus, population.members, tick)
        senders = {sender for sender, _ in seen.values()}
        assert senders == {member.member_id for member in population.members}
        assert runner.cooperative_codecs
    finally:
        runner.close()


def test_factory_forbids_spatial_chat_decision_with_cooperation():
    with pytest.raises(ValueError, match="não é compatível"):
        _population(
            spatial_chat_decision=True, cooperative_message_payload_size=PAYLOAD_WIDTH
        )
    with pytest.raises(ValueError, match="não é compatível"):
        _population(
            spatial_chat_decision=True,
            cooperative_role_vocabulary=("scout", "carrier"),
            cooperative_role_ids=("scout", "carrier"),
        )


# ---------------------------------------------------------------------------
# 7. Divergência memória → transmissão (auditoria §2.6)
#
# Na configuração cooperativa da fábrica (extra_output_size == 0), o
# ``decide()`` devolve as saídas neurais completas e a política de replay
# só aceita ações com o mesmo comprimento (4). Por isso um tick com ação
# replayada NÃO suprime a publicação: o payload transmitido é o replayado.
# Com extra_output_size > 0 o ``decide()`` agora também devolve ação +
# payload (correção desta etapa: extras lidos depois do payload); o ramo
# do runner para saídas com só a ação (sem payload) continua coberto pelo
# teste com fakes em test_cooperative_population_runner.py — ele só é
# atingido quando a memória replaya uma ação de 2 valores.
# ---------------------------------------------------------------------------

class _StubCollectiveMemory:
    """Só devolve o registro validado — o comportamento sob teste é o do
    runner/decide, não o do armazenamento."""

    def __init__(self, record):
        self._record = record

    def query_for_agent(self, **_kwargs):
        return (self._record,)


def test_replayed_collective_action_publishes_replayed_payload_then_resumes():
    population = _population()
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    runner = PopulationRunner(population, cooperative_codecs=_codecs(population, bus))
    try:
        scout = population.members[0]
        observation = scout.episode.observe()
        assert len(observation) == 47
        record = {
            "record_id": "replay-b2",
            "status": "validated",
            "payload": {
                "interface_signature": scout.episode.observation_interface_signature(),
                "state": list(observation),
                "action": [0.5, -0.5, 0.25, -0.25],
            },
        }
        scout.episode.collective_memory = _StubCollectiveMemory(record)
        scout.episode.memory_decision_policy = MemoryReplayPolicy(
            maximum_state_distance=0.0
        )
        scout.episode.memory_context_resolver = lambda _episode, _obs: "ctx"

        runner.step_all()
        assert scout.episode.last_memory_decision is not None
        assert scout.episode.last_memory_decision["source"] == "collective"
        tick1 = _messages_by_sequence(bus, population.members, tick=1)
        scout_payloads = [
            payload for sender, payload in tick1.values()
            if sender == scout.member_id
        ]
        # O tick replayado publica o payload replayado, não o neural.
        assert scout_payloads == [(0.25, -0.25)]

        runner.step_all()
        # O estado mudou: sem replay, o cérebro volta a decidir e publicar.
        assert scout.episode.last_memory_decision is None
        tick2 = _messages_by_sequence(bus, population.members, tick=2)
        # TTL 1 mantém a mensagem do tick 1 visível no tick 2 — só contam
        # as sequências novas.
        new_payloads = [
            payload for sequence, (sender, payload) in tick2.items()
            if sequence not in tick1 and sender == scout.member_id
        ]
        assert len(new_payloads) == 1
        assert new_payloads[0] != (0.25, -0.25)
    finally:
        runner.close()
