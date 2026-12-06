"""Executa um episódio de referência com controlador aleatório reproduzível."""

import argparse
from pathlib import Path

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.controllers import RandomController
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import (
    create_alternative_route_phase,
    create_simple_route_phase,
)


def _positive_max_steps(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "--max-steps deve ser um inteiro positivo."
        ) from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("--max-steps deve ser um inteiro positivo.")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(description="Executar episódio de referência.")
    parser.add_argument("--map", choices=("simple", "alternative"), default="simple")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-steps", type=_positive_max_steps, default=10_000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    phase = (
        create_simple_route_phase()
        if args.map == "simple"
        else create_alternative_route_phase()
    )
    config = SimulationConfig(
        seed=args.seed,
        max_steps_per_episode=args.max_steps,
    )
    result = EpisodeRunner(phase, config).run(RandomController(args.seed))
    print(f"Fase: {result.phase_id}")
    print(f"Resultado: {result.status}")
    print(f"Passos: {result.final_tick}")
    print(f"Motivo: {result.reason}")
    print(f"Posições registradas: {len(result.trajectory)}")

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result.record_json, encoding="utf-8")
        print(f"Registro: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
