"""Benchmarks reproduzíveis da física (núcleo, sem dependência de interface).

Execute explicitamente apenas na fase de validação/benchmark:
python -m neural_link_game.lab.benchmarks --entities 100 --steps 300

O custo de emissão de comandos do renderer fica em ``neural_link_game.rendering.benchmarks``.
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from time import perf_counter

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.world import World


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    name: str
    workload: dict[str, int]
    elapsed_seconds: float
    operations_per_second: float
    details: dict[str, float | int]


class BenchmarkSuite:
    @staticmethod
    def _world(entity_count: int) -> World:
        world = World()
        columns = max(1, int(entity_count ** 0.5))
        for index in range(entity_count):
            x = (index % columns) * 3.0
            y = (index // columns) * 3.0
            world.add_entity(ModularIndividual.create_circle(
                f"agent-{index:05d}",
                transform=Transform2D(position=Vector2(x, y)),
                collider_radius=0.45,
            ))
        return world

    def physics(self, entity_count: int, steps: int) -> BenchmarkResult:
        world = self._world(entity_count)
        physics = PhysicsSystem()
        started = perf_counter()
        for _ in range(steps):
            physics.update(world, 1.0 / 60.0)
        elapsed = perf_counter() - started
        return BenchmarkResult(
            "physics_broadphase",
            {"entities": entity_count, "steps": steps},
            elapsed,
            (entity_count * steps / elapsed) if elapsed else 0.0,
            {
                "candidate_pairs_last_step": physics.last_candidate_pairs,
                "possible_pairs_last_step": physics.last_possible_pairs,
                "candidate_ratio_last_step": (
                    physics.last_candidate_pairs / physics.last_possible_pairs
                    if physics.last_possible_pairs else 0.0
                ),
            },
        )


def write_report(report: dict, output: str) -> str:
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if output:
        destination = Path(output).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(encoded + "\n", encoding="utf-8")
    return encoded


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmarks de física do NeuralLinkGame")
    parser.add_argument("--entities", type=int, default=100)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    if args.entities < 1 or args.steps < 1:
        parser.error("entities e steps devem ser positivos.")
    report = {
        "warning": "Resultados são medidos somente quando este comando for executado.",
        "benchmarks": [asdict(BenchmarkSuite().physics(args.entities, args.steps))],
    }
    print(write_report(report, args.output))


if __name__ == "__main__":
    main()
