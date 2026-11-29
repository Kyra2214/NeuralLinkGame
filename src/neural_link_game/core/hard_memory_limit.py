"""Limite rígido de memória imposto pelo sistema operacional (melhor esforço).

Complementa o teto amostrado de ``ExecutionBudget.max_memory_bytes``: aqui o próprio
sistema operacional recusa alocações acima do limite, que chegam ao Python como
``MemoryError``. Os mecanismos medem grandezas diferentes e isso é explícito:

- Linux e Android: ``RLIMIT_AS`` limita o espaço de endereçamento *virtual* do processo (não o
  RSS). É reversível: o limite anterior é restaurado por ``release_hard_memory_limit``.
- Windows: Job Object com ``JOB_OBJECT_LIMIT_PROCESS_MEMORY`` limita a memória
  *commit* do processo. Um limite de job aplicado ao processo atual não pode ser
  removido; o handle é marcado como não reversível.
- Android: o kernel aceita RLIMIT_AS, mas o sistema também encerra apps por pressão de
  memória (low memory killer) independentemente deste limite; ele não o substitui.
- macOS e demais plataformas: não há mecanismo confiável; a aplicação é recusada com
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
    """O sistema operacional atual não oferece (ou recusou) um limite rígido."""


@dataclass(frozen=True, slots=True)
class HardMemoryLimitHandle:
    mechanism: str
    limit_bytes: int
    reversible: bool
    previous: tuple[int, int] | None = None


def hard_memory_limit_mechanism() -> str | None:
    """Nome do mecanismo disponível nesta plataforma, ou ``None``."""
    if sys.platform.startswith("linux") or sys.platform == "android":
        try:
            import resource  # noqa: F401
        except ImportError:
            return None
        return "rlimit_as"
    if sys.platform == "win32":
        return "job_object_process_memory"
    return None


def apply_hard_memory_limit(limit_bytes: int) -> HardMemoryLimitHandle:
    if isinstance(limit_bytes, bool) or not isinstance(limit_bytes, int) or limit_bytes < 1:
        raise ValueError("limit_bytes deve ser inteiro positivo.")
    mechanism = hard_memory_limit_mechanism()
    if mechanism is None:
        raise HardMemoryLimitUnavailable(
            f"Limite rígido de memória indisponível em {sys.platform!r}."
        )
    if mechanism == "rlimit_as":
        return _apply_rlimit_as(limit_bytes)
    return _apply_windows_job_limit(limit_bytes)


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


def _apply_windows_job_limit(limit_bytes: int) -> HardMemoryLimitHandle:
    import ctypes
    from ctypes import wintypes

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimits),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    job_object_extended_limit_information = 9
    job_object_limit_process_memory = 0x00000100

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = (
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
    )
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise HardMemoryLimitUnavailable(
            f"CreateJobObjectW falhou (erro {ctypes.get_last_error()})."
        )
    limits = ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = job_object_limit_process_memory
    limits.ProcessMemoryLimit = limit_bytes
    if not kernel32.SetInformationJobObject(
        job, job_object_extended_limit_information,
        ctypes.byref(limits), ctypes.sizeof(limits),
    ):
        error = ctypes.get_last_error()
        kernel32.CloseHandle(job)
        raise HardMemoryLimitUnavailable(f"SetInformationJobObject falhou (erro {error}).")
    if not kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess()):
        error = ctypes.get_last_error()
        kernel32.CloseHandle(job)
        raise HardMemoryLimitUnavailable(
            f"AssignProcessToJobObject falhou (erro {error}); o processo pode já "
            "pertencer a um job que o impede."
        )
    # O handle é mantido aberto de propósito: o limite vale enquanto o processo viver
    # e não pode ser removido do processo atual.
    return HardMemoryLimitHandle("job_object_process_memory", limit_bytes, False, None)
