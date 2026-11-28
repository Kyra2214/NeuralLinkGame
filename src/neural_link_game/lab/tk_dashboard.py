"""Painel Tk de experimentos, métricas históricas e inspeção individual."""

import json
from pathlib import Path

from neural_link_game.editor.library import PhasePackageManager
from neural_link_game.lab.dashboard import ExperimentDashboard
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.lab.replay import EpisodeReplay
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.rendering.tk_theme import (
    COLORS, apply_listbox_theme, apply_text_theme, apply_tk_theme,
)


class TkExperimentDashboard:
    def __init__(self, project_root: str | Path, *, parent=None) -> None:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk

        self.tk = tk
        self.filedialog = filedialog
        self.messagebox = messagebox
        self.ttk = ttk
        self.project_root = Path(project_root).expanduser().resolve()
        self.repository = ExperimentRepository(self.project_root)
        self.dashboard = ExperimentDashboard(self.repository)
        self.phases = FilePhaseRepository(self.project_root)
        self._owns_root = parent is None
        self.root = tk.Tk() if parent is None else tk.Toplevel(parent)
        self.style = apply_tk_theme(self.root, ttk)
        self.root.title("NeuralLinkGame | Laboratório de experimentos")
        self.root.geometry("1180x760")
        self._selected_experiment: str | None = None
        self._generation_documents: dict[int, dict] = {}
        self._build()
        self.refresh()

    def _build(self) -> None:
        ttk = self.ttk
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text="Atualizar", command=self.refresh).pack(side="left", padx=3)
        ttk.Button(top, text="Comparar selecionados", command=self._compare).pack(side="left", padx=3)
        ttk.Button(top, text="Exportar JSON", command=self._export_json).pack(side="left", padx=3)
        ttk.Button(top, text="Exportar CSV", command=self._export_csv).pack(side="left", padx=3)
        ttk.Button(top, text="Origens das descobertas", command=self._show_discoveries).pack(side="left", padx=3)

        body = ttk.Frame(self.root, padding=8)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Experimentos").pack(anchor="w")
        self.experiments_list = self.tk.Listbox(
            left, width=38, height=14, selectmode="extended", exportselection=False
        )
        apply_listbox_theme(self.experiments_list)
        self.experiments_list.pack(fill="x", pady=5)
        self.experiments_list.bind("<<ListboxSelect>>", self._on_experiment_selected)

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        ttk.Label(right, text="Histórico").pack(anchor="w")
        self.chart = self.tk.Canvas(right, height=230, background=COLORS["ink"], highlightthickness=0)
        self.chart.pack(fill="x", pady=5)
        generation_bar = ttk.Frame(right)
        generation_bar.pack(fill="x")
        ttk.Label(generation_bar, text="Geração:").pack(side="left")
        self.generation_var = self.tk.StringVar()
        self.generation_select = ttk.Combobox(
            generation_bar, textvariable=self.generation_var, state="readonly", width=12
        )
        self.generation_select.pack(side="left", padx=5)
        self.generation_select.bind("<<ComboboxSelected>>", self._on_generation_selected)
        ttk.Button(generation_bar, text="Reproduzir episódio", command=self._replay_selected).pack(side="left", padx=8)

        columns = (
            "member", "score", "status", "steps", "time",
            "collisions", "deaths", "new", "known",
        )
        self.members = ttk.Treeview(right, columns=columns, show="headings", height=14)
        labels = {
            "member": "Indivíduo", "score": "Score", "status": "Estado",
            "steps": "Ações", "time": "Tempo (s)", "collisions": "Colisões",
            "deaths": "Mortes", "new": "Descobertas novas", "known": "Reutilizadas",
        }
        widths = {
            "member": 150, "score": 60, "status": 90, "steps": 65,
            "time": 80, "collisions": 75, "deaths": 60, "new": 110, "known": 100,
        }
        for column in columns:
            self.members.heading(column, text=labels[column])
            self.members.column(column, width=widths[column], anchor="center")
        self.members.pack(fill="both", expand=True, pady=5)
        self.members.bind("<Double-1>", self._show_individual)

        self.status = ttk.Label(self.root, text="Pronto", anchor="w", padding=6)
        self.status.pack(fill="x")

    def run(self) -> None:
        if self._owns_root:
            self.root.mainloop()

    def refresh(self) -> None:
        self.experiments_list.delete(0, "end")
        self._overview = self.dashboard.overview()
        for item in self._overview:
            self.experiments_list.insert(
                "end",
                f"{item['name']} | gen {item['latest_generation'] or 0} | {item['experiment_id']}",
            )
        self.status.configure(text=f"{len(self._overview)} experimento(s) registrado(s).")
        if self._overview:
            self.experiments_list.selection_set(0)
            self._on_experiment_selected()

    def _selected_experiments(self) -> list[str]:
        indices = self.experiments_list.curselection()
        return [
            self._overview[index]["experiment_id"]
            for index in indices
            if 0 <= index < len(self._overview)
        ]

    def _on_experiment_selected(self, _event=None) -> None:
        selected = self._selected_experiments()
        if not selected:
            return
        self._selected_experiment = selected[0]
        manifest = self.repository.read_manifest(self._selected_experiment)
        generations = manifest.get("generations", [])
        self.generation_select["values"] = [str(item) for item in generations]
        if generations:
            self.generation_var.set(str(generations[-1]))
            self._load_generation(generations[-1])
        else:
            self._clear_generation()

    def _load_generation(self, generation: int) -> None:
        if self._selected_experiment is None:
            return
        document = self.repository.read_generation(self._selected_experiment, generation)
        self._generation_documents[generation] = document
        for item in self.members.get_children():
            self.members.delete(item)
        for individual in document["individuals"]:
            metrics = individual["metrics"]
            self.members.insert("", "end", iid=individual["member_id"], values=(
                individual["member_id"][:14],
                individual["score"],
                individual["status"],
                metrics.get("steps", 0),
                f"{metrics.get('elapsed_seconds', 0.0):.2f}",
                metrics.get("collisions", 0),
                metrics.get("deaths", 0),
                individual["new_discoveries"],
                individual["known_discoveries"],
            ))
        self._draw_history()
        aggregate = document["aggregate"]
        self.status.configure(
            text=(
                f"Geração {generation} | população {document['population_size']} | "
                f"conclusão {aggregate['completion_rate']:.1%} | "
                f"melhor score {aggregate['best_score']} | "
                f"diversidade {document['diversity']['mean_distance']:.4f}"
            )
        )

    def _on_generation_selected(self, _event=None) -> None:
        value = self.generation_var.get()
        if value:
            self._load_generation(int(value))

    def _clear_generation(self) -> None:
        self._generation_documents.clear()
        for item in self.members.get_children():
            self.members.delete(item)
        self.chart.delete("all")

    def _draw_history(self) -> None:
        if self._selected_experiment is None:
            return
        history = self.repository.history(self._selected_experiment)
        canvas = self.chart
        canvas.delete("all")
        width = max(canvas.winfo_width(), 600)
        height = max(canvas.winfo_height(), 230)
        margin = 34
        canvas.create_line(margin, height-margin, width-margin, height-margin, fill="#7d8795")
        scores = history["best_score"]
        if not scores:
            return
        maximum = max(max(scores), 1)
        points = []
        for index, score in enumerate(scores):
            x = margin + index * (width - 2*margin) / max(len(scores)-1, 1)
            y = height - margin - (score / maximum) * (height - 2*margin)
            points.extend((x, y))
        if len(points) >= 4:
            canvas.create_line(*points, fill="#7bdff2", width=2)
        canvas.create_text(margin, 12, anchor="w", fill="#f2f2f2",
                           text="Melhor score por geração")
        rates = history["completion_rate"]
        rate_points = []
        for index, rate in enumerate(rates):
            x = margin + index * (width - 2*margin) / max(len(rates)-1, 1)
            y = height - margin - rate * (height - 2*margin)
            rate_points.extend((x, y))
        if len(rate_points) >= 4:
            canvas.create_line(*rate_points, fill="#e6b566", width=2)
        canvas.create_text(width-margin, 12, anchor="e", fill="#f2f2f2",
                           text="Azul: score | Amarelo: conclusão")

    def _show_individual(self, _event=None) -> None:
        selection = self.members.selection()
        if not selection or self._selected_experiment is None or not self.generation_var.get():
            return
        member_id = selection[0]
        generation = int(self.generation_var.get())
        detail = self.dashboard.individual_detail(
            self._selected_experiment, generation, member_id
        )
        window = self.tk.Toplevel(self.root)
        window.title(f"Indivíduo | {member_id}")
        window.geometry("820x650")
        text = self.tk.Text(window, wrap="none")
        apply_text_theme(text)
        text.pack(fill="both", expand=True)
        text.insert("1.0", json.dumps(detail, ensure_ascii=False, indent=2))
        text.configure(state="disabled")

    def _compare(self) -> None:
        selected = self._selected_experiments()
        if len(selected) < 2:
            self.messagebox.showinfo("Comparar", "Selecione pelo menos dois experimentos.")
            return
        self._show_json("Comparação de experimentos", self.dashboard.compare(selected))

    def _show_discoveries(self) -> None:
        if self._selected_experiment is None:
            return
        self._show_json(
            "Origem das descobertas",
            self.dashboard.discovery_origins(self._selected_experiment),
        )

    def _show_json(self, title: str, document) -> None:
        window = self.tk.Toplevel(self.root)
        window.title(title)
        window.geometry("820x620")
        text = self.tk.Text(window, wrap="none")
        apply_text_theme(text)
        text.pack(fill="both", expand=True)
        text.insert("1.0", json.dumps(document, ensure_ascii=False, indent=2))
        text.configure(state="disabled")

    def _export_json(self) -> None:
        if self._selected_experiment is None:
            return
        destination = self.filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".json",
            initialfile=f"{self._selected_experiment}.json",
        )
        if destination:
            try:
                self.repository.export_json(self._selected_experiment, destination)
            except Exception as exc:
                self.messagebox.showerror("Exportação", str(exc), parent=self.root)

    def _export_csv(self) -> None:
        if self._selected_experiment is None:
            return
        destination = self.filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".csv",
            initialfile=f"{self._selected_experiment}.csv",
        )
        if destination:
            try:
                self.repository.export_raw_csv(self._selected_experiment, destination)
            except Exception as exc:
                self.messagebox.showerror("Exportação", str(exc), parent=self.root)

    def _replay_selected(self) -> None:
        selection = self.members.selection()
        if not selection or self._selected_experiment is None or not self.generation_var.get():
            return
        generation = int(self.generation_var.get())
        member_id = selection[0]
        document = self.repository.read_generation(self._selected_experiment, generation)
        individual = next(item for item in document["individuals"] if item["member_id"] == member_id)
        episode_path = self.repository.root / self._selected_experiment / individual["episode_record"]
        episode_text = episode_path.read_text(encoding="utf-8")
        episode_payload = json.loads(episode_text).get("payload", {})
        phase_id = episode_payload["metadata"]["phase_id"]
        try:
            phase = self.phases.load(phase_id)
            original_trajectory = tuple(individual["trajectory"])
            result = EpisodeReplay().replay(
                episode_text, phase, original_trajectory=original_trajectory
            )
            self._show_json("Resultado da reprodução", result.to_dict())
        except Exception as exc:
            self.messagebox.showerror("Falha na reprodução", str(exc), parent=self.root)
