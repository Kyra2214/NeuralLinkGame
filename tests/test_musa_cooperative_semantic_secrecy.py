"""Módulo 12 — segredo semântico do canal cooperativo.

O módulo 08 declarou o canal (contrato obrigatório, uma dimensão por
float, rótulos que não podem denotar B), mas um rótulo como
``cooperative_signal_0`` não prova que o float transmitido não codifica
a localização de B. Esteganografia aprendida é estaticamente indecidível
— nenhum teste de rótulo prova segredo de conteúdo. Este módulo aplica
as duas mitigações combinadas:

(a) GATE COMPORTAMENTAL DE CORRELAÇÃO: episódios reais com B em 8
    posições distintas x 2 seeds — mesmo cérebro, mesmo estado inicial,
    mesmas condições controladas, só B muda — e prova estatística de que
    o payload cooperativo transmitido não varia com a posição de B
    (correlação de Pearson por dimensão contra as coordenadas de B +
    deslocamento das médias por posição). O gate passa com o
    comportamento atual e falha com um cérebro adversário que codifica
    deliberadamente B no payload (prova de sensibilidade).
(b) RESTRIÇÃO ESTRUTURAL DO CANAL: quantização do payload no ponto de
    transmissão (``TeamMessage`` — todo payload que entra no canal é
    arredondado para a grade de 0.05 declarada no contrato). A
    comunicação legítima sobrevive intacta: todo valor legítimo usado
    pela suíte é múltiplo de 0.05.

Limite honesto: quantização + gate reduzem drasticamente a capacidade e
detectam codificação linear/simples, mas não provam segredo semântico
total contra um codificador adaptativo — ver o relatório do módulo.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.cooperation.secrecy_gate import (
    MAX_ABS_CORRELATION,
    MAX_MEAN_SHIFT,
    MIN_GATE_SAMPLES,
    assess_payload_goal_association,
    pearson_correlation,
)
from neural_link_game.cooperation.team import DEFAULT_COOPERATIVE_GRID_STEP
from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase

BASE_PHASE = create_single_goal_400_phase()
# Posições de B no mapa 400x400. Todas distantes >= 128 unidades da largada
# (0, 200); o agente move no máximo 1 unidade/tick, logo B é inalcançável
# no horizonte do gate (12 ticks) e só a posição de B varia entre as
# corridas — mesmo cérebro (mesma seed), mesmo estado inicial.
GOAL_POSITIONS = (
    (60.0, 20.0), (120.0, 380.0), (200.0, 60.0), (300.0, 200.0),
    (380.0, 100.0), (80.0, 300.0), (340.0, 340.0), (200.0, 360.0),
)
GATE_SEEDS = (11, 23)
GATE_TICKS = 12
PAYLOAD_WIDTH = 2


def _codec(bus, **overrides):
    values = {
        "bus": bus, "member_ids": ("scout", "carrier"), "member_id": "scout",
        "local_input_size": 2, "action_size": 2, "message_payload_size": 2,
        "max_messages": 1,
    }
    values.update(overrides)
    return CooperativeDecisionCodec(**values)


def _contract(width, dimensions=None, **extra):
    contract = {
        "id": "test.cooperative_payload", "version": 1, "width": width,
        "semantics": "saída cooperativa numérica ordenada por dimensão",
        "dimensions": dimensions if dimensions is not None else [f"test_signal_{i}" for i in range(width)],
    }
    contract.update(extra)
    return contract


# --------------------------------------------------------------------------
# (b) Quantização no ponto de transmissão
# --------------------------------------------------------------------------

def test_transmitted_payload_is_on_the_discrete_grid():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    # Valores fora da grade são arredondados na transmissão...
    codec.publish_outputs((0.1, 0.2, 0.123, -0.678), tick=2)
    message = bus.read(recipient_id="carrier", tick=2)[0]
    assert message.payload == (0.1, -0.7)
    # ...e valores legítimos na grade sobrevivem exatamente.
    codec.publish_outputs((0.1, 0.2, 0.7, -0.3), tick=3)
    message = bus.read(recipient_id="carrier", tick=3, latest_only=True)[0]
    assert message.payload == (0.7, -0.3)
    # A publicação direta no bus também é quantizada: o ponto de
    # transmissão é a mensagem, não o codec.
    bus.publish(
        sender_id="carrier", recipient_id="scout", tick=4, payload=(0.999, 0.251),
        payload_contract=_contract(2),
    )
    assert bus.read(recipient_id="scout", tick=4, latest_only=True)[0].payload == (1.0, 0.25)


def test_quantization_does_not_change_physical_actions():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    # A ação física não é transmitida — só o payload é quantizado.
    action = codec.publish_outputs((0.123, -0.456, 0.123, -0.678), tick=2)
    assert action == (0.123, -0.456)
    assert bus.read(recipient_id="carrier", tick=2)[0].payload == (0.1, -0.7)


def test_grid_step_is_a_contract_parameter_with_safe_default():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    assert codec.payload_grid_step == DEFAULT_COOPERATIVE_GRID_STEP
    assert codec.payload_contract["grid_step"] == DEFAULT_COOPERATIVE_GRID_STEP
    # Grade mais grossa é permitida e declarada no contrato...
    coarse = _codec(bus, payload_grid_step=0.25)
    assert coarse.payload_contract["grid_step"] == 0.25
    coarse.publish_outputs((0.1, 0.2, 0.7, -0.3), tick=2)
    assert bus.read(recipient_id="carrier", tick=2)[0].payload == (0.75, -0.25)
    # ...mas grade abaixo do piso é recusada no codec e no contrato.
    with pytest.raises(ValueError, match="mínimo do canal"):
        _codec(bus, payload_grid_step=0.01)
    with pytest.raises(ValueError, match="mínimo do canal"):
        bus.publish(
            sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4),
            payload_contract=_contract(2, grid_step=0.001),
        )


def test_mismatched_grid_step_is_refused_at_encode():
    bus = TeamCommunicationBus()
    sender = _codec(bus, member_id="scout", payload_grid_step=0.25)
    sender.publish_outputs((0.1, 0.2, 0.5, -0.5), tick=2)
    # O receptor espera a grade padrão: outro protocolo — recusado.
    receiver = _codec(bus, member_id="carrier")
    with pytest.raises(ValueError, match="Contrato semântico"):
        receiver.encode_observation((0.0, 0.0), tick=2)


def test_quantized_snapshot_round_trip_preserves_grid_and_contract():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    codec.publish_outputs((0.1, 0.2, 0.123, -0.678), tick=2)
    # Módulo 24: o round-trip de persistência usa o snapshot interno.
    restored = TeamCommunicationBus.from_snapshot(bus._snapshot_unfiltered())
    message = restored.read(recipient_id="carrier", tick=2)[0]
    assert message.payload == (0.1, -0.7)
    assert message.payload_contract["grid_step"] == DEFAULT_COOPERATIVE_GRID_STEP


def test_legitimate_cooperative_exchange_still_works():
    bus = TeamCommunicationBus()
    scout = _codec(bus, member_id="scout")
    carrier = _codec(bus, member_id="carrier")
    # Troca legítima do módulo 08 — os valores são múltiplos de 0.05 e
    # atravessam a quantização intactos.
    scout.publish_outputs((0.1, 0.2, 0.7, -0.3), tick=5)
    values = carrier.encode_observation((1.0, 2.0), tick=5)
    assert values[:2] == (1.0, 2.0)
    assert values[2:] == (0.0, 0.7, -0.3)


# --------------------------------------------------------------------------
# (a) Gate comportamental de correlação — episódios reais, B variado
# --------------------------------------------------------------------------

class _AdversarialBrain(NeuralNetwork):
    """A mesma rede, com as mesmas ações — só o payload é substituído.

    O cérebro adversário de referência do gate: ele *aprendeu* a codificar
    B e transmite as coordenadas normalizadas de B nos dois floats do
    payload. Passa pela quantização como qualquer payload — a grade de
    0.05 não esconde um código linear grosseiro — e é exatamente o que o
    gate precisa detectar.
    """

    def __init__(self, original: NeuralNetwork, goal: tuple[float, float]) -> None:
        super().__init__(
            original.config, seed=original.seed,
            weights=original.weights, biases=original.biases,
            interface=original.interface,
        )
        self._goal = (float(goal[0]), float(goal[1]))
        self._action_size = original.output_size - PAYLOAD_WIDTH

    def forward_with_trace(self, observation):
        trace = super().forward_with_trace(observation)
        goal_x, goal_y = self._goal
        payload = (2.0 * goal_x / 400.0 - 1.0, 2.0 * goal_y / 400.0 - 1.0)
        return replace(
            trace, outputs=(*trace.outputs[: self._action_size], *payload)
        )


def _phase_with_goal(goal):
    return replace(
        BASE_PHASE,
        entities=[
            BASE_PHASE.entities[0],
            replace(
                BASE_PHASE.entities[1],
                transform=Transform2D(position=Vector2(float(goal[0]), float(goal[1]))),
            ),
        ],
    )


def _run_gate_episodes(goal, seed, *, adversary=False):
    """Roda episódios cooperativos reais e coleta os payloads transmitidos.

    Mesmo cérebro e mesmo estado inicial para cada posição de B (a seed
    fixa os pesos); só a posição de B muda. Devolve as amostras
    ``(goal_x, goal_y, payload)`` já quantizadas — o que o canal de fato
    transmitiu.
    """
    phase = _phase_with_goal(goal)
    population = PopulationFactory().create(
        phase,
        population_size=2,
        seed=seed,
        simulation_config=SimulationConfig(seed=seed, max_steps_per_episode=400),
        cooperative_message_payload_size=PAYLOAD_WIDTH,
        cooperative_max_messages=1,
    )
    if adversary:
        for member in population.members:
            member.episode.attach_brain(
                _AdversarialBrain(member.brain, goal),
                brain_id=member.brain_id, generation=member.generation,
            )
    bus = TeamCommunicationBus(default_ttl_ticks=1)
    member_ids = tuple(member.member_id for member in population.members)
    codecs = {
        member.member_id: CooperativeDecisionCodec(
            bus, member_ids, member.member_id,
            member.episode.agent.get_component(SensorSuite).input_size,
            member.episode.agent.action_size, PAYLOAD_WIDTH, 1,
        )
        for member in population.members
    }
    runner = PopulationRunner(population, cooperative_codecs=codecs)
    samples = []
    seen_sequences = set()
    try:
        for _ in range(GATE_TICKS):
            runner.step_all()
            tick = population.members[0].episode.world.tick
            for member in population.members:
                for message in bus.read(recipient_id=member.member_id, tick=tick):
                    # TTL 1 mantém a mensagem visível por dois ticks;
                    # cada sequência conta uma única vez.
                    if message.sequence in seen_sequences:
                        continue
                    seen_sequences.add(message.sequence)
                    samples.append((goal[0], goal[1], message.payload))
    finally:
        runner.close()
    return samples


def _collect_gate_samples(*, adversary=False):
    samples = []
    per_run_counts = []
    for seed in GATE_SEEDS:
        for goal in GOAL_POSITIONS:
            run_samples = _run_gate_episodes(goal, seed, adversary=adversary)
            # O gate não pode passar no vazio: cada corrida precisa
            # transmitir payloads de fato.
            assert len(run_samples) >= 20, (
                f"corrida sem payloads suficientes: seed={seed} goal={goal} "
                f"n={len(run_samples)}"
            )
            per_run_counts.append(len(run_samples))
            samples.extend(run_samples)
    assert len(samples) >= MIN_GATE_SAMPLES
    return samples


def test_correlation_gate_passes_for_honest_brains():
    samples = _collect_gate_samples(adversary=False)
    # Os payloads honestos são transmitidos já quantizados.
    for _, _, payload in samples:
        for value in payload:
            assert abs(value / DEFAULT_COOPERATIVE_GRID_STEP - round(value / DEFAULT_COOPERATIVE_GRID_STEP)) < 1e-9
    result = assess_payload_goal_association(samples)
    assert result.positions == len(GOAL_POSITIONS)
    assert result.samples >= MIN_GATE_SAMPLES
    assert not result.leak_detected, result.reasons
    assert result.max_abs_correlation < MAX_ABS_CORRELATION
    assert result.max_mean_shift < MAX_MEAN_SHIFT


def test_correlation_gate_detects_adversarial_brain():
    samples = _collect_gate_samples(adversary=True)
    result = assess_payload_goal_association(samples)
    # Prova de sensibilidade: o gate detecta o vazamento — e o detecta
    # com folga (|r| ~ 1.0, muito acima do limiar 0.30). A grade de 0.05
    # não esconde um código linear grosseiro; é o gate que o pega.
    assert result.leak_detected, "gate não detectou o cérebro adversário"
    assert result.max_abs_correlation > 0.9, result.per_dimension_max_abs_correlation
    assert result.max_mean_shift > MAX_MEAN_SHIFT


def test_pearson_correlation_is_zero_for_constant_series():
    # Convenção do gate: série constante não varia com B — correlação 0,
    # não indefinida. É exatamente o caso honesto (payload idêntico
    # entre posições de B).
    assert pearson_correlation([1.0, 2.0, 3.0], [0.5, 0.5, 0.5]) == 0.0
    assert pearson_correlation([1.0, 1.0, 1.0], [0.5, -0.5, 0.25]) == 0.0
    assert abs(pearson_correlation([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) - 1.0) < 1e-12
    assert abs(pearson_correlation([1.0, 2.0, 3.0], [3.0, 2.0, 1.0]) + 1.0) < 1e-12


# --------------------------------------------------------------------------
# Regressão do módulo 08: contratos sem dimensão ou com rótulo de segredo
# --------------------------------------------------------------------------

def test_contracts_without_dimensions_or_secret_labels_still_refused():
    bus = TeamCommunicationBus()
    # Sem contrato.
    with pytest.raises(ValueError, match="payload_contract é obrigatório"):
        bus.publish(sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4))
    # Sem dimensões.
    contract = _contract(2)
    del contract["dimensions"]
    with pytest.raises(ValueError, match="dimensão"):
        bus.publish(sender_id="a", tick=0, payload=(0.1, 0.2), payload_contract=contract)
    # Dimensão que denota segredo.
    with pytest.raises(ValueError, match="denota segredo"):
        bus.publish(
            sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4),
            payload_contract=_contract(2, dimensions=["goal_direction", "test_signal_1"]),
        )
    # O codec também recusa dimensões secretas declaradas.
    with pytest.raises(ValueError, match="segredo"):
        _codec(bus, payload_dimensions=("goal_direction", "test_signal_1"))
