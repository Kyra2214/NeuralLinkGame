"""Testes do codec neural cooperativo. Reservados à validação final."""
import unittest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec


class CooperativeDecisionCodecTests(unittest.TestCase):
    def test_observation_has_fixed_width_and_sender_encoding(self):
        bus = TeamCommunicationBus()
        codec = CooperativeDecisionCodec(
            bus, ("scout", "carrier"), "carrier",
            local_input_size=3, action_size=2, message_payload_size=2, max_messages=2,
        )
        bus.publish(sender_id="scout", recipient_id="carrier", tick=5, payload=(0.5, -0.25), payload_contract=codec.payload_contract)
        values = codec.encode_observation((1, 2, 3), tick=5)
        self.assertEqual(len(values), codec.input_size)
        self.assertEqual(values[:3], (1.0, 2.0, 3.0))
        self.assertEqual(values[3:6], (0.0, 0.5, -0.25))

    def test_outputs_split_action_and_publish_message(self):
        bus = TeamCommunicationBus()
        codec = CooperativeDecisionCodec(
            bus, ("scout", "carrier"), "scout",
            local_input_size=3, action_size=2, message_payload_size=2,
        )
        action = codec.publish_outputs((0.1, -0.2, 0.7, 0.8), tick=9)
        self.assertEqual(action, (0.1, -0.2))
        message = bus.read(recipient_id="carrier", tick=9)[0]
        self.assertEqual(message.payload, (0.7, 0.8))

    def test_role_is_encoded_as_fixed_one_hot_input(self):
        codec = CooperativeDecisionCodec(
            None, ("scout", "carrier"), "carrier",
            local_input_size=2, action_size=2, message_payload_size=0,
            max_messages=0, role_id="carrier",
            role_vocabulary=("scout", "carrier"),
        )
        values = codec.encode_observation((0.25, -0.5), tick=0)
        self.assertEqual(values, (0.25, -0.5, 0.0, 1.0))
        self.assertEqual(codec.input_size, 4)
        self.assertEqual(codec.output_size, 2)

    def test_rejects_incompatible_network_dimensions(self):
        codec = CooperativeDecisionCodec(
            TeamCommunicationBus(), ("a",), "a", 2, 2, 1,
        )
        with self.assertRaises(ValueError):
            codec.encode_observation((1.0,), tick=0)
        with self.assertRaises(ValueError):
            codec.publish_outputs((1.0, 2.0), tick=0)


if __name__ == "__main__":
    unittest.main()
