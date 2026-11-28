"""Inicializa o painel do laboratório de experimentos."""

import argparse
from pathlib import Path

from neural_link_game.lab.tk_dashboard import TkExperimentDashboard


def main() -> int:
    parser = argparse.ArgumentParser(description="NeuralLinkGame experiment laboratory")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd())
    args = parser.parse_args()
    TkExperimentDashboard(args.project_dir).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
