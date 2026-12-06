"""Publicação de arquivo sem sobrescrever, com visibilidade atômica."""

from __future__ import annotations

import ctypes
import errno
import os
import shutil
import tempfile
from pathlib import Path


_AT_FDCWD = -100
_RENAME_NOREPLACE = 1


def _rename_noreplace(source: str | Path, destination: str | Path) -> None:
    """Renomeia atomicamente sem substituir; requer renameat2 no sistema."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        renameat2 = libc.renameat2
    except (AttributeError, OSError) as exc:
        raise NotImplementedError(
            "o sistema não oferece renameat2(RENAME_NOREPLACE)"
        ) from exc

    renameat2.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    )
    renameat2.restype = ctypes.c_int
    result = renameat2(
        _AT_FDCWD,
        os.fsencode(source),
        _AT_FDCWD,
        os.fsencode(destination),
        _RENAME_NOREPLACE,
    )
    if result == 0:
        return

    error = ctypes.get_errno()
    if error == errno.EEXIST:
        raise FileExistsError(destination)
    raise OSError(error, os.strerror(error), os.fspath(destination))


def link_or_copy_no_overwrite(source: str | Path, destination: str | Path) -> None:
    """Publica source em destination sem nunca sobrescrever.

    Primeiro tenta hard link, que publica atomicamente. Se o sistema de
    arquivos não oferece hard links, copia para um temporário no mesmo
    diretório, sincroniza os dados e usa renameat2(RENAME_NOREPLACE) para
    tornar o destino visível de uma só vez.

    Se o sistema não oferecer nenhum mecanismo atômico sem sobrescrita,
    falha de forma fechada: não publica um destino parcialmente copiado.
    """
    source_path = Path(source)
    destination_path = Path(destination)
    link = getattr(os, "link", None)
    if link is not None:
        try:
            link(source_path, destination_path)
            return
        except FileExistsError:
            raise
        except (NotImplementedError, PermissionError, OSError) as exc:
            if destination_path.exists():
                raise FileExistsError(destination_path) from exc

    temporary_path: Path | None = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination_path.name}.",
            suffix=".publishing",
            dir=destination_path.parent,
        )
        temporary_path = Path(temporary_name)
        with source_path.open("rb") as reader, os.fdopen(descriptor, "wb") as writer:
            shutil.copyfileobj(reader, writer)
            writer.flush()
            os.fsync(writer.fileno())
        _rename_noreplace(temporary_path, destination_path)
        temporary_path = None
        try:
            directory_fd = os.open(destination_path.parent, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
