"""Envelope JSON versionado para dados persistidos do projeto."""

import json
from typing import Any

from neural_link_game.core.errors import PersistenceError, UnsupportedSchemaVersion


def encode_document(kind: str, schema_version: int, payload: dict[str, Any]) -> str:
    if not isinstance(kind, str) or not kind.strip():
        raise PersistenceError("O tipo do documento não pode ser vazio.")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version < 1
    ):
        raise PersistenceError("schema_version deve ser inteiro maior ou igual a 1.")
    if not isinstance(payload, dict):
        raise PersistenceError("payload deve ser um objeto JSON.")

    document = {
        "kind": kind,
        "schema_version": schema_version,
        "payload": payload,
    }
    try:
        return json.dumps(
            document,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise PersistenceError(f"Documento não serializável: {exc}") from exc


def decode_document(
    content: str,
    *,
    expected_kind: str,
    supported_schema_versions: set[int],
) -> dict[str, Any]:
    try:
        document = json.loads(content)
    except (json.JSONDecodeError, TypeError, UnicodeDecodeError) as exc:
        raise PersistenceError(f"JSON inválido: {exc}") from exc

    if not isinstance(document, dict):
        raise PersistenceError("A raiz do documento deve ser um objeto JSON.")
    if document.get("kind") != expected_kind:
        raise PersistenceError(
            f"Tipo incompatível: esperado {expected_kind!r}, "
            f"recebido {document.get('kind')!r}."
        )

    version = document.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise PersistenceError("schema_version ausente ou inválido.")
    if version not in supported_schema_versions:
        raise UnsupportedSchemaVersion(
            f"Versão {version} não suportada para {expected_kind!r}."
        )

    payload = document.get("payload")
    if not isinstance(payload, dict):
        raise PersistenceError("payload ausente ou inválido.")
    return payload
