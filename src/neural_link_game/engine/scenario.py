"""Comportamentos e regras das entidades que pertencem ao cenário."""

from dataclasses import dataclass
from math import atan2, cos, hypot, radians, sin

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import (
    DoorState, Health, Inventory, TeleporterLink, TrapState,
)
from neural_link_game.domain.zones import CircularZone
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.scenario_components import (
    BehaviorComponent,
    EntityObjective,
    RuleSetComponent,
    ScenarioState,
    ScenarioStateComponent,
)
from neural_link_game.engine.carry import CarrySystem
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.events import AccessClass
from neural_link_game.engine.world import World


# Autorização do motor de cenário (módulo 17): o ScenarioSystem aplica
# transições de estado a partir dos eventos (``entity.died`` derrota a
# entidade, ``goal.reached`` completa a zona) e casa condições de
# evento de qualquer nome. É função do avaliador — o cenário define o
# mundo, não alimenta o cérebro — e a decisão sai como estado de
# entidade, nunca como conteúdo de evento. Autorização completa
# declarada em cada ponto de leitura, como no runner e nos objetivos.
_EVALUATOR_ACCESS = frozenset(AccessClass)


# Tolerância numérica do limite exato (Fase A/E): a mesma classe de
# defeito da coleta — o limite ``<= raio`` em float64 decidia pela
# direção de aproximação. 1e-9 absorve o ruído sem alterar nenhuma
# distância de jogo.
_TOUCH_EPSILON = 1e-9


@dataclass(slots=True)
class ScenarioEntity(WorldEntity):
    entity_type: str = "scenario"


@dataclass(slots=True)
class PatrolBehavior:
    route: tuple[Vector2, ...]
    speed: float = 1.0
    target_index: int = 0
    direction: int = 1
    loop: bool = False

    def update(self, world: World, entity: WorldEntity, delta_seconds: float) -> None:
        if len(self.route) < 2:
            return
        target = self.route[self.target_index]
        offset = target - entity.transform.position
        distance = hypot(offset.x, offset.y)
        body = entity.components.try_get(PhysicsBody)
        if body is None:
            body = entity.add_component(PhysicsBody())
        if distance <= max(self.speed * delta_seconds, 1e-6):
            entity.transform = Transform2D(
                position=target,
                rotation_radians=entity.transform.rotation_radians,
                scale=entity.transform.scale,
            )
            body.velocity = Vector2()
            self._advance_target()
            next_offset = self.route[self.target_index] - target
            if hypot(next_offset.x, next_offset.y) > 1e-9:
                entity.transform = Transform2D(
                    position=target,
                    rotation_radians=atan2(next_offset.y, next_offset.x),
                    scale=entity.transform.scale,
                )
        elif distance > 0:
            entity.transform = Transform2D(
                position=entity.transform.position,
                rotation_radians=atan2(offset.y, offset.x),
                scale=entity.transform.scale,
            )
            body.velocity = offset.scaled(self.speed / distance)

    def _advance_target(self) -> None:
        if self.loop:
            self.target_index = (self.target_index + 1) % len(self.route)
            return
        next_index = self.target_index + self.direction
        if next_index >= len(self.route) or next_index < 0:
            self.direction *= -1
            next_index = self.target_index + self.direction
        self.target_index = next_index


@dataclass(slots=True)
class ProximityPursuitBehavior:
    target_entity_id: str
    detection_range: float = 5.0
    speed: float = 1.5
    field_of_view_degrees: float = 360.0
    fallback: PatrolBehavior | None = None

    def update(self, world: World, entity: WorldEntity, delta_seconds: float) -> None:
        target = self._find_target(world)
        if target is None:
            self._fallback(world, entity, delta_seconds)
            return
        offset = target.transform.position - entity.transform.position
        distance = hypot(offset.x, offset.y)
        if distance > self.detection_range or not self._inside_field_of_view(entity, offset):
            self._fallback(world, entity, delta_seconds)
            return
        state = entity.components.try_get(ScenarioStateComponent)
        if state is not None:
            state.state = ScenarioState.ALERT
        body = entity.components.try_get(PhysicsBody)
        if body is None:
            body = entity.add_component(PhysicsBody())
        if distance > 1e-9:
            entity.transform = Transform2D(
                position=entity.transform.position,
                rotation_radians=atan2(offset.y, offset.x),
                scale=entity.transform.scale,
            )
            body.velocity = offset.scaled(self.speed / distance)
        else:
            body.velocity = Vector2()

    def _find_target(self, world: World) -> WorldEntity | None:
        try:
            target = world.get_entity_for(self.target_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            return None
        return target if target.enabled else None

    def _inside_field_of_view(self, entity: WorldEntity, offset: Vector2) -> bool:
        if self.field_of_view_degrees >= 360:
            return True
        target_angle = atan2(offset.y, offset.x)
        facing = entity.transform.rotation_radians
        delta = (target_angle - facing + 3.141592653589793) % (2 * 3.141592653589793) - 3.141592653589793
        return abs(delta) <= radians(self.field_of_view_degrees) / 2

    def _fallback(self, world: World, entity: WorldEntity, delta_seconds: float) -> None:
        state = entity.components.try_get(ScenarioStateComponent)
        if state is not None:
            state.state = ScenarioState.ACTIVE if self.fallback else ScenarioState.INACTIVE
        if self.fallback is not None:
            self.fallback.update(world, entity, delta_seconds)
        else:
            body = entity.components.try_get(PhysicsBody)
            if body is not None:
                body.velocity = Vector2()


@dataclass(slots=True)
class GuardBehavior:
    protected_entity_id: str
    target_entity_id: str
    guard_radius: float = 2.0
    detection_range: float = 4.0
    speed: float = 1.0

    def update(self, world: World, entity: WorldEntity, delta_seconds: float) -> None:
        try:
            protected = world.get_entity_for(self.protected_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            body = entity.components.try_get(PhysicsBody)
            if body is not None:
                body.velocity = Vector2()
            state = entity.components.try_get(ScenarioStateComponent)
            if state is not None:
                state.state = ScenarioState.INACTIVE
            return
        anchor = protected.transform.position
        target = None
        try:
            target = world.get_entity_for(self.target_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            pass
        if target is not None and not target.enabled:
            target = None

        state = entity.components.try_get(ScenarioStateComponent)
        if target is not None:
            target_offset = target.transform.position - entity.transform.position
            target_distance = hypot(target_offset.x, target_offset.y)
        else:
            target_distance = float("inf")
            target_offset = Vector2()

        body = entity.components.try_get(PhysicsBody)
        if body is None:
            body = entity.add_component(PhysicsBody())

        if target is not None and target_distance <= self.detection_range:
            if state is not None:
                state.state = ScenarioState.ALERT
            if target_distance > 1e-9:
                entity.transform = Transform2D(
                    position=entity.transform.position,
                    rotation_radians=atan2(target_offset.y, target_offset.x),
                    scale=entity.transform.scale,
                )
                body.velocity = target_offset.scaled(self.speed / target_distance)
            else:
                body.velocity = Vector2()
            return

        home_offset = anchor - entity.transform.position
        home_distance = hypot(home_offset.x, home_offset.y)
        if home_distance > self.guard_radius and home_distance > 1e-9:
            if state is not None:
                state.state = ScenarioState.ACTIVE
            entity.transform = Transform2D(
                position=entity.transform.position,
                rotation_radians=atan2(home_offset.y, home_offset.x),
                scale=entity.transform.scale,
            )
            body.velocity = home_offset.scaled(self.speed / home_distance)
        else:
            if state is not None:
                state.state = ScenarioState.INACTIVE
            body.velocity = Vector2()


@dataclass(frozen=True, slots=True)
class ProximityCondition:
    target_entity_id: str
    radius: float

    def evaluate(self, world: World, entity: WorldEntity) -> bool:
        try:
            target = (
                next(item for item in world.entities if item.enabled and item.entity_type == "individual")
                if self.target_entity_id == "$agent"
                else world.get_entity_for(self.target_entity_id, _EVALUATOR_ACCESS)
            )
        except (KeyError, StopIteration):
            return False
        offset = target.transform.position - entity.transform.position
        return hypot(offset.x, offset.y) <= self.radius + _TOUCH_EPSILON


@dataclass(frozen=True, slots=True)
class AllCondition:
    """Conjunção de condições (Fase E): todas precisam ser verdadeiras.

    Permite regras como "tem a chave E está perto da porta" sem inventar
    um tipo de condição novo por combinação — as subcondições são as
    mesmas do motor (``proximity``/``has_item``/``event``), avaliadas
    contra a mesma entidade dona da regra.
    """

    conditions: tuple

    def evaluate(self, world: World, entity: WorldEntity) -> bool:
        return all(
            condition.evaluate(world, entity) for condition in self.conditions
        )


@dataclass(frozen=True, slots=True)
class InventoryCondition:
    item_id: str

    def evaluate(self, world: World, entity: WorldEntity) -> bool:
        agent = entity if entity.entity_type == "individual" else next(
            (item for item in world.entities if item.enabled and item.entity_type == "individual"),
            None,
        )
        if agent is None:
            return False
        inventory = agent.components.try_get(Inventory)
        return inventory is not None and inventory.contains(self.item_id)


@dataclass(frozen=True, slots=True)
class EventCondition:
    event_name: str
    source_entity_id: str | None = None

    def evaluate(self, world: World, entity: WorldEntity) -> bool:
        for event in world.recent_events_for(_EVALUATOR_ACCESS):
            if event.name != self.event_name:
                continue
            if self.source_entity_id is not None and event.payload.get("entity_id") != self.source_entity_id:
                continue
            return True
        return False


@dataclass(frozen=True, slots=True)
class SetScenarioStateAction:
    state: ScenarioState

    def execute(self, world: World, entity: WorldEntity) -> None:
        component = entity.components.try_get(ScenarioStateComponent)
        if component is not None:
            component.state = self.state


@dataclass(frozen=True, slots=True)
class EmitScenarioEventAction:
    event_name: str
    payload: dict

    def execute(self, world: World, entity: WorldEntity) -> None:
        data = dict(self.payload)
        data.setdefault("entity_id", entity.entity_id)
        world.emit_event(self.event_name, data, access_class=AccessClass.RESTRICTED)


@dataclass(frozen=True, slots=True)
class OpenDoorAction:
    door_entity_id: str
    is_open: bool = True
    # Fase E (semântica chave/porta): abrir exige proximidade quando o
    # raio é configurado. ``None`` (padrão) preserva o comportamento
    # legado de longo alcance — cenários que o usam devem declará-lo
    # explicitamente na regra, não herdar o alcance por omissão.
    proximity_radius: float | None = None

    def execute(self, world: World, entity: WorldEntity) -> None:
        try:
            door = world.get_entity_for(self.door_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            return
        state = door.components.try_get(DoorState)
        if state is not None:
            # O ator é o indivíduo que segura a chave, não a entidade
            # dona da regra (Fase E — causa raiz do ``door-opened`` nunca
            # registrado: a regra vive na porta, então o evento anterior
            # marcava a própria porta como ator e o produtor do episódio,
            # que filtra por ``actor_entity_id == agent_id``, descartava
            # a abertura).
            agent = entity if entity.entity_type == "individual" else next(
                (item for item in world.entities if item.enabled and item.entity_type == "individual"),
                None,
            )
            actor_id = agent.entity_id if agent is not None else entity.entity_id
            if state.required_key_id:
                inventory = agent.components.try_get(Inventory) if agent is not None else None
                if inventory is None or not inventory.contains(state.required_key_id):
                    return
                # Coletar a chave destranca a porta (remoto, por posse):
                # o destrancar é uma transição própria, com evento
                # próprio, mesmo quando a abertura ainda não acontece.
                if not state.is_unlocked:
                    state.is_unlocked = True
                    world.emit_event(
                        "door.unlocked",
                        {
                            "entity_id": door.entity_id,
                            "actor_entity_id": actor_id,
                            "key_id": state.required_key_id,
                        },
                        access_class=AccessClass.RESTRICTED,
                    )
            # Abrir é outra transição: exige proximidade quando o raio
            # está configurado (a porta destrancada longe do agente
            # continua fechada). O portão só vale para abrir; fechar não
            # exige proximidade.
            if self.is_open and self.proximity_radius is not None and agent is not None:
                offset = agent.transform.position - door.transform.position
                if hypot(offset.x, offset.y) > self.proximity_radius + _TOUCH_EPSILON:
                    return
            was_open = state.is_open
            state.is_open = self.is_open
            if self.is_open and not was_open:
                world.emit_event(
                    "door.opened",
                    {
                        "entity_id": door.entity_id,
                        "actor_entity_id": actor_id,
                    },
                    access_class=AccessClass.RESTRICTED,
                )


@dataclass(frozen=True, slots=True)
class UnlockDoorAction:
    """Destranca a porta sem abri-la (Fase E): só a posse da chave.

    A transição é própria (evento ``door.unlocked``) e idempotente: uma
    porta já destrancada não reemite o evento. Sem chave exigida, a porta
    já nasce destrancada e a ação é não-op.
    """

    door_entity_id: str

    def execute(self, world: World, entity: WorldEntity) -> None:
        try:
            door = world.get_entity_for(self.door_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            return
        state = door.components.try_get(DoorState)
        if state is None or state.is_unlocked:
            return
        agent = entity if entity.entity_type == "individual" else next(
            (item for item in world.entities if item.enabled and item.entity_type == "individual"),
            None,
        )
        actor_id = agent.entity_id if agent is not None else entity.entity_id
        if state.required_key_id:
            inventory = agent.components.try_get(Inventory) if agent is not None else None
            if inventory is None or not inventory.contains(state.required_key_id):
                return
        state.is_unlocked = True
        world.emit_event(
            "door.unlocked",
            {
                "entity_id": door.entity_id,
                "actor_entity_id": actor_id,
                "key_id": state.required_key_id,
            },
            access_class=AccessClass.RESTRICTED,
        )


@dataclass(frozen=True, slots=True)
class ActivateEntityAction:
    target_entity_id: str
    enabled: bool = True

    def execute(self, world: World, entity: WorldEntity) -> None:
        try:
            target = world.get_entity_for(self.target_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            return
        was_enabled = target.enabled
        target.enabled = self.enabled
        if self.enabled and not was_enabled:
            world.emit_event(
                "entity.activated",
                {
                    "entity_id": target.entity_id,
                    "actor_entity_id": entity.entity_id,
                },
                access_class=AccessClass.RESTRICTED,
            )


def _acting_agent(world: World):
    """Indivíduo ativo que executa a interação (o mesmo critério de ``$agent``)."""
    return next(
        (item for item in world.entities if item.enabled and item.entity_type == "individual"),
        None,
    )


@dataclass(frozen=True, slots=True)
class PickupEntityAction:
    """O indivíduo pega a entidade dona da regra (exige ``Carryable`` e proximidade)."""

    def execute(self, world: World, entity: WorldEntity) -> None:
        agent = _acting_agent(world)
        if agent is not None:
            CarrySystem().pickup(world, agent.entity_id, entity.entity_id)


@dataclass(frozen=True, slots=True)
class DropCarriedAction:
    """O indivíduo solta o objeto que carrega, se houver."""

    def execute(self, world: World, entity: WorldEntity) -> None:
        agent = _acting_agent(world)
        if agent is not None:
            CarrySystem().drop(world, agent.entity_id)


@dataclass(frozen=True, slots=True)
class PushEntityAction:
    """O indivíduo empurra a entidade-alvo (exige ``Pushable``, ``PhysicsBody`` e proximidade)."""

    target_entity_id: str
    impulse: float = 1.0

    def execute(self, world: World, entity: WorldEntity) -> None:
        agent = _acting_agent(world)
        if agent is not None:
            CarrySystem().push(world, agent.entity_id, self.target_entity_id, impulse=self.impulse)


@dataclass(frozen=True, slots=True)
class NeutralizeEntityAction:
    """Desativa a entidade-alvo, marca-a como derrotada e registra o evento."""

    target_entity_id: str

    def execute(self, world: World, entity: WorldEntity) -> None:
        try:
            target = world.get_entity_for(self.target_entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            return
        if not target.enabled:
            return
        state = target.components.try_get(ScenarioStateComponent)
        if state is not None:
            state.state = ScenarioState.DEFEATED
        target.enabled = False
        actor = _acting_agent(world)
        world.emit_event(
            "entity.defeated",
            {
                "entity_id": target.entity_id,
                "actor_entity_id": actor.entity_id if actor is not None else entity.entity_id,
            },
            access_class=AccessClass.RESTRICTED,
        )


class ScenarioSystem:
    def update(self, world: World, delta_seconds: float) -> None:
        self._apply_event_transitions(world)
        for entity in world.entities:
            if not entity.enabled:
                continue
            behavior = entity.components.try_get(BehaviorComponent)
            if behavior is not None:
                behavior.behavior.update(world, entity, delta_seconds)
            rules = entity.components.try_get(RuleSetComponent)
            if rules is not None:
                for rule in rules.rules:
                    if rule.once and rule.triggered:
                        continue
                    if rule.condition.evaluate(world, entity):
                        for action in rule.actions:
                            action.execute(world, entity)
                        rule.triggered = True
        CarrySystem().update(world)
        self._process_traps(world, delta_seconds)
        self._process_teleporters(world)

    @staticmethod
    def _process_traps(world: World, delta_seconds: float) -> None:
        traps = [
            entity for entity in world.entities
            if entity.enabled and entity.components.try_get(TrapState) is not None
        ]
        agents = [
            entity for entity in world.entities
            if entity.enabled and entity.entity_type == "individual"
        ]
        for trap_entity in traps:
            trap = trap_entity.components.get(TrapState)
            zone = trap_entity.components.try_get(CircularZone)
            if zone is None:
                continue
            zone_radius = zone.radius * max(
                abs(trap_entity.transform.scale.x),
                abs(trap_entity.transform.scale.y),
            )
            eligible_agents = []
            for agent in agents:
                collider = agent.components.try_get(CircleCollider)
                agent_radius = collider.world_radius(agent.transform) if collider is not None else 0.0
                offset = agent.transform.position - trap_entity.transform.position
                distance = hypot(offset.x, offset.y)
                touching = distance <= zone_radius + agent_radius
                in_proximity = distance <= max(zone_radius, trap.trigger_range) + agent_radius
                eligible = (
                    in_proximity if trap.trigger_mode == "proximity" else touching
                )
                if eligible:
                    eligible_agents.append(agent)

            # A armadilha só rearma quando todos os indivíduos saem da área.
            # Um indivíduo fora não pode rearmar a armadilha sob outro que continua dentro.
            if not eligible_agents:
                if trap.trigger_mode != "timed":
                    trap.armed = True
                elif trap.armed:
                    trap.elapsed_seconds = 0.0
                continue
            if not trap.armed:
                continue
            if trap.trigger_mode == "timed":
                # O relógio é global por armadilha e avança uma vez por tick,
                # independentemente de quantos indivíduos estejam sobrepostos.
                trap.elapsed_seconds += delta_seconds
                if trap.elapsed_seconds < trap.delay_seconds:
                    continue

            # Uma armadilha representa um disparo por ciclo de ocupação.
            agent = eligible_agents[0]
            health = agent.components.try_get(Health)
            remaining = health.current if health is not None else None
            defeated = health.apply_damage(trap.damage) if health is not None else trap.damage > 0
            remaining = health.current if health is not None else remaining
            trap.armed = False
            world.emit_event(
                "trap.triggered",
                {
                    "entity_id": trap_entity.entity_id,
                    "agent_id": agent.entity_id,
                    "trigger_mode": trap.trigger_mode,
                    "damage": trap.damage,
                    "health_remaining": remaining,
                },
                access_class=AccessClass.RESTRICTED,
            )
            if defeated:
                world.emit_event(
                    "entity.died",
                    {
                        "entity_id": agent.entity_id,
                        "cause": "trap",
                        "trap_id": trap_entity.entity_id,
                    },
                    access_class=AccessClass.RESTRICTED,
                )
            if trap.trigger_mode == "timed":
                trap.elapsed_seconds = 0.0

    @staticmethod
    def _process_teleporters(world: World) -> None:
        teleporters = [
            entity for entity in world.entities
            if entity.enabled and entity.components.try_get(TeleporterLink) is not None
        ]
        if not teleporters:
            return
        for agent in (
            entity for entity in world.entities
            if entity.enabled and entity.entity_type == "individual"
        ):
            collider = agent.components.try_get(CircleCollider)
            agent_radius = collider.world_radius(agent.transform) if collider is not None else 0.0
            overlapping = []
            for teleporter in teleporters:
                zone = teleporter.components.try_get(CircularZone)
                if zone is None:
                    continue
                radius = zone.radius * max(
                    abs(teleporter.transform.scale.x),
                    abs(teleporter.transform.scale.y),
                )
                offset = agent.transform.position - teleporter.transform.position
                if hypot(offset.x, offset.y) <= radius + agent_radius:
                    overlapping.append(teleporter)

            if not overlapping:
                for teleporter in teleporters:
                    link = teleporter.components.get(TeleporterLink)
                    if world.tick - link.last_trigger_tick > link.cooldown_steps:
                        link.armed = True
                continue

            for source in overlapping:
                link = source.components.get(TeleporterLink)
                if (
                    not link.armed
                    or world.tick - link.last_trigger_tick <= link.cooldown_steps
                ):
                    continue
                try:
                    destination = world.get_entity_for(link.target_entity_id, _EVALUATOR_ACCESS)
                except KeyError:
                    continue
                destination_link = destination.components.try_get(TeleporterLink)
                source_link = link
                source_link.armed = False
                source_link.last_trigger_tick = world.tick
                if destination_link is not None:
                    destination_link.armed = False
                    destination_link.last_trigger_tick = world.tick
                entity_body = agent.components.try_get(PhysicsBody)
                agent.transform = Transform2D(
                    position=destination.transform.position,
                    rotation_radians=agent.transform.rotation_radians,
                    scale=agent.transform.scale,
                )
                if entity_body is not None:
                    entity_body.velocity = Vector2()
                    entity_body.acceleration = Vector2()
                world.emit_event(
                    "entity.teleported",
                    {
                        "entity_id": agent.entity_id,
                        "source_entity_id": source.entity_id,
                        "destination_entity_id": destination.entity_id,
                        "dangerous": bool(destination_link and destination_link.dangerous),
                    },
                    access_class=AccessClass.RESTRICTED,
                )
                if destination_link is not None and destination_link.dangerous:
                    world.emit_event(
                        "entity.died",
                        {
                            "entity_id": agent.entity_id,
                            "cause": "dangerous_teleporter",
                            "source_entity_id": source.entity_id,
                            "destination_entity_id": destination.entity_id,
                        },
                        access_class=AccessClass.RESTRICTED,
                    )
                break

    @staticmethod
    def _apply_event_transitions(world: World) -> None:
        for event in world.recent_events_for(_EVALUATOR_ACCESS):
            if event.name == "entity.died":
                entity_id = event.payload.get("entity_id")
                try:
                    entity = world.get_entity_for(entity_id, _EVALUATOR_ACCESS)
                except (KeyError, TypeError):
                    continue
                state = entity.components.try_get(ScenarioStateComponent)
                if state is not None:
                    state.state = ScenarioState.DEFEATED
            elif event.name == "goal.reached":
                zone_id = event.payload.get("zone_id")
                try:
                    zone = world.get_entity_for(zone_id, _EVALUATOR_ACCESS)
                except (KeyError, TypeError):
                    continue
                state = zone.components.try_get(ScenarioStateComponent)
                if state is not None:
                    state.state = ScenarioState.COMPLETED
