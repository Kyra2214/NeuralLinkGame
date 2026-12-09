"""Regressões do contrato semântico versionado de mensagens cooperativas."""
import pytest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec


def _codec(bus):
    return CooperativeDecisionCodec(
        bus, ("scout", "carrier"), "scout", 2, 2, 2, max_messages=1,
    )


def test_codec_publishes_versioned_payload_contract():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    codec.publish_outputs((0.1, 0.2, 0.3, 0.4), tick=2)

    message = bus.read(recipient_id="carrier", tick=2)[0]
    assert message.payload_contract == codec.payload_contract


def test_bus_snapshot_round_trip_preserves_payload_contract():
    bus = TeamCommunicationBus()
    codec = _codec(bus)
    codec.publish_outputs((0.1, 0.2, 0.3, 0.4), tick=2)

    # Módulo 24: o round-trip de persistência usa o snapshot interno.
    restored = TeamCommunicationBus.from_snapshot(bus._snapshot_unfiltered())
    message = restored.read(recipient_id="carrier", tick=2)[0]
    assert message.payload_contract == codec.payload_contract


def test_codec_rejects_a_different_payload_contract_before_decoding():
    bus = TeamCommunicationBus()
    bus.publish(
        sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4),
        payload_contract={
            "id": "other", "version": 1, "width": 2,
            "semantics": "outro significado",
            "dimensions": ["other_signal_0", "other_signal_1"],
        },
    )

    with pytest.raises(ValueError, match="Contrato semântico"):
        _codec(bus).encode_observation((0.0, 0.0), tick=2)


def test_message_without_contract_is_refused_at_publish():
    # Módulo 08: o caminho legado (mensagem sem contrato, decodificada
    # silenciosamente) foi fechado. Publicar sem contrato é recusado no bus.
    bus = TeamCommunicationBus()
    with pytest.raises(ValueError, match="payload_contract é obrigatório"):
        bus.publish(sender_id="carrier", recipient_id="scout", tick=2, payload=(0.3, 0.4))


def test_v1_bus_snapshot_with_legacy_message_is_refused():
    # Módulo 08: snapshots v1 com mensagem sem contrato não carregam mais.
    snapshot = {
        "schema_version": 1, "capacity": 8, "default_ttl_ticks": 1,
        "sequence": 1, "dropped_capacity": 0,
        "messages": [{
            "sequence": 1, "sender_id": "carrier", "recipient_id": "scout",
            "channel": "default", "payload": [0.3, 0.4],
            "created_tick": 2, "expires_tick": 3,
        }],
    }
    with pytest.raises(ValueError, match="payload_contract é obrigatório"):
        TeamCommunicationBus.from_snapshot(snapshot)
