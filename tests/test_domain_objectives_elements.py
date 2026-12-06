"""Domínio: grafo de objetivos (validação e serialização) e catálogo de elementos."""

import copy

import pytest

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.elements import ElementCatalog, ElementDefinition, PropertySpec, builtin_elements
from neural_link_game.domain.objectives import (
    ObjectiveCondition,
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveGroup,
    ObjectiveKind,
    condition_from_dict,
    condition_to_dict,
)


def _obj(oid, **kw):
    return ObjectiveDefinition(oid, ObjectiveKind.REACH, **kw)


# ----------------------------------------------------------------- objetivos
def test_condition_round_trip_and_defaults():
    condition = ObjectiveCondition("near", target_entity_id="t", radius=2.0, event_name="e",
                                   expected_state="open", duration_seconds=1.5, data={"k": [1]})
    data = condition_to_dict(condition)
    assert data == {"condition_type": "near", "target_entity_id": "t", "radius": 2.0, "event_name": "e",
                    "expected_state": "open", "duration_seconds": 1.5, "data": {"k": [1]}}
    assert condition_from_dict(data) == condition
    minimal = condition_from_dict({"condition_type": "x"})
    assert minimal == ObjectiveCondition("x") and minimal.data == {}
    source = {"condition_type": "x", "data": {"a": 1}}
    copied = condition_from_dict(source)
    copied.data["a"] = 2
    assert source["data"] == {"a": 1}  # cópia, não referência
    with pytest.raises(KeyError):
        condition_from_dict({})


def test_graph_serialization_round_trip():
    graph = ObjectiveGraph(
        objectives=[
            _obj("a", description="ir", target_entity_id="goal", duration_seconds=2.0),
            ObjectiveDefinition("b", ObjectiveKind.TRANSPORT, destination_entity_id="d", prerequisites=("a",),
                                preconditions=(ObjectiveCondition("c1"),), postconditions=(ObjectiveCondition("c2"),),
                                precondition_mode="any", postcondition_mode="any"),
        ],
        groups=[ObjectiveGroup("g", ("a", "b"), "any")],
        completion_mode="any",
    )
    data = graph.to_dict()
    assert data["completion_mode"] == "any"
    assert data["objectives"][1]["kind"] == "transport"
    assert data["objectives"][1]["prerequisites"] == ["a"]
    assert data["groups"] == [{"group_id": "g", "objective_ids": ["a", "b"], "mode": "any"}]
    assert ObjectiveGraph.from_dict(copy.deepcopy(data)).to_dict() == data


def test_graph_from_dict_defaults_and_none():
    assert ObjectiveGraph.from_dict(None) == ObjectiveGraph()
    graph = ObjectiveGraph.from_dict({"objectives": [{"objective_id": "a", "kind": "survive"}]})
    objective = graph.objectives[0]
    assert objective.kind is ObjectiveKind.SURVIVE and objective.description == ""
    assert objective.duration_seconds == 0.0 and objective.prerequisites == ()
    assert objective.precondition_mode == "all" and graph.completion_mode == "all" and graph.groups == []
    assert ObjectiveGraph.from_dict({}).objectives == []


@pytest.mark.parametrize(
    "graph, message",
    [
        (ObjectiveGraph(completion_mode="none"), "completion_mode"),
        (ObjectiveGraph([_obj("")]), "objective_id"),
        (ObjectiveGraph([_obj("a"), _obj("a")]), "duplicados"),
        (ObjectiveGraph([_obj("a", precondition_mode="x")]), "precondition_mode"),
        (ObjectiveGraph([_obj("a", postcondition_mode="x")]), "postcondition_mode"),
        (ObjectiveGraph([_obj("a"), _obj("b", prerequisites=("a", "a"))]), "Pré-requisitos duplicados"),
        (ObjectiveGraph([_obj("a", prerequisites=("zz",))]), "inexistentes"),
        (ObjectiveGraph([_obj("a")], [ObjectiveGroup("", ("a",))]), "grupo"),
        (ObjectiveGraph([_obj("a")], [ObjectiveGroup("g", ("a",)), ObjectiveGroup("g", ("a",))]), "grupo"),
        (ObjectiveGraph([_obj("a")], [ObjectiveGroup("g", ("a",), "x")]), "Modo de grupo"),
        (ObjectiveGraph([_obj("a")], [ObjectiveGroup("g", ("a", "a"))]), "duplicados"),
        (ObjectiveGraph([_obj("a")], [ObjectiveGroup("g", ())]), "vazio"),
        (ObjectiveGraph([_obj("a")], [ObjectiveGroup("g", ("b",))]), "inexistente"),
    ],
)
def test_validate_structure_rejects(graph, message):
    with pytest.raises(ValueError, match=message):
        graph.validate_structure()
    with pytest.raises(ValueError):
        graph.to_dict()


def test_from_dict_validates_and_rejects_unknown_kind():
    with pytest.raises(ValueError):
        ObjectiveGraph.from_dict({"objectives": [{"objective_id": "a", "kind": "voar"}]})
    with pytest.raises(ValueError, match="inexistentes"):
        ObjectiveGraph.from_dict({"objectives": [{"objective_id": "a", "kind": "reach", "prerequisites": ["q"]}]})


# ------------------------------------------------------------------ elementos
def test_builtin_catalog_contents_and_listing_order():
    catalog = ElementCatalog()
    types = {d.entity_type for d in builtin_elements()}
    assert {"floor", "wall", "goal", "start", "enemy", "teleporter", "crate", "door", "key"} <= types
    listed = catalog.list()
    assert len(listed) == len(types)
    assert [(d.category, d.label) for d in listed] == sorted((d.category, d.label) for d in listed)
    assert {d.category for d in catalog.list(category="hazards")} == {"hazards"}
    assert {d.entity_type for d in catalog.list(category="hazards")} == {"trap", "damage_zone"}
    assert catalog.list(category="nada") == ()


def test_catalog_register_get_and_errors():
    seed = ElementDefinition("seed", "Seed", "x", "circle", "#fff")
    catalog = ElementCatalog((seed,))
    assert catalog.list() == (seed,)
    # Observação: tupla vazia cai em `definitions or builtin_elements()` e carrega o catálogo padrão.
    assert len(ElementCatalog(()).list()) == len(builtin_elements())
    definition = ElementDefinition("blob", "Blob", "x", "circle", "#fff")
    catalog.register(definition)
    assert catalog.get("blob") is definition
    with pytest.raises(ValueError):
        catalog.register(definition)
    with pytest.raises(ValueError):
        catalog.register(ElementDefinition("", "v", "x", "circle", "#fff"))
    with pytest.raises(KeyError, match="desconhecido"):
        catalog.get("nope")


def test_default_properties_skip_none_and_are_deep_copies():
    definition = ElementDefinition(
        "t", "T", "c", "rect", "#000",
        (PropertySpec("route", "array", default=[]), PropertySpec("req", "string", required=True)),
    )
    first = definition.default_properties()
    assert first == {"route": []}  # sem default (None) não entra
    first["route"].append(1)
    assert definition.default_properties() == {"route": []}


def test_create_entity_applies_defaults_overrides_and_shape_color():
    catalog = ElementCatalog()
    wall = catalog.create_entity("w1", "wall", Vector2(2.0, 3.0), layer_id="L", overrides={"width": 4.0})
    assert (wall.entity_id, wall.entity_type, wall.layer_id) == ("w1", "wall", "L")
    assert wall.transform.position == Vector2(2.0, 3.0)
    assert wall.properties["width"] == 4.0 and wall.properties["height"] == 1.0
    assert wall.properties["shape"] == "rect" and wall.properties["color"] == "#7d8794"
    floor = catalog.create_entity("f", "floor", Vector2(), overrides={"color": "#123456"})
    assert floor.properties["color"] == "#123456" and floor.layer_id == "default"
    enemy1 = catalog.create_entity("e1", "enemy", Vector2())
    enemy1.properties["route"].append((1, 1))
    assert catalog.create_entity("e2", "enemy", Vector2()).properties["route"] == []
    with pytest.raises(KeyError):
        catalog.create_entity("x", "nope", Vector2())
