"""Interface de linha de comando do NeuralLinkGame."""
import argparse
import json
from pathlib import Path
import sys

from neural_link_game import __version__


def _editor(args) -> int:
    from neural_link_game.editor.tk_editor import TkPhaseEditor
    from neural_link_game.persistence.phase_repository import FilePhaseRepository
    TkPhaseEditor(FilePhaseRepository(args.project_dir)).run()
    return 0


def _validate_phase(args) -> int:
    from neural_link_game.domain.phase_validation import PhaseValidator
    from neural_link_game.editor.phase_codec import decode_phase
    phase = decode_phase(args.file.read_text(encoding="utf-8"))
    result = PhaseValidator().validate(phase)
    print(json.dumps({
        "phase_id": phase.phase_id,
        "name": phase.name,
        "valid": result.is_valid,
        "issues": [
            {"severity": issue.severity.value, "code": issue.code,
             "message": issue.message, "entity_id": issue.entity_id}
            for issue in result.issues
        ],
    }, ensure_ascii=False, indent=2))
    return 0 if result.is_valid else 2


def _gallery(args) -> int:
    from neural_link_game.persistence.phase_gallery import PhaseGallery
    entries = PhaseGallery(args.project_dir).list_entries(include_invalid=args.include_invalid)
    for entry in entries:
        status = "OK" if entry.valid else "INVALID"
        print(
            f"[{status}] {entry.phase_id or entry.path.name} | {entry.name} | "
            f"rev {entry.revision} | {entry.entity_count} entidades | {entry.path}"
        )
        if entry.error:
            print(f"  erro: {entry.error}")
    return 0 if all(entry.valid for entry in entries) else 2


def _export_phase(args) -> int:
    from neural_link_game.domain.phase_validation import PhaseValidator
    from neural_link_game.editor.phase_codec import decode_phase
    from neural_link_game.persistence.portable_package import PortablePackageManager
    phase = decode_phase(args.file.read_text(encoding="utf-8"))
    result = PhaseValidator().validate(phase)
    if not result.is_valid:
        raise ValueError("A fase contém erros e não pode ser empacotada.")
    PortablePackageManager().export_phase(phase, args.output)
    print(args.output.resolve())
    return 0


def _import_phase(args) -> int:
    from neural_link_game.persistence.portable_package import PortablePackageManager
    phase = PortablePackageManager().import_phase(args.package)
    destination = args.project_dir / "phases" / f"{phase.phase_id}.json"
    if destination.exists():
        raise FileExistsError(destination)
    from neural_link_game.editor.phase_codec import encode_phase
    from neural_link_game.editor.library import PhasePackageManager
    PhasePackageManager._atomic_write(destination, encode_phase(phase))
    print(destination)
    return 0


def _export_experiment(args) -> int:
    from neural_link_game.persistence.portable_package import PortablePackageManager
    source = args.project_dir / "experiments" / args.experiment_id
    PortablePackageManager().export_experiment(source, args.output)
    print(args.output.resolve())
    return 0


def _import_experiment(args) -> int:
    from neural_link_game.persistence.portable_package import PortablePackageManager
    destination = args.project_dir / "experiments"
    path = PortablePackageManager().import_experiment(args.package, destination)
    print(path)
    return 0


def _verify_package(args) -> int:
    from neural_link_game.persistence.portable_package import PortablePackageManager
    report = PortablePackageManager().verify(args.package)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["valid"] else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nlg",
        description="NeuralLinkGame: Studio de fases e laboratório de evolução neural.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    editor = commands.add_parser("editor", help="Abrir o editor visual de fases.")
    editor.add_argument("--project-dir", type=Path, default=Path.cwd())
    editor.set_defaults(handler=_editor)

    validate = commands.add_parser("validate-phase", help="Validar um arquivo de fase.")
    validate.add_argument("file", type=Path)
    validate.set_defaults(handler=_validate_phase)

    gallery = commands.add_parser("gallery", help="Listar fases locais sem alterá-las.")
    gallery.add_argument("--project-dir", type=Path, default=Path.cwd())
    gallery.add_argument("--include-invalid", action="store_true")
    gallery.set_defaults(handler=_gallery)

    export_phase = commands.add_parser("export-phase", help="Criar pacote portátil de fase.")
    export_phase.add_argument("file", type=Path)
    export_phase.add_argument("output", type=Path)
    export_phase.set_defaults(handler=_export_phase)

    import_phase = commands.add_parser("import-phase", help="Importar fase sem sobrescrever.")
    import_phase.add_argument("package", type=Path)
    import_phase.add_argument("--project-dir", type=Path, default=Path.cwd())
    import_phase.set_defaults(handler=_import_phase)

    export_experiment = commands.add_parser("export-experiment", help="Empacotar um experimento.")
    export_experiment.add_argument("experiment_id")
    export_experiment.add_argument("output", type=Path)
    export_experiment.add_argument("--project-dir", type=Path, default=Path.cwd())
    export_experiment.set_defaults(handler=_export_experiment)

    import_experiment = commands.add_parser("import-experiment", help="Importar experimento sem sobrescrever.")
    import_experiment.add_argument("package", type=Path)
    import_experiment.add_argument("--project-dir", type=Path, default=Path.cwd())
    import_experiment.set_defaults(handler=_import_experiment)

    verify = commands.add_parser("verify-package", help="Verificar checksums e compatibilidade de pacote.")
    verify.add_argument("package", type=Path)
    verify.set_defaults(handler=_verify_package)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (OSError, ValueError, TypeError, FileExistsError) as exc:
        print(f"nlg: erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
