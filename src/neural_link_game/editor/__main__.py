"""Inicializa o editor visual de fases."""

import argparse
from pathlib import Path

from neural_link_game.editor.tk_editor import TkPhaseEditor
from neural_link_game.persistence.phase_repository import FilePhaseRepository


def main() -> int:
    parser = argparse.ArgumentParser(description="NeuralLinkGame phase editor")
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=Path.cwd(),
        help="Pasta do projeto onde as fases serão armazenadas.",
    )
    args = parser.parse_args()
    TkPhaseEditor(FilePhaseRepository(args.project_dir)).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
