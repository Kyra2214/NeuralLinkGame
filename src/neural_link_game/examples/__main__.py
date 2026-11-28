"""Gera um conjunto local de fases demonstrativas."""

import argparse
from pathlib import Path

from neural_link_game.examples.reference_maps import (
    create_alternative_route_phase,
    create_compound_interaction_phase,
    create_exploration_return_phase,
    create_simple_route_phase,
)
from neural_link_game.persistence.phase_repository import FilePhaseRepository


def export_examples(project_dir: str | Path) -> tuple[Path, ...]:
    repository = FilePhaseRepository(project_dir)
    factories = (
        create_simple_route_phase,
        create_alternative_route_phase,
        create_exploration_return_phase,
        create_compound_interaction_phase,
    )
    written = []
    existing = set(repository.list_phase_ids())
    for factory in factories:
        phase = factory()
        if phase.phase_id in existing:
            continue
        written.append(repository.save(phase))
    return tuple(written)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Instala as fases demonstrativas locais do NeuralLinkGame."
    )
    parser.add_argument(
        "--project-dir", type=Path, default=Path.cwd(),
        help="Pasta do projeto de destino (padrão: diretório atual).",
    )
    args = parser.parse_args()
    written = export_examples(args.project_dir)
    print(f"{len(written)} fase(s) demonstrativa(s) adicionada(s).")
    for path in written:
        print(path)
    if not written:
        print("As fases de exemplo já existem; nenhum arquivo foi sobrescrito.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
