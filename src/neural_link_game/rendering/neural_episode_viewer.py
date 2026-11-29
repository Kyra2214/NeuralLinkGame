"""Visualização em tempo real de um episódio controlado por cérebro neural."""

from pathlib import Path

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.brain import NeuralNetwork
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.rendering.window import TkGameWindow
from neural_link_game.rendering.world_renderer import TkWorldRenderer


class NeuralEpisodeViewer:
    """Executa um episódio neural com pausa, passo único e reinício."""

    def __init__(
        self,
        phase: PhaseDocument,
        brain: NeuralNetwork,
        config: SimulationConfig | None = None,
        *,
        brain_id: str | None = None,
        width: int = 1100,
        height: int = 760,
    ) -> None:
        self.phase = phase
        self.config = config or SimulationConfig()
        self.episode = EpisodeRunner(phase, self.config)
        self.episode.attach_brain(brain, brain_id=brain_id)
        self.paused = False
        self._accumulator = 0.0
        self._fixed_delta = self.config.fixed_delta_seconds

        zoom_x = width * 0.82 / phase.world_width
        zoom_y = height * 0.82 / phase.world_height
        zoom = min(zoom_x, zoom_y)
        self.camera = Camera2D(
            width,
            height,
            position=Vector2(phase.world_width / 2, phase.world_height / 2),
            zoom=zoom,
        )
        self.window = TkGameWindow(
            f"NeuralLinkGame | {phase.name}",
            width,
            height,
            self._on_frame,
            target_fps=60,
        )
        self.renderer = TkWorldRenderer(self.window.canvas, self.camera)
        self.window.bind_key("<space>", self._toggle_pause)
        self.window.bind_key("<Right>", self._step_once)
        self.window.bind_key("<r>", self._reset)
        self.window.bind_key("<R>", self._reset)
        self.renderer.sensor_painter.show_readout = True
        self.window.bind_key("<s>", self._toggle_sensors)
        self.window.bind_key("<S>", self._toggle_sensors)

    def _toggle_sensors(self, _event=None) -> None:
        self.renderer.toggle_sensors()
        self.renderer.render(self.episode.world)
        self._draw_overlay()

    def run(self) -> None:
        self.renderer.render(self.episode.world)
        self._draw_overlay()
        self.window.run()

    def _on_frame(self, elapsed_seconds: float) -> None:
        if not self.paused and self.episode.status == "running":
            self._accumulator += min(max(elapsed_seconds, 0.0), self._fixed_delta * 8)
            steps = 0
            while (
                self._accumulator >= self._fixed_delta
                and self.episode.status == "running"
                and steps < 8
            ):
                self._step_brain()
                self._accumulator -= self._fixed_delta
                steps += 1
        self.renderer.render(self.episode.world)
        self._draw_overlay()

    def _step_brain(self) -> None:
        if self.episode.status != "running":
            return
        observation = self.episode.observe()
        action = self.episode.agent.brain.decide(observation)
        self.episode.step(action)

    def _toggle_pause(self, _event=None) -> None:
        self.paused = not self.paused
        self._accumulator = 0.0

    def _step_once(self, _event=None) -> None:
        if self.paused:
            self._step_brain()
            self.renderer.render(self.episode.world)
            self._draw_overlay()

    def _reset(self, _event=None) -> None:
        self.episode.reset()
        self._accumulator = 0.0
        self.paused = True
        self.renderer.render(self.episode.world)
        self._draw_overlay()

    def _draw_overlay(self) -> None:
        metrics = self.episode.score_tracker.metrics
        brain = self.episode.agent.brain
        status = self.episode.status.upper()
        lines = [
            f"Fase: {self.phase.name}",
            f"Estado: {status} | Tick: {self.episode.world.tick}/{self.config.max_steps_per_episode}",
            f"Pontuação: {self.episode.score_tracker.score}",
            (
                f"Passos: {metrics.steps} | Distância: {metrics.distance_traveled:.2f} | "
                f"Colisões: {metrics.collisions}"
            ),
            (
                f"Erros explícitos: {metrics.wrong_paths} | Mortes: {metrics.deaths} | "
                f"Concluiu: {'sim' if metrics.completed else 'não'}"
            ),
            f"Rede: {brain.layer_sizes[0]} → {' → '.join(map(str, brain.layer_sizes[1:]))}",
            "SPACE: pausar/continuar | →: passo único (pausado) | R: reiniciar | "
            f"S: sensores ({'ligados' if self.renderer.show_sensors else 'desligados'})",
        ]
        if self.episode.reason:
            lines.append(f"Motivo do encerramento: {self.episode.reason}")
        self.window.canvas.create_text(
            12,
            12,
            anchor="nw",
            text="\n".join(lines),
            fill="#ffffff",
            font=("TkDefaultFont", 10, "bold"),
        )


def run_neural_viewer(
    phase: PhaseDocument,
    brain: NeuralNetwork,
    config: SimulationConfig | None = None,
) -> None:
    NeuralEpisodeViewer(phase, brain, config).run()
