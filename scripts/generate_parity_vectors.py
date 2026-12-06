"""Gera vetores de referência Python para a paridade numérica Kotlin/Python.

Uso: python scripts/generate_parity_vectors.py [--check]

Os vetores usam pesos explícitos (não dependem do PRNG do Python), de modo que
uma implementação Kotlin possa reproduzi-los sem imitar `random.Random`.
`--check` falha se o arquivo versionado divergir do gerado.
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neural_link_game.core.coordinates import Transform2D, Vector2  # noqa: E402
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig  # noqa: E402
from neural_link_game.domain.sensors import RaySensor  # noqa: E402

OUTPUT_DIR = ROOT / "tests" / "fixtures" / "parity"
OUTPUT = OUTPUT_DIR / "mlp_vectors.json"
RAY_OUTPUT = OUTPUT_DIR / "ray_vectors.json"
TOPOLOGIES = ((3, (), 2), (4, (3,), 2), (6, (5, 4), 3))
ACTIVATIONS = ("tanh", "relu", "sigmoid", "linear")
CASES_PER_TOPOLOGY = 3


def _lcg(state: int):
    """Gerador congruencial simples, trivial de reproduzir em Kotlin."""
    while True:
        state = (state * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        yield (state >> 11) / float(1 << 53) * 2.0 - 1.0


def build() -> dict:
    cases = []
    stream = _lcg(20261205)
    for inputs_size, hidden, outputs_size in TOPOLOGIES:
        for activation in ACTIVATIONS:
            sizes = [inputs_size, *hidden, outputs_size]
            weights = [
                [[round(next(stream) * 0.8, 6) for _ in range(sizes[i])] for _ in range(sizes[i + 1])]
                for i in range(len(sizes) - 1)
            ]
            biases = [[round(next(stream) * 0.3, 6) for _ in range(sizes[i + 1])] for i in range(len(sizes) - 1)]
            network = NeuralNetwork(
                NeuralNetworkConfig(inputs_size, hidden, outputs_size, activation, activation),
                weights=weights,
                biases=biases,
            )
            samples = []
            for _ in range(CASES_PER_TOPOLOGY):
                values = [round(next(stream), 6) for _ in range(inputs_size)]
                outputs = list(network.forward(values))
                assert all(math.isfinite(v) for v in outputs)
                samples.append({"inputs": values, "outputs": outputs})
            cases.append({
                "input_size": inputs_size,
                "hidden_sizes": list(hidden),
                "output_size": outputs_size,
                "hidden_activation": activation,
                "output_activation": activation,
                "weights": weights,
                "biases": biases,
                "samples": samples,
            })
    return {
        "schema": "nlg-parity-mlp-v1",
        "tolerance_absolute": 1e-12,
        "note": "Pesos explícitos; outputs são a referência Python (float64).",
        "cases": cases,
    }


def build_rays() -> dict:
    """Interseção raio-círculo e raio-retângulo (o `None` vira null)."""
    stream = _lcg(77031205)
    sensor = RaySensor(ray_count=1, max_distance=10.0, field_of_view_degrees=0.0)

    def point(scale: float) -> list[float]:
        return [round(next(stream) * scale, 6), round(next(stream) * scale, 6)]

    def aim(origin: list[float], target: list[float], spread: float) -> list[float]:
        angle = math.atan2(target[1] - origin[1], target[0] - origin[0]) + next(stream) * spread
        return [round(math.cos(angle), 6), round(math.sin(angle), 6)]

    circles = []
    for _ in range(40):
        origin, center = point(4.0), point(5.0)
        direction = aim(origin, center, 0.5)
        radius = round(abs(next(stream)) * 1.5 + 0.1, 6)
        result = sensor._ray_circle(Vector2(*origin), Vector2(*direction), Vector2(*center), radius)
        circles.append({"origin": origin, "direction": direction, "center": center,
                        "radius": radius, "distance": result})
    rectangles = []
    for _ in range(40):
        origin, position = point(4.0), point(5.0)
        direction = aim(origin, position, 0.4)
        rotation = round(next(stream) * math.pi, 6)
        scale = [round(abs(next(stream)) * 0.8 + 0.6, 6), round(abs(next(stream)) * 0.8 + 0.6, 6)]
        width, height = round(abs(next(stream)) * 2.0 + 0.3, 6), round(abs(next(stream)) * 2.0 + 0.3, 6)
        bounds = [-width / 2, -height / 2, width / 2, height / 2]
        transform = Transform2D(position=Vector2(*position), rotation_radians=rotation, scale=Vector2(*scale))
        result = sensor._ray_rectangle(Vector2(*origin), Vector2(*direction), transform, tuple(bounds))
        rectangles.append({"origin": origin, "direction": direction, "position": position,
                           "rotation_radians": rotation, "scale": scale, "bounds": bounds,
                           "max_distance": sensor.max_distance, "distance": result})
    return {"schema": "nlg-parity-ray-v1", "tolerance_absolute": 1e-12,
            "note": "distance null = sem interseção; direções unitárias arredondadas, apontadas ao alvo com ruído angular.",
            "circles": circles, "rectangles": rectangles}


def main() -> int:
    outputs = {
        OUTPUT: json.dumps(build(), indent=1, sort_keys=True) + "\n",
        RAY_OUTPUT: json.dumps(build_rays(), indent=1, sort_keys=True) + "\n",
    }
    if "--check" in sys.argv:
        for path, text in outputs.items():
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                print(f"Vetores de paridade divergem: {path.name}; regenere com o script.")
                return 1
        print("Vetores de paridade em dia.")
        return 0
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8")
        print(f"Gravado {path} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
