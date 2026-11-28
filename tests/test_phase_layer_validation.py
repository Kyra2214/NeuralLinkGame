"""Regressões da validação de camadas e agrupamentos. Não executadas."""
import unittest
from neural_link_game.domain.phase import PhaseLayer, PhaseEntity


class PhaseLayerValidationTests(unittest.TestCase):
    def test_layer_without_group_is_valid(self):
        layer = PhaseLayer("default", "Default")
        self.assertEqual(layer.layer_id, "default")

    def test_entity_rejects_blank_group_id(self):
        with self.assertRaises(ValueError):
            PhaseEntity("entity-1", "wall", group_id="   ")


if __name__ == "__main__":
    unittest.main()
