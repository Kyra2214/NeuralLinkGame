#!/usr/bin/env python3
"""Verificação estática: nenhum experimento entra no código.

Regra do projeto (inviolável): experimentos existem apenas em documentos
(`docs/`, `README.md`, `CHANGELOG.md`, `RESUME_SESSION.md`). O código não cita
experimentos numerados, não tem perfis, IDs, configurações nem diretórios
fixos de experimento. Um experimento novo é iniciado pelo usuário, informando
o que precisar por argumentos genéricos (por exemplo ``--experiment-id``).

Examina `src/`, `tests/`, `scripts/` e `android/` (arquivos de texto, sem
importar nem executar nada) e falha se encontrar um identificador de
experimento numerado. Sai com código 1 e lista as ocorrências.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CODE_DIRS = ("src", "tests", "scripts", "android")
SKIP_DIRS = {".git", "__pycache__", "build", ".gradle", "node_modules", ".venv", "venv"}
# Montado por partes para o próprio verificador não casar com o padrão.
PATTERN = re.compile("(?i)\\b" + "ex" + "p" + "[-_ ]?\\d{1,3}\\b")


def scan(root: Path) -> list[tuple[str, int, str]]:
    found: list[tuple[str, int, str]] = []
    for name in CODE_DIRS:
        base = root / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or SKIP_DIRS.intersection(path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue  # binário
            for number, line in enumerate(text.splitlines(), start=1):
                if PATTERN.search(line):
                    found.append((path.relative_to(root).as_posix(), number, line.strip()[:120]))
    return found


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    violations = scan(root)
    if violations:
        print("Experimentos devem existir só em documentos; encontrados no código:")
        for file, number, line in violations:
            print(f"  {file}:{number}: {line}")
        return 1
    print("Código sem referências a experimentos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
