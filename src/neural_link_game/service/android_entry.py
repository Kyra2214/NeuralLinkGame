"""Ponto de entrada do núcleo para a ponte Kotlin (Chaquopy).

Mantém uma instância de ``CoreService`` por pasta de projeto e expõe somente texto JSON.
Não importa interface gráfica.
"""

from __future__ import annotations

import threading
from pathlib import Path

from neural_link_game.service.core_service import CoreService

_services: dict[str, CoreService] = {}
_lock = threading.Lock()


def _service(project_root: str) -> CoreService:
    key = str(Path(project_root).expanduser().resolve())
    with _lock:
        service = _services.get(key)
        if service is None:
            service = _services[key] = CoreService(key)
        return service


def handle_json(project_root: str, request_json: str) -> str:
    return _service(project_root).handle_json(request_json)
