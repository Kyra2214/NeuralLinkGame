"""Limite rígido de memória imposto pelo sistema operacional (melhor esforço).

Complementa o teto amostrado de ``ExecutionBudget.max_memory_bytes``: aqui o próprio
sistema operacional recusa alocações acima do limite, que chegam ao Python como
``MemoryError``. Os mecanismos medem grandezas diferentes e isso é explícito:

- Android: ``RLIMIT_AS`` limita o espaço de endereçamento *virtual* do processo
  (não o RSS). É reversível: o limite anterior é restaurado por ``release_hard_memory_limit``.
  O kernel aceita RLIMIT_AS, mas o sistema também encerra apps por pressão de memória
  (low memory killer) independentemente deste limite; ele não o substitui.
- Ambientes sem esse mecanismo: não há alternativa suportada; a aplicação é recusada com
  ``HardMemoryLimitUnavailable`` em vez de fingir proteção.

Não depende de bibliotecas externas.
"""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


class HardMemoryLimitUnavailable(RuntimeError):
    """O sistema não oferece (ou recusou) um limite rígido."""


@dataclass(frozen=True, slots=True)
class HardMemoryLimitHandle:
    mechanism: str
    limit_bytes: int
    reversible: bool
    previous: tuple[int, int] | None = None


def hard_memory_limit_mechanism() -> str | None:
    """Nome do mecanismo disponível no aparelho, ou ``None``.

    Disponível apenas quando ``sys.platform == "android"`` (app e Termux).
    """
    if sys.platform == "android":
        try:
            import resource  # noqa: F401
        except ImportError:
            return None
        return "rlimit_as"
    return None


def apply_hard_memory_limit(limit_bytes: int) -> HardMemoryLimitHandle:
    if isinstance(limit_bytes, bool) or not isinstance(limit_bytes, int) or limit_bytes < 1:
        raise ValueError("limit_bytes deve ser inteiro positivo.")
    mechanism = hard_memory_limit_mechanism()
    if mechanism is None:
        raise HardMemoryLimitUnavailable(
            f"Limite rígido de memória indisponível em {sys.platform!r}."
        )
    return _apply_rlimit_as(limit_bytes)


def release_hard_memory_limit(handle: HardMemoryLimitHandle) -> bool:
    """Restaura o limite anterior quando possível; retorna se algo foi restaurado."""
    if not handle.reversible or handle.previous is None:
        return False
    if handle.mechanism == "rlimit_as":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, handle.previous)
        return True
    return False


@contextmanager
def hard_memory_limit(limit_bytes: int) -> Iterator[HardMemoryLimitHandle]:
    handle = apply_hard_memory_limit(limit_bytes)
    try:
        yield handle
    finally:
        release_hard_memory_limit(handle)


def _current_virtual_bytes() -> int | None:
    try:
        pages = int(Path("/proc/self/statm").read_text(encoding="ascii").split()[0])
        return pages * int(os.sysconf("SC_PAGE_SIZE"))
    except (OSError, ValueError, IndexError):
        return None


def _apply_rlimit_as(limit_bytes: int) -> HardMemoryLimitHandle:
    import resource

    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if hard != resource.RLIM_INFINITY and limit_bytes > hard:
        raise ValueError("limit_bytes excede o limite máximo (hard) do sistema.")
    current = _current_virtual_bytes()
    if current is not None and limit_bytes <= current:
        raise ValueError(
            "limit_bytes não excede a memória virtual atual do processo "
            f"({current} bytes); RLIMIT_AS mede espaço virtual, não RSS."
        )
    try:
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, hard))
    except (ValueError, OSError) as exc:
        raise HardMemoryLimitUnavailable(f"RLIMIT_AS recusado: {exc}") from exc
    return HardMemoryLimitHandle("rlimit_as", limit_bytes, True, (soft, hard))
