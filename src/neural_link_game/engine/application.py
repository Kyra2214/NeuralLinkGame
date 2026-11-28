"""Composição da janela, runner e renderer para a execução visual mínima."""

from collections.abc import Callable
from typing import Any

from neural_link_game.core.coordinates import Vector2
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.engine.objectives import ObjectiveSystem
from neural_link_game.engine.runner import SimulationRunner, WorldUpdate
from neural_link_game.engine.world import World
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.rendering.grid import Grid2D
from neural_link_game.rendering.window import TkGameWindow
from neural_link_game.rendering.world_renderer import TkWorldRenderer


class WorldApplication:
    def __init__(
        self,
        world: World,
        *,
        title: str = "NeuralLinkGame",
        width: int = 960,
        height: int = 640,
        camera_position: Vector2 = Vector2(),
        fixed_delta_seconds: float = 1.0 / 60.0,
        update: WorldUpdate | None = None,
        physics: PhysicsSystem | None = None,
        scenario_system: ScenarioSystem | None = None,
        objective_system: ObjectiveSystem | None = None,
        grid: Grid2D | None = None,
        overlay: Callable[[Any], None] | None = None,
        parent=None,
    ) -> None:
        self.world = world
        self._user_update = update
        self._physics = physics
        self._scenario_system = scenario_system
        self._objective_system = objective_system
        self.runner = SimulationRunner(
            world,
            fixed_delta_seconds,
            update=self._update_world,
        )
        self._width = width
        self._height = height
        self._camera = Camera2D(width, height, position=camera_position)
        self._grid = grid or Grid2D()
        self._overlay = overlay
        self._window = TkGameWindow(
            title,
            width,
            height,
            self._on_frame,
            self.runner.stop,
            parent=parent,
        )
        self._renderer = TkWorldRenderer(
            self._window.canvas,
            self._camera,
            self._grid,
        )

    def run(self) -> None:
        self.runner.start()
        self._renderer.render(self.world)
        self._draw_overlay()
        self._window.run()

    def pause(self) -> None:
        self.runner.pause()

    def resume(self) -> None:
        self.runner.resume()

    def step_once(self) -> None:
        self.runner.step_once()
        self._renderer.render(self.world)
        self._draw_overlay()

    def reset(self) -> None:
        self.runner.reset()
        if self._physics is not None:
            self._physics.reset()
        if self._objective_system is not None:
            self._objective_system.reset(self.world)
        self._renderer.render(self.world)
        self._draw_overlay()

    def close(self) -> None:
        self._window.close()

    def bind_key(self, sequence: str, callback) -> None:
        self._window.bind_key(sequence, callback)

    def _update_world(self, world: World, delta_seconds: float) -> None:
        if self._user_update is not None:
            self._user_update(world, delta_seconds)
        if self._scenario_system is not None:
            self._scenario_system.update(world, delta_seconds)
        if self._physics is not None:
            self._physics.update(world, delta_seconds)
        if self._objective_system is not None:
            self._objective_system.update(world, delta_seconds)

    def _on_frame(self, elapsed_seconds: float) -> None:
        self.runner.advance_frame(elapsed_seconds)
        self._renderer.render(self.world)
        self._draw_overlay()

    def _draw_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay(self._window.canvas)
