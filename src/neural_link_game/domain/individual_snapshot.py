"""Snapshot versionado de indivíduos circulares e retangulares."""
from dataclasses import dataclass
from typing import Any
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.interactions import Health, Inventory
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.sensors import (
    BodyDimensionsSensor, ContactSensor, GoalVectorSensor, ProximitySensor,
    RaySensor, SelfStateSensor, Sensor, SensorSuite, SensorDescriptor,
    SemanticMemorySensor, LearnedSkillSensor, CollectiveSemanticSensor,
    TeleportedSensor,
)
from neural_link_game.domain.interface_contract import InterfaceContract, action_contract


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
    experiment_id: str | None = None
    namespace: str | None = None
    provenance: dict[str, Any] | None = None
    interface_contracts: dict[str, Any] | None = None

    @classmethod
    def capture(cls, individual: ModularIndividual, *, brain_id: str | None = None,
                generation: int = 0, score: int = 0,
                experiment_id: str | None = None, namespace: str | None = None,
                provenance: dict[str, Any] | None = None,
                extra_inputs: tuple[dict[str, Any], ...] = ()) -> "IndividualSnapshot":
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
        if rectangle_visual is not None and rectangle_collider is not None and differential is not None:
            body_kind = "rectangle"
            visual_width, visual_height = rectangle_visual.width, rectangle_visual.height
            collider_width, collider_height = rectangle_collider.width, rectangle_collider.height
            visual_radius, collider_radius = max(visual_width, visual_height) / 2, max(collider_width, collider_height) / 2
            max_speed = differential.max_wheel_speed
            direction_x, direction_y = differential.left_command, differential.right_command
            wheel_base, visual_color = differential.wheel_base, rectangle_visual.color
        elif circle_visual is not None and circle_collider is not None and movement is not None:
            body_kind = "circle"
            visual_width = visual_height = collider_width = collider_height = wheel_base = 0.0
            visual_radius, collider_radius = circle_visual.radius, circle_collider.radius
            max_speed, visual_color = movement.max_speed, circle_visual.color
            direction_x, direction_y = movement.direction.x, movement.direction.y
        else:
            raise ValueError("Combinação de corpo/colisor não serializável.")
        return cls(
            entity_id=individual.entity_id, position_x=individual.transform.position.x,
            position_y=individual.transform.position.y, rotation_radians=individual.transform.rotation_radians,
            scale_x=individual.transform.scale.x, scale_y=individual.transform.scale.y,
            visual_radius=visual_radius, visual_color=visual_color, collider_radius=collider_radius,
            max_speed=max_speed, velocity_x=body.velocity.x, velocity_y=body.velocity.y,
            acceleration_x=body.acceleration.x, acceleration_y=body.acceleration.y,
            mass=body.mass, restitution=body.restitution, friction=body.friction,
            direction_x=direction_x, direction_y=direction_y,
            sensors=tuple(_sensor_to_dict(sensor) for sensor in suite.sensors),
            health_current=health.current, health_maximum=health.maximum,
            inventory_items=tuple(sorted(inventory.item_ids)), brain_id=brain_id,
            generation=generation, score=score, body_kind=body_kind,
            visual_width=visual_width, visual_height=visual_height,
            collider_width=collider_width, collider_height=collider_height,
            wheel_base=wheel_base,
            left_command=direction_x if body_kind == "rectangle" else 0.0,
            right_command=direction_y if body_kind == "rectangle" else 0.0,
            experiment_id=experiment_id, namespace=namespace,
            provenance=dict(provenance) if provenance is not None else None,
            interface_contracts={
                "sensor_contracts": [contract.to_dict() for contract in suite.contracts],
                "action_contract": individual.body_profile.resolved_action_contract.to_dict(),
                # Blocos extras da observação (mapa, chat, codec): sem eles o
                # snapshot não identificaria a interface completa do cérebro.
                "extra_inputs": [dict(block) for block in extra_inputs],
            },
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "individual_snapshot", "schema_version": 2, "entity_id": self.entity_id,
            "transform": {"position": {"x": self.position_x, "y": self.position_y},
                          "rotation_radians": self.rotation_radians,
                          "scale": {"x": self.scale_x, "y": self.scale_y}},
            "body": {"type": self.body_kind, "visual_width": self.visual_width,
                     "visual_height": self.visual_height, "collider_width": self.collider_width,
                     "collider_height": self.collider_height, "wheel_base": self.wheel_base,
                     "left_command": self.left_command, "right_command": self.right_command,
                     "health_current": self.health_current, "health_maximum": self.health_maximum,
                     "inventory_items": list(self.inventory_items), "visual_radius": self.visual_radius,
                     "visual_color": self.visual_color, "collider_radius": self.collider_radius,
                     "max_speed": self.max_speed,
                     "velocity": {"x": self.velocity_x, "y": self.velocity_y},
                     "acceleration": {"x": self.acceleration_x, "y": self.acceleration_y},
                     "mass": self.mass, "restitution": self.restitution, "friction": self.friction,
                     "direction": {"x": self.direction_x, "y": self.direction_y}},
            "sensors": list(self.sensors), "brain_id": self.brain_id,
            "generation": self.generation, "score": self.score,
            "experiment_id": self.experiment_id, "namespace": self.namespace,
            "provenance": dict(self.provenance) if self.provenance is not None else None,
            "interface_contracts": (
                {
                    "sensor_contracts": [dict(item) for item in self.interface_contracts.get("sensor_contracts", [])],
                    "action_contract": dict(self.interface_contracts["action_contract"]),
                    "extra_inputs": [dict(item) for item in self.interface_contracts.get("extra_inputs", [])],
                }
                if self.interface_contracts is not None else None
            ),
        }

    @classmethod
    def from_dict(
        cls, data: dict[str, Any], *, allow_goal_guidance: bool = False
    ) -> "IndividualSnapshot":
        version = data.get("schema_version")
        if data.get("kind") != "individual_snapshot" or version not in {1, 2}:
            raise ValueError("Snapshot de indivíduo incompatível.")
        if type(allow_goal_guidance) is not bool:
            raise ValueError("allow_goal_guidance deve ser booleano explícito.")
        if allow_goal_guidance:
            raise ValueError("allow_goal_guidance=true é proibido: B não pode orientar a entrada neural.")
        transform, body = data["transform"], data["body"]
        sensors = tuple(dict(item) for item in data["sensors"])
        for sensor in sensors:
            _sensor_from_dict(sensor, allow_goal_guidance=allow_goal_guidance)
        interface_contracts = _parse_interface_contracts(data.get("interface_contracts"))
        if interface_contracts is not None:
            _validate_interface_contracts(interface_contracts, sensors, str(body.get("type", "circle")))
        return cls(
            entity_id=data["entity_id"], position_x=float(transform["position"]["x"]),
            position_y=float(transform["position"]["y"]),
            rotation_radians=float(transform.get("rotation_radians", 0.0)),
            scale_x=float(transform["scale"]["x"]), scale_y=float(transform["scale"]["y"]),
            visual_radius=float(body["visual_radius"]), visual_color=str(body["visual_color"]),
            collider_radius=float(body["collider_radius"]), max_speed=float(body["max_speed"]),
            velocity_x=float(body["velocity"]["x"]), velocity_y=float(body["velocity"]["y"]),
            acceleration_x=float(body["acceleration"]["x"]), acceleration_y=float(body["acceleration"]["y"]),
            mass=float(body["mass"]), restitution=float(body["restitution"]), friction=float(body["friction"]),
            direction_x=float(body["direction"]["x"]), direction_y=float(body["direction"]["y"]),
            sensors=sensors,
            health_current=float(body.get("health_current", 3.0)),
            health_maximum=float(body.get("health_maximum", 3.0)),
            inventory_items=tuple(str(item) for item in body.get("inventory_items", [])),
            brain_id=data.get("brain_id"), generation=int(data.get("generation", 0)),
            score=int(data.get("score", 0)), schema_version=2,
            body_kind=str(body.get("type", "circle")),
            visual_width=float(body.get("visual_width", 0.0)),
            visual_height=float(body.get("visual_height", 0.0)),
            collider_width=float(body.get("collider_width", 0.0)),
            collider_height=float(body.get("collider_height", 0.0)),
            wheel_base=float(body.get("wheel_base", 0.0)),
            left_command=float(body.get("left_command", 0.0)),
            right_command=float(body.get("right_command", 0.0)),
            experiment_id=data.get("experiment_id"),
            namespace=data.get("namespace"),
            provenance=(dict(data["provenance"]) if data.get("provenance") is not None else None),
            interface_contracts=interface_contracts,
        )

    def instantiate(
        self, brain_repository=None, *, allow_goal_guidance: bool = False
    ) -> ModularIndividual:
        if type(allow_goal_guidance) is not bool:
            raise ValueError("allow_goal_guidance deve ser booleano explícito.")
        if allow_goal_guidance:
            raise ValueError("allow_goal_guidance=true é proibido: B não pode orientar a entrada neural.")
        transform = Transform2D(position=Vector2(self.position_x, self.position_y),
                                rotation_radians=self.rotation_radians,
                                scale=Vector2(self.scale_x, self.scale_y))
        sensors = tuple(
            _sensor_from_dict(item, allow_goal_guidance=allow_goal_guidance)
            for item in self.sensors
        )
        if self.interface_contracts is not None:
            _validate_interface_contracts(self.interface_contracts, self.sensors, self.body_kind)
        if self.body_kind == "rectangle":
            individual = ModularIndividual.create_rectangle(
                self.entity_id, transform=transform, width=self.visual_width,
                height=self.visual_height, collider_width=self.collider_width,
                collider_height=self.collider_height, max_wheel_speed=self.max_speed,
                wheel_base=self.wheel_base, color=self.visual_color, sensors=sensors)
        elif self.body_kind == "circle":
            individual = ModularIndividual.create_circle(
                self.entity_id, transform=transform, visual_radius=self.visual_radius,
                collider_radius=self.collider_radius, max_speed=self.max_speed,
                color=self.visual_color, sensors=sensors)
        else:
            raise ValueError(f"Tipo de corpo desconhecido no snapshot: {self.body_kind!r}.")
        body = individual.get_component(PhysicsBody)
        body.velocity, body.acceleration = Vector2(self.velocity_x, self.velocity_y), Vector2(self.acceleration_x, self.acceleration_y)
        body.mass, body.restitution, body.friction = self.mass, self.restitution, self.friction
        health = individual.get_component(Health)
        health.current, health.maximum = self.health_current, self.health_maximum
        individual.get_component(Inventory).item_ids = set(self.inventory_items)
        movement = individual.components.try_get(DirectionalMovement)
        differential = individual.components.try_get(DifferentialDriveMovement)
        if movement is not None:
            movement.direction = Vector2(self.direction_x, self.direction_y)
        if differential is not None:
            differential.left_command, differential.right_command = self.left_command, self.right_command
        if self.brain_id is not None and brain_repository is not None:
            brain = brain_repository.load(self.brain_id)
            brain_interface = getattr(brain, "interface", None)
            if brain_interface is not None and self.interface_contracts is not None:
                # O cérebro declara uma interface: ela precisa ser a mesma
                # que o snapshot registrou para este indivíduo.
                from neural_link_game.domain.interface_contract import (
                    build_interface,
                    interface_signature,
                )
                snapshot_interface = build_interface(
                    [InterfaceContract.from_dict(item) for item in
                     self.interface_contracts["sensor_contracts"]],
                    InterfaceContract.from_dict(self.interface_contracts["action_contract"]),
                    self.interface_contracts.get("extra_inputs", ()),
                )
                if interface_signature(brain_interface) != interface_signature(snapshot_interface):
                    raise ValueError(
                        "Contratos semânticos do cérebro incompatíveis com o snapshot."
                    )
            # Cérebro legado sem interface: só é aceito porque o snapshot o
            # identifica explicitamente (indivíduo, experimento, namespace e
            # contratos validados contra os sensores restaurados acima).
            # Sem snapshot com contratos, a restauração não identifica a
            # interface e o attach recusa.
            individual.attach_brain(
                brain,
                extra_inputs=tuple(
                    dict(item) for item in
                    (self.interface_contracts or {}).get("extra_inputs", [])
                ),
                allow_legacy_interface=brain_interface is None
                and self.interface_contracts is not None,
            )
        return individual


def _parse_interface_contracts(data: Any) -> dict[str, Any] | None:
    """Lê contratos persistidos; ausência mantém compatibilidade legada explícita."""
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ValueError("interface_contracts do snapshot deve ser um objeto.")
    sensor_data = data.get("sensor_contracts")
    action_data = data.get("action_contract")
    if not isinstance(sensor_data, list) or not isinstance(action_data, dict):
        raise ValueError("interface_contracts deve conter contratos de sensores e ação.")
    sensors = [InterfaceContract.from_dict(item) for item in sensor_data]
    action = InterfaceContract.from_dict(action_data)
    if any(contract.kind != "sensor" for contract in sensors) or action.kind != "action":
        raise ValueError("interface_contracts contém kind incompatível.")
    extra_inputs = data.get("extra_inputs", [])
    if not isinstance(extra_inputs, list) or any(
        not isinstance(item, dict) or not isinstance(item.get("name"), str)
        or not isinstance(item.get("width"), int) or item["width"] < 1
        for item in extra_inputs
    ):
        raise ValueError("extra_inputs do snapshot deve ser uma lista de blocos nomeados.")
    return {
        "sensor_contracts": [contract.to_dict() for contract in sensors],
        "action_contract": action.to_dict(),
        "extra_inputs": [dict(item) for item in extra_inputs],
    }


def _validate_interface_contracts(
    contracts: dict[str, Any], sensors: tuple[dict[str, Any], ...], body_kind: str
) -> None:
    """Compara o significado completo, e não apenas dimensão/nome, antes de restaurar."""
    restored_sensors = tuple(_sensor_from_dict(item) for item in sensors)
    actual_sensor_contracts = [sensor.descriptor.contract for sensor in restored_sensors]
    stored_sensor_contracts = [InterfaceContract.from_dict(item) for item in contracts["sensor_contracts"]]
    if [contract.signature() for contract in stored_sensor_contracts] != [
        contract.signature() for contract in actual_sensor_contracts
    ]:
        raise ValueError("Contratos semânticos dos sensores incompatíveis com o snapshot.")
    action_schema = {
        "circle": "direction_xy_v1",
        "rectangle": "differential_drive_v1",
    }.get(body_kind)
    if action_schema is None:
        raise ValueError(f"Tipo de corpo desconhecido para contrato de ação: {body_kind!r}.")
    stored_action = InterfaceContract.from_dict(contracts["action_contract"])
    actual_action = action_contract(action_schema, 2, semantics="saídas de ação do corpo")
    if stored_action.signature() != actual_action.signature():
        raise ValueError("Contrato semântico da ação incompatível com o snapshot.")


@dataclass(frozen=True, slots=True)
class _SnapshotMemoryFeatureSensor:
    """Mantém a dimensão do snapshot sem embutir bancos de memória nele."""

    sensor_type: str
    feature_count: int = 3

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor(self.sensor_type, self.feature_count, "Placeholder de memória ao restaurar snapshot.")

    def read(self, world, observer_id) -> tuple[float, ...]:
        return (0.0,) * self.feature_count


def _sensor_to_dict(sensor: Sensor) -> dict[str, Any]:
    if isinstance(sensor, _SnapshotMemoryFeatureSensor):
        return {"type": sensor.sensor_type, "feature_count": sensor.feature_count}
    if isinstance(sensor, SemanticMemorySensor):
        return {"type": "semantic_memory_features", "feature_count": sensor.descriptor.output_size}
    if isinstance(sensor, LearnedSkillSensor):
        return {"type": "learned_skill_features", "feature_count": sensor.descriptor.output_size}
    if isinstance(sensor, CollectiveSemanticSensor):
        return {"type": "collective_semantic_features", "feature_count": sensor.descriptor.output_size}
    if isinstance(sensor, SelfStateSensor): return {"type": "self_state", "max_speed": sensor.max_speed}
    if isinstance(sensor, RaySensor): return {"type": "rays", "ray_count": sensor.ray_count, "max_distance": sensor.max_distance, "field_of_view_degrees": sensor.field_of_view_degrees, "ignored_entity_types": list(sensor.ignored_entity_types)}
    if isinstance(sensor, ContactSensor): return {"type": "contact"}
    if isinstance(sensor, TeleportedSensor): return {"type": "teleported"}
    if isinstance(sensor, BodyDimensionsSensor): return {"type": "body_dimensions", "maximum_dimension": sensor.maximum_dimension}
    if isinstance(sensor, GoalVectorSensor): return {"type": "goal_vector", "max_distance": sensor.max_distance}
    if isinstance(sensor, ProximitySensor): return {"type": "proximity", "target_types": list(sensor.target_types), "max_distance": sensor.max_distance}
    raise ValueError(f"Sensor sem serializador: {type(sensor).__name__}")


def _sensor_from_dict(
    data: dict[str, Any], *, allow_goal_guidance: bool = False
) -> Sensor:
    if type(allow_goal_guidance) is not bool:
        raise ValueError("allow_goal_guidance deve ser booleano explícito.")
    if allow_goal_guidance:
        raise ValueError("allow_goal_guidance=true é proibido: B não pode orientar a entrada neural.")
    sensor_type = data["type"]
    if sensor_type in {"semantic_memory_features", "learned_skill_features", "collective_semantic_features"}:
        return _SnapshotMemoryFeatureSensor(sensor_type, int(data.get("feature_count", 3)))
    if sensor_type == "self_state": return SelfStateSensor(data.get("max_speed"))
    if sensor_type == "rays": return RaySensor(data.get("ray_count", 8), data.get("max_distance", 6.0), data.get("field_of_view_degrees", 360.0), tuple(data.get("ignored_entity_types", ("goal",))))
    if sensor_type == "contact": return ContactSensor()
    if sensor_type == "teleported": return TeleportedSensor()
    if sensor_type == "body_dimensions": return BodyDimensionsSensor(data.get("maximum_dimension", 4.0))
    if sensor_type == "goal_vector":
        raise ValueError("GoalVectorSensor é proibido: autorização não pode expor B.")
    if sensor_type == "proximity":
        target_types = tuple(data.get("target_types", ()))
        if "goal" in target_types:
            raise ValueError("proximity para goal é proibido: B não pode orientar a entrada neural.")
        return ProximitySensor(target_types, data.get("max_distance", 8.0))
    raise ValueError(f"Tipo de sensor desconhecido: {sensor_type}")
