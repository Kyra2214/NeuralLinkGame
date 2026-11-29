"""Visualização em grade de uma população treinando no mesmo desafio."""

import time
from typing import Any

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.evolution.population import Population
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.rendering.world_renderer import TkWorldRenderer


_AGENT_COLORS = (
    "#4da3ff",
    "#ff9f43",
    "#55c271",
    "#d77bff",
    "#ff6b6b",
    "#45c4b0",
    "#e4c84a",
    "#f28ab2",
    "#9aa7ff",
    "#b6d66b",
)


class PopulationViewer:
    """Mostra cada episódio isolado em um painel sincronizado."""

    def __init__(
        self,
        population: Population,
        *,
        columns: int = 3,
        panel_width: int = 390,
        panel_height: int = 270,
        parallel: bool = False,
    ) -> None:
        if columns < 1 or panel_width < 160 or panel_height < 140:
            raise ValueError("Dimensões do painel e número de colunas inválidos.")
        try:
            import tkinter as tk
            from tkinter import ttk
        except ImportError as exc:
            raise RuntimeError("Tkinter não está disponível nesta instalação do Python.") from exc

        self._tk = tk
        self.population = population
        self.runner = PopulationRunner(population)
        self.parallel = parallel
        self.columns = columns
        self.panel_width = panel_width
        self.panel_height = panel_height
        self.paused = False
        self._accumulator = 0.0
        self._last_frame = time.perf_counter()
        self._fixed_delta = population.members[0].episode.config.fixed_delta_seconds

        self.root = tk.Tk()
        from neural_link_game.rendering.tk_theme import COLORS, apply_tk_theme
        apply_tk_theme(self.root, ttk)
        self.root.title(f"NeuralLinkGame | População {population.population_id}")
        rows = (population.size + columns - 1) // columns
        self.root.geometry(f"{columns * panel_width}x{rows * (panel_height + 30) + 70}")
        toolbar = tk.Label(
            self.root,
            text=(
                "SPACE: pausar/continuar | →: passo único (pausado) | R: reiniciar | "
                "S: sensores do indivíduo selecionado"
            ),
            anchor="w",
            background=COLORS["panel"],
            foreground=COLORS["text"],
        )
        toolbar.pack(fill=tk.X, padx=8, pady=6)
        self.grid = tk.Frame(self.root, background=COLORS["panel"])
        self.grid.pack(fill=tk.BOTH, expand=True)

        self.selected_member_id = population.members[0].member_id
        self._panels: list[tuple[Any, Any, TkWorldRenderer, Any]] = []
        for index, member in enumerate(population.members):
            row, column = divmod(index, columns)
            panel = tk.LabelFrame(
                self.grid,
                text=member.member_id,
                padx=3,
                pady=3,
                background=COLORS["panel"],
                foreground=COLORS["text"],
            )
            panel.grid(row=row, column=column, padx=4, pady=4, sticky="nsew")
            canvas = tk.Canvas(
                panel,
                width=panel_width,
                height=panel_height,
                background=COLORS["ink"],
                highlightthickness=0,
            )
            canvas.pack(fill=tk.BOTH, expand=True)
            phase = member.episode.phase
            zoom = min(
                (panel_width - 30) / phase.world_width,
                (panel_height - 30) / phase.world_height,
            )
            camera = Camera2D(
                panel_width,
                panel_height,
                position=Vector2(phase.world_width / 2, phase.world_height / 2),
                zoom=zoom,
            )
            renderer = TkWorldRenderer(canvas, camera)
            visual = member.episode.agent.get_component(CircleVisual)
            visual.color = _AGENT_COLORS[index % len(_AGENT_COLORS)]
            panel.bind(
                "<Button-1>",
                lambda _event, member_id=member.member_id: self.select_member(member_id),
            )
            canvas.bind(
                "<Button-1>",
                lambda _event, member_id=member.member_id: self.select_member(member_id),
            )
            self._panels.append((member, canvas, renderer, panel))

        for column in range(columns):
            self.grid.grid_columnconfigure(column, weight=1)
        self.root.bind("<space>", self._toggle_pause)
        self.root.bind("<Right>", self._step_once)
        self.root.bind("<r>", self._reset)
        self.root.bind("<R>", self._reset)
        self.sensors_visible = False
        self.root.bind("<s>", self._toggle_sensors)
        self.root.bind("<S>", self._toggle_sensors)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def run(self) -> None:
        self._render_all()
        self._last_frame = time.perf_counter()
        self.root.after(16, self._on_frame)
        self.root.mainloop()

    def _on_frame(self) -> None:
        now = time.perf_counter()
        elapsed = max(0.0, now - self._last_frame)
        self._last_frame = now
        if not self.paused and self.population.active_members:
            self._accumulator += min(elapsed, self._fixed_delta * 8)
            steps = 0
            while (
                self._accumulator >= self._fixed_delta
                and self.population.active_members
                and steps < 8
            ):
                self.runner.step_all(parallel=self.parallel)
                self._accumulator -= self._fixed_delta
                steps += 1
        self._render_all()
        self.root.after(16, self._on_frame)

    def select_member(self, member_id: str) -> None:
        if not any(member.member_id == member_id for member in self.population.members):
            raise KeyError(f"Indivíduo inexistente na população: {member_id}")
        self.selected_member_id = member_id
        self._render_all()

    def _close(self) -> None:
        self.runner.close()
        self.root.destroy()

    def _toggle_sensors(self, _event=None) -> None:
        """Mostra os sensores somente do indivíduo selecionado."""
        self.sensors_visible = not self.sensors_visible
        self._render_all()

    def _toggle_pause(self, _event=None) -> None:
        self.paused = not self.paused
        self._accumulator = 0.0

    def _step_once(self, _event=None) -> None:
        if self.paused and self.population.active_members:
            self.runner.step_all(parallel=self.parallel)
            self._render_all()

    def _reset(self, _event=None) -> None:
        self.runner.reset()
        self._accumulator = 0.0
        self.paused = True
        self._render_all()

    def _render_all(self) -> None:
        for member, canvas, renderer, panel in self._panels:
            panel.configure(
                relief="solid" if member.member_id == self.selected_member_id else "groove",
                borderwidth=3 if member.member_id == self.selected_member_id else 1,
            )
            renderer.show_sensors = (
                self.sensors_visible and member.member_id == self.selected_member_id
            )
            renderer.render(member.episode.world)
            metrics = member.episode.score_tracker.metrics
            lines = [
                f"{member.status.upper()} | tick {member.episode.world.tick}",
                f"Score {member.episode.score_tracker.score} | steps {metrics.steps}",
                (
                    f"distance {metrics.distance_traveled:.1f} | "
                    f"collisions {metrics.collisions}"
                ),
                f"history {len(member.history)} | generation {member.generation}",
            ]
            canvas.create_text(
                7,
                7,
                anchor="nw",
                text="\n".join(lines),
                fill="#ffffff",
                font=("TkDefaultFont", 9, "bold"),
            )
        summary = self.population.summary()
        self.root.title(
            f"NeuralLinkGame | {self.population.population_id} | "
            f"ativos {summary['active']} | concluídos {summary['completed']} | "
            f"falharam {summary['failed']} | eliminados {summary['eliminated']} | "
            f"selecionado {self.selected_member_id}"
        )


def run_population_viewer(
    population: Population,
    *,
    parallel: bool = False,
) -> None:
    PopulationViewer(population, parallel=parallel).run()
