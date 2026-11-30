"""Publicação de arquivo sem sobrescrever, compatível com o Python do Android e do Termux."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def link_or_copy_no_overwrite(source: str | Path, destination: str | Path) -> None:
    """Publica ``source`` em ``destination`` sem nunca sobrescrever.

    Usa ``os.link`` quando disponível (atômico). No Android/Termux o Python
    não expõe ``os.link`` (ou o sistema de arquivos recusa links físicos);
    nesse caso cria o destino com ``O_EXCL`` e copia o conteúdo, removendo o
    destino parcial se a cópia falhar. ``FileExistsError`` se já existir.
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
    try:
        with source_path.open("rb") as reader, destination_path.open("xb") as writer:
            shutil.copyfileobj(reader, writer)
            writer.flush()
            os.fsync(writer.fileno())
    except FileExistsError:
        raise
    except BaseException:
        destination_path.unlink(missing_ok=True)
        raise
