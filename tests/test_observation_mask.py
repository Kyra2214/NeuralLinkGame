"""Testes de observabilidade parcial. Reservados à validação final."""
import unittest

from neural_link_game.lab.observation import ObservationMask


class ObservationMaskTests(unittest.TestCase):
    def test_fixed_visibility_masks_hidden_sensor_values(self):
        mask = ObservationMask(4, visible_indices=(0, 2), seed=7)
        result = mask.apply((1, 2, 3, 4), tick=10, member_id="agent")
        self.assertEqual(result, (1.0, 0.0, 3.0, 0.0))

    def test_dropout_is_reproducible_per_member_and_tick(self):
        mask = ObservationMask(8, dropout_probability=0.5, seed=21)
        first = mask.apply(tuple(float(i) for i in range(8)), tick=4, member_id="agent")
        second = mask.apply(tuple(float(i) for i in range(8)), tick=4, member_id="agent")
        self.assertEqual(first, second)

    def test_rejects_indices_outside_observation(self):
        with self.assertRaises(ValueError):
            ObservationMask(3, visible_indices=(3,))


if __name__ == "__main__":
    unittest.main()
