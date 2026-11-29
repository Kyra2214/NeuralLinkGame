"""Fachada de serviço do núcleo, sem dependência de interface gráfica."""

from neural_link_game.service.core_service import API_VERSION, CoreService

__all__ = ["API_VERSION", "CoreService"]
