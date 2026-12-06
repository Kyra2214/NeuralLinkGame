"""Contrato de serialização e validação do envelope JSON versionado."""

import json

import pytest

from neural_link_game.core.errors import PersistenceError, UnsupportedSchemaVersion
from neural_link_game.persistence.json_document import decode_document, encode_document


def test_document_roundtrip_is_deterministic_and_keeps_unicode():
    payload = {"nome": "fase-á", "nested": {"b": 2, "a": 1}}

    encoded = encode_document("phase", 1, payload)

    assert encoded == encode_document("phase", 1, payload)
    assert "fase-á" in encoded
    assert decode_document(
        encoded,
        expected_kind="phase",
        supported_schema_versions={1},
    ) == payload


@pytest.mark.parametrize("kind", ["", "  ", None, 1, False])
def test_encode_rejects_invalid_kind(kind):
    with pytest.raises(PersistenceError, match="tipo do documento"):
        encode_document(kind, 1, {})


@pytest.mark.parametrize("version", [True, False, 0, -1, 1.0, 1.5, "1", None])
def test_encode_rejects_non_positive_or_non_integer_schema_version(version):
    with pytest.raises(PersistenceError, match="schema_version"):
        encode_document("phase", version, {})


@pytest.mark.parametrize("payload", [None, [], "text", 1])
def test_encode_rejects_non_object_payload(payload):
    with pytest.raises(PersistenceError, match="payload"):
        encode_document("phase", 1, payload)


@pytest.mark.parametrize("payload", [{"value": object()}, {"value": float("nan")}, {"value": float("inf")}])
def test_encode_wraps_json_serialization_errors(payload):
    with pytest.raises(PersistenceError, match="não serializável"):
        encode_document("phase", 1, payload)


def test_decode_rejects_non_json_input_and_non_object_root():
    with pytest.raises(PersistenceError, match="JSON inválido"):
        decode_document(None, expected_kind="phase", supported_schema_versions={1})
    with pytest.raises(PersistenceError, match="raiz"):
        decode_document("[]", expected_kind="phase", supported_schema_versions={1})


def test_decode_rejects_wrong_kind_and_invalid_schema_version():
    with pytest.raises(PersistenceError, match="Tipo incompatível"):
        decode_document(
            json.dumps({"kind": "other", "schema_version": 1, "payload": {}}),
            expected_kind="phase",
            supported_schema_versions={1},
        )
    for version in (None, True, 1.5, "1"):
        with pytest.raises(PersistenceError, match="schema_version"):
            decode_document(
                json.dumps({"kind": "phase", "schema_version": version, "payload": {}}),
                expected_kind="phase",
                supported_schema_versions={1},
            )


def test_decode_distinguishes_unsupported_schema_from_malformed_schema():
    with pytest.raises(UnsupportedSchemaVersion):
        decode_document(
            json.dumps({"kind": "phase", "schema_version": 2, "payload": {}}),
            expected_kind="phase",
            supported_schema_versions={1},
        )


@pytest.mark.parametrize("payload", [None, [], "text", 1])
def test_decode_rejects_non_object_payload(payload):
    with pytest.raises(PersistenceError, match="payload"):
        decode_document(
            json.dumps({"kind": "phase", "schema_version": 1, "payload": payload}),
            expected_kind="phase",
            supported_schema_versions={1},
        )
