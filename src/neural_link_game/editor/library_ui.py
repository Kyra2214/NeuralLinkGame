"""Janela de biblioteca com miniaturas, metadados e importação/exportação."""

from pathlib import Path
from typing import Callable

from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.editor.library import (
    PhasePackageManager,
    PhaseProjectIndex,
    PhaseThumbnail,
)
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.rendering.tk_theme import COLORS, apply_listbox_theme, apply_tk_theme


class PhaseLibraryWindow:
    def __init__(
        self,
        root,
        repository: FilePhaseRepository,
        on_open: Callable[[PhaseDocument], None],
    ) -> None:
        import tkinter as tk
        from tkinter import filedialog, messagebox, simpledialog, ttk

        self.tk = tk
        self.filedialog = filedialog
        self.messagebox = messagebox
        self.simpledialog = simpledialog
        self.repository = repository
        self.on_open = on_open
        self.index = PhaseProjectIndex(repository.root)
        self.packages = PhasePackageManager()
        self.phases: dict[str, PhaseDocument] = {}

        self.window = tk.Toplevel(root)
        apply_tk_theme(self.window, ttk)
        self.window.title("NeuralLinkGame | Biblioteca de fases")
        self.window.geometry("900x560")
        self.window.transient(root)

        left = ttk.Frame(self.window, padding=8)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Fases do projeto").pack(anchor="w")
        self.phase_list = tk.Listbox(left, width=38, height=24, exportselection=False)
        apply_listbox_theme(self.phase_list)
        self.phase_list.pack(fill="both", expand=True, pady=5)
        self.phase_list.bind("<<ListboxSelect>>", self._on_select)

        actions = ttk.Frame(left)
        actions.pack(fill="x")
        ttk.Button(actions, text="Abrir", command=self._open_selected).pack(fill="x", pady=2)
        ttk.Button(actions, text="Importar", command=self._import).pack(fill="x", pady=2)
        ttk.Button(actions, text="Exportar", command=self._export).pack(fill="x", pady=2)
        ttk.Button(actions, text="Organizar", command=self._organize).pack(fill="x", pady=2)
        ttk.Button(actions, text="Atualizar", command=self.refresh).pack(fill="x", pady=2)

        right = ttk.Frame(self.window, padding=10)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Miniatura").pack(anchor="w")
        self.preview = tk.Canvas(right, width=520, height=330, background=COLORS["ink"], highlightthickness=0)
        self.preview.pack(fill="both", expand=True, pady=6)
        self.metadata = ttk.Label(right, text="Selecione uma fase para ver os metadados.", justify="left")
        self.metadata.pack(fill="x", pady=5)
        self.refresh()

    def refresh(self) -> None:
        self.phases = {}
        self.phase_list.delete(0, "end")
        for phase_id in self.repository.list_phase_ids():
            try:
                phase = self.repository.load(phase_id)
            except Exception:
                continue
            self.phases[phase_id] = phase
            metadata = self.index.metadata(phase_id)
            category = metadata.get("category", "sem categoria") or "sem categoria"
            folder = metadata.get("folder", "") or "/"
            self.phase_list.insert(
                "end",
                f"[{category}] {folder} | {phase.name} ({phase_id[:10]})",
            )
        self.preview.delete("all")
        self.metadata.configure(text=f"{len(self.phases)} fase(s) no projeto.")

    def _selected_phase(self) -> PhaseDocument | None:
        selection = self.phase_list.curselection()
        if not selection:
            return None
        phase_id = tuple(self.phases)[selection[0]]
        return self.phases.get(phase_id)

    def _on_select(self, _event=None) -> None:
        phase = self._selected_phase()
        if phase is None:
            return
        thumbnail = PhaseThumbnail.from_phase(phase)
        self._draw_thumbnail(thumbnail)
        metadata = self.index.metadata(phase.phase_id)
        self.metadata.configure(text=(
            f"{phase.name}\nID: {phase.phase_id}\n"
            f"Dimensões: {phase.world_width:g} × {phase.world_height:g}\n"
            f"Entidades: {thumbnail.entity_count} | Objetivos: {thumbnail.objective_count}\n"
            f"Tipos: {', '.join(thumbnail.entity_types)}\n"
            f"Pasta: {metadata.get('folder', '') or '/'} | "
            f"Categoria: {metadata.get('category', '') or 'sem categoria'}\n"
            f"Tags: {', '.join(metadata.get('tags', []))}\n"
            f"{metadata.get('description', '')}"
        ))

    def _draw_thumbnail(self, thumbnail: PhaseThumbnail) -> None:
        canvas = self.preview
        canvas.delete("all")
        width = max(canvas.winfo_width(), 520)
        height = max(canvas.winfo_height(), 330)
        margin = 18
        canvas.create_rectangle(margin, margin, width - margin, height - margin, outline="#566170")
        world_w = max(thumbnail.world_width, 1e-9)
        world_h = max(thumbnail.world_height, 1e-9)
        scale = min((width - margin * 2) / world_w, (height - margin * 2) / world_h)
        for item in thumbnail.preview:
            x = margin + item["x"] * world_w * scale
            y = margin + item["y"] * world_h * scale
            w = max(3.0, item["width"] * scale)
            h = max(3.0, item["height"] * scale)
            color = item["color"]
            if item["entity_type"] in {"start", "goal", "key", "trap", "damage_zone", "safe_zone"}:
                radius = max(w, h) / 2
                canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill=color, outline="")
            else:
                canvas.create_rectangle(x-w/2, y-h/2, x+w/2, y+h/2, fill=color, outline="")

    def _open_selected(self) -> None:
        phase = self._selected_phase()
        if phase is not None:
            self.on_open(phase)
            self.window.destroy()

    def _import(self) -> None:
        source = self.filedialog.askopenfilename(
            parent=self.window,
            title="Importar fase",
            filetypes=(("Arquivos de fase", "*.json"), ("Todos os arquivos", "*.*")),
        )
        if not source:
            return
        try:
            self.packages.import_into_repository(source, self.repository)
            self.refresh()
        except Exception as exc:
            self.messagebox.showerror("Falha ao importar", str(exc), parent=self.window)

    def _export(self) -> None:
        phase = self._selected_phase()
        if phase is None:
            return
        destination = self.filedialog.asksaveasfilename(
            parent=self.window,
            title="Exportar fase",
            initialfile=f"{phase.phase_id}.json",
            defaultextension=".json",
            filetypes=(("Arquivos de fase", "*.json"),),
        )
        if not destination:
            return
        try:
            self.packages.export_phase(phase, destination)
        except Exception as exc:
            self.messagebox.showerror("Falha ao exportar", str(exc), parent=self.window)

    def _organize(self) -> None:
        phase = self._selected_phase()
        if phase is None:
            return
        folder = self.simpledialog.askstring(
            "Organizar fase", "Pasta relativa:", initialvalue="",
            parent=self.window,
        )
        if folder is None:
            return
        category = self.simpledialog.askstring(
            "Organizar fase", "Categoria:", initialvalue="geral",
            parent=self.window,
        )
        if category is None:
            return
        tags_text = self.simpledialog.askstring(
            "Organizar fase", "Tags separadas por vírgula:", initialvalue="",
            parent=self.window,
        )
        if tags_text is None:
            return
        description = self.simpledialog.askstring(
            "Organizar fase", "Descrição:", initialvalue="",
            parent=self.window,
        )
        if description is None:
            return
        try:
            self.index.assign(
                phase.phase_id,
                folder=folder.strip(),
                category=category.strip(),
                tags=tuple(item.strip() for item in tags_text.split(",") if item.strip()),
                description=description.strip(),
            )
            self.refresh()
        except Exception as exc:
            self.messagebox.showerror("Falha ao organizar", str(exc), parent=self.window)
