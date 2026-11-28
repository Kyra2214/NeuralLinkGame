"""Captura e restauração versionada do estado de um indivíduo."""

from typing import Any

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody


class IndividualStateCodec:
    SCHEMA_VERSION = 1

    @classmethod
    def capture(cls, individual: ModularIndividual) -> dict[str, Any]:
        movement = individual.components.try_get(DirectionalMovement)
        physics = individual.components.try_get(PhysicsBody)
        brain = individual.brain
        if brain is not None and not callable(getattr(brain, "to_dict", None)):
            raise TypeError("O cérebro conectado não oferece serialização versionada.")
        return {
            "kind": "individual_state",
            "schema_version": cls.SCHEMA_VERSION,
            "individual_id": individual.entity_id,
            "entity_type": individual.entity_type,
            "transform": {
                "position": _vector(individual.transform.position),
                "rotation_radians": individual.transform.rotation_radians,
                "scale": _vector(individual.transform.scale),
            },
            "movement": None if movement is None else {
                "max_speed": movement.max_speed,
                "direction": _vector(movement.direction),
            },
            "physics": None if physics is None else {
                "mass": physics.mass,
                "velocity": _vector(physics.velocity),
                "acceleration": _vector(physics.acceleration),
                "restitution": physics.restitution,
                "friction": physics.friction,
                "is_static": physics.is_static,
            },
            "brain": None if brain is None else brain.to_dict(),
        }

    @classmethod
    def restore(
        cls,
        individual: ModularIndividual,
        data: dict[str, Any],
    ) -> None:
        if data.get("kind") != "individual_state":
            raise ValueError("Documento não contém estado de indivíduo.")
        if data.get("schema_version") != cls.SCHEMA_VERSION:
            raise ValueError("Versão de estado individual não suportada.")
        if data.get("individual_id") != individual.entity_id:
            raise ValueError("O ID do estado não corresponde ao indivíduo de destino.")

        transform = data["transform"]
        individual.transform = Transform2D(
            position=_read_vector(transform["position"]),
            rotation_radians=float(transform["rotation_radians"]),
            scale=_read_vector(transform["scale"]),
        )

        movement_data = data.get("movement")
        movement = individual.components.try_get(DirectionalMovement)
        if movement_data is not None:
            if movement is None:
                raise ValueError("O indivíduo de destino não possui componente de movimento.")
            movement.max_speed = float(movement_data["max_speed"])
            movement.direction = _read_vector(movement_data["direction"])

        physics_data = data.get("physics")
        physics = individual.components.try_get(PhysicsBody)
        if physics_data is not None:
            if physics is None:
                raise ValueError("O indivíduo de destino não possui corpo físico.")
            physics.mass = float(physics_data["mass"])
            physics.velocity = _read_vector(physics_data["velocity"])
            physics.acceleration = _read_vector(physics_data["acceleration"])
            physics.restitution = float(physics_data["restitution"])
            physics.friction = float(physics_data["friction"])
            physics.is_static = bool(physics_data["is_static"])

        brain_data = data.get("brain")
        if brain_data is None:
            individual.detach_brain()
        else:
            from neural_link_game.domain.brain import NeuralNetwork
            individual.attach_brain(NeuralNetwork.from_dict(brain_data))


def _vector(vector: Vector2) -> dict[str, float]:
    return {"x": vector.x, "y": vector.y}


def _read_vector(data: dict[str, Any]) -> Vector2:
    return Vector2(float(data["x"]), float(data["y"]))
