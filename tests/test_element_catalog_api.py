"""Contrato público do catálogo declarativo de elementos."""
from neural_link_game.service.core_service import CoreService


def test_catalog_api_exposes_all_builtin_elements_and_property_contracts(tmp_path):
    service = CoreService(tmp_path / "project")
    response = service.handle("elements.catalog")
    assert response["ok"], response
    elements = response["result"]["elements"]
    by_type = {item["entity_type"]: item for item in elements}

    assert {
        "floor", "path", "wall", "obstacle", "moving_obstacle", "trap",
        "damage_zone", "safe_zone", "start", "goal", "door", "key",
        "teleporter", "platform", "crate", "enemy",
    } <= set(by_type)
    assert by_type["floor"]["category"] == "terrain"
    assert by_type["floor"]["shape"] == "rect"
    assert by_type["enemy"]["supports_rotation"] is True

    teleporter = {item["key"]: item for item in by_type["teleporter"]["properties"]}
    assert teleporter["target_entity_id"]["required"] is True
    assert teleporter["cooldown_steps"]["default"] == 1
    assert teleporter["cooldown_steps"]["value_type"] == "integer"


def test_catalog_api_filters_by_category_without_mutating_the_catalog(tmp_path):
    service = CoreService(tmp_path / "project")
    all_items = service.handle("elements.catalog")["result"]["elements"]
    hazards = service.handle("elements.catalog", {"category": "hazards"})
    assert hazards["ok"], hazards
    assert {item["category"] for item in hazards["result"]["elements"]} == {"hazards"}
    assert len(hazards["result"]["elements"]) < len(all_items)


def test_catalog_api_rejects_invalid_category_parameter(tmp_path):
    response = CoreService(tmp_path / "project").handle(
        "elements.catalog", {"category": ""}
    )
    assert response["ok"] is False
    assert "category" in response["error"]["message"]
