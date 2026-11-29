"""Editor visual inicial de fases, baseado em Tkinter."""

from __future__ import annotations

import json
from copy import deepcopy
from math import cos, hypot, pi, radians, sin
from uuid import uuid4

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.domain.objectives import ObjectiveGraph
from neural_link_game.domain.sensors import (
    build_sensors_from_config,
    default_agent_sensor_config,
)
from neural_link_game.editor.elements import ElementCatalog
from neural_link_game.editor.model import PhaseEditorModel
from neural_link_game.editor.library import PhaseTemplateRepository, PrefabLibrary
from neural_link_game.editor.library_ui import PhaseLibraryWindow
from neural_link_game.editor.validation import PhaseValidator
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.rendering.camera import Camera2D
from neural_link_game.editor.renderer import TkPhaseRenderer
from neural_link_game.rendering.tk_theme import (
    COLORS, apply_listbox_theme, apply_text_theme, apply_tk_theme,
)


class TkPhaseEditor:
    def __init__(
        self,
        repository: FilePhaseRepository,
        model: PhaseEditorModel | None = None,
        *,
        title: str = "NeuralLinkGame | Phase Editor",
    ) -> None:
        try:
            import tkinter as tk
            from tkinter import messagebox, simpledialog, ttk
        except ImportError as exc:
            raise RuntimeError("Tkinter não está disponível nesta instalação do Python.") from exc

        self.tk = tk
        self.ttk = ttk
        self.messagebox = messagebox
        self.simpledialog = simpledialog
        self.repository = repository
        self.templates = PhaseTemplateRepository(repository.root)
        self.prefabs = PrefabLibrary(repository.root)
        self.model = model or PhaseEditorModel()
        self.catalog = ElementCatalog()
        self.validator = PhaseValidator(self.catalog)
        self.mode = "select"
        self._drag_origin: Vector2 | None = None
        self._preview_delta = Vector2()
        self._pan_origin: tuple[int, int] | None = None
        self._pan_last: tuple[int, int] | None = None
        self._path_start: Vector2 | None = None
        self._path_entity_type = "path"
        self._route_entity_id: str | None = None
        self._route_points: list[Vector2] = []
        self.selected_cell: tuple[int, int] | None = None

        self.root = tk.Tk()
        self.style = apply_tk_theme(self.root, ttk)
        self.root.title(title)
        self.root.geometry("1280x800")
        self._build_layout()

        self.camera = Camera2D(
            800,
            600,
            position=Vector2(self.model.phase.world_width / 2, self.model.phase.world_height / 2),
            zoom=32.0,
        )
        self.renderer = TkPhaseRenderer(self.canvas, self.camera)
        self._bind_events()
        self._refresh_layers()
        self._refresh_properties()
        self._render()

    def run(self) -> None:
        self.root.mainloop()

    def _build_layout(self) -> None:
        tk, ttk = self.tk, self.ttk
        toolbar = ttk.Frame(self.root, padding=6)
        toolbar.grid(row=0, column=0, columnspan=3, sticky="ew")
        ttk.Button(toolbar, text="Selecionar", command=self._select_mode).pack(side="left", padx=2)
        self.entity_type_var = tk.StringVar(value="start")
        ttk.Combobox(
            toolbar,
            textvariable=self.entity_type_var,
            values=tuple(item.entity_type for item in self.catalog.list()),
            width=12,
            state="readonly",
        ).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Posicionar", command=self._place_mode).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Desenhar caminho", command=lambda: self._draw_path_mode("path")).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Desenhar parede", command=lambda: self._draw_path_mode("wall")).pack(side="left", padx=2)
        self.snap_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="Encaixar na grade", variable=self.snap_var, command=self._sync_snap).pack(side="left", padx=8)
        ttk.Button(toolbar, text="Desfazer", command=self._undo).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Refazer", command=self._redo).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Novo", command=self._new_phase).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Abrir", command=self._open_phase).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Salvar", command=self._save_phase).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Objetivos", command=self._open_objectives_editor).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Validar", command=self._validate_phase).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Biblioteca", command=self._open_library).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Salvar template", command=self._save_template).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Abrir template", command=self._open_template).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Salvar prefab", command=self._save_prefab).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Inserir prefab", command=self._insert_prefab).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Sensores do agente", command=self._edit_agent_sensors).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Testar fase", command=self._test_phase).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Ajuda", command=self._show_help).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Laboratório", command=self._open_lab).pack(side="left", padx=2)

        left = ttk.Frame(self.root, padding=6)
        left.grid(row=1, column=0, sticky="ns")
        ttk.Label(left, text="Elementos").pack(anchor="w")
        for definition in self.catalog.list():
            item_frame = ttk.Frame(left)
            item_frame.pack(fill="x", pady=1)
            tk.Label(item_frame, text="  ", background=definition.preview_color, width=2).pack(side="left", padx=(0, 4))
            ttk.Button(
                item_frame,
                text=definition.label,
                command=lambda value=definition.entity_type: self._choose_and_place(value),
            ).pack(side="left", fill="x", expand=True)
        ttk.Separator(left).pack(fill="x", pady=8)
        ttk.Label(left, text="Camadas").pack(anchor="w")
        self.layers_list = tk.Listbox(left, height=9, exportselection=False)
        apply_listbox_theme(self.layers_list)
        self.layers_list.pack(fill="x", pady=4)
        self.layers_list.bind("<<ListboxSelect>>", self._on_layer_selected)
        ttk.Button(left, text="Adicionar camada", command=self._add_layer).pack(fill="x", pady=2)
        ttk.Button(left, text="Mostrar/ocultar", command=self._toggle_layer_visibility).pack(fill="x", pady=2)
        ttk.Button(left, text="Bloquear/desbloquear", command=self._toggle_layer_lock).pack(fill="x", pady=2)
        ttk.Button(left, text="Agrupar seleção", command=self._group).pack(fill="x", pady=2)
        ttk.Button(left, text="Desagrupar", command=self._ungroup).pack(fill="x", pady=2)
        ttk.Separator(left).pack(fill="x", pady=8)
        ttk.Label(left, text="Hierarquia de entidades").pack(anchor="w")
        self.hierarchy_list = tk.Listbox(
            left, height=14, selectmode="extended", exportselection=False
        )
        apply_listbox_theme(self.hierarchy_list)
        self.hierarchy_list.pack(fill="both", expand=True, pady=4)
        self.hierarchy_list.bind("<<ListboxSelect>>", self._on_hierarchy_selected)
        ttk.Button(left, text="Alinhar centros X", command=lambda: self._align_selected("center_x")).pack(fill="x", pady=2)
        ttk.Button(left, text="Alinhar centros Y", command=lambda: self._align_selected("center_y")).pack(fill="x", pady=2)
        ttk.Button(left, text="Distribuir X", command=lambda: self._distribute_selected("x")).pack(fill="x", pady=2)
        ttk.Button(left, text="Distribuir Y", command=lambda: self._distribute_selected("y")).pack(fill="x", pady=2)

        center = ttk.Frame(self.root)
        center.grid(row=1, column=1, sticky="nsew")
        self.canvas = tk.Canvas(center, background=COLORS["ink"], highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        right = ttk.Frame(self.root, padding=8)
        right.grid(row=1, column=2, sticky="ns")
        ttk.Label(right, text="Propriedades", font=("TkDefaultFont", 11, "bold")).pack(anchor="w", pady=(0, 8))
        self.selection_label = ttk.Label(right, text="Nenhum elemento selecionado")
        self.selection_label.pack(anchor="w", pady=3)
        self.x_var = tk.StringVar(value="0")
        self.y_var = tk.StringVar(value="0")
        self.rotation_var = tk.StringVar(value="0")
        for label, variable in (("X", self.x_var), ("Y", self.y_var), ("Rotação (graus)", self.rotation_var)):
            ttk.Label(right, text=label).pack(anchor="w")
            ttk.Entry(right, textvariable=variable, width=24).pack(fill="x", pady=(0, 5))
        ttk.Label(right, text="Propriedades JSON").pack(anchor="w")
        self.properties_text = tk.Text(right, width=30, height=18, wrap="word")
        apply_text_theme(self.properties_text)
        self.properties_text.pack(fill="both", expand=True, pady=4)
        ttk.Button(right, text="Aplicar propriedades", command=self._apply_properties).pack(fill="x", pady=4)
        ttk.Button(right, text="Editar rota (JSON)", command=self._edit_patrol_route).pack(fill="x", pady=2)
        ttk.Button(right, text="Desenhar rota", command=self._draw_patrol_route).pack(fill="x", pady=2)
        ttk.Button(right, text="Editar gatilhos/regras", command=self._edit_rules).pack(fill="x", pady=2)

        self.status_var = tk.StringVar(value="Pronto")
        status = ttk.Label(self.root, textvariable=self.status_var, anchor="w", padding=5)
        status.grid(row=2, column=0, columnspan=3, sticky="ew")

        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(1, weight=1)

    def _bind_events(self) -> None:
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-2>", self._on_pan_start)
        self.canvas.bind("<ButtonPress-3>", self._finish_route_drawing)
        self.canvas.bind("<B2-Motion>", self._on_pan_drag)
        self.canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas.bind("<Button-4>", lambda event: self._zoom_at(event.x, event.y, 1.15))
        self.canvas.bind("<Button-5>", lambda event: self._zoom_at(event.x, event.y, 1 / 1.15))
        self.canvas.bind("<Configure>", lambda _event: self._render())
        self.root.bind("<Delete>", lambda _event: self._delete())
        self.root.bind("<r>", lambda _event: self._rotate())
        self.root.bind("<Control-z>", lambda _event: self._undo())
        self.root.bind("<Control-y>", lambda _event: self._redo())
        self.root.bind("<Control-c>", lambda _event: self._copy())
        self.root.bind("<Control-v>", lambda _event: self._paste())
        self.root.bind("<Control-d>", lambda _event: self._duplicate())

    def _on_press(self, event) -> None:
        world_point = self.camera.screen_to_world(Vector2(event.x, event.y))
        if self.mode == "draw_route":
            self._route_points.append(world_point)
            self.status_var.set(f"Rota: {len(self._route_points)} ponto(s). Botão direito para finalizar.")
            self._render()
            return
        if self.mode in {"draw_path", "draw_wall"}:
            if self._path_start is None:
                self._path_start = world_point
                self.status_var.set("Ponto inicial definido. Clique no ponto final.")
            else:
                try:
                    self.model.draw_path(
                        self._path_entity_type,
                        self._path_start,
                        world_point,
                        spacing=max(self.model.phase.cell_width, 0.25),
                    )
                    self.status_var.set("Caminho desenhado.")
                except Exception as exc:
                    self.messagebox.showerror("Erro ao desenhar", str(exc), parent=self.root)
                self._path_start = None
                self.mode = "select"
                self._refresh_properties()
                self._render()
            return
        if self.mode == "place":
            self._place_at(world_point)
            return
        entity_id = self._hit_test(world_point)
        additive = bool(event.state & 0x0001)
        if entity_id is None:
            if not additive:
                self.model.clear_selection()
            cell_x = int(world_point.x // self.model.phase.cell_width)
            cell_y = int(world_point.y // self.model.phase.cell_height)
            if 0 <= cell_x < self.model.phase.width_cells and 0 <= cell_y < self.model.phase.height_cells:
                self.selected_cell = (cell_x, cell_y)
            else:
                self.selected_cell = None
            self._drag_origin = None
        else:
            self.selected_cell = None
            selected_entity = next(item for item in self.model.phase.entities if item.entity_id == entity_id)
            if selected_entity.group_id and not additive:
                self.model.select_group(selected_entity.group_id)
            else:
                self.model.select(entity_id, additive=additive)
            self._drag_origin = world_point
            self._preview_delta = Vector2()
        self._refresh_properties()
        self._render()

    def _on_drag(self, event) -> None:
        if self._drag_origin is None or not self.model.selected_ids:
            return
        current = self.camera.screen_to_world(Vector2(event.x, event.y))
        self._preview_delta = current - self._drag_origin
        self._render()

    def _on_release(self, event) -> None:
        if self._drag_origin is None:
            return
        current = self.camera.screen_to_world(Vector2(event.x, event.y))
        delta = current - self._drag_origin
        if self.model.snap_to_grid:
            delta = Vector2(
                round(delta.x / self.model.phase.cell_width) * self.model.phase.cell_width,
                round(delta.y / self.model.phase.cell_height) * self.model.phase.cell_height,
            )
        if delta.x or delta.y:
            try:
                self.model.move_selected(delta)
            except ValueError as exc:
                self.status_var.set(str(exc))
        self._drag_origin = None
        self._preview_delta = Vector2()
        self._refresh_properties()
        self._render()

    def _on_pan_start(self, event) -> None:
        self._pan_last = (event.x, event.y)

    def _on_pan_drag(self, event) -> None:
        if self._pan_last is None:
            return
        previous_x, previous_y = self._pan_last
        self.camera.pan_screen(Vector2(event.x - previous_x, event.y - previous_y))
        self._pan_last = (event.x, event.y)
        self._render()

    def _on_mouse_wheel(self, event) -> None:
        self._zoom_at(event.x, event.y, 1.15 if event.delta > 0 else 1 / 1.15)

    def _zoom_at(self, x: int, y: int, factor: float) -> None:
        self.camera.zoom_at(Vector2(x, y), factor)
        self._render()

    def _hit_test(self, point: Vector2) -> str | None:
        visible = {layer.layer_id for layer in self.model.phase.layers if layer.visible}
        for entity in reversed(self.model.phase.entities):
            if entity.layer_id not in visible:
                continue
            layer = next(layer for layer in self.model.phase.layers if layer.layer_id == entity.layer_id)
            if layer.locked:
                continue
            local = entity.transform.world_to_local(point)
            properties = entity.properties
            if properties.get("shape") == "rect" or entity.entity_type in {"wall", "obstacle", "door", "platform"}:
                if abs(local.x) <= float(properties.get("width", 1.0)) / 2 and abs(local.y) <= float(properties.get("height", 1.0)) / 2:
                    return entity.entity_id
            else:
                radius = float(properties.get("radius", 0.35)) + 0.15
                if hypot(local.x, local.y) <= radius:
                    return entity.entity_id
        return None

    def _place_at(self, position: Vector2) -> None:
        entity_type = self.entity_type_var.get()
        try:
            definition = self.catalog.get(entity_type)
            properties = definition.default_properties()
            properties.update({"shape": definition.shape, "color": definition.preview_color})
            self.model.place_entity(entity_type, position, properties=properties)
            self.status_var.set(f"Elemento {definition.label} criado.")
        except (ValueError, KeyError) as exc:
            self.status_var.set(str(exc))
        self._refresh_properties()
        self._render()

    def _choose_and_place(self, entity_type: str) -> None:
        self.entity_type_var.set(entity_type)
        self.mode = "place"
        self.status_var.set(f"Clique na grade para posicionar: {entity_type}")

    def _draw_path_mode(self, entity_type: str) -> None:
        self.mode = "draw_path" if entity_type == "path" else "draw_wall"
        self._path_entity_type = entity_type
        self._path_start = None
        self.status_var.set(
            f"Desenho de {entity_type}: clique no início e depois no fim."
        )

    def _open_lab(self) -> None:
        try:
            from neural_link_game.lab.tk_dashboard import TkExperimentDashboard
            TkExperimentDashboard(self.repository.root, parent=self.root)
        except Exception as exc:
            self.messagebox.showerror("Laboratório", str(exc), parent=self.root)

    def _show_help(self) -> None:
        from pathlib import Path

        help_window = self.tk.Toplevel(self.root)
        apply_tk_theme(help_window, self.ttk)
        help_window.title("Ajuda | Editor de fases")
        help_window.geometry("760x620")
        content = []
        for filename in ("EDITOR.md", "ADVANCED_CHALLENGES.md", "CURRICULUM.md"):
            path = self.repository.root / "docs" / filename
            if path.exists():
                content.append(f"\n\n# {filename}\n\n{path.read_text(encoding='utf-8')}")
        if not content:
            content = ["Documentação não encontrada na pasta docs do projeto."]
        text_widget = self.tk.Text(help_window, wrap="word")
        apply_text_theme(text_widget)
        scrollbar = self.ttk.Scrollbar(help_window, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text_widget.pack(side="left", fill="both", expand=True)
        text_widget.insert("1.0", "\n".join(content))
        text_widget.configure(state="disabled")

    def _test_phase(self) -> None:
        try:
            from neural_link_game.domain.individual import ModularIndividual
            from neural_link_game.rendering.application import WorldApplication
            from neural_link_game.engine.objectives import ObjectiveSystem
            from neural_link_game.engine.phase_loader import PhaseLoader
            from neural_link_game.engine.physics import PhysicsSystem, WorldBounds
            from neural_link_game.engine.scenario import ScenarioSystem

            phase = deepcopy(self.model.phase)
            loaded = PhaseLoader().load(phase, spawn_individual=True)
            if loaded.agent_entity_id is None:
                raise ValueError("A fase precisa de um ponto inicial.")
            agent = loaded.world.get_entity(loaded.agent_entity_id)
            if not isinstance(agent, ModularIndividual):
                raise TypeError("O agente de teste não foi criado corretamente.")
            objectives = ObjectiveSystem(loaded.objective_graph, loaded.agent_entity_id)
            pressed: set[str] = set()
            paused = {"value": False}

            def key_down(event) -> None:
                if event.keysym in {"Left", "Right", "Up", "Down"}:
                    pressed.add(event.keysym)

            def key_up(event) -> None:
                pressed.discard(event.keysym)

            def update(_world, delta_seconds: float) -> None:
                x = float("Right" in pressed) - float("Left" in pressed)
                y = float("Down" in pressed) - float("Up" in pressed)
                agent.act((x, y), delta_seconds)

            def overlay(canvas) -> None:
                state = objectives.inspect()
                lines = [
                    f"Fase: {state['phase_state']} | Tempo: {state['elapsed_seconds']:.1f}s",
                    "Setas: mover | Espaço: pausar/continuar | R: reiniciar | .: passo único",
                ]
                for objective_id, item in state["objectives"].items():
                    lines.append(f"{objective_id}: {item['status']}")
                lines.append("Entidades:")
                for entity in loaded.world.entities[:8]:
                    position = entity.transform.position
                    lines.append(
                        f"{entity.entity_type} {entity.entity_id[:8]} "
                        f"({position.x:.1f}, {position.y:.1f})"
                    )
                canvas.create_text(10, 10, anchor="nw", text="\n".join(lines), fill="#f2f2f2")

            application = WorldApplication(
                loaded.world,
                title=f"Teste de fase | {phase.name}",
                camera_position=Vector2(phase.world_width / 2, phase.world_height / 2),
                update=update,
                physics=PhysicsSystem(WorldBounds(0, 0, phase.world_width, phase.world_height)),
                scenario_system=ScenarioSystem(),
                objective_system=objectives,
                overlay=overlay,
                parent=self.root,
            )

            def toggle_pause(_event=None) -> None:
                paused["value"] = not paused["value"]
                application.pause() if paused["value"] else application.resume()

            def reset_playtest(_event=None) -> None:
                application.reset()
                application.runner.start()
                paused["value"] = False

            def step_playtest(_event=None) -> None:
                if not paused["value"]:
                    toggle_pause()
                application.step_once()

            application.bind_key("<KeyPress>", key_down)
            application.bind_key("<KeyRelease>", key_up)
            application.bind_key("<space>", toggle_pause)
            application.bind_key("<r>", reset_playtest)
            application.bind_key("<period>", step_playtest)
            application.run()
        except Exception as exc:
            self.messagebox.showerror("Falha no teste da fase", str(exc), parent=self.root)

    def _edit_rules(self) -> None:
        selected = [
            item for item in self.model.phase.entities
            if item.entity_id in self.model.selected_ids
        ]
        if len(selected) != 1:
            self.messagebox.showinfo(
                "Regras de cenário", "Selecione uma única entidade.", parent=self.root
            )
            return
        entity = selected[0]
        raw = self.simpledialog.askstring(
            "Gatilhos e conexões",
            "Regras em JSON (condition + actions):",
            initialvalue=json.dumps(
                entity.properties.get("rules", []),
                ensure_ascii=False,
                indent=2,
            ),
            parent=self.root,
        )
        if raw is None:
            return
        try:
            rules = json.loads(raw)
            if not isinstance(rules, list):
                raise ValueError("As regras precisam ser uma lista.")
            self.model.set_property(entity.entity_id, "rules", rules)
            result = self.validator.validate(self.model.phase)
            if not result.is_valid:
                messages = "\n".join(item.message for item in result.errors)
                self.model.undo()
                raise ValueError(messages)
            self._refresh_properties()
            self._render()
            self.status_var.set("Gatilhos e regras atualizados.")
        except Exception as exc:
            self.messagebox.showerror("Regras inválidas", str(exc), parent=self.root)

    def _render_rule_overlays(self) -> None:
        selected = [
            item for item in self.model.phase.entities
            if item.entity_id in self.model.selected_ids
        ]
        if not selected:
            return
        by_id = {item.entity_id: item for item in self.model.phase.entities}
        for source in selected:
            rules = source.properties.get("rules", [])
            if not isinstance(rules, list):
                continue
            for rule in rules:
                if not isinstance(rule, dict):
                    continue
                references = []
                condition = rule.get("condition", {})
                if isinstance(condition, dict):
                    references.append(condition.get("source_entity_id"))
                for action in rule.get("actions", []):
                    if isinstance(action, dict):
                        references.extend((
                            action.get("target_entity_id"),
                            action.get("door_entity_id"),
                        ))
                origin = self.camera.world_to_screen(source.transform.position)
                for target_id in references:
                    target = by_id.get(target_id) if isinstance(target_id, str) else None
                    if target is None:
                        continue
                    destination = self.camera.world_to_screen(target.transform.position)
                    self.canvas.create_line(
                        origin.x, origin.y, destination.x, destination.y,
                        fill="#d6a8ff", width=2, dash=(2, 4), arrow="last",
                    )

    def _edit_agent_sensors(self) -> None:
        current = self.model.phase.metadata.get(
            "agent_sensors", default_agent_sensor_config()
        )
        raw = self.simpledialog.askstring(
            "Sensores do agente",
            "Configuração JSON dos sensores:",
            initialvalue=json.dumps(current, ensure_ascii=False, indent=2),
            parent=self.root,
        )
        if raw is None:
            return
        try:
            config = json.loads(raw)
            build_sensors_from_config(config)
            self.model.set_metadata("agent_sensors", config)
            self._render()
            self.status_var.set("Configuração de sensores atualizada.")
        except Exception as exc:
            self.messagebox.showerror("Sensores inválidos", str(exc), parent=self.root)

    def _render_sensor_overlays(self) -> None:
        canvas = self.canvas
        start = next(
            (item for item in self.model.phase.entities if item.entity_type == "start"),
            None,
        )
        config = self.model.phase.metadata.get(
            "agent_sensors", default_agent_sensor_config()
        ) or default_agent_sensor_config()
        if start is not None:
            ray_config = next(
                (item for item in config if item.get("type") == "rays"),
                None,
            )
            if ray_config is not None:
                ray_count = int(ray_config.get("ray_count", 8))
                max_distance = float(ray_config.get("max_distance", 6.0))
                field_of_view = float(ray_config.get("field_of_view_degrees", 360.0))
                for index in range(ray_count):
                    fraction = 0.0 if ray_count == 1 else index / (ray_count - 1)
                    angle = start.transform.rotation_radians + radians(
                        (fraction - 0.5) * field_of_view
                    )
                    end = start.transform.position + Vector2(
                        cos(angle) * max_distance,
                        sin(angle) * max_distance,
                    )
                    first = self.camera.world_to_screen(start.transform.position)
                    last = self.camera.world_to_screen(end)
                    canvas.create_line(
                        first.x, first.y, last.x, last.y,
                        fill="#66c2a5", dash=(3, 4), width=1,
                    )
        for entity in self.model.phase.entities:
            if entity.entity_type != "enemy":
                continue
            if entity.entity_id not in self.model.selected_ids:
                continue
            radius = float(entity.properties.get("detection_range", 5.0)) * self.camera.zoom
            center = self.camera.world_to_screen(entity.transform.position)
            canvas.create_oval(
                center.x-radius, center.y-radius, center.x+radius, center.y+radius,
                outline="#e6b566", dash=(5, 3), width=1,
            )
            fov = float(entity.properties.get("fov_degrees", 360.0))
            if fov < 360.0:
                start_angle = -(
                    entity.transform.rotation_radians * 180.0 / pi + fov / 2
                )
                canvas.create_arc(
                    center.x-radius, center.y-radius, center.x+radius, center.y+radius,
                    start=start_angle, extent=fov, style="arc",
                    outline="#e6b566", width=2,
                )

    def _draw_patrol_route(self) -> None:
        selected = [
            item for item in self.model.phase.entities
            if item.entity_id in self.model.selected_ids
        ]
        if len(selected) != 1 or selected[0].entity_type not in {"moving_obstacle", "enemy"}:
            self.messagebox.showinfo(
                "Desenhar rota", "Selecione um único obstáculo móvel ou inimigo.",
                parent=self.root,
            )
            return
        self._route_entity_id = selected[0].entity_id
        self._route_points = []
        self.mode = "draw_route"
        self.status_var.set("Clique nos pontos da rota. Botão direito para finalizar.")

    def _finish_route_drawing(self, _event=None) -> None:
        if self.mode != "draw_route":
            return
        try:
            if self._route_entity_id is None or len(self._route_points) < 2:
                raise ValueError("A rota precisa de pelo menos dois pontos.")
            self.model.set_patrol_route(
                self._route_entity_id,
                [{"x": point.x, "y": point.y} for point in self._route_points],
            )
            self.status_var.set(f"Rota atualizada com {len(self._route_points)} pontos.")
        except Exception as exc:
            self.messagebox.showerror("Rota inválida", str(exc), parent=self.root)
        self._route_entity_id = None
        self._route_points = []
        self.mode = "select"
        self._refresh_properties()
        self._render()

    def _edit_patrol_route(self) -> None:
        selected = [
            item for item in self.model.phase.entities
            if item.entity_id in self.model.selected_ids
        ]
        if len(selected) != 1:
            self.messagebox.showinfo(
                "Editar rota", "Selecione um único obstáculo móvel ou inimigo.",
                parent=self.root,
            )
            return
        entity = selected[0]
        if entity.entity_type not in {"moving_obstacle", "enemy"}:
            self.messagebox.showinfo(
                "Editar rota", "A seleção não possui rota de patrulha.",
                parent=self.root,
            )
            return
        raw = self.simpledialog.askstring(
            "Editar rota de patrulha",
            "Pontos em JSON (lista de objetos x/y):",
            initialvalue=json.dumps(entity.properties.get("route", []), ensure_ascii=False, indent=2),
            parent=self.root,
        )
        if raw is None:
            return
        try:
            points = json.loads(raw)
            self.model.set_patrol_route(entity.entity_id, points)
            self._refresh_properties()
            self._render()
            self.status_var.set("Rota de patrulha atualizada.")
        except Exception as exc:
            self.messagebox.showerror("Rota inválida", str(exc), parent=self.root)

    def _select_mode(self) -> None:
        self.mode = "select"
        self.status_var.set("Modo de seleção")

    def _place_mode(self) -> None:
        self.mode = "place"
        self.status_var.set(f"Clique na grade para posicionar: {self.entity_type_var.get()}")

    def _sync_snap(self) -> None:
        self.model.snap_to_grid = self.snap_var.get()

    def _rotate(self) -> None:
        try:
            self.model.rotate_selected(pi / 2)
            self._refresh_properties()
            self._render()
        except ValueError as exc:
            self.status_var.set(str(exc))

    def _delete(self) -> None:
        self.model.delete_selected()
        self._refresh_properties()
        self._render()

    def _copy(self) -> None:
        count = self.model.copy_selected()
        self.status_var.set(f"{count} elemento(s) copiado(s).")

    def _paste(self) -> None:
        self.model.paste()
        self._refresh_properties()
        self._render()

    def _duplicate(self) -> None:
        self.model.duplicate_selected()
        self._refresh_properties()
        self._render()

    def _group(self) -> None:
        group_id = self.model.group_selected()
        self.status_var.set("Grupo criado." if group_id else "Selecione pelo menos dois elementos editáveis.")
        self._render()

    def _ungroup(self) -> None:
        self.model.ungroup_selected()
        self.status_var.set("Elementos desagrupados.")
        self._render()

    def _open_objectives_editor(self) -> None:
        dialog = self.tk.Toplevel(self.root)
        apply_tk_theme(dialog, self.ttk)
        dialog.title("Objetivos e lógica da fase")
        dialog.geometry("720x560")
        self.ttk.Label(
            dialog,
            text="Edite o grafo JSON. Dependências, grupos all/any e condições são validados ao aplicar.",
        ).pack(anchor="w", padx=8, pady=8)
        editor = self.tk.Text(dialog, wrap="none")
        apply_text_theme(editor)
        editor.pack(fill="both", expand=True, padx=8, pady=4)
        editor.insert(
            "1.0",
            json.dumps(self.model.phase.objectives.to_dict(), ensure_ascii=False, indent=2),
        )

        def apply_objectives() -> None:
            try:
                data = json.loads(editor.get("1.0", "end"))
                graph = ObjectiveGraph.from_dict(data)
                candidate = deepcopy(self.model.phase)
                candidate.objectives = graph
                result = self.validator.validate(candidate)
                if not result.is_valid:
                    details = "\\n".join(issue.message for issue in result.errors)
                    raise ValueError(details)
                self.model.set_objective_graph(graph)
                self.status_var.set(f"Grafo de objetivos aplicado: {len(graph.objectives)} objetivo(s).")
                dialog.destroy()
            except (ValueError, KeyError, TypeError) as exc:
                self.messagebox.showerror("Objetivos inválidos", str(exc), parent=dialog)

        self.ttk.Button(dialog, text="Aplicar", command=apply_objectives).pack(anchor="e", padx=8, pady=8)

    def _validate_phase(self) -> None:
        result = self.validator.validate(self.model.phase)
        lines = [
            f"{issue.severity.value.upper()}: {issue.message}"
            for issue in result.issues
        ]
        if not lines:
            self.status_var.set("Fase válida.")
            self.messagebox.showinfo("Validação", "Nenhum problema encontrado.", parent=self.root)
        else:
            self.status_var.set(f"Validação: {len(result.errors)} erro(s), {len(result.issues) - len(result.errors)} aviso(s).")
            self.messagebox.showwarning("Validação da fase", "\n".join(lines), parent=self.root)

    def _undo(self) -> None:
        if self.model.undo():
            self._refresh_layers()
            self._refresh_properties()
            self._render()

    def _redo(self) -> None:
        if self.model.redo():
            self._refresh_layers()
            self._refresh_properties()
            self._render()

    def _refresh_properties(self) -> None:
        selected = [
            entity for entity in self.model.phase.entities
            if entity.entity_id in self.model.selected_ids
        ]
        if len(selected) != 1:
            self.selection_label.configure(
                text=f"{len(selected)} elemento(s) selecionado(s)" if selected else "Nenhum elemento selecionado"
            )
            return
        entity = selected[0]
        self.selection_label.configure(text=f"{entity.entity_type} | {entity.entity_id[:10]}")
        self.x_var.set(f"{entity.transform.position.x:g}")
        self.y_var.set(f"{entity.transform.position.y:g}")
        self.rotation_var.set(f"{entity.transform.rotation_radians * 180 / pi:g}")
        self.properties_text.delete("1.0", "end")
        self.properties_text.insert("1.0", json.dumps(entity.properties, ensure_ascii=False, indent=2))

    def _apply_properties(self) -> None:
        selected = [
            entity for entity in self.model.phase.entities
            if entity.entity_id in self.model.selected_ids
        ]
        if len(selected) != 1:
            return
        try:
            entity = selected[0]
            transform = Transform2D(
                position=Vector2(float(self.x_var.get()), float(self.y_var.get())),
                rotation_radians=float(self.rotation_var.get()) * pi / 180,
                scale=entity.transform.scale,
            )
            properties = json.loads(self.properties_text.get("1.0", "end"))
            if not isinstance(properties, dict):
                raise ValueError("Propriedades precisam formar um objeto JSON.")
            self.model.set_properties(entity.entity_id, properties)
            self.model.set_transform(entity.entity_id, transform)
            self.status_var.set("Propriedades aplicadas.")
        except (ValueError, json.JSONDecodeError, KeyError) as exc:
            self.status_var.set(f"Erro nas propriedades: {exc}")
        self._refresh_properties()
        self._render()

    def _refresh_layers(self) -> None:
        self.layers_list.delete(0, "end")
        active_index = 0
        for index, layer in enumerate(sorted(self.model.phase.layers, key=lambda item: item.order)):
            flags = ("●" if layer.visible else "○") + (" 🔒" if layer.locked else "")
            self.layers_list.insert("end", f"{flags} {layer.name}")
            if layer.layer_id == self.model.active_layer_id:
                active_index = index
        if self.model.phase.layers:
            self.layers_list.selection_clear(0, "end")
            self.layers_list.selection_set(active_index)

    def _on_layer_selected(self, _event=None) -> None:
        selection = self.layers_list.curselection()
        if not selection:
            return
        layers = sorted(self.model.phase.layers, key=lambda item: item.order)
        index = selection[0]
        if index < len(layers):
            self.model.active_layer_id = layers[index].layer_id

    def _add_layer(self) -> None:
        name = self.simpledialog.askstring("Nova camada", "Nome da camada:", parent=self.root)
        if name:
            try:
                self.model.add_layer(name)
                self._refresh_layers()
                self._render()
            except ValueError as exc:
                self.status_var.set(str(exc))

    def _toggle_layer_visibility(self) -> None:
        layer = self._active_layer()
        if layer is None:
            return
        self.model.set_layer_visibility(layer.layer_id, not layer.visible)
        self._refresh_layers()
        self._render()

    def _toggle_layer_lock(self) -> None:
        layer = self._active_layer()
        if layer is None:
            return
        self.model.set_layer_locked(layer.layer_id, not layer.locked)
        self._refresh_layers()
        self._render()

    def _active_layer(self):
        return next((layer for layer in self.model.phase.layers if layer.layer_id == self.model.active_layer_id), None)

    def _new_phase(self) -> None:
        name = self.simpledialog.askstring("Nova fase", "Nome da fase:", parent=self.root)
        if not name:
            return
        self.model = PhaseEditorModel(PhaseDocument(phase_id=uuid4().hex, name=name))
        self.camera.position = Vector2(self.model.phase.world_width / 2, self.model.phase.world_height / 2)
        self.camera.zoom = 32.0
        self._refresh_layers()
        self._refresh_properties()
        self._render()

    def _open_phase(self) -> None:
        phase_id = self.simpledialog.askstring("Abrir fase", "ID da fase:", parent=self.root)
        if not phase_id:
            return
        try:
            self.model = PhaseEditorModel.open(self.repository, phase_id)
            self.camera.position = Vector2(self.model.phase.world_width / 2, self.model.phase.world_height / 2)
            self._refresh_layers()
            self._refresh_properties()
            self._render()
            self.status_var.set(f"Fase {phase_id} aberta.")
        except Exception as exc:
            self.messagebox.showerror("Erro ao abrir fase", str(exc), parent=self.root)

    def _load_phase_document(self, phase: PhaseDocument) -> None:
        self.model = PhaseEditorModel(deepcopy(phase))
        self.camera.position = Vector2(
            self.model.phase.world_width / 2,
            self.model.phase.world_height / 2,
        )
        self._refresh_layers()
        self._refresh_properties()
        self._render()
        self.status_var.set(f"Fase {phase.phase_id} aberta pela biblioteca.")

    def _open_library(self) -> None:
        PhaseLibraryWindow(self.root, self.repository, self._load_phase_document)

    def _save_template(self) -> None:
        template_id = self.simpledialog.askstring(
            "Salvar template", "ID do template:", parent=self.root
        )
        if not template_id:
            return
        try:
            path = self.templates.save(self.model.phase, template_id.strip())
            self.status_var.set(f"Template salvo: {path}")
        except Exception as exc:
            self.messagebox.showerror("Erro ao salvar template", str(exc), parent=self.root)

    def _open_template(self) -> None:
        templates = self.templates.list_templates()
        if not templates:
            self.messagebox.showinfo("Templates", "Nenhum template salvo.", parent=self.root)
            return
        template_id = self.simpledialog.askstring(
            "Abrir template",
            "ID disponível: " + ", ".join(templates),
            parent=self.root,
        )
        if not template_id:
            return
        name = self.simpledialog.askstring("Abrir template", "Nome da nova fase:", parent=self.root)
        if not name:
            return
        try:
            phase = self.templates.load(
                template_id.strip(),
                phase_id=uuid4().hex,
                name=name,
            )
            self._load_phase_document(phase)
        except Exception as exc:
            self.messagebox.showerror("Erro ao abrir template", str(exc), parent=self.root)

    def _save_prefab(self) -> None:
        if not self.model.selected_ids:
            self.messagebox.showinfo("Prefab", "Selecione as entidades que formarão o prefab.", parent=self.root)
            return
        prefab_id = self.simpledialog.askstring("Salvar prefab", "ID do prefab:", parent=self.root)
        if not prefab_id:
            return
        name = self.simpledialog.askstring("Salvar prefab", "Nome do prefab:", parent=self.root)
        if not name:
            return
        try:
            path = self.prefabs.save(
                self.model.phase,
                self.model.selected_ids,
                prefab_id=prefab_id.strip(),
                name=name,
            )
            self.status_var.set(f"Prefab salvo: {path}")
        except Exception as exc:
            self.messagebox.showerror("Erro ao salvar prefab", str(exc), parent=self.root)

    def _insert_prefab(self) -> None:
        prefabs = self.prefabs.list_prefabs()
        if not prefabs:
            self.messagebox.showinfo("Prefabs", "Nenhum prefab salvo.", parent=self.root)
            return
        prefab_id = self.simpledialog.askstring(
            "Inserir prefab",
            "ID disponível: " + ", ".join(prefabs),
            parent=self.root,
        )
        if not prefab_id:
            return
        try:
            self.prefabs.instantiate(self.model, prefab_id.strip())
            self._refresh_properties()
            self._render()
            self.status_var.set(f"Prefab inserido: {prefab_id}")
        except Exception as exc:
            self.messagebox.showerror("Erro ao inserir prefab", str(exc), parent=self.root)

    def _save_phase(self) -> None:
        try:
            path = self.model.save(self.repository)
            self.status_var.set(f"Fase salva: {path}")
        except Exception as exc:
            self.messagebox.showerror("Erro ao salvar fase", str(exc), parent=self.root)

    def _render_route_overlays(self) -> None:
        canvas = self.canvas
        for entity in self.model.phase.entities:
            route = entity.properties.get("route", [])
            if entity.entity_type not in {"moving_obstacle", "enemy"} or len(route) < 2:
                continue
            points = [
                self.camera.world_to_screen(Vector2(float(item["x"]), float(item["y"])))
                for item in route
            ]
            coordinates = [value for point in points for value in (point.x, point.y)]
            color = "#f0c674" if entity.entity_id in self.model.selected_ids else "#718096"
            canvas.create_line(*coordinates, fill=color, width=2, dash=(5, 3))
            for index, point in enumerate(points):
                radius = 4 if entity.entity_id in self.model.selected_ids else 3
                canvas.create_oval(
                    point.x-radius, point.y-radius, point.x+radius, point.y+radius,
                    fill=color, outline="",
                )
        if self.mode == "draw_route" and self._route_points:
            points = [
                self.camera.world_to_screen(point) for point in self._route_points
            ]
            coordinates = [value for point in points for value in (point.x, point.y)]
            if len(coordinates) >= 4:
                canvas.create_line(*coordinates, fill="#7bdff2", width=2, dash=(4, 2))
            for point in points:
                canvas.create_oval(point.x-4, point.y-4, point.x+4, point.y+4,
                                   fill="#7bdff2", outline="")

    def _refresh_hierarchy(self) -> None:
        self.hierarchy_list.delete(0, "end")
        self.hierarchy_list.selection_clear(0, "end")
        self._hierarchy_ids = []
        layers = {layer.layer_id: layer.name for layer in self.model.phase.layers}
        for entity in self.model.phase.entities:
            group = f"[{entity.group_id[:6]}] " if entity.group_id else ""
            label = (
                f"{layers.get(entity.layer_id, entity.layer_id)} / "
                f"{group}{entity.entity_type} / {entity.entity_id[:10]}"
            )
            self.hierarchy_list.insert("end", label)
            self._hierarchy_ids.append(entity.entity_id)
        for index, entity_id in enumerate(self._hierarchy_ids):
            if entity_id in self.model.selected_ids:
                self.hierarchy_list.selection_set(index)

    def _on_hierarchy_selected(self, _event=None) -> None:
        indices = self.hierarchy_list.curselection()
        self.model.select_many([
            self._hierarchy_ids[index]
            for index in indices
            if 0 <= index < len(self._hierarchy_ids)
        ])
        self._refresh_properties()
        self._render()

    def _align_selected(self, alignment: str) -> None:
        try:
            self.model.align_selected(alignment)
            self._refresh_properties()
            self._render()
            self.status_var.set(f"Seleção alinhada: {alignment}")
        except Exception as exc:
            self.messagebox.showerror("Erro ao alinhar", str(exc), parent=self.root)

    def _distribute_selected(self, axis: str) -> None:
        try:
            self.model.distribute_selected(axis)
            self._refresh_properties()
            self._render()
            self.status_var.set(f"Elementos distribuídos no eixo {axis.upper()}")
        except Exception as exc:
            self.messagebox.showerror("Erro ao distribuir", str(exc), parent=self.root)

    def _render(self) -> None:
        if hasattr(self, "hierarchy_list"):
            self._refresh_hierarchy()
        if hasattr(self, "renderer"):
            self.renderer.render(
                self.model.phase,
                self.model.selected_ids,
                preview_delta=self._preview_delta,
                selected_cell=self.selected_cell,
            )
            self._render_route_overlays()
            self._render_sensor_overlays()
            self._render_rule_overlays()
