"""Descrição estável da interface sensório-motora de cada corpo."""
from dataclasses import dataclass

from neural_link_game.domain.interface_contract import InterfaceContract, action_contract


@dataclass(frozen=True, slots=True)
class BodyProfile:
    body_id: str
    visual_id: str
    collider_id: str
    action_schema: str
    action_size: int
    sensor_schema: tuple[tuple[str, int], ...]
    action_contract_version: int = 1
    sensor_contracts: tuple[InterfaceContract, ...] = ()

    def __post_init__(self) -> None:
        if not all((self.body_id, self.visual_id, self.collider_id, self.action_schema)):
            raise ValueError("Identificadores do perfil corporal não podem ser vazios.")
        if self.action_size < 1:
            raise ValueError("action_size deve ser positivo.")
        if not self.sensor_schema or any(not name or size < 1 for name, size in self.sensor_schema):
            raise ValueError("O perfil precisa declarar sensores com dimensões positivas.")
        if self.sensor_contracts:
            if len(self.sensor_contracts) != len(self.sensor_schema):
                raise ValueError("sensor_contracts deve corresponder à ordem de sensor_schema.")
            for (name, size), contract in zip(self.sensor_schema, self.sensor_contracts):
                if contract.kind != "sensor" or contract.contract_id != name or contract.width != size:
                    raise ValueError("Contrato de sensor não corresponde ao perfil legado.")
        action_contract(self.action_schema, self.action_size, semantics="saídas de ação do corpo")

    @property
    def observation_size(self) -> int:
        return sum(size for _, size in self.sensor_schema)

    @property
    def resolved_sensor_contracts(self) -> tuple[InterfaceContract, ...]:
        if self.sensor_contracts:
            return self.sensor_contracts
        return tuple(
            InterfaceContract("sensor", name, 1, size, "contrato legado sem semântica detalhada")
            for name, size in self.sensor_schema
        )

    @property
    def resolved_action_contract(self) -> InterfaceContract:
        return action_contract(self.action_schema, self.action_size, semantics="saídas de ação do corpo")

    def to_dict(self) -> dict:
        return {
            "body_id": self.body_id,
            "visual_id": self.visual_id,
            "collider_id": self.collider_id,
            "action_schema": self.action_schema,
            "action_size": self.action_size,
            "sensor_schema": [{"name": name, "size": size} for name, size in self.sensor_schema],
            "action_contract": self.resolved_action_contract.to_dict(),
            "sensor_contracts": [contract.to_dict() for contract in self.resolved_sensor_contracts],
        }
