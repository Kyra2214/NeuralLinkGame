"""Interações de carregar, soltar e empurrar objetos do cenário."""

from math import hypot, isfinite

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.interactions import Carryable, CarrySlot, Pushable
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.engine.events import AccessClass
from neural_link_game.engine.world import World


class CarrySystem:
    PICKUP_DISTANCE = 1.0
    PUSH_DISTANCE = 1.25

    def update(self, world: World) -> None:
        agents = [
            entity for entity in world.entities
            if entity.enabled and entity.entity_type == "individual"
        ]
        for agent in agents:
            slot = agent.components.try_get(CarrySlot)
            if slot is None:
                continue
            if slot.carried_entity_id is not None:
                self._follow_carrier(world, agent, slot)
                continue
            candidates = [
                entity for entity in world.entities
                if entity.enabled
                and entity.entity_type != "individual"
                and (carryable := entity.components.try_get(Carryable)) is not None
                and carryable.auto_pickup
                and carryable.holder_entity_id is None
                and self._distance(agent.transform.position, entity.transform.position)
                    <= self.PICKUP_DISTANCE
            ]
            if candidates:
                self.pickup(world, agent.entity_id, candidates[0].entity_id)

    def pickup(self, world: World, agent_id: str, item_id: str) -> bool:
        try:
            agent = world.get_entity(agent_id)
            item = world.get_entity(item_id)
        except KeyError:
            return False
        slot = agent.components.try_get(CarrySlot)
        carryable = item.components.try_get(Carryable)
        if (
            slot is None or carryable is None or slot.carried_entity_id is not None
            or carryable.holder_entity_id is not None or not item.enabled
            or self._distance(agent.transform.position, item.transform.position) > self.PICKUP_DISTANCE
        ):
            return False
        carryable.holder_entity_id = agent.entity_id
        slot.carried_entity_id = item.entity_id
        self._follow_carrier(world, agent, slot)
        world.emit_event(
            "item.picked_up",
            {"agent_id": agent.entity_id, "item_id": item.entity_id},
            access_class=AccessClass.INDIVIDUAL,
            recipient_id=agent.entity_id,
        )
        return True

    def drop(
        self,
        world: World,
        agent_id: str,
        *,
        position: Vector2 | None = None,
    ) -> bool:
        try:
            agent = world.get_entity(agent_id)
        except KeyError:
            return False
        slot = agent.components.try_get(CarrySlot)
        if slot is None or slot.carried_entity_id is None:
            return False
        try:
            item = world.get_entity(slot.carried_entity_id)
        except KeyError:
            slot.carried_entity_id = None
            return False
        carryable = item.components.get(Carryable)
        if position is not None:
            item.transform = Transform2D(
                position=position,
                rotation_radians=item.transform.rotation_radians,
                scale=item.transform.scale,
            )
        carryable.holder_entity_id = None
        slot.carried_entity_id = None
        body = item.components.try_get(PhysicsBody)
        if body is not None:
            body.velocity = Vector2()
        world.emit_event(
            "item.dropped",
            {"agent_id": agent.entity_id, "item_id": item.entity_id},
            access_class=AccessClass.INDIVIDUAL,
            recipient_id=agent.entity_id,
        )
        return True

    def push(
        self,
        world: World,
        agent_id: str,
        item_id: str,
        *,
        impulse: float = 1.0,
    ) -> bool:
        try:
            agent = world.get_entity(agent_id)
            item = world.get_entity(item_id)
        except KeyError:
            return False
        pushable = item.components.try_get(Pushable)
        body = item.components.try_get(PhysicsBody)
        if pushable is None or body is None or body.is_static:
            return False
        if (
            isinstance(impulse, bool)
            or not isinstance(impulse, (int, float))
            or not isfinite(impulse)
            or impulse < 0
        ):
            raise ValueError("impulse deve ser finito e não negativo.")
        offset = item.transform.position - agent.transform.position
        distance = hypot(offset.x, offset.y)
        if distance <= 1e-9 or distance > self.PUSH_DISTANCE:
            return False
        magnitude = min(float(impulse), pushable.maximum_impulse)
        body.velocity = body.velocity + offset.scaled(magnitude / distance)
        world.emit_event(
            "item.pushed",
            {"agent_id": agent.entity_id, "item_id": item.entity_id, "impulse": magnitude},
            access_class=AccessClass.INDIVIDUAL,
            recipient_id=agent.entity_id,
        )
        return True

    @staticmethod
    def _follow_carrier(world: World, agent, slot: CarrySlot) -> None:
        try:
            item = world.get_entity(slot.carried_entity_id)
        except (KeyError, TypeError):
            slot.carried_entity_id = None
            return
        carryable = item.components.try_get(Carryable)
        if carryable is None or carryable.holder_entity_id != agent.entity_id:
            slot.carried_entity_id = None
            return
        position = agent.transform.position + carryable.offset
        item.transform = Transform2D(
            position=position,
            rotation_radians=item.transform.rotation_radians,
            scale=item.transform.scale,
        )
        body = item.components.try_get(PhysicsBody)
        agent_body = agent.components.try_get(PhysicsBody)
        if body is not None:
            body.velocity = agent_body.velocity if agent_body is not None else Vector2()

    @staticmethod
    def _distance(first: Vector2, second: Vector2) -> float:
        return hypot(first.x - second.x, first.y - second.y)
