"""Distribuição, pacotes portáteis e compatibilidade."""
from neural_link_game.distribution.project import ProjectInitializer
from neural_link_game.distribution.portable import (
    BUNDLE_KIND, BUNDLE_MANIFEST, PortableBundleError, PortableBundleManager,
)

__all__ = ["BUNDLE_KIND", "BUNDLE_MANIFEST", "PortableBundleError", "PortableBundleManager"]
