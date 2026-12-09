"""Regressões do contrato semântico sensório-motor em snapshots individuais."""
from copy import deepcopy

import pytest

from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.interface_contract import InterfaceContract
from neural_link_game.domain.individual_snapshot import IndividualSnapshot


def test_snapshot_persists_sensor_and_action_contracts():
    snapshot = IndividualSnapshot.capture(ModularIndividual.create_circle("agent"))

    contracts = snapshot.to_dict()["interface_contracts"]
    assert [item["contract_id"] for item in contracts["sensor_contracts"]] == [
        # Fase E: TeleportedSensor próprio + teleporter na proximidade.
        "self_state", "rays", "contact", "teleported", "proximity_enemy_key_door_trap_teleporter"
    ]
    assert contracts["action_contract"]["contract_id"] == "direction_xy"
    restored = IndividualSnapshot.from_dict(snapshot.to_dict()).instantiate()
    assert restored.body_profile.resolved_action_contract.signature() == (
        InterfaceContract.from_dict(contracts["action_contract"]).signature()
    )


def test_snapshot_rejects_sensor_contract_with_same_shape_but_different_semantics():
    data = IndividualSnapshot.capture(ModularIndividual.create_circle("agent")).to_dict()
    data["interface_contracts"]["sensor_contracts"][0]["semantics"] = "sentido inventado"

    with pytest.raises(ValueError, match="sensores incompatíveis"):
        IndividualSnapshot.from_dict(data)


def test_snapshot_rejects_action_contract_version_or_identity_change():
    data = IndividualSnapshot.capture(ModularIndividual.create_circle("agent")).to_dict()
    data["interface_contracts"]["action_contract"]["contract_id"] = "other_action"

    with pytest.raises(ValueError, match="ação incompatível"):
        IndividualSnapshot.from_dict(data)


def test_snapshot_without_contracts_remains_explicitly_legacy_compatible():
    data = IndividualSnapshot.capture(ModularIndividual.create_circle("legacy")).to_dict()
    data.pop("interface_contracts")

    restored = IndividualSnapshot.from_dict(data).instantiate()
    assert restored.entity_id == "legacy"
