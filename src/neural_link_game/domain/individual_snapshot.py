"""Snapshot serializável do estado de um indivíduo modular."""

from dataclasses import dataclass
from typing import Any

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.interactions import Health, Inventory
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.sensors import (
    ContactSensor,
    GoalVectorSensor,
    ProximitySensor,
    RaySensor,
    SelfStateSensor,
    Sensor,
    SensorSuite,
    BodyDimensionsSensor,
)


@dataclass(frozen=True, slots=True)
class IndividualSnapshot:
    entity_id: str
    position_x: float
    position_y: float
    rotation_radians: float
    scale_x: float
    scale_y: float
    visual_radius: float
    visual_color: str
    collider_radius: float
    max_speed: float
    velocity_x: float
    velocity_y: float
    acceleration_x: float
    acceleration_y: float
    mass: float
    restitution: float
    friction: float
    direction_x: float
    direction_y: float
    sensors: tuple[dict[str, Any], ...]
    health_current: float = 3.0
    health_maximum: float = 3.0
    inventory_items: tuple[str, ...] = ()
    brain_id: str | None = None
    generation: int = 0
    score: int = 0
    schema_version: int = 2
    body_kind: str = "circle"
    visual_width: float = 0.0
    visual_height: float = 0.0
    collider_width: float = 0.0
    collider_height: float = 0.0
    wheel_base: float = 0.0
    left_command: float = 0.0
    right_command: float = 0.0

    @classmethod
    def capture(
        cls,
        individual: ModularIndividual,
        *,
        brain_id: str | None = None,
        generation: int = 0,
        score: int = 0,
    ) -> "IndividualSnapshot":
        circle_visual = individual.components.try_get(CircleVisual)
        rectangle_visual = individual.components.try_get(RectangleVisual)
        circle_collider = individual.components.try_get(CircleCollider)
        rectangle_collider = individual.components.try_get(RectangleCollider)
        movement = individual.components.try_get(DirectionalMovement)
        differential = individual.components.try_get(DifferentialDriveMovement)
        body = individual.get_component(PhysicsBody)
        suite = individual.get_component(SensorSuite)
        health = individual.get_component(Health)
        inventory = individual.get_component(Inventory)
        if rectangle_visual is not None and rectangle_collider is not None:
            body_kind = "rectangle"
            visual_width, visual_height = rectangle_visual.width, rectangle_visual.height
            collider_width, collider_height = rectangle_collider.width, rectangle_collider.height
            visual_radius = max(visual_width, visual_height) / 2.0
            collider_radius = max(collider_width, collider_height) / 2.0
            max_speed = differential.max_wheel_speed if differential is not None else 1.0
            direction_x = differential.left_command if differential is not None else 0.0
            direction_y = differential.right_command if differential is not None else 0.0
            wheel_base = differential.wheel_base if differential is not None else 0.0
            visual_color = rectangle_visual.color
        elif circle_visual is not None and circle_collider is not None and movement is not None:
            body_kind = "circle"
            visual_width = visual_height = collider_width = collider_height = wheel_base = 0.0
            direction_x, direction_y = movement.direction.x, movement.direction.y
            visual_radius, collider_radius = circle_visual.radius, circle_collider.radius
            max_speed, visual_color = movement.max_speed, circle_visual.color
        else:
            raise ValueError("O indivíduo possui uma combinação de corpo/colisor não serializável.")
        return cls(
            entity_id=individual.entity_id,
            position_x=individual.transform.position.x,
            position_y=individual.transform.position.y,
            rotation_radians=individual.transform.rotation_radians,
            scale_x=individual.transform.scale.x,
            scale_y=individual.transform.scale.y,
            visual_radius=visual_radius,
            visual_color=visual_color,
            collider_radius=collider_radius,
            max_speed=max_speed,
            velocity_x=body.velocity.x,
            velocity_y=body.velocity.y,
            acceleration_x=body.acceleration.x,
            acceleration_y=body.acceleration.y,
            mass=body.mass,
            restitution=body.restitution,
            friction=body.friction,
            direction_x=direction_x,
            direction_y=direction_y,
            sensors=tuple(_sensor_to_dict(sensor) for sensor in suite.sensors),
            health_current=health.current,
            health_maximum=health.maximum,
            inventory_items=tuple(sorted(inventory.item_ids)),
            brain_id=brain_id,
            generation=generation,
            score=score,
            body_kind=body_kind,
            visual_width=visual_width,
            visual_height=visual_height,
            collider_width=collider_width,
            collider_height=collider_height,
            wheel_base=wheel_base,
            left_command=direction_x if body_kind == "rectangle" else 0.0,
            right_command=direction_y if body_kind == "rectangle" else 0.0,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "individual_snapshot",
            "schema_version": self.schema_version,
            "entity_id": self.entity_id,
            "transform": {
                "position": {"x": self.position_x, "y": self.position_y},
                "rotation_radians": self.rotation_radians,
                "scale": {"x": self.scale_x, "y": self.scale_y},
            },
            "body": {
                "health_current": self.health_current,
                "health_maximum": self.health_maximum,
                "inventory_items": list(self.inventory_items),
                "type": self.body_kind,
                "visual_width": self.visual_width,
                "visual_height": self.visual_height,
                "collider_width": self.collider_width,
                "collider_height": self.collider_height,
                "wheel_base": self.wheel_base,
                "left_command": self.left_command,
                "right_command": self.right_command,
                "visual_radius": self.visual_radius,
                "visual_color": self.visual_color,
                "collider_radius": self.collider_radius,
                "max_speed": self.max_speed,
                "velocity": {"x": self.velocity_x, "y": self.velocity_y},
                "acceleration": {"x": self.acceleration_x, "y": self.acceleration_y},
                "mass": self.mass,
                "restitution": self.restitution,
                "friction": self.friction,
                "direction": {"x": self.direction_x, "y": self.direction_y},
            },
            "sensors": list(self.sensors),
            "brain_id": self.brain_id,
            "generation": self.generation,
            "score": self.score,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IndividualSnapshot":
        if data.get("kind") != "individual_snapshot" or data.get("schema_version") not in {1, 2}:
            raise ValueError("Snapshot de indivíduo incompatível.")
        transform = data["transform"]
        body = data["body"]
        return cls(
            entity_id=data["entity_id"],
            position_x=float(transform["position"]["x"]),
            position_y=float(transform["position"]["y"]),
            rotation_radians=float(transform.get("rotation_radians", 0.0)),
            scale_x=float(transform["scale"]["x"]),
            scale_y=float(transform["scale"]["y"]),
            visual_radius=float(body["visual_radius"]),
            visual_color=str(body["visual_color"]),
            collider_radius=float(body["collider_radius"]),
            max_speed=float(body["max_speed"]),
            velocity_x=float(body["velocity"]["x"]),
            velocity_y=float(body["velocity"]["y"]),
            acceleration_x=float(body["acceleration"]["x"]),
            acceleration_y=float(body["acceleration"]["y"]),
            mass=float(body["mass"]),
            restitution=float(body["restitution"]),
            friction=float(body["friction"]),
            direction_x=float(body["direction"]["x"]),
            direction_y=float(body["direction"]["y"]),
            sensors=tuple(dict(item) for item in data["sensors"]),
            health_current=float(body.get("health_current", 3.0)),
            health_maximum=float(body.get("health_maximum", 3.0)),
            inventory_items=tuple(str(item) for item in body.get("inventory_items", [])),
            brain_id=data.get("brain_id"),
            generation=int(data.get("generation", 0)),
            score=int(data.get("score", 0)),
            schema_version=2,
            body_kind=str(body.get("type", "circle")),
            visual_width=float(body.get("visual_width", 0.0)),
            visual_height=float(body.get("visual_height", 0.0)),
            collider_width=float(body.get("collider_width", 0.0)),
            collider_height=float(body.get("collider_height", 0.0)),
            wheel_base=float(body.get("wheel_base", 0.0)),
            left_command=float(body.get("left_command", 0.0)),
            right_command=float(body.get("right_command", 0.0)),
        )

    def instantiate(self, brain_repository=None) -> ModularIndividual:
        transform = Transform2D(
            position=Vector2(self.position_x, self.position_y),
            rotation_radians=self.rotation_radians,
            scale=Vector2(self.scale_x, self.scale_y),
        )
        sensors = tuple(_sensor_from_dict(item) for item in self.sensors)
        if self.body_kind == "rectangle":
            individual = ModularIndividual.create_rectangle(
                self.entity_id,
                transform=transform,
                width=self.visual_width,
                height=self.visual_height,
                collider_width=self.collider_width,
                collider_height=self.collider_height,
                max_wheel_speed=self.max_speed,
                wheel_base=self.wheel_base,
                color=self.visual_color,
                sensors=sensors,
            )
        elif self.body_kind == "circle":
            individual = ModularIndividual.create_circle(
                self.entity_id,
                transform=transform,
                visual_radius=self.visual_radius,
                collider_radius=self.collider_radius,
                max_speed=self.max_speed,
                color=self.visual_color,
                sensors=sensors,
            )
        else:
            raise ValueError(f"Tipo de corpo desconhecido no snapshot: {self.body_kind!r}.")
        body = individual.get_component(PhysicsBody)
        health = individual.get_component(Health)
        health.current = self.health_current
        health.maximum = self.health_maximum
        inventory = individual.get_component(Inventory)
        inventory.item_ids = set(self.inventory_items)
        body.velocity = Vector2(self.velocity_x, self.velocity_y)
        body.acceleration = Vector2(self.acceleration_x, self.acceleration_y)
        body.mass = self.mass
        body.restitution = self.restitution
        body.friction = self.friction
        movement = individual.components.try_get(DirectionalMovement)
        if movement is not None:
            movement.direction = Vector2(self.direction_x, self.direction_y)
        differential = individual.components.try_get(DifferentialDriveMovement)
        if differential is not None:
            differential.left_command = self.left_command
            differential.right_command = self.right_command
        if self.brain_id is not None and brain_repository is not None:
            individual.attach_brain(brain_repository.load(self.brain_id))
        return individual


def _sensor_to_dict(sensor: Sensor) -> dict[str, Any]:
    if isinstance(sensor, SelfStateSensor):
        return {"type": "self_state", "max_speed": sensor.max_speed}
    if isinstance(sensor, RaySensor):
        return {
            "type": "rays",
            "ray_count": sensor.ray_count,
            "max_distance": sensor.max_distance,
            "field_of_view_degrees": sensor.field_of_view_degrees,
        }
    if isinstance(sensor, ContactSensor):
        return {"type": "contact"}
    if isinstance(sensor, BodyDimensionsSensor):
        return {"type": "body_dimensions", "maximum_dimension": sensor.maximum_dimension}
    if isinstance(sensor, GoalVectorSensor):
        return {"type": "goal_vector", "max_distance": sensor.max_distance}
    if isinstance(sensor, ProximitySensor):
        return {
            "type": "proximity",
            "target_types": list(sensor.target_types),
            "max_distance": sensor.max_distance,
        }
    raise ValueError(f"Sensor sem serializador: {type(sensor).__name__}")


def _sensor_from_dict(data: dict[str, Any]) -> Sensor:
    sensor_type = data["type"]
    if sensor_type == "self_state":
        return SelfStateSensor(data.get("max_speed"))
    if sensor_type == "rays":
        return RaySensor(
            data.get("ray_count", 8),
            data.get("max_distance", 6.0),
            data.get("field_of_view_degrees", 360.0),
        )
    if sensor_type == "contact":
        return ContactSensor()
    if sensor_type == "body_dimensions":
        return BodyDimensionsSensor(data.get("maximum_dimension", 4.0))
    if sensor_type == "goal_vector":
        return GoalVectorSensor(data.get("max_distance", 8.0))
    if sensor_type == "proximity":
        return ProximitySensor(tuple(data.get("target_types", ())), data.get("max_distance", 8.0))
    raise ValueError(f"Tipo de sensor desconhecido: {sensor_type}")
