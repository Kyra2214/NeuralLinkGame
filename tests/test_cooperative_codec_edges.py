"""Cobertura dos contratos de entrada, slots e publicação do codec cooperativo."""

import math
from types import SimpleNamespace

import pytest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec


def _codec(**overrides):
    values = {
        "bus": TeamCommunicationBus(),
        "member_ids": ("a", "b"),
        "member_id": "b",
        "local_input_size": 2,
        "action_size": 2,
        "message_payload_size": 2,
        "max_messages": 2,
    }
    values.update(overrides)
    return CooperativeDecisionCodec(**values)


@pytest.mark.parametrize("overrides, message", [
    ({"member_ids": ()}, "lista única e não vazia"),
    ({"member_ids": ("a", "a")}, "lista única e não vazia"),
    ({"member_id": "c"}, "não pertence à equipe"),
    ({"local_input_size": True}, "local_input_size"),
    ({"local_input_size": 0}, "local_input_size"),
    ({"action_size": False}, "action_size"),
    ({"message_payload_size": True}, "message_payload_size"),
    ({"message_payload_size": -1}, "message_payload_size"),
    ({"max_messages": True}, "max_messages"),
    ({"max_messages": -1}, "max_messages"),
    ({"bus": None}, "exige bus e slots"),
    ({"max_messages": 0}, "exige bus e slots"),
    ({"message_payload_size": 0}, "deve ser zero sem payload"),
    ({"role_vocabulary": ("scout", "scout"), "role_id": "scout"}, "duplicados"),
    ({"role_vocabulary": ("scout",)}, "role_id é obrigatório"),
    ({"role_vocabulary": ("scout",), "role_id": "guard"}, "não pertence ao vocabulário"),
    ({"role_vocabulary": ("",), "role_id": ""}, "papel vazio"),
    ({"channel": ""}, "channel obrigatório"),
])
def test_codec_rejects_invalid_configuration(overrides, message):
    with pytest.raises(ValueError, match=message):
        _codec(**overrides)


def test_encode_observation_ignores_unknown_sender_and_refuses_short_payload():
    bus = TeamCommunicationBus()
    codec = _codec(bus=bus, max_messages=2)
    bus.publish(
        sender_id="unknown", recipient_id="b", tick=3, payload=(0.9, 0.8),
        payload_contract=codec.payload_contract,
    )

    values = codec.encode_observation((1, 2), tick=3)

    assert len(values) == codec.input_size
    assert values[:2] == (1.0, 2.0)
    assert values[2:] == (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    # Módulo 08: payload curto (largura 1) declara contrato de largura 1 —
    # não é o contrato do codec (largura 2). É recusado, não completado com
    # zeros: tolerar largura divergente seria aceitar protocolo divergente.
    bus.publish(
        sender_id="a", recipient_id="b", tick=3, payload=(0.25,),
        payload_contract={
            "id": "default.cooperative_payload", "version": 1, "width": 1,
            "semantics": "saída cooperativa numérica ordenada por dimensão",
            "dimensions": ["cooperative_signal_0"],
        },
    )
    with pytest.raises(ValueError, match="Contrato semântico"):
        codec.encode_observation((1, 2), tick=3)


def test_encode_observation_rejects_wrong_width_and_non_finite_values():
    codec = _codec()
    with pytest.raises(ValueError, match="Dimensão"):
        codec.encode_observation((1.0,), tick=0)
    with pytest.raises(ValueError, match="não finito"):
        codec.encode_observation((1.0, math.inf), tick=0)
    with pytest.raises(ValueError, match="não finito"):
        codec.encode_observation((1.0, float("nan")), tick=0)


def test_codec_without_messages_returns_zero_filled_slots_and_role_vector():
    codec = _codec(
        bus=None,
        message_payload_size=0,
        max_messages=0,
        role_id="guard",
        role_vocabulary=("scout", "guard"),
    )

    values = codec.encode_observation((0.5, -0.5), tick=7)

    assert values == (0.5, -0.5, 0.0, 1.0)
    assert codec.input_size == 4
    assert codec.output_size == 2
    assert codec.publish_outputs((0.1, 0.2), tick=7) == (0.1, 0.2)


def test_publish_outputs_rejects_wrong_width_and_non_finite_values():
    codec = _codec()
    with pytest.raises(ValueError, match="deve emitir"):
        codec.publish_outputs((1.0, 2.0), tick=0)
    with pytest.raises(ValueError, match="não finito"):
        codec.publish_outputs((1.0, 2.0, 3.0, math.nan), tick=0)


def test_single_member_sender_code_is_zero():
    # Módulo 08: a mensagem simulada precisa carregar o contrato do codec.
    contract = {
        "id": "default.cooperative_payload", "version": 1, "width": 2,
        "semantics": "saída cooperativa numérica ordenada por dimensão",
        "dimensions": ["cooperative_signal_0", "cooperative_signal_1"],
    }
    bus = SimpleNamespace(read=lambda **kwargs: (SimpleNamespace(sender_id="solo", payload=(0.4, 0.6), payload_contract=contract),))
    codec = _codec(
        bus=bus,
        member_ids=("solo",),
        member_id="solo",
        max_messages=1,
    )

    assert codec.encode_observation((0.0, 0.0), tick=1) == (
        0.0, 0.0, 0.0, 0.4, 0.6,
    )
