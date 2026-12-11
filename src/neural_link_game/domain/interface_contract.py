"""Contratos semânticos versionados das interfaces sensório-motoras.

O contrato é deliberadamente declarativo: dimensão igual não prova equivalência.
A assinatura canônica permite detectar mudanças de significado, parâmetros,
normalização ou política de acesso sem reinterpretar pesos silenciosamente.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any


_ACTION_VERSION = re.compile(r"^(?P<name>.+)_v(?P<version>[1-9][0-9]*)$")


@dataclass(frozen=True, slots=True)
class InterfaceContract:
    """Descrição mínima e verificável de um canal de sensor ou ação."""

    kind: str
    contract_id: str
    version: int
    width: int
    semantics: str
    unit: str = "normalized"
    normalization: str = ""
    parameters: tuple[tuple[str, str], ...] = ()
    access_class: str = "public"

    def __post_init__(self) -> None:
        if self.kind not in {"sensor", "action"}:
            raise ValueError("kind do contrato deve ser 'sensor' ou 'action'.")
        if not isinstance(self.contract_id, str) or not self.contract_id.strip():
            raise ValueError("contract_id não pode ser vazio.")
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise ValueError("version deve ser inteiro positivo.")
        if isinstance(self.width, bool) or not isinstance(self.width, int) or self.width < 1:
            raise ValueError("width deve ser inteiro positivo.")
        if not isinstance(self.semantics, str) or not self.semantics.strip():
            raise ValueError("semantics não pode ser vazio.")
        if self.access_class not in {"public", "individual", "restricted", "mission_secret", "debug"}:
            raise ValueError("access_class do contrato é inválida.")
        keys = [key for key, _ in self.parameters]
        if len(keys) != len(set(keys)):
            raise ValueError("parameters não podem conter chaves duplicadas.")

    @property
    def identity(self) -> tuple[str, str, int]:
        return self.kind, self.contract_id, self.version

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "contract_id": self.contract_id,
            "version": self.version,
            "width": self.width,
            "semantics": self.semantics,
            "unit": self.unit,
            "normalization": self.normalization,
            "parameters": {key: value for key, value in self.parameters},
            "access_class": self.access_class,
        }

    def signature(self) -> str:
        canonical = json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InterfaceContract":
        if not isinstance(data, dict):
            raise TypeError("Contrato de interface deve ser um objeto.")
        parameters = data.get("parameters", {})
        if not isinstance(parameters, dict):
            raise ValueError("parameters do contrato deve ser um objeto.")
        return cls(
            kind=str(data["kind"]),
            contract_id=str(data["contract_id"]),
            version=data["version"],
            width=data["width"],
            semantics=str(data["semantics"]),
            unit=str(data.get("unit", "normalized")),
            normalization=str(data.get("normalization", "")),
            parameters=tuple(sorted((str(key), str(value)) for key, value in parameters.items())),
            access_class=str(data.get("access_class", "public")),
        )


def action_contract(action_schema: str, width: int, *, semantics: str = "motor action") -> InterfaceContract:
    """Converte o identificador histórico ``*_vN`` em contrato explícito."""
    match = _ACTION_VERSION.fullmatch(action_schema)
    if match is None:
        raise ValueError(f"action_schema sem versão semântica explícita: {action_schema!r}.")
    return InterfaceContract("action", match.group("name"), int(match.group("version")), width, semantics)


def build_interface(
    sensor_contracts: tuple[InterfaceContract, ...] | list[InterfaceContract],
    action_contract_: InterfaceContract,
    extra_inputs: tuple[dict[str, Any], ...] | list[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Monta a interface observável de um indivíduo: sensores + ação + extras.

    Os blocos extras (mapa individual, decisão de chat, codec cooperativo)
    entram na ordem em que aparecem na observação. A expansão preserva o
    significado das entradas antigas mesmo quando um bloco novo é inserido
    antes de um bloco antigo (remapeamento de pesos — ver ``expand_brain``).
    """
    return {
        "sensor_contracts": [contract.to_dict() for contract in sensor_contracts],
        "action_contract": action_contract_.to_dict(),
        "extra_inputs": [dict(block) for block in extra_inputs],
    }


def interface_signature(interface: Mapping[str, Any]) -> str:
    """Assinatura canônica de uma interface: igualdade aqui é igualdade
    semântica completa — nome, versão, significado, largura, normalização
    e classe de acesso. Dimensão igual não prova equivalência."""
    canonical = json.dumps(dict(interface), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
