#!/usr/bin/env python3
"""Inventário de bibliotecas nativas carregadas pelo Python da plataforma atual.

Deve ser executado em cada plataforma de release (Linux, Windows, macOS), no mesmo
Python usado para construir/distribuir. O resultado é um JSON versionado com versões
reportadas pelos módulos da biblioteca padrão e, quando a plataforma permite, os
arquivos de bibliotecas nativas realmente mapeados no processo, com tamanho e SHA-256.

O inventário não declara licenças: ele apenas lista o que existe. A confirmação das
licenças e avisos de cada componente permanece uma etapa humana registrada em
``docs/NATIVE_LIBRARIES.md``.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1

# Módulos de extensão cujas bibliotecas nativas interessam à distribuição.
_PROBE_MODULES = (
    "_tkinter", "_sqlite3", "_ssl", "_hashlib", "_ctypes", "zlib", "_bz2",
    "_lzma", "pyexpat", "_decimal", "_uuid", "readline",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _reported_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {}

    def probe(key: str, module: str, attribute: str) -> None:
        try:
            versions[key] = str(getattr(importlib.import_module(module), attribute))
        except Exception:
            versions[key] = None

    probe("sqlite", "sqlite3", "sqlite_version")
    probe("openssl", "ssl", "OPENSSL_VERSION")
    probe("zlib", "zlib", "ZLIB_VERSION")
    probe("expat", "pyexpat", "EXPAT_VERSION")
    try:
        import tkinter
        interpreter = tkinter.Tcl()
        versions["tcl"] = str(interpreter.eval("info patchlevel"))
        versions["tk_compiled"] = str(tkinter.TkVersion)
    except Exception:
        versions["tcl"] = None
        versions["tk_compiled"] = None
    return versions


def _probe_modules() -> dict[str, str | None]:
    """Importa cada módulo de extensão e informa o arquivo que o fornece."""
    found: dict[str, str | None] = {}
    for name in _PROBE_MODULES:
        try:
            module = importlib.import_module(name)
        except Exception:
            found[name] = None
            continue
        found[name] = getattr(module, "__file__", None) or "built-in"
    return found


def _linux_mapped_libraries() -> list[Path]:
    paths: set[Path] = set()
    try:
        lines = Path("/proc/self/maps").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        parts = line.split(maxsplit=5)
        if len(parts) < 6:
            continue
        name = parts[5].strip()
        if name.startswith("/") and (".so" in Path(name).name):
            paths.add(Path(name))
    return sorted(paths)


def _windows_loaded_modules() -> list[Path]:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("Psapi.dll", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.EnumProcessModules.argtypes = (
        wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    )
    psapi.EnumProcessModules.restype = wintypes.BOOL
    psapi.GetModuleFileNameExW.argtypes = (
        wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD,
    )
    psapi.GetModuleFileNameExW.restype = wintypes.DWORD
    process = kernel32.GetCurrentProcess()
    capacity = 2048
    modules = (wintypes.HMODULE * capacity)()
    needed = wintypes.DWORD()
    if not psapi.EnumProcessModules(
        process, modules, ctypes.sizeof(modules), ctypes.byref(needed)
    ):
        return []
    count = min(capacity, needed.value // ctypes.sizeof(wintypes.HMODULE))
    paths: set[Path] = set()
    buffer = ctypes.create_unicode_buffer(32768)
    for index in range(count):
        if psapi.GetModuleFileNameExW(process, modules[index], buffer, len(buffer)):
            paths.add(Path(buffer.value))
    return sorted(paths)


def _loaded_native_files() -> tuple[list[Path], str | None]:
    """Retorna (arquivos, limitação). Limitação não nula descreve o que não foi coberto."""
    if sys.platform.startswith(("linux", "android")):
        # Python 3.13+ no Android/Termux reporta sys.platform == "android"; /proc/self/maps existe.
        return _linux_mapped_libraries(), None
    if sys.platform == "win32":
        return _windows_loaded_modules(), None
    return [], (
        f"Listagem de bibliotecas mapeadas não implementada em {sys.platform!r}; "
        "registrar manualmente (por exemplo com otool -L nos módulos de extensão)."
    )


def build_inventory() -> dict:
    versions = _reported_versions()
    modules = _probe_modules()  # importa os módulos antes de ler os mapeamentos
    files, limitation = _loaded_native_files()
    libraries = []
    for path in files:
        entry: dict[str, object] = {"path": str(path), "name": path.name}
        try:
            stat = path.stat()
            entry["size_bytes"] = stat.st_size
            entry["sha256"] = _sha256(path)
        except OSError as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        libraries.append(entry)
    return {
        "kind": "native_library_inventory",
        "schema_version": SCHEMA_VERSION,
        "created": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": sys.version,
            "implementation": platform.python_implementation(),
            "libc": " ".join(filter(None, platform.libc_ver())) or None,
        },
        "reported_versions": versions,
        "extension_modules": modules,
        "libraries": libraries,
        "limitations": [item for item in (
            limitation,
            "Lista somente o que foi carregado após importar os módulos sondados; "
            "bibliotecas carregadas sob demanda (plugins Tcl, codecs opcionais) podem faltar.",
            "Não afirma licenças; confirmar em docs/NATIVE_LIBRARIES.md.",
        ) if item],
    }


def write_inventory(output: Path, inventory: dict | None = None) -> dict:
    inventory = inventory if inventory is not None else build_inventory()
    raw = output.expanduser()
    if raw.is_symlink() or any(parent.is_symlink() for parent in raw.parents):
        raise ValueError("O caminho de saída não pode conter links simbólicos.")
    target = raw.parent.resolve() / raw.name
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("wb") as handle:
            handle.write((json.dumps(inventory, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return inventory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("dist") / f"native-libraries-{platform.system().lower()}-{platform.machine().lower()}.json",
    )
    args = parser.parse_args(argv)
    inventory = write_inventory(args.output)
    print(f"Inventário nativo criado com {len(inventory['libraries'])} arquivos: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
