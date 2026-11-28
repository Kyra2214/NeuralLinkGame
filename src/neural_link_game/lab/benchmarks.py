"""Benchmarks reproduzíveis de física e custo de emissão do renderer.

Execute explicitamente apenas na fase de validação/benchmark:
python -m neural_link_game.lab.benchmarks --entities 100 --steps 300 --frames 30
"""
import argparse
from dataclasses import asdict, dataclass
import json
from time import perf_counter

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.world import World
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.rendering.grid import Grid2D
from neural_link_game.rendering.world_renderer import TkWorldRenderer


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    name: str
    workload: dict[str, int]
    elapsed_seconds: float
    operations_per_second: float
    details: dict[str, float | int]


class _CountingCanvas:
    def __init__(self, width: int = 1280, height: int = 720) -> None:
        self.width = width
        self.height = height
        self.operations = 0

    def winfo_width(self):
        return self.width

    def winfo_height(self):
        return self.height

    def delete(self, *_args):
        self.operations = 0

    def create_line(self, *_args, **_kwargs):
        self.operations += 1

    def create_polygon(self, *_args, **_kwargs):
        self.operations += 1

    def create_oval(self, *_args, **_kwargs):
        self.operations += 1

    def create_text(self, *_args, **_kwargs):
        self.operations += 1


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

    def renderer_commands(self, entity_count: int, frames: int) -> BenchmarkResult:
        world = self._world(entity_count)
        canvas = _CountingCanvas()
        camera = Camera2D(1280, 720, position=Vector2(20.0, 20.0), zoom=12.0)
        renderer = TkWorldRenderer(canvas, camera, Grid2D())
        started = perf_counter()
        operations = 0
        for _ in range(frames):
            renderer.render(world)
            operations += canvas.operations
        elapsed = perf_counter() - started
        return BenchmarkResult(
            "renderer_command_emission",
            {"entities": entity_count, "frames": frames},
            elapsed,
            (frames / elapsed) if elapsed else 0.0,
            {"canvas_commands": operations, "commands_per_frame": operations / frames},
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmarks do NeuralLinkGame")
    parser.add_argument("--entities", type=int, default=100)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    if args.entities < 1 or args.steps < 1 or args.frames < 1:
        parser.error("entities, steps e frames devem ser positivos.")
    suite = BenchmarkSuite()
    report = {
        "warning": "Resultados são medidos somente quando este comando for executado.",
        "benchmarks": [
            asdict(suite.physics(args.entities, args.steps)),
            asdict(suite.renderer_commands(args.entities, args.frames)),
        ],
    }
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        from pathlib import Path
        destination = Path(args.output).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
