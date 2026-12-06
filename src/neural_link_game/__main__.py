"""Interface de linha de comando do NeuralLinkGame."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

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

    update_check = commands.add_parser("update-check", help="Planejar atualização sem modificar dados.")
    update_check.add_argument("--project-dir", type=Path, default=Path.cwd())

    migrate = commands.add_parser("migrate", help="Migrar documentos selecionados sem sobrescrever originais.")
    migrate.add_argument("--project-dir", type=Path, default=Path.cwd())
    migrate.add_argument("--file", action="append", dest="files", required=True)
    migrate.add_argument("--backup", type=Path)

    restore_backup = commands.add_parser(
        "restore-backup", help="Restaurar um backup em uma nova pasta, sem mesclar dados."
    )
    restore_backup.add_argument("--source", type=Path, required=True)
    restore_backup.add_argument("--destination", type=Path, required=True)

    backup = commands.add_parser("backup", help="Criar, verificar ou restaurar backup completo.")
    backup_commands = backup.add_subparsers(dest="backup_command", required=True)
    backup_create = backup_commands.add_parser("create", help="Criar backup completo com snapshot SQLite.")
    backup_create.add_argument("--project-dir", type=Path, default=Path.cwd())
    backup_create.add_argument("--output", type=Path, required=True)
    backup_verify = backup_commands.add_parser("verify", help="Verificar manifesto e hashes do backup.")
    backup_verify.add_argument("--project-dir", type=Path, default=Path.cwd())
    backup_verify.add_argument("--source", type=Path, required=True)
    backup_restore = backup_commands.add_parser("restore", help="Restaurar sem sobrescrever arquivos existentes.")
    backup_restore.add_argument("--project-dir", type=Path, required=True)
    backup_restore.add_argument("--source", type=Path, required=True)

    examples = commands.add_parser(
        "examples", help="Instalar o conjunto de fases demonstrativas.",
        description="Instalar o conjunto de fases demonstrativas.",
    )
    examples.add_argument("--project-dir", type=Path, default=Path.cwd())

    validate = commands.add_parser("validate-phase", help="Validar um documento de fase.")
    validate.add_argument("file", type=Path)

    gallery = commands.add_parser("gallery", help="Listar fases locais sem modificá-las.")
    gallery.add_argument("--project-dir", type=Path, default=Path.cwd())
    gallery.add_argument("--include-invalid", action="store_true")

    binary_manifest = commands.add_parser(
        "binary-manifest", help="Criar manifesto SHA-256 para arquivos binários selecionados."
    )
    binary_manifest.add_argument("--project-dir", type=Path, default=Path.cwd())
    binary_manifest.add_argument("--output", type=Path, default=Path(".neural_link_game/binary-manifest.json"))
    binary_manifest.add_argument("--file", action="append", dest="files", required=True)

    verify_binaries = commands.add_parser(
        "verify-binaries", help="Verificar arquivos binários por manifesto, sem alterá-los."
    )
    verify_binaries.add_argument("--project-dir", type=Path, default=Path.cwd())
    verify_binaries.add_argument("--manifest", type=Path, default=Path(".neural_link_game/binary-manifest.json"))

    bundle = commands.add_parser("bundle", help="Importar/exportar/verificar pacotes portáteis.")
    bundle_commands = bundle.add_subparsers(dest="bundle_command", required=True)
    export = bundle_commands.add_parser("export", help="Exportar fases e experimentos.")
    export.add_argument("--project-dir", type=Path, default=Path.cwd())
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--phase", action="append", dest="phase_ids")
    export.add_argument("--experiment", action="append", dest="experiment_ids")
    export.add_argument("--no-project-data", action="store_true", help="Omitir knowledge/, generations/ e checkpoints/.")
    export.add_argument(
        "--external-file", action="append", dest="external_files", default=[], metavar="NOME=CAMINHO",
        help="Incluir arquivo externo em knowledge/external/NOME (pode ser repetido).",
    )
    imported = bundle_commands.add_parser("import", help="Importar um pacote sem sobrescrever dados.")
    imported.add_argument("--project-dir", type=Path, default=Path.cwd())
    imported.add_argument("--source", type=Path, required=True)
    verify = bundle_commands.add_parser("verify", help="Verificar pacote sem importar arquivos.")
    verify.add_argument("--source", type=Path, required=True)
    return parser


def _missing_project_message(project_dir: Path) -> str | None:
    """Mensagem de erro se `project_dir` não for uma pasta existente; senão `None`."""
    path = Path(project_dir).expanduser()
    if not path.exists():
        return f"Erro: o projeto não existe: {path}"
    if not path.is_dir():
        return f"Erro: o caminho do projeto não é uma pasta: {path}"
    return None


def _expected_errors() -> tuple[type[BaseException], ...]:
    """Erros esperados de uso (arquivo ausente, conflito, dado recusado), sem `Exception` genérica.

    Qualquer outra exceção (p. ex. `TypeError`, `KeyError`, `ValueError` simples,
    `PermissionError`) indica defeito ou ambiente anormal e mantém o traceback.
    """
    from neural_link_game.core.errors import (
        BackupError, BinaryIntegrityError, ConfigurationError, PersistenceError,
        ProjectUpdateError,
    )
    from neural_link_game.distribution.portable import PortableBundleError
    from neural_link_game.persistence.migrations import DocumentMigrationError
    return (
        FileNotFoundError, FileExistsError, NotADirectoryError,
        PersistenceError, ConfigurationError, BackupError, ProjectUpdateError,
        BinaryIntegrityError, PortableBundleError, DocumentMigrationError,
    )


_OS_ERROR_LABELS = (
    (FileNotFoundError, "arquivo ou pasta não encontrado"),
    (FileExistsError, "já existe"),
    (NotADirectoryError, "não é uma pasta"),
)


def _describe_error(exc: BaseException) -> str:
    """Texto curto e claro para um erro esperado."""
    if isinstance(exc, OSError):
        name = exc.filename
        if name is None and len(exc.args) == 1 and isinstance(exc.args[0], os.PathLike):
            name = exc.args[0]
        if name is not None:
            for kind, label in _OS_ERROR_LABELS:
                if isinstance(exc, kind):
                    return f"{label}: {name}"
    return str(exc) or type(exc).__name__


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _dispatch(args, parser)
    except _expected_errors() as exc:
        print(f"Erro: {_describe_error(exc)}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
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

    if args.command == "restore-backup":
        from neural_link_game.distribution.update import ProjectUpdateManager
        destination = ProjectUpdateManager().restore_backup_to_new_project(
            args.source, args.destination
        )
        print(f"Backup restaurado em novo projeto: {destination}")
        return 0

    if args.command == "backup":
        from neural_link_game.persistence.backup import ProjectBackup
        manager = ProjectBackup(args.project_dir if hasattr(args, "project_dir") else Path.cwd())
        if args.backup_command == "create":
            problem = _missing_project_message(args.project_dir)
            if problem is not None:
                print(problem, file=sys.stderr)
                return 2
            output = manager.create(args.output)
            print(f"Backup criado: {output}")
            return 0
        if args.backup_command == "verify":
            manifest = manager.inspect(args.source)
            print(json.dumps(manifest, ensure_ascii=False, indent=2))
            return 0
        restored = ProjectBackup(args.project_dir).restore(args.source, overwrite=False)
        print(f"{len(restored)} arquivo(s) restaurado(s).")
        for path in restored:
            print(path)
        return 0

    if args.command == "update-check":
        from neural_link_game.distribution.update import ProjectUpdatePlanner
        report = ProjectUpdatePlanner().plan(args.project_dir)
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return 0 if report.can_migrate else 2

    if args.command == "migrate":
        from neural_link_game.distribution.update import ProjectUpdateManager
        migrated = ProjectUpdateManager().apply_migrations(
            args.project_dir, tuple(args.files), backup_path=args.backup
        )
        for path in migrated:
            print(path)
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

    if args.command == "validate-phase":
        from neural_link_game.domain.phase_validation import PhaseValidator
        from neural_link_game.persistence.phase_codec import decode_phase
        phase = decode_phase(args.file.read_text(encoding="utf-8"))
        result = PhaseValidator().validate(phase)
        print(json.dumps({
            "phase_id": phase.phase_id, "name": phase.name,
            "valid": result.is_valid,
            "issues": [
                {"severity": issue.severity.value, "code": issue.code,
                 "message": issue.message, "entity_id": issue.entity_id}
                for issue in result.issues
            ],
        }, ensure_ascii=False, indent=2))
        return 0 if result.is_valid else 2

    if args.command == "gallery":
        from neural_link_game.persistence.phase_gallery import PhaseGallery
        problem = _missing_project_message(args.project_dir)
        if problem is not None:
            print(problem, file=sys.stderr)
            return 2
        entries = PhaseGallery(args.project_dir).list_entries(
            include_invalid=args.include_invalid
        )
        for entry in entries:
            status = "OK" if entry.valid else "INVALID"
            print(f"[{status}] {entry.phase_id or entry.path.name} | {entry.name} | {entry.path}")
            if entry.error:
                print(f"  erro: {entry.error}")
        return 0 if all(entry.valid for entry in entries) else 2

    if args.command == "binary-manifest":
        from neural_link_game.persistence.binary_integrity import BinaryArtifactVerifier
        path = BinaryArtifactVerifier(args.project_dir).write_manifest(
            tuple(args.files), args.output
        )
        print(f"Manifesto binário criado: {path}")
        return 0

    if args.command == "verify-binaries":
        from neural_link_game.persistence.binary_integrity import BinaryArtifactVerifier
        report = BinaryArtifactVerifier(args.project_dir).verify(args.manifest)
        print(json.dumps({
            "checked_files": report.checked_files,
            "valid": report.is_valid,
            "issues": [
                {"path": issue.path, "code": issue.code, "message": issue.message}
                for issue in report.issues
            ],
        }, ensure_ascii=False, indent=2))
        return 0 if report.is_valid else 2

    if args.command == "bundle":
        from neural_link_game.distribution import PortableBundleManager
        manager = PortableBundleManager()
        if args.bundle_command == "export":
            if any("=" not in spec or not all(spec.split("=", 1)) for spec in args.external_files):
                parser.error("--external-file exige o formato NOME=CAMINHO.")
            destination = manager.export_project(
                args.project_dir,
                args.output,
                phase_ids=tuple(args.phase_ids) if args.phase_ids else None,
                experiment_ids=tuple(args.experiment_ids) if args.experiment_ids else None,
                include_project_data=not args.no_project_data,
                extra_files=tuple(
                    (f"knowledge/external/{spec.split('=', 1)[0]}", spec.split('=', 1)[1])
                    for spec in args.external_files
                    if "=" in spec and spec.split("=", 1)[0] and spec.split("=", 1)[1]
                ),
            )
            print(f"Pacote exportado: {destination}")
            return 0
        if args.bundle_command == "verify":
            report = manager.verify(args.source)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["valid"] else 2
        written = manager.import_bundle(args.source, args.project_dir)
        print(f"{len(written)} arquivo(s) importado(s) em {args.project_dir}.")
        for path in written:
            print(path)
        return 0

    parser.error(f"Comando não reconhecido: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
