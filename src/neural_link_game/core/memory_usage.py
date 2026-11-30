"""Medição de memória residente do processo sem dependências externas (Android)."""

from __future__ import annotations

import os
from pathlib import Path
import sys


def process_resident_memory_bytes() -> int | None:
    """Retorna o RSS atual lido de ``/proc``; ``None`` se indisponível.

    Disponível apenas quando ``sys.platform == "android"`` (app e Termux).
    """
    if sys.platform == "android":
        try:
            resident_pages = int(Path("/proc/self/statm").read_text(encoding="ascii").split()[1])
            return resident_pages * int(os.sysconf("SC_PAGE_SIZE"))
        except (OSError, ValueError, IndexError):
            return None
    return None
