"""Snapshot serializável do estado de um indivíduo modular."""

from dataclasses import dataclass
from typing import Any

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.body import CircleVisual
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
    schema_version: int = 1

    @classmethod
    def capture(
        cls,
        individual: ModularIndividual,
        *,
        brain_id: str | None = None,
        generation: int = 0,
        score: int = 0,
    ) -> "IndividualSnapshot":
        visual = individual.get_component(CircleVisual)
        collider = individual.get_component(CircleCollider)
        movement = individual.get_component(DirectionalMovement)
        body = individual.get_component(PhysicsBody)
        suite = individual.get_component(SensorSuite)
        health = individual.get_component(Health)
        inventory = individual.get_component(Inventory)
        return cls(
            entity_id=individual.entity_id,
            position_x=individual.transform.position.x,
            position_y=individual.transform.position.y,
            rotation_radians=individual.transform.rotation_radians,
            scale_x=individual.transform.scale.x,
            scale_y=individual.transform.scale.y,
            visual_radius=visual.radius,
            visual_color=visual.color,
            collider_radius=collider.radius,
            max_speed=movement.max_speed,
            velocity_x=body.velocity.x,
            velocity_y=body.velocity.y,
            acceleration_x=body.acceleration.x,
            acceleration_y=body.acceleration.y,
            mass=body.mass,
            restitution=body.restitution,
            friction=body.friction,
            direction_x=movement.direction.x,
            direction_y=movement.direction.y,
            sensors=tuple(_sensor_to_dict(sensor) for sensor in suite.sensors),
            health_current=health.current,
            health_maximum=health.maximum,
            inventory_items=tuple(sorted(inventory.item_ids)),
            brain_id=brain_id,
            generation=generation,
            score=score,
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
        if data.get("kind") != "individual_snapshot" or data.get("schema_version") != 1:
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
            schema_version=1,
        )

    def instantiate(self, brain_repository=None) -> ModularIndividual:
        transform = Transform2D(
            position=Vector2(self.position_x, self.position_y),
            rotation_radians=self.rotation_radians,
            scale=Vector2(self.scale_x, self.scale_y),
        )
        sensors = tuple(_sensor_from_dict(item) for item in self.sensors)
        individual = ModularIndividual.create_circle(
            self.entity_id,
            transform=transform,
            visual_radius=self.visual_radius,
            collider_radius=self.collider_radius,
            max_speed=self.max_speed,
            color=self.visual_color,
            sensors=sensors,
        )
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
        movement = individual.get_component(DirectionalMovement)
        movement.direction = Vector2(self.direction_x, self.direction_y)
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
    if sensor_type == "goal_vector":
        return GoalVectorSensor(data.get("max_distance", 8.0))
    if sensor_type == "proximity":
        return ProximitySensor(tuple(data.get("target_types", ())), data.get("max_distance", 8.0))
    raise ValueError(f"Tipo de sensor desconhecido: {sensor_type}")
