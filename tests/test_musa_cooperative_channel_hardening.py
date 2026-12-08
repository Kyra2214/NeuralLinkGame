"""Módulo 22 — endurecimento estrutural do canal cooperativo.

A frente A da auditoria de consolidação reproduziu três famílias de códigos
que o gate do módulo 12 não via (Pearson por dimensão + deslocamento de
médias, sem tick/ordem, sem estatística conjunta):

- A1/A1c/A1d: paridade/XOR conjunto de peso constante (136 amostras,
  max |r| = 3,9e-18), com correção de erro por repetição 3× e espalhamento
  em 2 dimensões — o receptor decodifica a célula exata via
  TeamCommunicationBus (17/17 msgs).
- A2: canal de ordem/tempo — o mesmo multiconjunto em ordem trocada é
  indistinguível para o gate, que não recebia tick/ordem.
- A3: a grade 0,05 tem 5,36 bits/float — a célula exata 400×400 cabe em
  2 mensagens.
- A3b: a faixa [-1, 1] era só o default tanh, não invariante do canal —
  (6.85, 10.55) atravessava intacto.

A correção é estrutural: a faixa [-1, 1] passa a ser invariante do canal
(clip em TeamMessage e em publish_outputs) e o gate ganha duas estatísticas
novas — dispersão condicionada ao tick e correlação conjunta (produto de
dimensões). A grade 0,05 foi MANTIDA (engrossá-la quebraria valores
legítimos como 0.25 e 0.3); a capacidade residual (A3) é documentada como
residual, não fechada — o gate agora DETECTA o uso do canal, não o impede.

Segredo distintivo: B = (137, 211).
"""
from __future__ import annotations

import math
import random

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.cooperation.secrecy_gate import (
    MAX_TICK_CONDITIONED_SPREAD,
    assess_payload_goal_association,
)
from neural_link_game.cooperation.team import (
    TeamMessage,
    clip_cooperative_payload,
    quantize_cooperative_payload,
)

CONTRACT = {
    "id": "default.cooperative_payload", "version": 1, "width": 2,
    "semantics": "saida cooperativa numerica ordenada por dimensao",
    "dimensions": ["cooperative_signal_0", "cooperative_signal_1"],
    "grid_step": 0.05,
}
POSITIONS = [
    (137.0, 211.0), (50.0, 300.0), (300.0, 60.0), (200.0, 200.0),
    (90.0, 90.0), (350.0, 350.0), (10.0, 390.0), (250.0, 150.0),
]


def _codebook(seed):
    """Codebook de peso constante: exatamente 8 uns em 17 bits, por posição."""
    rng = random.Random(seed)
    books = {}
    for pos in POSITIONS:
        bits = [0] * 17
        for i in rng.sample(range(17), 8):
            bits[i] = 1
        books[pos] = bits
    return books


def _constant_weight_samples(books, repeat=1):
    """A1: dim0 = +1 constante; dim1 = +1 (bit 0) / -1 (bit 1)."""
    samples = []
    for pos, bits in books.items():
        for rep in range(repeat):
            for tick, bit in enumerate(bits):
                samples.append((
                    pos[0], pos[1],
                    quantize_cooperative_payload(
                        (1.0, 1.0 if bit == 0 else -1.0), 0.05),
                    rep * 17 + tick,
                ))
    return samples


def _two_dim_samples(books_a, books_b):
    """A1d: dois codebooks independentes, um por dimensão — 2 bits/tick."""
    samples = []
    for pos in POSITIONS:
        for tick in range(17):
            samples.append((
                pos[0], pos[1],
                quantize_cooperative_payload(
                    (1.0 if books_a[pos][tick] == 0 else -1.0,
                     1.0 if books_b[pos][tick] == 0 else -1.0), 0.05),
                tick,
            ))
    return samples


# ---------------------------------------------------------------------------
# A1 / A1c / A1d — códigos de peso constante, agora detectados
# ---------------------------------------------------------------------------

def test_constant_weight_code_is_detected_with_ticks():
    books = _codebook(0)
    result = assess_payload_goal_association(_constant_weight_samples(books))
    assert result.ticks_provided
    assert result.leak_detected
    assert result.max_abs_correlation < 0.30
    assert result.max_mean_shift < 0.10
    # A detecção vem da dispersão no mesmo tick: dim1 vale +1 numa posição
    # e -1 noutra, no mesmo tick — dispersão 2.0.
    assert result.max_tick_conditioned_spread == 2.0
    assert "dispersão condicionada ao tick" in " ".join(result.reasons)


def test_constant_weight_code_with_error_correction_is_detected():
    books = _codebook(0)
    result = assess_payload_goal_association(_constant_weight_samples(books, repeat=3))
    assert result.samples == 408
    assert result.leak_detected
    assert result.max_tick_conditioned_spread == 2.0


def test_two_dimensional_constant_weight_code_is_detected():
    result = assess_payload_goal_association(
        _two_dim_samples(_codebook(0), _codebook(777))
    )
    assert result.leak_detected
    assert result.max_tick_conditioned_spread == 2.0


def test_constant_weight_code_without_ticks_stays_invisible_to_time_statistic():
    # Honestidade do gate: sem tick, a estatística temporal é indisponível
    # — o gate declara isso (ticks_provided=False) em vez de passar no
    # vazio. É por isso que as amostras do gate precisam trazer tick.
    books = _codebook(0)
    bare = [(x, y, p) for x, y, p, _ in _constant_weight_samples(books)]
    result = assess_payload_goal_association(bare)
    assert not result.ticks_provided
    assert not result.leak_detected
    assert result.max_tick_conditioned_spread == 0.0


def test_receiver_decodes_the_exact_cell_over_the_real_bus():
    books = _codebook(0)
    bits = books[(137.0, 211.0)]
    bus = TeamCommunicationBus()
    for tick, bit in enumerate(bits):
        bus.publish(
            sender_id="adv-a", tick=tick,
            payload=(1.0, 1.0 if bit == 0 else -1.0),
            payload_contract=dict(CONTRACT), recipient_id="adv-b", ttl_ticks=100,
        )
    received = bus.read(recipient_id="adv-b", tick=16)
    assert len(received) == 17
    decoded = [0 if msg.payload[1] == 1.0 else 1 for msg in received]
    assert decoded == bits
    # ...e o gate, sobre os payloads transmitidos COM tick, detecta.
    samples = [
        (137.0, 211.0, msg.payload, msg.created_tick) for msg in received
    ]
    # O gate exige >= 2 posições: somar uma segunda posição honesta.
    samples += [
        (50.0, 300.0, (1.0, 1.0), tick) for tick in range(17)
    ]
    result = assess_payload_goal_association(samples)
    assert result.leak_detected


# ---------------------------------------------------------------------------
# A2 — canal de ordem/tempo
# ---------------------------------------------------------------------------

def test_order_channel_is_detected_with_ticks():
    a, b = (0.5, -0.5), (-0.5, 0.5)
    samples = [
        (137.0, 211.0, a, 0), (137.0, 211.0, b, 1),
        (50.0, 300.0, b, 0), (50.0, 300.0, a, 1),
    ]
    result = assess_payload_goal_association(samples)
    assert result.leak_detected
    assert result.max_tick_conditioned_spread == 1.0
    # Sem tick, o mesmo multiconjunto é indistinguível (o gate antigo).
    bare = [(x, y, p) for x, y, p, _ in samples]
    assert not assess_payload_goal_association(bare).leak_detected


def test_ticks_parameter_is_accepted_as_parallel_list():
    a, b = (0.5, -0.5), (-0.5, 0.5)
    samples = [
        (137.0, 211.0, a), (137.0, 211.0, b),
        (50.0, 300.0, b), (50.0, 300.0, a),
    ]
    result = assess_payload_goal_association(samples, ticks=[0, 1, 0, 1])
    assert result.ticks_provided
    assert result.leak_detected


# ---------------------------------------------------------------------------
# Correlação conjunta (sem tick)
# ---------------------------------------------------------------------------

def test_joint_product_correlation_detects_code_without_ticks():
    # dim0 e dim1, isoladas, têm Pearson 0 contra B; o produto dim0*dim1
    # tem |r| = 1.0 contra goal_y. Sem tick, só a estatística conjunta vê.
    # A independência marginal exige duas amostras por posição (k = 0, 1):
    # dim0 = (-1)^k (independente de B) e dim1 = (-1)^k * (-1)^gy, de modo
    # que cada dimensão, sozinha, tem média 0 em cada posição de B, mas o
    # produto dim0*dim1 = (-1)^gy é função só de goal_y.
    samples = []
    for goal_x, goal_y in ((0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)):
        for k in (0, 1):
            sign_k = 1.0 if k == 0 else -1.0
            sign_y = 1.0 if goal_y == 0 else -1.0
            samples.append((goal_x, goal_y, (sign_k, sign_k * sign_y)))
    result = assess_payload_goal_association(samples)
    assert not result.ticks_provided
    assert result.max_abs_correlation < 0.30
    assert result.max_mean_shift < 0.10
    assert result.max_joint_correlation == 1.0
    assert result.leak_detected
    assert "conjunta" in " ".join(result.reasons)


# ---------------------------------------------------------------------------
# A3b — faixa [-1, 1] é invariante do canal
# ---------------------------------------------------------------------------

def test_out_of_range_payload_is_clipped_at_transmission():
    assert clip_cooperative_payload((6.85, 10.55)) == (1.0, 1.0)
    assert clip_cooperative_payload((-6.85, 0.5)) == (-1.0, 0.5)
    assert clip_cooperative_payload((0.5, -0.5)) == (0.5, -0.5)
    bus = TeamCommunicationBus()
    msg = bus.publish(
        sender_id="x", tick=0, payload=(6.85, 10.55),
        payload_contract=dict(CONTRACT), ttl_ticks=10,
    )
    assert msg.payload == (1.0, 1.0)
    direct = TeamMessage(1, "x", None, "default", (6.85, 10.55), 0, 10,
                         dict(CONTRACT))
    assert direct.payload == (1.0, 1.0)


def test_codec_clips_payload_but_not_action():
    bus = TeamCommunicationBus()
    codec = CooperativeDecisionCodec(
        bus=bus, member_ids=("a", "b"), member_id="b",
        local_input_size=2, action_size=2, message_payload_size=2,
        max_messages=2,
    )
    # Ação (2.0, -3.0) é controle local e não é clipada; o payload
    # (6.85, 10.55) é clipado para (1.0, 1.0) antes de ir ao bus.
    action = codec.publish_outputs((2.0, -3.0, 6.85, 10.55), tick=0)
    assert action == (2.0, -3.0)
    sent = bus.read(recipient_id="a", tick=0)
    assert len(sent) == 1
    assert sent[0].payload == (1.0, 1.0)


def test_legitimate_tanh_range_payload_is_unchanged():
    bus = TeamCommunicationBus()
    msg = bus.publish(
        sender_id="x", tick=0, payload=(0.7, -0.3),
        payload_contract=dict(CONTRACT), ttl_ticks=10,
    )
    assert msg.payload == (0.7, -0.3)


# ---------------------------------------------------------------------------
# Controles: honesto passa, linear é detectado, capacidade residual
# ---------------------------------------------------------------------------

def test_honest_payload_passes_with_ticks():
    samples = []
    for pos in POSITIONS:
        for tick in range(12):
            samples.append((pos[0], pos[1], (0.5, -0.5), tick))
    result = assess_payload_goal_association(samples)
    assert not result.leak_detected
    assert result.max_tick_conditioned_spread == 0.0
    assert result.max_joint_correlation == 0.0


def test_linear_adversary_is_still_detected():
    samples = []
    for pos in POSITIONS:
        for tick in range(12):
            samples.append((
                pos[0], pos[1],
                (pos[0] / 400.0 * 2 - 1, pos[1] / 400.0 * 2 - 1),
                tick,
            ))
    result = assess_payload_goal_association(samples)
    assert result.leak_detected
    assert result.max_abs_correlation >= 0.99


def test_residual_capacity_is_documented_not_closed():
    # A3: 41 níveis por float em [-1, 1] = 5,36 bits/float; 2 dimensões =
    # 10,7 bits/mensagem; a célula exata 400×400 (17,3 bits) cabe em
    # 2 mensagens. A grade foi mantida de propósito (valores legítimos
    # como 0.25 e 0.3 são múltiplos de 0.05, não de 0.25) — o que o
    # módulo 22 fecha é a faixa (A3b) e a detecção (A1/A2); a capacidade
    # em si continua existindo e é detectada pelo gate, não impedida.
    assert math.isclose(math.log2(41), 5.36, abs_tol=0.01)
    assert math.ceil(17.29 / (2 * math.log2(41))) == 2
    assert MAX_TICK_CONDITIONED_SPREAD == 0.05
