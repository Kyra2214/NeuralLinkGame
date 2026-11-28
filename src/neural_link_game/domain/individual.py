"""Indivíduo modular com corpo, colisor, sensores, ações e cérebro desacoplados."""

from dataclasses import dataclass

from neural_link_game.contracts import BrainPort, WorldPort
from neural_link_game.core.coordinates import Transform2D
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.components import ComponentHost
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.interactions import CarrySlot, Health, Inventory
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.sensors import Sensor, SensorSuite, default_agent_sensors
from neural_link_game.engine.entity import WorldEntity


@dataclass(slots=True)
class ModularIndividual(WorldEntity):
    entity_type: str = "individual"
    brain: BrainPort | None = None

    def __post_init__(self) -> None:
        WorldEntity.__post_init__(self)
        self.components.bind(self.entity_id)

    @classmethod
    def create_circle(
        cls,
        entity_id: str,
        *,
        transform: Transform2D = Transform2D(),
        visual_radius: float = 0.5,
        collider_radius: float = 0.5,
        max_speed: float = 1.0,
        color: str = "#3978c5",
        sensors: tuple[Sensor, ...] | None = None,
    ) -> "ModularIndividual":
        individual = cls(entity_id=entity_id, transform=transform)
        individual.add_component(CircleVisual(visual_radius, color))
        individual.add_component(CircleCollider(collider_radius))
        individual.add_component(SensorSuite(sensors if sensors is not None else default_agent_sensors()))
        individual.add_component(DirectionalMovement(max_speed))
        individual.add_component(PhysicsBody())
        individual.add_component(Health())
        individual.add_component(Inventory())
        individual.add_component(CarrySlot())
        return individual

    def add_component(self, component):
        return self.components.add(component)

    def get_component(self, component_type):
        return self.components.get(component_type)

    def observe(self, world: WorldPort) -> tuple[float, ...]:
        sensors = self.get_component(SensorSuite)
        return sensors.observe(world, self.entity_id)

    def attach_brain(self, brain: BrainPort) -> None:
        sensors = self.get_component(SensorSuite)
        if brain.input_size != sensors.input_size:
            raise ValueError(
                f"Cérebro espera {brain.input_size} entradas, mas os sensores fornecem {sensors.input_size}."
            )
        if brain.output_size != 2:
            raise ValueError("O indivíduo circular inicial exige duas saídas direcionais.")
        self.brain = brain

    def detach_brain(self) -> None:
        self.brain = None

    def decide(self, world: WorldPort) -> tuple[float, ...]:
        if self.brain is None:
            raise RuntimeError("Este indivíduo ainda não possui um cérebro conectado.")
        return self.brain.decide(self.observe(world))

    def act(self, action: tuple[float, ...], delta_seconds: float) -> None:
        movement = self.get_component(DirectionalMovement)
        movement.apply_action(action)
        physics_body = self.components.try_get(PhysicsBody)
        if physics_body is not None:
            physics_body.velocity = movement.direction.scaled(movement.max_speed)
        else:
            self.transform = movement.advance(self.transform, delta_seconds)

    def think_and_act(self, world: WorldPort, delta_seconds: float) -> tuple[tuple[float, ...], tuple[float, ...]]:
        observation = self.observe(world)
        if self.brain is None:
            raise RuntimeError("Este indivíduo ainda não possui um cérebro conectado.")
        action = self.brain.decide(observation)
        self.act(action, delta_seconds)
        return observation, action
