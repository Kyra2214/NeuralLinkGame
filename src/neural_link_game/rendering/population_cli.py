"""Cria uma população de dez cérebros e abre a visualização simultânea."""

import argparse
from pathlib import Path

from neural_link_game.core.config import SimulationConfig
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.rendering.population_viewer import PopulationViewer


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Visualizar uma população neural na mesma fase."
    )
    parser.add_argument("--project-dir", type=Path, default=Path.cwd())
    parser.add_argument("--phase-id", required=True)
    parser.add_argument("--population-size", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-steps", type=int, default=10_000)
    parser.add_argument("--parallel", action="store_true")
    args = parser.parse_args()

    phase = FilePhaseRepository(args.project_dir).load(args.phase_id)
    config = SimulationConfig(
        seed=args.seed,
        max_steps_per_episode=args.max_steps,
    )
    population = PopulationFactory().create(
        phase,
        population_size=args.population_size,
        seed=args.seed,
        simulation_config=config,
    )
    PopulationViewer(population, parallel=args.parallel).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
