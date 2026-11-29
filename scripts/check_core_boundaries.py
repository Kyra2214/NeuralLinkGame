#!/usr/bin/env python3
"""Verificação estática da fronteira entre o núcleo e as interfaces (Fase 24).

Regras (via AST, sem importar nem executar o código do projeto):

1. Nenhum módulo do núcleo importa Tkinter, em nenhum nível.
2. Módulos de interface (``rendering``, ``editor``, ``lab/tk_dashboard.py``, ``lab/__main__.py``) só podem
   importar Tkinter dentro de funções/métodos (importação preguiçosa), nunca no topo.
3. Nenhum módulo do núcleo importa pacotes de interface (``rendering``, ``editor``,
   ``neural_link_game.lab.tk_dashboard``). Sem exceções declaradas (``ALLOWED_CORE_TO_UI`` vazio).

Sai com código 1 e lista as violações quando houver alguma.
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

PACKAGE = "neural_link_game"
UI_PACKAGES = ("rendering", "editor")
UI_FILES = {"lab/tk_dashboard.py", "lab/__main__.py"}
# Pontos de entrada de aplicação: podem carregar interfaces sob demanda.
APP_FILES = {"__main__.py", "cli.py"}
TK_ROOTS = {"tkinter", "_tkinter", "turtle"}
# (arquivo do núcleo relativo ao pacote, módulo importado): exceções documentadas.
# Vazio desde a Fase 24: nenhuma exceção restante.
ALLOWED_CORE_TO_UI: set[tuple[str, str]] = set()


def _is_ui(relative: Path) -> bool:
    posix = relative.as_posix()
    return relative.parts[0] in UI_PACKAGES or posix in UI_FILES


def _imports(tree: ast.AST):
    """Gera (módulo, linha, no_topo) para cada importação."""
    def visit(node: ast.AST, top_level: bool):
        for child in ast.iter_child_nodes(node):
            nested = top_level and not isinstance(
                child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
            )
            if isinstance(child, ast.Import):
                for alias in child.names:
                    yield alias.name, child.lineno, top_level
            elif isinstance(child, ast.ImportFrom):
                if child.level == 0 and child.module:
                    yield child.module, child.lineno, top_level
            yield from visit(child, nested)
    yield from visit(tree, True)


def check(source_root: Path) -> list[str]:
    package_dir = source_root / PACKAGE
    if not package_dir.is_dir():
        raise FileNotFoundError(f"Pacote não encontrado: {package_dir}")
    violations: list[str] = []
    for path in sorted(package_dir.rglob("*.py")):
        relative = path.relative_to(package_dir)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        ui = _is_ui(relative) or relative.as_posix() in APP_FILES
        for module, line, top_level in _imports(tree):
            root = module.split(".")[0]
            where = f"{relative.as_posix()}:{line}"
            if root in TK_ROOTS:
                if not ui:
                    violations.append(f"{where}: núcleo importa {module}.")
                elif top_level:
                    violations.append(f"{where}: {module} importado no topo; use importação preguiçosa.")
            elif not ui and module.startswith(PACKAGE + "."):
                parts = module.split(".")
                target = Path(*parts[1:]) if len(parts) > 1 else Path()
                target_posix = target.as_posix()
                is_ui_target = (
                    parts[1] in UI_PACKAGES
                    or any(target_posix == item[:-3] or target_posix.startswith(item[:-3] + "/") for item in UI_FILES)
                )
                if is_ui_target and (relative.as_posix(), module) not in ALLOWED_CORE_TO_UI:
                    violations.append(f"{where}: núcleo importa interface {module}.")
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
