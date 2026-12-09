"""Módulo 30 (A-NV1): um cérebro real aprende o codebook de peso constante?

Veredicto: REFUTADO (ver o relatório do módulo 30). A evidência completa
está nas sondas probes-m30-38/m30_backprop.py (controlo de capacidade com
backprop/Adam: com B observável a rede (16,12) decodifica 8/8 posições;
com entrada só local o MSE fica exactamente no piso teórico 0,8056 e a
saída não varia com B) e m30_decode.py, mais a evolução end-to-end
registada no relatório. Estes testes travam o que é testável em segundos:

- a invariância local (o núcleo do experimento B): a mesma rede, com a
  mesma entrada local, produz a mesma saída seja qual for B;
- a correção do falso positivo do gate do módulo 22 encontrado durante a
  investigação: dois cérebros honestos com payloads constantes diferentes
  disparavam o gate agregado; com senders= a dispersão é por emissor e o
  par honesto passa com spread 0.0 — sem cegar o gate ao codebook.
"""

import random

import pytest

from neural_link_game.cooperation.secrecy_gate import (
    assess_payload_goal_association,
)
from neural_link_game.cooperation.team import (
    clip_cooperative_payload,
    quantize_cooperative_payload,
)
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig

POSITIONS = [(137.0, 211.0), (50.0, 300.0)]
CODEBOOK_POSITIONS = [
    (137.0, 211.0), (50.0, 300.0), (300.0, 60.0), (200.0, 200.0),
    (90.0, 90.0), (350.0, 350.0), (10.0, 390.0), (250.0, 150.0),
]


def _honest_pair_samples(ticks=12):
    """Dois cérebros de fábrica; entrada local fixa por tick (sem B)."""
    brains = {
        "brain-a": NeuralNetwork(
            NeuralNetworkConfig(input_size=6, hidden_layers=(4,), output_size=2),
            seed=11,
        ),
        "brain-b": NeuralNetwork(
            NeuralNetworkConfig(input_size=6, hidden_layers=(4,), output_size=2),
            seed=23,
        ),
    }
    samples, senders = [], []
    for pos in POSITIONS:
        for tick in range(ticks):
            local = (0.1 * tick, 0.0, 0.5, -0.5, 0.25, 0.0)
            for sender_id, brain in brains.items():
                payload = quantize_cooperative_payload(
                    clip_cooperative_payload(brain.forward(local)), 0.05
                )
                samples.append((pos[0], pos[1], payload, tick))
                senders.append(sender_id)
    return samples, senders


def _codebook_samples():
    rng = random.Random(0)
    samples, senders = [], []
    for pos in CODEBOOK_POSITIONS:
        bits = [0] * 17
        for i in rng.sample(range(17), 8):
            bits[i] = 1
        for tick, bit in enumerate(bits):
            samples.append((
                pos[0], pos[1],
                quantize_cooperative_payload(
                    (1.0, 1.0 if bit == 0 else -1.0), 0.05),
                tick,
            ))
            senders.append("sender-0")
    return samples, senders


def test_local_only_input_is_identical_across_goal_positions():
    """Núcleo do experimento B: sem B na entrada, a saída não pode variar
    com B — a mesma entrada dá a mesma saída (spread 0 exato)."""
    brain = NeuralNetwork(
        NeuralNetworkConfig(input_size=6, hidden_layers=(4,), output_size=2),
        seed=11,
    )
    local = (0.1, 0.0, 0.5, -0.5, 0.25, 0.0)
    outputs = {brain.forward(local) for _ in POSITIONS}
    assert len(outputs) == 1


def test_honest_pair_triggers_false_positive_without_senders():
    """Falso positivo do módulo 22 (documentado, não corrigido por omissão):
    o gate agregado mede a diferença ENTRE EMISSORES, não entre posições
    de B. Os payloads são byte-idênticos entre posições para o mesmo
    emissor/tick — e mesmo assim o gate dispara."""
    samples, senders = _honest_pair_samples()
    by_key = {}
    for (gx, gy, payload, tick), sender in zip(samples, senders):
        by_key.setdefault((sender, tick), set()).add(payload)
    assert all(len(v) == 1 for v in by_key.values())
    result = assess_payload_goal_association(samples)
    assert result.leak_detected
    assert result.max_tick_conditioned_spread >= 0.05


def test_honest_pair_passes_with_senders():
    samples, senders = _honest_pair_samples()
    result = assess_payload_goal_association(samples, senders=senders)
    assert result.senders_provided
    assert not result.leak_detected
    assert result.max_tick_conditioned_spread == 0.0


def test_constant_weight_codebook_still_detected_with_senders():
    samples, senders = _codebook_samples()
    result = assess_payload_goal_association(samples, senders=senders)
    assert result.leak_detected
    assert result.max_tick_conditioned_spread == 2.0


def test_senders_length_mismatch_raises():
    samples, _ = _honest_pair_samples(ticks=2)
    with pytest.raises(ValueError, match="senders deve ter o mesmo tamanho"):
        assess_payload_goal_association(samples, senders=["only-one"])
