"""Tokens visuais compartilhados para as ferramentas Tk do NeuralLinkGame."""

from __future__ import annotations

COLORS = {
    "ink": "#171B21",
    "panel": "#222A33",
    "grid": "#394553",
    "signal": "#48A878",
    "neural": "#4389C5",
    "warning": "#C58A43",
    "danger": "#A94343",
    "text": "#F1F5F9",
    "muted": "#AAB6C4",
}


def apply_tk_theme(root, ttk):
    """Aplica a paleta NLG sem depender de temas ou pacotes externos."""
    style = ttk.Style(root)
    try:
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass

    style.configure(
        ".",
        background=COLORS["panel"],
        foreground=COLORS["text"],
    )
    style.configure("TFrame", background=COLORS["panel"])
    style.configure(
        "TLabel",
        background=COLORS["panel"],
        foreground=COLORS["text"],
    )
    style.configure(
        "TButton",
        background=COLORS["grid"],
        foreground=COLORS["text"],
        padding=(8, 5),
        borderwidth=0,
    )
    style.map(
        "TButton",
        background=[
            ("disabled", COLORS["panel"]),
            ("pressed", COLORS["signal"]),
            ("active", COLORS["neural"]),
        ],
        foreground=[("disabled", COLORS["muted"])],
    )
    style.configure(
        "TCheckbutton",
        background=COLORS["panel"],
        foreground=COLORS["text"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", COLORS["panel"])],
        foreground=[("disabled", COLORS["muted"])],
    )
    style.configure(
        "TRadiobutton",
        background=COLORS["panel"],
        foreground=COLORS["text"],
    )
    style.map(
        "TRadiobutton",
        background=[("active", COLORS["panel"])],
        foreground=[("disabled", COLORS["muted"])],
    )
    style.configure(
        "TNotebook",
        background=COLORS["ink"],
        borderwidth=0,
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["grid"],
        foreground=COLORS["text"],
        padding=(10, 6),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["neural"]), ("active", COLORS["signal"])],
        foreground=[("disabled", COLORS["muted"])],
    )
    style.configure(
        "TLabelframe",
        background=COLORS["panel"],
        bordercolor=COLORS["grid"],
    )
    style.configure(
        "TLabelframe.Label",
        background=COLORS["panel"],
        foreground=COLORS["neural"],
    )
    style.configure(
        "TScale",
        background=COLORS["panel"],
        troughcolor=COLORS["ink"],
    )
    style.configure(
        "TProgressbar",
        background=COLORS["signal"],
        troughcolor=COLORS["ink"],
        bordercolor=COLORS["grid"],
    )
    style.configure(
        "TScrollbar",
        background=COLORS["grid"],
        troughcolor=COLORS["ink"],
        arrowcolor=COLORS["text"],
        bordercolor=COLORS["panel"],
    )
    style.configure("TSeparator", background=COLORS["grid"])
    style.configure(
        "TEntry",
        fieldbackground=COLORS["ink"],
        foreground=COLORS["text"],
    )
    style.configure(
        "TCombobox",
        fieldbackground=COLORS["ink"],
        background=COLORS["grid"],
        foreground=COLORS["text"],
        arrowcolor=COLORS["text"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["ink"])],
        foreground=[("readonly", COLORS["text"])],
    )
    style.configure(
        "Treeview",
        background=COLORS["ink"],
        fieldbackground=COLORS["ink"],
        foreground=COLORS["text"],
        rowheight=25,
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["grid"],
        foreground=COLORS["text"],
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["neural"])],
        foreground=[("selected", COLORS["text"])],
    )
    root.configure(background=COLORS["ink"])
    return style


def apply_listbox_theme(widget) -> None:
    widget.configure(
        background=COLORS["ink"],
        foreground=COLORS["text"],
        selectbackground=COLORS["neural"],
        selectforeground=COLORS["text"],
        highlightbackground=COLORS["grid"],
        highlightcolor=COLORS["neural"],
        relief="flat",
        borderwidth=1,
    )


def apply_text_theme(widget) -> None:
    widget.configure(
        background=COLORS["ink"],
        foreground=COLORS["text"],
        insertbackground=COLORS["text"],
        selectbackground=COLORS["neural"],
        selectforeground=COLORS["text"],
        relief="flat",
        borderwidth=1,
    )
