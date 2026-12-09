"""Regressões dos contratos semânticos versionados de sensores e ações."""

from neural_link_game.curriculum.skills import SkillTransferRegistry
from neural_link_game.domain.body_profile import BodyProfile
from neural_link_game.domain.interface_contract import InterfaceContract, action_contract
from neural_link_game.domain.sensors import SensorDescriptor


def test_sensor_descriptor_exposes_versioned_contract_and_stable_signature():
    descriptor = SensorDescriptor(
        "proximity", 2, "distância e categoria", 2,
        "normalized", "distance=[0,1];category=enum",
        (("range", "8"), ("categories", "item,door")),
    )
    contract = descriptor.contract
    assert contract.identity == ("sensor", "proximity", 2)
    assert contract.width == 2
    assert contract.to_dict()["parameters"] == {"categories": "item,door", "range": "8"}
    assert contract.signature() == InterfaceContract.from_dict(contract.to_dict()).signature()


def test_action_schema_is_versioned_and_rejects_unversioned_names():
    contract = action_contract("direction_xy_v3", 2)
    assert contract.identity == ("action", "direction_xy", 3)
    try:
        action_contract("direction_xy", 2)
    except ValueError as exc:
        assert "versão" in str(exc)
    else:
        raise AssertionError("schema de ação sem versão deveria ser rejeitado")


def test_body_profile_exports_sensor_and_action_contracts():
    profile = BodyProfile(
        "body", "visual", "collider", "direction_xy_v1", 2,
        (("rays", 8),),
        sensor_contracts=(InterfaceContract("sensor", "rays", 1, 8, "raios"),),
    )
    exported = profile.to_dict()
    assert exported["action_contract"]["contract_id"] == "direction_xy"
    assert exported["sensor_contracts"][0]["contract_id"] == "rays"


def test_transfer_rejects_same_sensor_prefix_with_different_semantics():
    registry = SkillTransferRegistry.defaults()
    source = {
        "body_id": "a", "action_schema": "direction_xy_v1",
        "sensor_schema": [{"name": "proximity", "size": 2}],
        "sensor_contracts": [InterfaceContract("sensor", "proximity", 1, 2, "distance").to_dict(),
                             InterfaceContract("sensor", "rays", 1, 8, "rays").to_dict()],
    }
    target = {
        "body_id": "b", "action_schema": "direction_xy_v1",
        "sensor_schema": [{"name": "proximity_extended", "size": 2}],
        "sensor_contracts": [InterfaceContract("sensor", "proximity", 2, 2, "distance plus identity").to_dict(),
                             InterfaceContract("sensor", "rays", 1, 8, "rays").to_dict()],
    }
    result = registry.evaluate("item_approach", source, target)
    assert not result.transferable
    assert "Contratos semânticos incompatíveis" in result.reason
