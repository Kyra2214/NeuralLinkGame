"""Indivíduo modular com corpo, colisor, sensores, ações e cérebro desacoplados."""

from dataclasses import dataclass
from typing import Any

from neural_link_game.contracts import BrainPort, WorldPort
from neural_link_game.domain.interface_contract import (
    build_interface,
    interface_signature,
)
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.body_profile import BodyProfile
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.components import ComponentHost
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.interactions import CarrySlot, Health, Inventory
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.sensors import Sensor, SensorSuite, default_agent_sensors, default_rectangle_sensors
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

    @classmethod
    def create_rectangle(
        cls, entity_id: str, *, transform: Transform2D = Transform2D(),
        width: float = 0.9, height: float = 0.55,
        collider_width: float | None = None, collider_height: float | None = None,
        max_wheel_speed: float = 1.0, wheel_base: float | None = None,
        color: str = "#278b78", sensors: tuple[Sensor, ...] | None = None,
    ) -> "ModularIndividual":
        """Cria o segundo corpo experimental, com controle diferencial."""
        individual = cls(entity_id=entity_id, transform=transform)
        individual.add_component(RectangleVisual(width, height, color))
        individual.add_component(RectangleCollider(
            collider_width if collider_width is not None else width,
            collider_height if collider_height is not None else height,
        ))
        individual.add_component(SensorSuite(
            sensors if sensors is not None else default_rectangle_sensors(width, height)
        ))
        individual.add_component(DifferentialDriveMovement(
            max_wheel_speed, wheel_base if wheel_base is not None else width * 0.8
        ))
        individual.add_component(PhysicsBody())
        individual.add_component(Health())
        individual.add_component(Inventory())
        individual.add_component(CarrySlot())
        return individual

    @property
    def body_id(self) -> str:
        if self.components.try_get(CircleCollider) is not None:
            return "circle_v1"
        if self.components.try_get(RectangleCollider) is not None:
            return "rectangle_differential_v1"
        return "custom"

    @property
    def action_size(self) -> int:
        differential = self.components.try_get(DifferentialDriveMovement)
        return differential.action_size if differential is not None else 2

    @property
    def action_schema(self) -> str:
        differential = self.components.try_get(DifferentialDriveMovement)
        return differential.action_schema if differential is not None else "direction_xy_v1"

    @property
    def body_profile(self) -> BodyProfile:
        sensors = self.get_component(SensorSuite)
        if self.body_id == "circle_v1":
            visual_id, collider_id = "circle_visual_v1", "circle_collider_v1"
        elif self.body_id == "rectangle_differential_v1":
            visual_id, collider_id = "rectangle_visual_v1", "rectangle_collider_v1"
        else:
            visual_id, collider_id = "custom_visual", "custom_collider"
        return BodyProfile(
            self.body_id, visual_id, collider_id, self.action_schema, self.action_size,
            tuple((item.name, item.output_size) for item in sensors.descriptors),
            sensor_contracts=tuple(item.contract for item in sensors.descriptors),
        )

    def add_component(self, component):
        return self.components.add(component)

    def get_component(self, component_type):
        return self.components.get(component_type)

    def observe(self, world: WorldPort) -> tuple[float, ...]:
        sensors = self.get_component(SensorSuite)
        return sensors.observe(world, self.entity_id)

    def observation_interface(
        self, extra_inputs: tuple[dict[str, Any], ...] = ()
    ) -> dict[str, Any]:
        """Interface observável deste indivíduo: contratos de sensores + ação
        + blocos extras (na ordem da observação). A assinatura desta interface
        é a identidade semântica da observação que o cérebro vai receber."""
        profile = self.body_profile
        return build_interface(
            profile.sensor_contracts,
            profile.resolved_action_contract,
            extra_inputs,
        )

    def attach_brain(
        self, brain: BrainPort, *, additional_input_size: int = 0,
        additional_output_size: int = 0,
        extra_inputs: tuple[dict[str, Any], ...] = (),
        allow_legacy_interface: bool = False,
    ) -> None:
        sensors = self.get_component(SensorSuite)
        expected_input = sensors.input_size + additional_input_size
        expected_output = self.action_size + additional_output_size
        if brain.input_size != expected_input:
            raise ValueError(
                f"Cérebro espera {brain.input_size} entradas, mas o contrato fornece {expected_input}."
            )
        if brain.output_size != expected_output:
            raise ValueError(
                f"A interface {self.action_schema} exige {expected_output} saídas; "
                f"o cérebro fornece {brain.output_size}."
            )
        # Compatibilidade semântica (módulo 07): dimensão igual não prova
        # equivalência. Um cérebro com interface declarada só conecta se a
        # assinatura completa for idêntica à deste indivíduo. Um cérebro sem
        # interface é legado não identificado e só conecta com permissão
        # explícita do chamador.
        expected_interface = self.observation_interface(extra_inputs)
        brain_interface = getattr(brain, "interface", None)
        if brain_interface is not None:
            if interface_signature(brain_interface) != interface_signature(expected_interface):
                raise ValueError(
                    "Contratos semânticos do cérebro incompatíveis com este indivíduo: "
                    f"cérebro {interface_signature(brain_interface)[:12]}, "
                    f"indivíduo {interface_signature(expected_interface)[:12]}. "
                    "Dimensão igual não prova equivalência."
                )
        elif not allow_legacy_interface:
            raise ValueError(
                "Cérebro sem interface identificada não pode ser conectado; "
                "carimbe a interface na criação ou passe allow_legacy_interface=True "
                "explicitamente no ponto de conexão."
            )
        self.brain = brain

    def detach_brain(self) -> None:
        self.brain = None

    def decide(self, world: WorldPort) -> tuple[float, ...]:
        if self.brain is None:
            raise RuntimeError("Este indivíduo ainda não possui um cérebro conectado.")
        return self.brain.decide(self.observe(world))

    def apply_action(self, action: tuple[float, ...], delta_seconds: float) -> None:
        """Recebe a ação pelo contrato público sem expor componentes ao cérebro."""
        self.act(action, delta_seconds)

    def act(self, action: tuple[float, ...], delta_seconds: float) -> None:
        differential = self.components.try_get(DifferentialDriveMovement)
        if differential is not None:
            differential.apply_action(action)
            body = self.components.try_get(PhysicsBody)
            if body is None:
                raise RuntimeError("Direção diferencial exige PhysicsBody.")
            self.transform = differential.prepare_physics(self.transform, body, delta_seconds)
            return
        movement = self.get_component(DirectionalMovement)
        movement.apply_action(action)
        physics_body = self.components.try_get(PhysicsBody)
        if physics_body is not None:
            # PhysicsSystem integra velocidade * delta_seconds. Não dividir pelo
            # delta aqui: isso multiplicaria o deslocamento por 60 em um tick de 1/60 s.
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
