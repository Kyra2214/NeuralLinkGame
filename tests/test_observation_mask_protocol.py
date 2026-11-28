"""Testes da aplicação de máscaras em protocolos controlados."""
import unittest

from neural_link_game.domain.observation import ObservationMask


class ObservationMaskProtocolTests(unittest.TestCase):
    def test_mask_serializes_fixed_and_stochastic_configuration(self):
        mask = ObservationMask(5, visible_indices=(0, 2, 4), dropout_probability=0.1, seed=8)
        self.assertEqual(mask.to_dict(), {
            "input_size": 5, "visible_indices": [0, 2, 4],
            "dropout_probability": 0.1, "seed": 8,
        })


if __name__ == "__main__":
    unittest.main()
