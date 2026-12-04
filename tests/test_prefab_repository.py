import pytest

from neural_link_game.service.core_service import CoreService


def _prefab_payload(name="Caixa de ferramentas", blocks=None):
    return {
        "name": name,
        "cols": 8,
        "rows": 8,
        "layers": [{
            "layer_id": "default", "name": "Principal", "order": 0,
            "visible": True, "locked": False,
        }],
        "blocks": blocks or [
            {"type": "wall", "col": 1, "row": 1, "w": 1, "h": 1, "layer_id": "default"},
            {"type": "obstacle", "col": 4, "row": 1, "w": 2, "h": 1, "layer_id": "default"},
        ],
    }


def test_prefab_lifecycle_save_list_get_and_delete(tmp_path):
    service = CoreService(tmp_path)

    saved = service.handle("prefabs.save", _prefab_payload())
    assert saved["ok"], saved
    assert saved["result"]["prefab_id"] == "caixa-de-ferramentas"
    assert saved["result"]["block_count"] == 2

    listed = service.handle("prefabs.list")
    assert listed["ok"]
    assert listed["result"]["prefabs"] == [{
        "prefab_id": "caixa-de-ferramentas",
        "name": "Caixa de ferramentas",
        "block_count": 2,
        "cols": 8,
        "rows": 8,
    }]

    loaded = service.handle("prefabs.get", {"prefab_id": "caixa-de-ferramentas"})
    assert loaded["ok"]
    assert loaded["result"]["blocks"] == _prefab_payload()["blocks"]

    deleted = service.handle("prefabs.delete", {"prefab_id": "caixa-de-ferramentas"})
    assert deleted["ok"] and deleted["result"]["deleted"] is True
    assert service.handle("prefabs.get", {"prefab_id": "caixa-de-ferramentas"})["ok"] is False


def test_prefab_save_rejects_duplicate_without_explicit_overwrite(tmp_path):
    service = CoreService(tmp_path)
    assert service.handle("prefabs.save", _prefab_payload())["ok"]
    duplicate = service.handle("prefabs.save", _prefab_payload())
    assert duplicate["ok"] is False
    assert "overwrite=true" in duplicate["error"]["message"]


def test_prefab_save_rejects_overlapping_blocks(tmp_path):
    service = CoreService(tmp_path)
    payload = _prefab_payload(blocks=[
        {"type": "wall", "col": 1, "row": 1, "w": 2, "h": 2},
        {"type": "obstacle", "col": 2, "row": 2, "w": 1, "h": 1},
    ])
    result = service.handle("prefabs.save", payload)
    assert result["ok"] is False
    assert "sobrepostos" in result["error"]["message"]


@pytest.mark.parametrize("prefab_id", ["../phases/evil", "", "UpperCase", "x" * 65])
def test_prefab_get_rejects_unsafe_identifiers(tmp_path, prefab_id):
    result = CoreService(tmp_path).handle("prefabs.get", {"prefab_id": prefab_id})
    assert result["ok"] is False
    assert "prefab_id" in result["error"]["message"]


def test_prefab_repository_requires_complete_teleporter_pairs(tmp_path):
    service = CoreService(tmp_path)
    payload = _prefab_payload(blocks=[
        {
            "type": "teleporter", "col": 1, "row": 1, "w": 1, "h": 1,
            "properties": {"pair_id": "pair-a"},
        },
    ])
    result = service.handle("prefabs.save", payload)
    assert result["ok"] is False
    assert "exatamente duas vezes" in result["error"]["message"]


def test_prefab_repository_preserves_group_ids(tmp_path):
    service = CoreService(tmp_path)
    payload = _prefab_payload(blocks=[
        {"type": "wall", "col": 1, "row": 1, "w": 1, "h": 1, "group_id": "g-1"},
        {"type": "obstacle", "col": 4, "row": 1, "w": 1, "h": 1, "group_id": "g-1"},
    ])
    saved = service.handle("prefabs.save", payload)
    assert saved["ok"], saved
    loaded = service.handle("prefabs.get", {"prefab_id": "caixa-de-ferramentas"})
    assert [block["group_id"] for block in loaded["result"]["blocks"]] == ["g-1", "g-1"]
