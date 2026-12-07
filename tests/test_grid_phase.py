"""Editor por toque: montagem de fase a partir da grade (``phases.create_from_grid``)."""
import json

import pytest

from neural_link_game.service.core_service import CoreService
from neural_link_game.service.grid_phase import GridBlock, GridCell, path_exists, slugify, unique_phase_id


def _draft(**overrides):
    draft = {
        "name": "Minha fase", "cols": 10, "rows": 10,
        "start": {"col": 0, "row": 5}, "goal": {"col": 9, "row": 5}, "blocks": [],
    }
    draft.update(overrides)
    return draft


def _create(tmp_path, **overrides):
    return CoreService(tmp_path / "project").handle("phases.create_from_grid", _draft(**overrides))


def test_creates_a_valid_phase_with_a_and_b_at_cell_centers(tmp_path):
    service = CoreService(tmp_path / "project")
    response = service.handle("phases.create_from_grid", _draft())
    assert response["ok"], response
    assert response["result"]["phase_id"] == "minha-fase"
    assert response["result"]["reachable"] is True
    payload = json.loads(service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"])["payload"]
    assert payload["size"]["width_cells"] == 10 and payload["size"]["height_cells"] == 10
    entities = {item["entity_id"]: item for item in payload["entities"]}
    # linha 5 de 10 (de cima para baixo): y do mundo = 10 - 5.5 = 4.5
    assert entities["start"]["transform"]["position"] == {"x": 0.5, "y": 4.5}
    assert entities["goal"]["transform"]["position"] == {"x": 9.5, "y": 4.5}
    assert service.handle("phases.validate", {"phase_id": "minha-fase"})["result"]["valid"] is True


def test_blocks_become_rect_entities_and_the_big_wall_fits_a_400_grid(tmp_path):
    blocks = [
        {"type": "wall", "col": 100, "row": 100, "w": 230, "h": 30},
        {"type": "obstacle", "col": 10, "row": 10, "w": 2, "h": 3},
    ]
    service = CoreService(tmp_path / "project")
    response = service.handle("phases.create_from_grid", _draft(
        name="Grande", cols=400, rows=400, start={"col": 0, "row": 200}, goal={"col": 399, "row": 200}, blocks=blocks,
    ))
    assert response["ok"], response
    payload = json.loads(service.handle("phases.get", {"phase_id": "grande"})["result"]["document"])["payload"]
    wall = next(item for item in payload["entities"] if item["entity_type"] == "wall")
    assert wall["properties"]["width"] == 230.0 and wall["properties"]["height"] == 30.0
    assert wall["transform"]["position"] == {"x": 215.0, "y": 400 - 115.0}
    assert response["result"]["reachable"] is True  # dá para contornar a parede


def test_a_full_wall_makes_b_unreachable_but_still_saves(tmp_path):
    wall = {"type": "wall", "col": 5, "row": 0, "w": 1, "h": 10}
    response = _create(tmp_path, blocks=[wall])
    assert response["ok"] and response["result"]["reachable"] is False


def test_damage_zone_does_not_block_the_path():
    assert path_exists(3, 1, GridCell(0, 0), GridCell(2, 0), [GridBlock("damage_zone", 1, 0, 1, 1)])
    assert not path_exists(3, 1, GridCell(0, 0), GridCell(2, 0), [GridBlock("wall", 1, 0, 1, 1)])


@pytest.mark.parametrize("overrides, text", [
    ({"name": "  "}, "nome"),
    ({"cols": 0}, "entre 1 e"),
    ({"rows": 1001}, "entre 1 e"),
    ({"start": {"col": 10, "row": 0}}, "fora da grade"),
    ({"goal": {"col": 0, "row": 5}}, "mesmo quadrado"),
    ({"blocks": [{"type": "wall", "col": 9, "row": 9, "w": 2, "h": 1}]}, "limites"),
    ({"blocks": [{"type": "lava", "col": 1, "row": 1, "w": 1, "h": 1}]}, "desconhecido"),
    ({"blocks": [{"type": "wall", "col": 0, "row": 5, "w": 1, "h": 1}]}, "cobre"),
    ({"blocks": [{"type": "wall", "col": 1, "row": 1, "w": 0, "h": 1}]}, "ao menos 1"),
    ({"cols": True}, "inteiro"),
])
def test_invalid_drafts_are_rejected_with_a_portuguese_message(tmp_path, overrides, text):
    response = _create(tmp_path, **overrides)
    assert response["ok"] is False
    assert text in response["error"]["message"]


def test_same_name_gets_a_new_id_and_never_overwrites(tmp_path):
    service = CoreService(tmp_path / "project")
    first = service.handle("phases.create_from_grid", _draft())["result"]["phase_id"]
    second = service.handle("phases.create_from_grid", _draft())["result"]["phase_id"]
    assert (first, second) == ("minha-fase", "minha-fase-2")
    clash = service.handle("phases.create_from_grid", _draft(phase_id="minha-fase"))
    assert clash["ok"] is False and "já existe" in clash["error"]["message"]
    updated = service.handle("phases.create_from_grid", _draft(phase_id="minha-fase", overwrite=True))
    assert updated["ok"]
    assert updated["result"]["revision"] == 2


def test_slug_and_unique_id():
    assert slugify("Fase Única: A → B!") == "fase-unica-a-b"
    assert slugify("???") == "fase"
    assert unique_phase_id("a", ["a", "a-2"]) == "a-3"


def test_rotated_grid_block_uses_rotated_footprint_for_pathfinding():
    block = GridBlock("wall", 1, 0, 2, 1, rotation_degrees=90)

    assert block.footprint_width == 1
    assert block.footprint_height == 2
    assert block.covers(GridCell(1, 1))
    assert not block.covers(GridCell(2, 0))
    assert not path_exists(3, 2, GridCell(0, 0), GridCell(2, 0), [block])


def test_create_from_grid_persists_block_rotation_in_world_transform(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{
            "type": "wall", "col": 4, "row": 4, "w": 2, "h": 1,
            "rotation_degrees": 90,
        }],
    )

    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    wall = next(item for item in payload["entities"] if item["entity_type"] == "wall")
    assert wall["transform"]["rotation_radians"] == pytest.approx(1.5707963267948966)
    assert wall["properties"]["width"] == 2.0
    assert wall["properties"]["height"] == 1.0


def test_grid_editor_rejects_rotation_outside_full_turn(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{
            "type": "wall", "col": 4, "row": 4, "w": 2, "h": 1,
            "rotation_degrees": 361,
        }],
    )

    assert response["ok"] is False
    assert "menos de 360" in response["error"]["message"]


def test_grid_editor_persists_layer_order_visibility_lock_and_entity_assignment(tmp_path):
    layers = [
        {"layer_id": "default", "name": "Principal", "order": 0, "visible": True, "locked": False},
        {"layer_id": "details", "name": "Detalhes", "order": 1, "visible": False, "locked": True},
    ]
    response = _create(
        tmp_path,
        layers=layers,
        blocks=[{
            "type": "wall", "col": 2, "row": 2, "w": 1, "h": 1,
            "layer_id": "details",
        }],
    )

    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    assert payload["layers"] == layers
    wall = next(item for item in payload["entities"] if item["entity_type"] == "wall")
    assert wall["layer_id"] == "details"


def test_grid_editor_rejects_blocks_referencing_unknown_layers(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{
            "type": "wall", "col": 2, "row": 2, "w": 1, "h": 1,
            "layer_id": "missing",
        }],
    )

    assert response["ok"] is False
    assert "camada inexistente" in response["error"]["message"]


@pytest.mark.parametrize("layers", [
    [],
    [
        {"layer_id": "default", "name": "A"},
        {"layer_id": "default", "name": "B"},
    ],
    [{"layer_id": "default", "name": "Principal", "visible": "yes"}],
])
def test_grid_editor_rejects_invalid_layer_definitions(tmp_path, layers):
    response = _create(tmp_path, layers=layers)

    assert response["ok"] is False
    assert any(word in response["error"]["message"].lower() for word in ("camada", "layers"))


def test_arbitrary_rotated_grid_block_uses_exact_cell_intersection():
    block = GridBlock("wall", 0, 0, 2, 1, rotation_degrees=45.0)

    assert block.footprint_width == 3
    assert block.footprint_height == 3
    assert block.covers(GridCell(0, 0))
    assert not block.covers(GridCell(0, 2))


def test_grid_editor_persists_arbitrary_rotation_in_world_transform(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{
            "type": "wall", "col": 4, "row": 4, "w": 2, "h": 1,
            "rotation_degrees": 37.5,
        }],
    )

    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    wall = next(item for item in payload["entities"] if item["entity_type"] == "wall")
    assert wall["transform"]["rotation_radians"] == pytest.approx(0.6544984694978736)
    assert wall["properties"]["width"] == 2.0
    assert wall["properties"]["height"] == 1.0


def test_continuous_block_offsets_change_world_position(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{
            "type": "wall", "col": 4, "row": 4, "w": 1, "h": 1,
            "offset_x": 0.25, "offset_y": -0.25,
        }],
    )
    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    wall = next(item for item in payload["entities"] if item["entity_type"] == "wall")
    assert wall["transform"]["position"] == {"x": 4.75, "y": 5.75}


def test_continuous_block_offsets_are_bounded_and_finite(tmp_path):
    for value in (0.5, -0.5001, float("nan"), float("inf"), True):
        response = _create(
            tmp_path,
            blocks=[{
                "type": "wall", "col": 4, "row": 4, "w": 1, "h": 1,
                "offset_x": value,
            }],
        )
        assert response["ok"] is False
        assert "deslocamento X" in response["error"]["message"]


def test_grid_editor_source_draft_is_persisted_for_lossless_reopening(tmp_path):
    layers = [
        {"layer_id": "default", "name": "Principal", "order": 0, "visible": True, "locked": False},
        {"layer_id": "details", "name": "Detalhes", "order": 1, "visible": False, "locked": True},
    ]
    blocks = [
        {
            "type": "wall", "col": 3, "row": 4, "w": 2, "h": 1,
            "rotation_degrees": 37.5, "layer_id": "details",
            "offset_x": 0.21, "offset_y": -0.32,
        },
        {
            "type": "damage_zone", "col": 7, "row": 2, "w": 2, "h": 3,
            "rotation_degrees": 0.0, "layer_id": "default",
            "offset_x": -0.15, "offset_y": 0.12,
        },
    ]
    response = _create(tmp_path, layers=layers, blocks=blocks)
    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    document = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )
    editor = document["payload"]["metadata"]["grid_editor"]
    assert editor == {
        "name": "Minha fase",
        "cols": 10,
        "rows": 10,
        "active_layer_id": "default",
        "start": {"col": 0, "row": 5},
        "goal": {"col": 9, "row": 5},
        "layers": layers,
        "blocks": [
            blocks[0],
            dict(blocks[1], properties={
                "radius": 1.0, "damage": 1.0, "trigger": "contact",
                "trigger_range": 1.0, "delay_seconds": 1.0,
            }),
        ],
    }


def test_grid_editor_persists_selected_layer_and_rejects_unknown_active_layer(tmp_path):
    layers = [
        {"layer_id": "default", "name": "Principal", "order": 0, "visible": True, "locked": False},
        {"layer_id": "details", "name": "Detalhes", "order": 1, "visible": True, "locked": False},
    ]
    response = _create(tmp_path, layers=layers, active_layer_id="details")
    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    assert payload["metadata"]["grid_editor"]["active_layer_id"] == "details"

    invalid = _create(tmp_path / "invalid", layers=layers, active_layer_id="missing")
    assert invalid["ok"] is False
    assert "camada ativa" in invalid["error"]["message"].lower()


def test_reopening_and_saving_existing_grid_phase_updates_same_id_and_revision(tmp_path):
    service = CoreService(tmp_path / "project")
    first = service.handle("phases.create_from_grid", _draft(
        blocks=[{
            "type": "wall", "col": 3, "row": 3, "w": 2, "h": 1,
            "rotation_degrees": 27.0, "offset_x": 0.2, "offset_y": -0.1,
        }],
    ))
    assert first["ok"], first
    phase_id = first["result"]["phase_id"]

    edited = _draft(
        phase_id=phase_id,
        overwrite=True,
        active_layer_id="default",
        blocks=[{
            "type": "damage_zone", "col": 4, "row": 4, "w": 2, "h": 2,
            "rotation_degrees": 13.0, "offset_x": -0.2, "offset_y": 0.1,
        }],
    )
    second = service.handle("phases.create_from_grid", edited)
    assert second["ok"], second
    assert second["result"]["phase_id"] == phase_id
    assert second["result"]["revision"] == 2

    saved = json.loads(service.handle("phases.get", {"phase_id": phase_id})["result"]["document"])
    editor = saved["payload"]["metadata"]["grid_editor"]
    # O serviço normaliza a camada ativa no bloco salvo, mesmo quando o
    # rascunho de entrada omite layer_id.
    expected_blocks = [dict(
        edited["blocks"][0],
        layer_id="default",
        properties={
            "radius": 1.0, "damage": 1.0, "trigger": "contact",
            "trigger_range": 1.0, "delay_seconds": 1.0,
        },
    )]
    assert editor["blocks"] == expected_blocks
    assert editor["active_layer_id"] == "default"


def test_floor_and_path_are_nonblocking_overlays_and_can_underlay_a_wall(tmp_path):
    assert path_exists(
        3, 1, GridCell(0, 0), GridCell(2, 0),
        [GridBlock("floor", 0, 0, 3, 1), GridBlock("path", 0, 0, 3, 1)],
    )
    response = _create(
        tmp_path,
        blocks=[
            {"type": "floor", "col": 3, "row": 3, "w": 2, "h": 2},
            {"type": "wall", "col": 3, "row": 3, "w": 1, "h": 1},
        ],
    )
    assert response["ok"], response


def test_platform_blocks_path_and_colliding_blockers_are_rejected(tmp_path):
    assert not path_exists(
        3, 1, GridCell(0, 0), GridCell(2, 0),
        [GridBlock("platform", 1, 0, 1, 1)],
    )
    response = _create(
        tmp_path,
        blocks=[
            {"type": "wall", "col": 3, "row": 3, "w": 2, "h": 2},
            {"type": "platform", "col": 4, "row": 4, "w": 1, "h": 1},
        ],
    )
    assert response["ok"] is False
    assert "se sobrepõem" in response["error"]["message"]


def test_trap_and_safe_zone_use_circular_footprints_and_catalog_radii(tmp_path):
    trap = GridBlock("trap", 4, 4, 1, 1)
    damage = GridBlock("damage_zone", 4, 4, 1, 1)
    safe = GridBlock("safe_zone", 4, 4, 1, 1)
    assert trap.radius == pytest.approx(0.5)
    assert damage.radius == pytest.approx(0.75)
    assert safe.radius == pytest.approx(0.75)
    assert not trap.covers(GridCell(5, 4))
    assert damage.covers(GridCell(5, 4))
    assert safe.covers(GridCell(5, 4))
    assert path_exists(10, 10, GridCell(0, 0), GridCell(9, 9), [damage, safe, trap])

    response = _create(
        tmp_path,
        blocks=[
            {"type": "trap", "col": 4, "row": 4, "w": 1, "h": 1},
            {"type": "safe_zone", "col": 6, "row": 6, "w": 1, "h": 1},
        ],
    )
    assert response["ok"], response
    payload = json.loads(
        CoreService(tmp_path / "project").handle(
            "phases.get", {"phase_id": "minha-fase"}
        )["result"]["document"]
    )["payload"]
    entities = {item["entity_type"]: item for item in payload["entities"]}
    assert entities["trap"]["properties"]["radius"] == pytest.approx(0.5)
    assert entities["safe_zone"]["properties"]["radius"] == pytest.approx(0.75)


def test_circular_zone_cannot_extend_outside_the_world(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{"type": "safe_zone", "col": 0, "row": 0, "w": 1, "h": 1}],
    )
    assert response["ok"] is False
    assert "limites da grade" in response["error"]["message"]


def test_grid_editor_creates_key_and_locked_door_with_matching_reference(tmp_path):
    response = _create(
        tmp_path,
        blocks=[
            {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1, "properties": {"key_id": "vault"}},
            {"type": "door", "col": 5, "row": 2, "w": 1, "h": 2, "properties": {"key_id": "vault", "is_open": False}},
        ],
    )

    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"])["payload"]
    entities = {item["entity_type"]: item for item in payload["entities"] if item["entity_type"] in {"key", "door"}}
    assert entities["key"]["properties"]["key_id"] == "vault"
    assert entities["door"]["properties"]["key_id"] == "vault"
    assert entities["door"]["properties"]["is_open"] is False
    assert service.handle("phases.validate", {"phase_id": "minha-fase"})["result"]["valid"] is True


def test_grid_editor_rejects_door_with_missing_key_reference(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{"type": "door", "col": 5, "row": 2, "w": 1, "h": 2, "properties": {"key_id": "missing"}}],
    )

    assert response["ok"] is False
    assert "chave" in response["error"]["message"].lower()


def test_grid_editor_pairs_teleporters_and_persists_target_ids(tmp_path):
    response = _create(
        tmp_path,
        blocks=[
            {"type": "teleporter", "col": 2, "row": 2, "w": 1, "h": 1},
            {"type": "teleporter", "col": 7, "row": 7, "w": 1, "h": 1, "properties": {"dangerous": True, "cooldown_steps": 3}},
        ],
    )

    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"])["payload"]
    teleporters = [item for item in payload["entities"] if item["entity_type"] == "teleporter"]
    assert len(teleporters) == 2
    assert teleporters[0]["properties"]["target_entity_id"] == teleporters[1]["entity_id"]
    assert teleporters[1]["properties"]["target_entity_id"] == teleporters[0]["entity_id"]
    assert teleporters[1]["properties"]["dangerous"] is True
    assert teleporters[1]["properties"]["cooldown_steps"] == 3
    assert service.handle("phases.validate", {"phase_id": "minha-fase"})["result"]["valid"] is True


def test_grid_editor_rejects_unpaired_teleporter(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{"type": "teleporter", "col": 2, "row": 2, "w": 1, "h": 1}],
    )

    assert response["ok"] is False
    assert "pares" in response["error"]["message"]


def test_grid_editor_creates_crate_with_interaction_properties(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{"type": "crate", "col": 3, "row": 3, "w": 1, "h": 1,
                 "properties": {"auto_pickup": True, "maximum_impulse": 7.5}}],
    )

    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"])["payload"]
    crate = next(item for item in payload["entities"] if item["entity_type"] == "crate")
    assert crate["properties"]["auto_pickup"] is True
    assert crate["properties"]["maximum_impulse"] == 7.5


def test_grid_editor_rejects_invalid_interaction_properties(tmp_path):
    response = _create(
        tmp_path,
        blocks=[{"type": "crate", "col": 3, "row": 3, "w": 1, "h": 1,
                 "properties": {"auto_pickup": "yes"}}],
    )

    assert response["ok"] is False
    assert "auto_pickup" in response["error"]["message"]


def test_key_and_teleporter_use_catalog_circle_radii_and_do_not_block_path():
    key = GridBlock("key", 4, 4, 1, 1)
    teleporter = GridBlock("teleporter", 6, 4, 1, 1)
    assert key.radius == pytest.approx(0.2)
    assert teleporter.radius == pytest.approx(0.4)
    assert not key.covers(GridCell(5, 4))
    assert not teleporter.covers(GridCell(7, 4))
    assert path_exists(10, 10, GridCell(0, 0), GridCell(9, 9), [key, teleporter])


def test_teleporter_pair_ids_link_explicit_reciprocal_destinations(tmp_path):
    response = _create(tmp_path, blocks=[
        {"type": "teleporter", "col": 1, "row": 1, "w": 1, "h": 1, "properties": {"pair_id": "alpha"}},
        {"type": "teleporter", "col": 7, "row": 7, "w": 1, "h": 1, "properties": {"pair_id": "beta"}},
        {"type": "teleporter", "col": 1, "row": 7, "w": 1, "h": 1, "properties": {"pair_id": "alpha"}},
        {"type": "teleporter", "col": 7, "row": 1, "w": 1, "h": 1, "properties": {"pair_id": "beta"}},
    ])
    assert response["ok"], response
    payload = json.loads(CoreService(tmp_path / "project").handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"])["payload"]
    portals = {item["entity_id"]: item for item in payload["entities"] if item["entity_type"] == "teleporter"}
    assert portals["block-0001"]["properties"]["target_entity_id"] == "block-0003"
    assert portals["block-0003"]["properties"]["target_entity_id"] == "block-0001"
    assert portals["block-0002"]["properties"]["target_entity_id"] == "block-0004"
    assert portals["block-0004"]["properties"]["target_entity_id"] == "block-0002"


@pytest.mark.parametrize("pair_ids, message", [(["alpha", "beta"], "exatamente dois"), (["alpha", ""], "todos os teletransportadores")])
def test_teleporter_pair_ids_reject_incomplete_or_mixed_groups(tmp_path, pair_ids, message):
    blocks = [{"type": "teleporter", "col": 1, "row": 1, "w": 1, "h": 1,
               "properties": ({"pair_id": pair_id} if pair_id else {})} for pair_id in pair_ids]
    response = _create(tmp_path, blocks=blocks)
    assert response["ok"] is False
    assert message in response["error"]["message"]


def test_moving_obstacle_route_is_saved_and_loaded_into_patrol_behavior(tmp_path):
    from neural_link_game.domain.interactions import PatrolPath
    from neural_link_game.engine.phase_loader import PhaseLoader
    from neural_link_game.persistence.phase_codec import decode_phase

    blocks = [{
        "type": "moving_obstacle", "col": 3, "row": 3, "w": 1, "h": 1,
        "properties": {
            "route": [{"x": 3.5, "y": 6.5}, {"x": 6.5, "y": 6.5}],
            "speed": 1.5, "loop": True,
        },
    }]
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=blocks))
    assert created["ok"], created

    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    moving = next(item for item in phase.entities if item.entity_type == "moving_obstacle")
    assert moving.properties["route"] == [{"x": 3.5, "y": 6.5}, {"x": 6.5, "y": 6.5}]
    assert moving.properties["speed"] == 1.5
    assert moving.properties["loop"] is True

    loaded = PhaseLoader().load(phase)
    obstacle = loaded.world.get_entity(moving.entity_id)
    patrol = obstacle.components.get(PatrolPath)
    assert patrol.points[0].x == 3.5 and patrol.points[0].y == 6.5
    assert patrol.speed == 1.5 and patrol.loop is True

    from neural_link_game.engine.physics import PhysicsSystem
    from neural_link_game.engine.scenario import ScenarioSystem
    initial_x = obstacle.transform.position.x
    scenario = ScenarioSystem()
    physics = PhysicsSystem()
    scenario.update(loaded.world, 0.1)  # alcança o primeiro ponto e avança o alvo
    scenario.update(loaded.world, 0.1)  # define a velocidade em direção ao próximo ponto
    physics.update(loaded.world, 0.1)
    assert obstacle.transform.position.x > initial_x


@pytest.mark.parametrize("properties, message", [
    ({"route": []}, "pelo menos dois pontos"),
    ({"route": [{"x": 3.5, "y": 6.5}, {"x": 3.5, "y": 6.5}]}, "dois pontos diferentes"),
    ({"route": [{"x": 0.1, "y": 6.5}, {"x": 6.5, "y": 6.5}]}, "limites seguros"),
    ({"route": [{"x": 3.5, "y": 6.5}, {"x": 6.5, "y": 6.5}], "speed": -1}, "speed"),
    ({"route": [{"x": 3.5, "y": 6.5}, {"x": 6.5, "y": 6.5}], "loop": "yes"}, "loop"),
])
def test_moving_obstacle_rejects_invalid_route_and_motion_settings(tmp_path, properties, message):
    block = {"type": "moving_obstacle", "col": 3, "row": 3, "w": 1, "h": 1, "properties": properties}
    response = _create(tmp_path, blocks=[block])
    assert response["ok"] is False
    assert message in response["error"]["message"]


def test_phase_validator_rejects_moving_obstacle_route_outside_world_clearance(tmp_path):
    from neural_link_game.domain.phase_validation import PhaseValidator
    from neural_link_game.persistence.phase_codec import decode_phase

    block = {
        "type": "moving_obstacle", "col": 3, "row": 3, "w": 1, "h": 1,
        "properties": {
            "route": [{"x": 3.5, "y": 6.5}, {"x": 6.5, "y": 6.5}],
            "speed": 1.0, "loop": False,
        },
    }
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=[block]))
    assert created["ok"], created
    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    moving = next(item for item in phase.entities if item.entity_type == "moving_obstacle")
    moving.properties["route"][0] = {"x": 0.1, "y": 6.5}

    result = PhaseValidator().validate(phase)
    assert any(issue.code == "route.out_of_bounds" for issue in result.errors)


def test_trap_and_zone_properties_round_trip_into_runtime_components(tmp_path):
    from neural_link_game.domain.interactions import TrapState
    from neural_link_game.domain.zones import CircularZone
    from neural_link_game.engine.phase_loader import PhaseLoader
    from neural_link_game.persistence.phase_codec import decode_phase

    blocks = [
        {"type": "trap", "col": 2, "row": 2, "w": 1, "h": 1, "properties": {
            "radius": 0.8, "damage": 2.5, "trigger": "proximity",
            "trigger_range": 1.4, "delay_seconds": 0.7,
        }},
        {"type": "damage_zone", "col": 5, "row": 2, "w": 1, "h": 1, "properties": {
            "radius": 1.1, "damage": 3.0, "trigger": "timed",
            "trigger_range": 2.0, "delay_seconds": 1.5,
        }},
        {"type": "safe_zone", "col": 8, "row": 2, "w": 1, "h": 1, "properties": {
            "radius": 1.25,
        }},
    ]
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=blocks))
    assert created["ok"], created

    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    loaded = PhaseLoader().load(phase)

    trap = loaded.world.get_entity("block-0001")
    trap_state = trap.components.get(TrapState)
    trap_zone = trap.components.get(CircularZone)
    assert trap_state.damage == 2.5
    assert trap_state.trigger_mode == "proximity"
    assert trap_state.trigger_range == 1.4
    assert trap_state.delay_seconds == 0.7
    assert trap_zone.radius == 0.8

    damage_zone = loaded.world.get_entity("block-0002")
    damage_state = damage_zone.components.get(TrapState)
    assert damage_state.damage == 3.0
    assert damage_state.trigger_mode == "timed"
    assert damage_zone.components.get(CircularZone).radius == 1.1

    safe_zone = loaded.world.get_entity("block-0003")
    assert safe_zone.components.get(CircularZone).radius == 1.25


@pytest.mark.parametrize("block_type, properties, message", [
    ("trap", {"radius": 0}, "radius"),
    ("damage_zone", {"damage": -1}, "damage"),
    ("trap", {"trigger": "automatic"}, "trigger"),
    ("damage_zone", {"trigger_range": -0.1}, "trigger_range"),
    ("trap", {"delay_seconds": -1}, "delay_seconds"),
    ("safe_zone", {"radius": -1}, "radius"),
])
def test_trap_and_zone_properties_reject_invalid_values(tmp_path, block_type, properties, message):
    block = {"type": block_type, "col": 3, "row": 3, "w": 1, "h": 1, "properties": properties}
    response = _create(tmp_path, blocks=[block])
    assert response["ok"] is False
    assert message in response["error"]["message"]


@pytest.mark.parametrize("properties, behavior_type", [
    ({
        "behavior": "patrol",
        "route": [{"x": 3.5, "y": 6.5}, {"x": 6.5, "y": 6.5}],
        "speed": 1.5, "loop": True,
    }, "PatrolBehavior"),
    ({
        "behavior": "pursue", "target_entity_id": "start",
        "route": [], "speed": 1.7, "detection_range": 7.0, "fov_degrees": 120.0,
    }, "ProximityPursuitBehavior"),
    ({
        "behavior": "guard", "target_entity_id": "start", "guard_target_id": "goal",
        "route": [], "speed": 1.2, "detection_range": 4.0, "guard_radius": 2.5,
    }, "GuardBehavior"),
])
def test_enemy_behaviors_are_created_and_loaded_from_grid_editor(tmp_path, properties, behavior_type):
    from neural_link_game.domain.scenario_components import BehaviorComponent
    from neural_link_game.engine.phase_loader import PhaseLoader
    from neural_link_game.engine.scenario import GuardBehavior, PatrolBehavior, ProximityPursuitBehavior
    from neural_link_game.persistence.phase_codec import decode_phase

    block = {"type": "enemy", "col": 3, "row": 3, "w": 1, "h": 1, "properties": properties}
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=[block]))
    assert created["ok"], created
    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    loaded = PhaseLoader().load(phase)
    enemy = loaded.world.get_entity("block-0001")
    behavior = enemy.components.get(BehaviorComponent).behavior
    expected = {
        "PatrolBehavior": PatrolBehavior,
        "ProximityPursuitBehavior": ProximityPursuitBehavior,
        "GuardBehavior": GuardBehavior,
    }[behavior_type]
    assert isinstance(behavior, expected)


@pytest.mark.parametrize("properties, message", [
    ({"behavior": "patrol", "route": []}, "dois pontos"),
    ({"behavior": "patrol", "route": [{"x": 3.5, "y": 6.5}, {"x": 3.5, "y": 6.5}]}, "dois pontos diferentes"),
    ({"behavior": "patrol", "route": [{"x": 0.1, "y": 6.5}, {"x": 6.5, "y": 6.5}]}, "limites seguros"),
    ({"behavior": "pursue", "target_entity_id": "missing", "route": []}, "referenciar alvo"),
    ({"behavior": "guard", "target_entity_id": "start", "guard_target_id": "missing", "route": []}, "referenciar objeto protegido"),
    ({"behavior": "pursue", "target_entity_id": "start", "fov_degrees": 361, "route": []}, "fov_degrees"),
    ({"behavior": "pursue", "target_entity_id": "start", "speed": -1, "route": []}, "speed"),
])
def test_enemy_grid_editor_rejects_invalid_behavior_configuration(tmp_path, properties, message):
    block = {"type": "enemy", "col": 3, "row": 3, "w": 1, "h": 1, "properties": properties}
    response = _create(tmp_path, blocks=[block])
    assert response["ok"] is False
    assert message in response["error"]["message"]


def test_enemy_agent_alias_resolves_after_spawned_individual_is_added(tmp_path):
    from neural_link_game.domain.scenario_components import BehaviorComponent, ObjectiveComponent
    from neural_link_game.engine.phase_loader import PhaseLoader
    from neural_link_game.engine.scenario import GuardBehavior
    from neural_link_game.persistence.phase_codec import decode_phase

    block = {
        "type": "enemy", "col": 3, "row": 3, "w": 1, "h": 1,
        "properties": {
            "behavior": "guard", "target_entity_id": "goal",
            "guard_target_id": "$agent", "route": [],
        },
    }
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=[block]))
    assert created["ok"], created
    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    loaded = PhaseLoader().load(phase, spawn_individual=True, individual_id="agent-42")

    enemy = loaded.world.get_entity("block-0001")
    behavior = enemy.components.get(BehaviorComponent).behavior
    objective = enemy.components.get(ObjectiveComponent).objectives[0]
    assert isinstance(behavior, GuardBehavior)
    assert behavior.target_entity_id == "goal"
    assert behavior.protected_entity_id == "agent-42"
    assert objective.target_entity_id == "agent-42"


def test_teleporter_direct_ids_create_reciprocal_pairs_and_preserve_automatic_fallback(tmp_path):
    from neural_link_game.persistence.phase_codec import decode_phase

    blocks = [
        {"type": "teleporter", "col": 1, "row": 1, "w": 1, "h": 1,
         "properties": {"target_entity_id": "block-0002"}},
        {"type": "teleporter", "col": 3, "row": 1, "w": 1, "h": 1,
         "properties": {"target_entity_id": "block-0001"}},
        {"type": "teleporter", "col": 5, "row": 1, "w": 1, "h": 1, "properties": {}},
        {"type": "teleporter", "col": 7, "row": 1, "w": 1, "h": 1, "properties": {}},
    ]
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=blocks))
    assert created["ok"], created
    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    targets = {
        entity.entity_id: entity.properties["target_entity_id"]
        for entity in phase.entities if entity.entity_type == "teleporter"
    }
    assert targets == {
        "block-0001": "block-0002",
        "block-0002": "block-0001",
        "block-0003": "block-0004",
        "block-0004": "block-0003",
    }


@pytest.mark.parametrize("first_target, second_target, message", [
    ("block-0002", "", "recíprocos"),
    ("block-9999", "block-0001", "inexistente"),
    ("goal", "block-0001", "inexistente"),
])
def test_teleporter_direct_ids_reject_invalid_references(tmp_path, first_target, second_target, message):
    blocks = [
        {"type": "teleporter", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"target_entity_id": first_target}},
        {"type": "teleporter", "col": 5, "row": 2, "w": 1, "h": 1,
         "properties": {"target_entity_id": second_target}},
    ]
    response = _create(tmp_path, blocks=blocks)
    assert response["ok"] is False
    assert message in response["error"]["message"]


def test_path_overlay_keeps_continuous_thickness_without_blocking_navigation(tmp_path):
    from neural_link_game.persistence.phase_codec import decode_phase

    blocks = [{
        "type": "path", "col": 2, "row": 4, "w": 5, "h": 1,
        "properties": {"thickness": 0.25},
    }]
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=blocks))
    assert created["ok"], created
    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    path_entity = next(entity for entity in phase.entities if entity.entity_type == "path")
    assert path_entity.properties["width"] == 5.0
    assert path_entity.properties["height"] == 0.25
    assert phase.metadata["grid_editor"]["blocks"][0]["properties"]["thickness"] == 0.25

    from neural_link_game.service.grid_phase import GridBlock, GridCell, path_exists
    overlay = GridBlock("path", 2, 4, 5, 1, properties={"thickness": 0.25})
    assert path_exists(10, 10, GridCell(0, 0), GridCell(9, 9), [overlay])


@pytest.mark.parametrize("thickness, message", [
    (0, "thickness"),
    (-0.1, "thickness"),
    (float("nan"), "thickness"),
    (2.0, "limites da grade"),
])
def test_path_overlay_rejects_invalid_or_out_of_bounds_thickness(tmp_path, thickness, message):
    block = {
        "type": "path", "col": 2, "row": 0, "w": 4, "h": 1,
        "properties": {"thickness": thickness},
    }
    response = _create(tmp_path, blocks=[block])
    assert response["ok"] is False
    assert message in response["error"]["message"]


def test_floor_and_path_custom_colors_survive_phase_and_editor_metadata(tmp_path):
    from neural_link_game.persistence.phase_codec import decode_phase

    blocks = [
        {"type": "floor", "col": 1, "row": 1, "w": 3, "h": 2,
         "properties": {"color": "#123456"}},
        {"type": "path", "col": 4, "row": 5, "w": 4, "h": 1,
         "properties": {"thickness": 0.4, "color": "#ABCDEF"}},
    ]
    service = CoreService(tmp_path / "project")
    created = service.handle("phases.create_from_grid", _draft(blocks=blocks))
    assert created["ok"], created
    document = service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    phase = decode_phase(document)
    floor = next(entity for entity in phase.entities if entity.entity_type == "floor")
    path = next(entity for entity in phase.entities if entity.entity_type == "path")
    assert floor.properties["color"] == "#123456"
    assert path.properties["color"] == "#abcdef"
    assert phase.metadata["grid_editor"]["blocks"][0]["properties"]["color"] == "#123456"


@pytest.mark.parametrize("color", ["red", "#123", "#GGGGGG", "#12345678", ""])
def test_floor_and_path_reject_invalid_custom_colors(tmp_path, color):
    block = {"type": "floor", "col": 2, "row": 2, "w": 2, "h": 2, "properties": {"color": color}}
    response = _create(tmp_path, blocks=[block])
    assert response["ok"] is False
    assert "color" in response["error"]["message"]


def test_rotated_thin_path_hit_test_uses_physical_center_and_thickness():
    from neural_link_game.service.grid_phase import GridBlock, GridCell

    path = GridBlock(
        "path", 0, 0, 5, 1, rotation_degrees=90,
        properties={"thickness": 0.25},
    )
    assert path.covers(GridCell(2, 0))
    assert path.covers(GridCell(2, 2))
    assert not path.covers(GridCell(0, 0))


def test_group_id_round_trips_from_editor_draft_to_phase_entities(tmp_path):
    response = _create(
        tmp_path,
        blocks=[
            {"type": "wall", "col": 2, "row": 2, "w": 1, "h": 1, "group_id": "group-0001"},
            {"type": "obstacle", "col": 5, "row": 2, "w": 1, "h": 1, "group_id": "group-0001"},
        ],
    )
    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    grouped = [item for item in payload["entities"] if item["entity_type"] in {"wall", "obstacle"}]
    assert [item["group_id"] for item in grouped] == ["group-0001", "group-0001"]
    assert [item["group_id"] for item in payload["metadata"]["grid_editor"]["blocks"]] == [
        "group-0001", "group-0001",
    ]


@pytest.mark.parametrize("group_id", ["", " " * 2, "x" * 65, 7, True])
def test_grid_editor_rejects_invalid_group_ids(tmp_path, group_id):
    response = _create(
        tmp_path,
        blocks=[{
            "type": "wall", "col": 2, "row": 2, "w": 1, "h": 1,
            "group_id": group_id,
        }],
    )
    assert response["ok"] is False
    assert "group_id" in response["error"]["message"]


def test_scenario_rules_are_preserved_on_generic_grid_entities(tmp_path):
    rules = [{
        "condition": {
            "type": "event",
            "event_name": "switch.activated",
            "source_entity_id": "block-0002",
        },
        "actions": [{
            "type": "activate_entity",
            "target_entity_id": "block-0002",
            "enabled": True,
        }],
        "once": False,
    }]
    response = _create(
        tmp_path,
        blocks=[
            {
                "type": "wall", "col": 2, "row": 2, "w": 1, "h": 1,
                "properties": {"rules": rules},
            },
            {"type": "obstacle", "col": 5, "row": 2, "w": 1, "h": 1},
        ],
    )
    assert response["ok"], response
    service = CoreService(tmp_path / "project")
    payload = json.loads(
        service.handle("phases.get", {"phase_id": "minha-fase"})["result"]["document"]
    )["payload"]
    wall = next(item for item in payload["entities"] if item["entity_type"] == "wall")
    assert wall["properties"]["rules"] == rules



@pytest.mark.parametrize("blocks", [
    [{"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
      "properties": {"key_id": "orphan"}}],
    [
        {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": "vault"}},
        {"type": "key", "col": 3, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": "vault"}},
        {"type": "door", "col": 5, "row": 2, "w": 1, "h": 2,
         "properties": {"key_id": "vault", "is_open": False}},
    ],
    [
        {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": "vault"}},
        {"type": "door", "col": 5, "row": 2, "w": 1, "h": 2,
         "properties": {"key_id": "vault", "is_open": False}},
        {"type": "door", "col": 7, "row": 2, "w": 1, "h": 2,
         "properties": {"key_id": "vault", "is_open": False}},
    ],
])
def test_grid_editor_rejects_orphaned_or_ambiguous_key_door_pairs(tmp_path, blocks):
    response = _create(tmp_path, blocks=blocks)
    assert response["ok"] is False
    assert any(word in response["error"]["message"].lower() for word in ("chave", "porta", "key_id"))
