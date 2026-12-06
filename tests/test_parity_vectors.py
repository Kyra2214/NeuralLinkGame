"""Vetores de paridade numérica (referência Python para o futuro port Kotlin)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import RaySensor

ROOT = Path(__file__).resolve().parents[1]
VECTORS = ROOT / "tests" / "fixtures" / "parity" / "mlp_vectors.json"
RAY_VECTORS = ROOT / "tests" / "fixtures" / "parity" / "ray_vectors.json"


class ParityVectorTests(unittest.TestCase):
    def test_vectors_replay_through_python_reference(self) -> None:
        data = json.loads(VECTORS.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "nlg-parity-mlp-v1")
        self.assertEqual(len(data["cases"]), 12)
        for case in data["cases"]:
            network = NeuralNetwork(
                NeuralNetworkConfig(
                    case["input_size"], tuple(case["hidden_sizes"]), case["output_size"],
                    case["hidden_activation"], case["output_activation"],
                ),
                weights=case["weights"],
                biases=case["biases"],
            )
            for sample in case["samples"]:
                actual = network.forward(sample["inputs"])
                for left, right in zip(actual, sample["outputs"]):
                    self.assertAlmostEqual(left, right, delta=data["tolerance_absolute"])

    def test_ray_vectors_replay_and_cover_hits_and_misses(self) -> None:
        data = json.loads(RAY_VECTORS.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "nlg-parity-ray-v1")
        sensor = RaySensor(ray_count=1, max_distance=10.0, field_of_view_degrees=0.0)
        tolerance = data["tolerance_absolute"]

        def check(expected, actual) -> None:
            if expected is None:
                self.assertIsNone(actual)
            else:
                self.assertIsNotNone(actual)
                self.assertAlmostEqual(actual, expected, delta=tolerance)

        for case in data["circles"]:
            check(case["distance"], sensor._ray_circle(
                Vector2(*case["origin"]), Vector2(*case["direction"]),
                Vector2(*case["center"]), case["radius"]))
        for case in data["rectangles"]:
            transform = Transform2D(
                position=Vector2(*case["position"]),
                rotation_radians=case["rotation_radians"],
                scale=Vector2(*case["scale"]),
            )
            check(case["distance"], sensor._ray_rectangle(
                Vector2(*case["origin"]), Vector2(*case["direction"]),
                transform, tuple(case["bounds"])))
        for group in ("circles", "rectangles"):
            hits = [case["distance"] is not None for case in data[group]]
            self.assertTrue(any(hits) and not all(hits), group)

    def test_committed_vectors_match_generator(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "generate_parity_vectors.py"), "--check"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
