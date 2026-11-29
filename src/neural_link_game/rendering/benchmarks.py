"""Benchmark do custo de emissão de comandos do renderer, mais a física (interface).

python -m neural_link_game.rendering.benchmarks --entities 100 --steps 300 --frames 30
"""
import argparse
from dataclasses import asdict
from time import perf_counter

from neural_link_game.core.coordinates import Vector2
from neural_link_game.lab.benchmarks import BenchmarkResult, BenchmarkSuite, write_report
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.rendering.grid import Grid2D
from neural_link_game.rendering.world_renderer import TkWorldRenderer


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


class RenderBenchmarkSuite(BenchmarkSuite):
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
    parser = argparse.ArgumentParser(description="Benchmarks de física e renderer do NeuralLinkGame")
    parser.add_argument("--entities", type=int, default=100)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    if args.entities < 1 or args.steps < 1 or args.frames < 1:
        parser.error("entities, steps e frames devem ser positivos.")
    suite = RenderBenchmarkSuite()
    report = {
        "warning": "Resultados são medidos somente quando este comando for executado.",
        "benchmarks": [
            asdict(suite.physics(args.entities, args.steps)),
            asdict(suite.renderer_commands(args.entities, args.frames)),
        ],
    }
    print(write_report(report, args.output))


if __name__ == "__main__":
    main()
