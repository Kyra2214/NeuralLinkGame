"""Janela mínima baseada em Tkinter, carregada somente quando solicitada."""

from __future__ import annotations

import time
from collections.abc import Callable


FrameCallback = Callable[[float], None]
CloseCallback = Callable[[], None]


class TkGameWindow:
    """Janela/loop de apresentação; não contém regras do mundo."""

    def __init__(
        self,
        title: str,
        width: int,
        height: int,
        on_frame: FrameCallback,
        on_close: CloseCallback | None = None,
        *,
        target_fps: int = 60,
        parent=None,
    ) -> None:
        if width <= 0 or height <= 0 or target_fps <= 0:
            raise ValueError("Dimensões e target_fps devem ser positivos.")
        try:
            import tkinter as tk
            from tkinter import ttk
        except ImportError as exc:
            raise RuntimeError(
                "Tkinter não está disponível nesta instalação do Python."
            ) from exc

        self._tk = tk
        self._owns_mainloop = parent is None
        self._root = tk.Tk() if parent is None else tk.Toplevel(parent)
        from neural_link_game.rendering.tk_theme import COLORS, apply_tk_theme
        apply_tk_theme(self._root, ttk)
        self._root.title(title)
        self._root.geometry(f"{width}x{height}")
        self.canvas = tk.Canvas(
            self._root,
            width=width,
            height=height,
            background=COLORS["ink"],
            highlightthickness=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self._on_frame = on_frame
        self._on_close = on_close
        self._interval_ms = max(1, round(1000 / target_fps))
        self._last_frame = time.perf_counter()
        self._closed = False
        self._root.protocol("WM_DELETE_WINDOW", self.close)

    def bind_key(self, sequence: str, callback) -> None:
        self._root.bind(sequence, callback)

    def run(self) -> None:
        self._last_frame = time.perf_counter()
        self._schedule_next_frame()
        if self._owns_mainloop:
            self._root.mainloop()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._on_close is not None:
            self._on_close()
        self._root.destroy()

    def _schedule_next_frame(self) -> None:
        if self._closed:
            return
        now = time.perf_counter()
        elapsed = now - self._last_frame
        self._last_frame = now
        self._on_frame(elapsed)
        self._root.after(self._interval_ms, self._schedule_next_frame)
