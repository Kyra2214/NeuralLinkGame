"""Compatibilidade: a codificação de fases vive em ``persistence.phase_codec``.

O módulo foi movido para que o núcleo não dependa do pacote de editor (Fase 24).
Este reexport preserva importações existentes.
"""

from neural_link_game.persistence.phase_codec import (  # noqa: F401
    PHASE_SCHEMA_VERSION,
    decode_phase,
    encode_phase,
    phase_payload,
)

__all__ = ["PHASE_SCHEMA_VERSION", "decode_phase", "encode_phase", "phase_payload"]
