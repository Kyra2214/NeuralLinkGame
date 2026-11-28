"""Interface de linha de comando do NeuralLinkGame."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from neural_link_game import __version__


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="neural-link-game",
        description="NeuralLinkGame: laboratório de aprendizado neural por jogos.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")

    init = commands.add_parser("init", help="Inicializar a estrutura de um projeto local.")
    init.add_argument("--project-dir", type=Path, default=Path.cwd())
    init.add_argument("--examples", action="store_true", help="Adicionar as fases demonstrativas.")

    for name, description in (
        ("editor", "Abrir o editor visual e a galeria local de fases."),
        ("lab", "Abrir o painel de experimentos."),
        ("examples", "Instalar o conjunto de fases demonstrativas."),
    ):
        command = commands.add_parser(name, help=description, description=description)
        command.add_argument("--project-dir", type=Path, default=Path.cwd())

    bundle = commands.add_parser("bundle", help="Importar/exportar pacotes portáteis.")
    bundle_commands = bundle.add_subparsers(dest="bundle_command", required=True)
    export = bundle_commands.add_parser("export", help="Exportar fases e experimentos.")
    export.add_argument("--project-dir", type=Path, default=Path.cwd())
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--phase", action="append", dest="phase_ids")
    export.add_argument("--experiment", action="append", dest="experiment_ids")
    imported = bundle_commands.add_parser("import", help="Importar um pacote sem sobrescrever dados.")
    imported.add_argument("--project-dir", type=Path, default=Path.cwd())
    imported.add_argument("--source", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        print(f"NeuralLinkGame {__version__}")
        parser.print_help()
        return 0

    if args.command == "init":
        from neural_link_game.distribution import ProjectInitializer
        result = ProjectInitializer().initialize(
            args.project_dir, include_examples=args.examples
        )
        print(f"Projeto inicializado: {result['project_root']}")
        print(f"Pastas criadas: {len(result['created_directories'])}")
        print("Metadados criados." if result["created_metadata"] else "Metadados existentes preservados.")
        print(f"Fases demonstrativas adicionadas: {len(result['example_files'])}")
        return 0

    if args.command == "editor":
        from neural_link_game.editor.tk_editor import TkPhaseEditor
        from neural_link_game.persistence.phase_repository import FilePhaseRepository
        TkPhaseEditor(FilePhaseRepository(args.project_dir)).run()
        return 0

    if args.command == "lab":
        from neural_link_game.lab.tk_dashboard import TkExperimentDashboard
        TkExperimentDashboard(args.project_dir).run()
        return 0

    if args.command == "examples":
        from neural_link_game.examples.__main__ import export_examples
        written = export_examples(args.project_dir)
        print(f"{len(written)} fase(s) demonstrativa(s) adicionada(s) em {args.project_dir}.")
        for path in written:
            print(path)
        if not written:
            print("As fases de exemplo já existem; nenhum arquivo foi sobrescrito.")
        return 0

    if args.command == "bundle":
        from neural_link_game.distribution import PortableBundleManager
        manager = PortableBundleManager()
        if args.bundle_command == "export":
            destination = manager.export_project(
                args.project_dir,
                args.output,
                phase_ids=tuple(args.phase_ids) if args.phase_ids else None,
                experiment_ids=tuple(args.experiment_ids) if args.experiment_ids else None,
            )
            print(f"Pacote exportado: {destination}")
            return 0
        written = manager.import_bundle(args.source, args.project_dir)
        print(f"{len(written)} arquivo(s) importado(s) em {args.project_dir}.")
        for path in written:
            print(path)
        return 0

    parser.error(f"Comando não reconhecido: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
