"""Testes de on_detach dos componentes, ComponentHost.detach_all e world_corners dos retângulos."""
import math

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.components import ComponentHost
from neural_link_game.domain.interactions import (
    CarrySlot, Carryable, Collectible, DoorState, Health, Inventory,
    PatrolPath, Pushable, TeleporterLink, TrapState,
)
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.scenario_components import (
    BehaviorComponent, ObjectiveComponent, RuleSetComponent, ScenarioStateComponent,
)
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.domain.zones import CircularZone, ZoneKind

FACTORIES = {
    "CircleVisual": lambda: CircleVisual(1.0),
    "CircleCollider": lambda: CircleCollider(1.0),
    "Collectible": lambda: Collectible("item"),
    "DoorState": DoorState,
    "TeleporterLink": lambda: TeleporterLink("destino"),
    "PatrolPath": lambda: PatrolPath((Vector2(0, 0), Vector2(1, 1))),
    "TrapState": TrapState,
    "Health": Health,
    "Inventory": Inventory,
    "CarrySlot": CarrySlot,
    "Carryable": Carryable,
    "Pushable": Pushable,
    "DirectionalMovement": DirectionalMovement,
    "PhysicsBody": PhysicsBody,
    "RectangleVisual": lambda: RectangleVisual(2.0, 1.0),
    "RectangleCollider": lambda: RectangleCollider(2.0, 1.0),
    "DifferentialDriveMovement": DifferentialDriveMovement,
    "ScenarioStateComponent": ScenarioStateComponent,
    "BehaviorComponent": lambda: BehaviorComponent(object()),
    "RuleSetComponent": RuleSetComponent,
    "ObjectiveComponent": ObjectiveComponent,
    "SensorSuite": SensorSuite,
    "CircularZone": lambda: CircularZone(1.0, ZoneKind.GOAL),
}


def test_every_domain_component_with_on_detach_is_covered_by_this_file():
    import importlib, inspect, pkgutil
    import neural_link_game.domain as package

    found = set()
    for info in pkgutil.iter_modules(package.__path__):
        module = importlib.import_module(f"neural_link_game.domain.{info.name}")
        for name, cls in vars(module).items():
            if inspect.isclass(cls) and cls.__module__ == module.__name__ and "on_detach" in vars(cls):
                found.add(name)
    assert found == set(FACTORIES)


@pytest.mark.parametrize("name", sorted(FACTORIES))
def test_on_detach_clears_entity_id_after_attach(name):
    component = FACTORIES[name]()
    component.on_attach("entidade-1")
    assert component.entity_id == "entidade-1"
    component.on_detach()
    assert component.entity_id is None


@pytest.mark.parametrize("name", sorted(FACTORIES))
def test_on_detach_is_idempotent_and_allows_reattach(name):
    component = FACTORIES[name]()
    component.on_detach()
    component.on_attach("a")
    component.on_detach()
    component.on_detach()
    assert component.entity_id is None
    component.on_attach("b")
    assert component.entity_id == "b"


def test_directional_movement_detach_resets_direction():
    movement = DirectionalMovement(direction=Vector2(1.0, 0.5))
    movement.on_attach("e")
    movement.on_detach()
    assert (movement.direction.x, movement.direction.y) == (0.0, 0.0)


def test_differential_drive_detach_resets_both_commands():
    drive = DifferentialDriveMovement()
    drive.left_command, drive.right_command = 0.7, -0.3
    drive.on_attach("e")
    drive.on_detach()
    assert (drive.left_command, drive.right_command) == (0.0, 0.0)


def test_detach_keeps_configuration_of_components():
    visual, collider = RectangleVisual(2.0, 1.0, color="#fff"), RectangleCollider(3.0, 4.0)
    for component in (visual, collider):
        component.on_attach("e")
        component.on_detach()
    assert (visual.width, visual.height, visual.color) == (2.0, 1.0, "#fff")
    assert (collider.width, collider.height) == (3.0, 4.0)


# -------------------------------------------------------------------- detach_all
class _Probe:
    def __init__(self, label, log):
        self.label, self.log = label, log

    def on_attach(self, entity_id):
        self.log.append(("attach", self.label))

    def on_detach(self):
        self.log.append(("detach", self.label))


def _probe_type(name):
    return type(name, (_Probe,), {})


def test_detach_all_detaches_in_reverse_insertion_order_and_clears():
    log = []
    host = ComponentHost()
    kinds = [_probe_type(f"P{i}") for i in range(3)]
    for i, kind in enumerate(kinds):
        host.add(kind(i, log))
    host.detach_all()
    assert log == [("detach", 2), ("detach", 1), ("detach", 0)]
    assert host.values() == ()


def test_detach_all_on_empty_host_is_a_no_op():
    host = ComponentHost()
    host.detach_all()
    assert host.values() == ()


def test_detach_all_second_call_does_not_detach_again():
    log = []
    host = ComponentHost()
    host.add(_probe_type("A")(1, log))
    host.detach_all()
    host.detach_all()
    assert log == [("detach", 1)]


def test_detach_all_removes_components_from_lookup_and_allows_adding_again():
    host = ComponentHost()
    host.add(PhysicsBody())
    host.detach_all()
    assert PhysicsBody not in host
    assert host.try_get(PhysicsBody) is None
    with pytest.raises(KeyError):
        host.get(PhysicsBody)
    host.add(PhysicsBody())  # não é mais duplicado
    assert PhysicsBody in host


def test_detach_all_clears_entity_id_of_real_components():
    host = ComponentHost()
    body = host.add(PhysicsBody())
    zone = host.add(CircularZone(1.0, ZoneKind.SAFE))
    host.bind("e1")
    assert body.entity_id == zone.entity_id == "e1"
    host.detach_all()
    assert body.entity_id is None and zone.entity_id is None


def test_detach_all_runs_every_detach_even_with_many_components():
    log = []
    host = ComponentHost()
    for i in range(10):
        host.add(_probe_type(f"Q{i}")(i, log))
    host.detach_all()
    assert [item[1] for item in log] == list(range(9, -1, -1))


# ------------------------------------------------------------------ world_corners
def _approx_xy(corners, expected, abs=1e-9):
    """Compara cantos com tolerância, ponto a ponto (``approx`` não aceita listas aninhadas)."""
    got = _xy(corners)
    assert len(got) == len(expected)
    for (gx, gy), (ex, ey) in zip(got, expected):
        assert gx == pytest.approx(ex, abs=abs)
        assert gy == pytest.approx(ey, abs=abs)


def _xy(points):
    return [(p.x, p.y) for p in points]


@pytest.mark.parametrize("make", [
    lambda: RectangleVisual(4.0, 2.0),
    lambda: RectangleCollider(4.0, 2.0),
])
def test_world_corners_identity_transform_order_and_count(make):
    corners = make().world_corners(Transform2D())
    assert isinstance(corners, tuple) and len(corners) == 4
    assert _xy(corners) == [(-2.0, -1.0), (2.0, -1.0), (2.0, 1.0), (-2.0, 1.0)]


@pytest.mark.parametrize("make", [
    lambda: RectangleVisual(4.0, 2.0),
    lambda: RectangleCollider(4.0, 2.0),
])
def test_world_corners_translate_with_position(make):
    corners = make().world_corners(Transform2D(position=Vector2(10.0, -5.0)))
    assert _xy(corners) == [(8.0, -6.0), (12.0, -6.0), (12.0, -4.0), (8.0, -4.0)]


@pytest.mark.parametrize("make", [
    lambda: RectangleVisual(4.0, 2.0),
    lambda: RectangleCollider(4.0, 2.0),
])
def test_world_corners_rotate_a_quarter_turn(make):
    corners = make().world_corners(Transform2D(rotation_radians=math.pi / 2))
    _approx_xy(corners, [(1.0, -2.0), (1.0, 2.0), (-1.0, 2.0), (-1.0, -2.0)])


@pytest.mark.parametrize("make", [
    lambda: RectangleVisual(4.0, 2.0),
    lambda: RectangleCollider(4.0, 2.0),
])
def test_world_corners_apply_scale(make):
    corners = make().world_corners(Transform2D(scale=Vector2(2.0, 3.0)))
    assert _xy(corners) == [(-4.0, -3.0), (4.0, -3.0), (4.0, 3.0), (-4.0, 3.0)]


def test_world_corners_scale_rotation_and_position_compose_in_that_order():
    corners = RectangleVisual(2.0, 2.0).world_corners(
        Transform2D(position=Vector2(5.0, 5.0), rotation_radians=math.pi / 2, scale=Vector2(2.0, 1.0)),
    )
    # canto (-1,-1) → escala (-2,-1) → gira 90° (1,-2) → soma posição (6,3)
    assert (corners[0].x, corners[0].y) == pytest.approx((6.0, 3.0), abs=1e-9)


def test_collider_world_corners_include_local_offset_before_the_transform():
    collider = RectangleCollider(2.0, 2.0, local_offset=Vector2(3.0, 0.0))
    assert _xy(collider.world_corners(Transform2D())) == [(2.0, -1.0), (4.0, -1.0), (4.0, 1.0), (2.0, 1.0)]
    rotated = collider.world_corners(Transform2D(rotation_radians=math.pi))
    _approx_xy(rotated, [(-2.0, 1.0), (-4.0, 1.0), (-4.0, -1.0), (-2.0, -1.0)])


def test_visual_world_corners_ignore_color_and_depend_only_on_size():
    a = RectangleVisual(2.0, 2.0, color="#000").world_corners(Transform2D())
    b = RectangleVisual(2.0, 2.0, color="#fff").world_corners(Transform2D())
    assert _xy(a) == _xy(b)


def test_visual_and_collider_agree_when_collider_has_no_offset():
    transform = Transform2D(position=Vector2(1.0, 2.0), rotation_radians=0.3, scale=Vector2(1.5, 0.5))
    _approx_xy(
        RectangleVisual(3.0, 1.0).world_corners(transform),
        _xy(RectangleCollider(3.0, 1.0).world_corners(transform)),
    )
