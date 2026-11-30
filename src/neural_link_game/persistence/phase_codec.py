"""Codificação e validação de arquivos de fase."""

from typing import Any

from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.persistence.json_document import decode_document, encode_document


PHASE_SCHEMA_VERSION = 1


def encode_phase(phase: PhaseDocument) -> str:
    if phase.schema_version != PHASE_SCHEMA_VERSION:
        raise ValueError("Versão de fase incompatível com esta versão do app.")
    return encode_document("phase", PHASE_SCHEMA_VERSION, phase.to_dict())


def decode_phase(content: str) -> PhaseDocument:
    payload = decode_document(
        content,
        expected_kind="phase",
        supported_schema_versions={PHASE_SCHEMA_VERSION},
    )
    phase = PhaseDocument.from_dict(payload)
    if phase.schema_version != PHASE_SCHEMA_VERSION:
        raise ValueError("schema_version do envelope e da fase divergem.")
    return phase


def phase_payload(content: str) -> dict[str, Any]:
    """Retorna o payload validado sem criar uma segunda representação do schema."""
    return decode_document(
        content,
        expected_kind="phase",
        supported_schema_versions={PHASE_SCHEMA_VERSION},
    )
