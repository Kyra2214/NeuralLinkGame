"""Renderer de fase para o editor Tkinter."""

from typing import Any

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity
from neural_link_game.rendering.camera import Camera2D


class TkPhaseRenderer:
    def __init__(self, canvas: Any, camera: Camera2D) -> None:
        self.canvas = canvas
        self.camera = camera

    def render(
        self,
        phase: PhaseDocument,
        selected_ids: set[str],
        *,
        preview_delta: Vector2 = Vector2(),
        show_grid: bool = True,
        selected_cell: tuple[int, int] | None = None,
    ) -> None:
        self.canvas.delete("all")
        width = max(1, int(self.canvas.winfo_width()))
        height = max(1, int(self.canvas.winfo_height()))
        self.camera.viewport_width = width
        self.camera.viewport_height = height
        if show_grid:
            self._draw_grid(phase, width, height)
        if selected_cell is not None:
            self._draw_selected_cell(phase, selected_cell)

        visible_layers = {
            layer.layer_id for layer in phase.layers if layer.visible
        }
        for entity in phase.entities:
            if entity.layer_id not in visible_layers:
                continue
            transform = entity.transform
            if entity.entity_id in selected_ids:
                transform = Transform2D(
                    position=transform.position + preview_delta,
                    rotation_radians=transform.rotation_radians,
                    scale=transform.scale,
                )
            self._draw_entity(entity, transform, entity.entity_id in selected_ids)

    def _draw_grid(self, phase: PhaseDocument, width: int, height: int) -> None:
        top_left = self.camera.screen_to_world(Vector2(0, 0))
        bottom_right = self.camera.screen_to_world(Vector2(width, height))
        min_x = max(0, int(top_left.x // phase.cell_width) - 1)
        max_x = min(phase.width_cells, int(bottom_right.x // phase.cell_width) + 2)
        min_y = max(0, int(top_left.y // phase.cell_height) - 1)
        max_y = min(phase.height_cells, int(bottom_right.y // phase.cell_height) + 2)

        for cell_x in range(min_x, max_x + 1):
            world_x = cell_x * phase.cell_width
            screen_x = self.camera.world_to_screen(Vector2(world_x, 0)).x
            self.canvas.create_line(screen_x, 0, screen_x, height, fill="#343a43")

        for cell_y in range(min_y, max_y + 1):
            world_y = cell_y * phase.cell_height
            screen_y = self.camera.world_to_screen(Vector2(0, world_y)).y
            self.canvas.create_line(0, screen_y, width, screen_y, fill="#343a43")

    def _draw_selected_cell(self, phase: PhaseDocument, cell: tuple[int, int]) -> None:
        x = cell[0] * phase.cell_width
        y = cell[1] * phase.cell_height
        top_left = self.camera.world_to_screen(Vector2(x, y))
        bottom_right = self.camera.world_to_screen(
            Vector2(x + phase.cell_width, y + phase.cell_height)
        )
        self.canvas.create_rectangle(
            top_left.x,
            top_left.y,
            bottom_right.x,
            bottom_right.y,
            outline="#ffd166",
            fill="#ffd166",
            stipple="gray25",
            width=2,
        )

    def _draw_entity(
        self,
        entity: PhaseEntity,
        transform: Transform2D,
        selected: bool,
    ) -> None:
        properties = entity.properties
        color = str(properties.get("color", "#3978c5"))
        outline = "#ffd166" if selected else "#e7edf5"
        shape = str(properties.get("shape", "circle"))
        if shape == "rect" or entity.entity_type in {"wall", "obstacle", "door", "platform"}:
            width = float(properties.get("width", 1.0))
            height = float(properties.get("height", 1.0))
            half_w, half_h = width / 2, height / 2
            corners = (
                Vector2(-half_w, -half_h),
                Vector2(half_w, -half_h),
                Vector2(half_w, half_h),
                Vector2(-half_w, half_h),
            )
            points: list[float] = []
            for corner in corners:
                screen = self.camera.world_to_screen(transform.local_to_world(corner))
                points.extend((screen.x, screen.y))
            self.canvas.create_polygon(
                *points,
                fill=color,
                outline=outline,
                width=2 if selected else 1,
            )
        else:
            radius = float(properties.get("radius", 0.35))
            center = self.camera.world_to_screen(transform.position)
            screen_radius = radius * max(abs(transform.scale.x), abs(transform.scale.y)) * self.camera.zoom
            self.canvas.create_oval(
                center.x - screen_radius,
                center.y - screen_radius,
                center.x + screen_radius,
                center.y + screen_radius,
                fill=color,
                outline=outline,
                width=2 if selected else 1,
            )
        center = self.camera.world_to_screen(transform.position)
        self.canvas.create_text(
            center.x + 8,
            center.y - 8,
            text=entity.entity_type,
            anchor="sw",
            fill="#f2f2f2",
        )
