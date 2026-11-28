"""Abre uma fase com um cérebro salvo para visualização neural."""

import argparse
from pathlib import Path

from neural_link_game.core.config import SimulationConfig
from neural_link_game.persistence.brain_repository import FileBrainRepository
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.rendering.neural_episode_viewer import NeuralEpisodeViewer


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Visualizar um indivíduo neural em uma fase salva."
    )
    parser.add_argument("--project-dir", type=Path, default=Path.cwd())
    parser.add_argument("--phase-id", required=True)
    parser.add_argument("--brain-id", required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-steps", type=int, default=10_000)
    args = parser.parse_args()

    phase = FilePhaseRepository(args.project_dir).load(args.phase_id)
    brain = FileBrainRepository(args.project_dir).load(args.brain_id)
    config = SimulationConfig(
        seed=args.seed,
        max_steps_per_episode=args.max_steps,
    )
    NeuralEpisodeViewer(phase, brain, config, brain_id=args.brain_id).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
