#!/usr/bin/env python3
"""Verificação estática da fronteira entre o núcleo Python e a interface Android (Fase 24).

A interface é Kotlin/Compose; o pacote Python é somente núcleo (via AST, sem executar o código):

1. Não existem pacotes de interface no núcleo (``rendering``, ``editor``).
2. Nenhum módulo importa esses pacotes.

Sai com código 1 e lista as violações quando houver alguma.
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

PACKAGE = "neural_link_game"
FORBIDDEN_UI_PACKAGES = ("rendering", "editor")


def _imports(tree: ast.AST):
    """Gera (módulo, linha) para cada importação absoluta."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node.lineno
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module, node.lineno


def check(source_root: Path) -> list[str]:
    package_dir = source_root / PACKAGE
    if not package_dir.is_dir():
        raise FileNotFoundError(f"Pacote não encontrado: {package_dir}")
    violations: list[str] = []
    for name in FORBIDDEN_UI_PACKAGES:
        if (package_dir / name).exists():
            violations.append(f"{name}/: pacote de interface não pertence ao núcleo Android.")
    for path in sorted(package_dir.rglob("*.py")):
        relative = path.relative_to(package_dir)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for module, line in _imports(tree):
            where = f"{relative.as_posix()}:{line}"
            parts = module.split(".")
            if module.startswith(PACKAGE + ".") and parts[1] in FORBIDDEN_UI_PACKAGES:
                violations.append(f"{where}: importa interface {module}.")
    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "src")
    args = parser.parse_args(argv)
    violations = check(args.source)
    for item in violations:
        print(item)
    if violations:
        print(f"{len(violations)} violação(ões) de fronteira.")
        return 1
    print("Fronteira núcleo/interface respeitada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
