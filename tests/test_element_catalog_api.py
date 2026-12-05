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

def test_every_builtin_property_default_matches_its_declared_schema(tmp_path):
    service = CoreService(tmp_path / "project")
    elements = service.handle("elements.catalog")["result"]["elements"]

    for element in elements:
        properties = element["properties"]
        keys = [property_spec["key"] for property_spec in properties]
        assert len(keys) == len(set(keys)), element["entity_type"]
        for spec in properties:
            if not spec["has_default"]:
                continue
            value = spec["default"]
            value_type = spec["value_type"]
            if value_type == "number":
                assert isinstance(value, (int, float)) and not isinstance(value, bool)
            elif value_type == "integer":
                assert isinstance(value, int) and not isinstance(value, bool)
            elif value_type == "boolean":
                assert isinstance(value, bool)
            elif value_type == "string":
                assert isinstance(value, str)
            elif value_type == "array":
                assert isinstance(value, list)
            elif value_type == "object":
                assert isinstance(value, dict)
            else:
                raise AssertionError(f"Tipo de propriedade desconhecido: {value_type}")
            if spec["minimum"] is not None:
                assert value >= spec["minimum"]
            if spec["choices"]:
                assert value in spec["choices"]
