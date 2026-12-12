"""Converte documentos de fase em entidades executáveis do mundo."""

from dataclasses import dataclass

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import (
    Carryable, Collectible, DoorState, PatrolPath, Pushable, TeleporterLink, TrapState,
)
from neural_link_game.domain.scenario_components import (
    BehaviorComponent,
    EntityObjective,
    ObjectiveComponent,
    ScenarioStateComponent,
)
from neural_link_game.engine.scenario_rules import ScenarioRuleFactory
from neural_link_game.engine.scenario import (
    GuardBehavior,
    PatrolBehavior,
    ProximityPursuitBehavior,
    ScenarioEntity,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.phase import PhaseDocument, PhaseEntity
from neural_link_game.domain.objectives import ObjectiveGraph
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.sensors import build_sensors_from_config
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.domain.phase_validation import PhaseValidator
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.world import World


@dataclass(frozen=True, slots=True)
class LoadedPhase:
    phase_id: str
    revision: int
    world: World
    start_entity_ids: tuple[str, ...]
    goal_entity_ids: tuple[str, ...]
    objective_graph: ObjectiveGraph
    agent_entity_id: str | None = None


def _goal_guidance_authorization(metadata: dict) -> bool:
    """Mantém compatibilidade tipada, mas nunca autoriza expor B à rede."""
    value = metadata.get("allow_goal_guidance", False)
    if type(value) is not bool:
        raise ValueError("allow_goal_guidance deve ser booleano explícito.")
    if value:
        raise ValueError("allow_goal_guidance=true é proibido: B não pode orientar a entrada neural.")
    return False


class PhaseLoader:
    def __init__(self, validator: PhaseValidator | None = None) -> None:
        self.validator = validator or PhaseValidator()

    def load(
        self,
        phase: PhaseDocument,
        *,
        spawn_individual: bool = False,
        individual_id: str = "manual-agent",
    ) -> LoadedPhase:
        result = self.validator.validate(phase)
        if not result.is_valid:
            details = "; ".join(issue.message for issue in result.errors)
            raise ValueError(f"Fase inválida: {details}")

        world = World()
        starts: list[str] = []
        goals: list[str] = []
        for definition in phase.entities:
            entity = self._create_entity(definition)
            world.add_entity(entity)
            if definition.entity_type == "start":
                starts.append(definition.entity_id)
            elif definition.entity_type == "goal":
                goals.append(definition.entity_id)

        agent_entity_id = None
        if spawn_individual and starts:
            if not individual_id.strip():
                raise ValueError("individual_id não pode ser vazio.")
            start = world.get_entity(starts[0])
            agent_entity_id = individual_id
            allow_goal_guidance = _goal_guidance_authorization(phase.metadata)
            suffix = 1
            while any(item.entity_id == agent_entity_id for item in world.entities):
                agent_entity_id = f"{individual_id}-{suffix}"
                suffix += 1
            body_config = phase.metadata.get("agent_body", {})
            if not isinstance(body_config, dict):
                raise ValueError("agent_body deve ser um objeto de configuração.")
            body_type = str(body_config.get("type", "circle"))
            if body_type == "circle":
                individual = ModularIndividual.create_circle(
                    agent_entity_id,
                    transform=start.transform,
                    max_speed=float(body_config.get("max_speed", 1.0)),
                    sensors=build_sensors_from_config(
                        phase.metadata.get("agent_sensors"),
                        world_bounds=(0.0, 0.0, phase.world_width, phase.world_height),
                        allow_goal_guidance=allow_goal_guidance,
                    ),
                )
            elif body_type == "rectangle":
                individual = ModularIndividual.create_rectangle(
                    agent_entity_id, transform=start.transform,
                    width=float(body_config.get("width", 0.9)),
                    height=float(body_config.get("height", 0.55)),
                    collider_width=float(body_config.get("collider_width", body_config.get("width", 0.9))),
                    collider_height=float(body_config.get("collider_height", body_config.get("height", 0.55))),
                    max_wheel_speed=float(body_config.get("max_wheel_speed", 1.0)),
                    wheel_base=float(body_config.get("wheel_base", 0.72)),
                    color=str(body_config.get("color", "#278b78")),
                    sensors=build_sensors_from_config(
                        phase.metadata["agent_sensors"],
                        world_bounds=(0.0, 0.0, phase.world_width, phase.world_height),
                        allow_goal_guidance=allow_goal_guidance,
                    ) if "agent_sensors" in phase.metadata else None,
                )
            else:
                raise ValueError(f"Tipo de corpo neural desconhecido: {body_type!r}.")
            world.add_entity(individual)
            self._resolve_agent_aliases(world, agent_entity_id)

        return LoadedPhase(
            phase_id=phase.phase_id,
            revision=phase.revision,
            world=world,
            start_entity_ids=tuple(starts),
            goal_entity_ids=tuple(goals),
            objective_graph=phase.objectives,
            agent_entity_id=agent_entity_id,
        )

    @staticmethod
    def _resolve_agent_aliases(world: World, agent_entity_id: str) -> None:
        """Resolve the `$agent` alias after the optional agent has been spawned."""
        for entity in world.entities:
            behavior_component = entity.components.try_get(BehaviorComponent)
            if behavior_component is not None:
                behavior = behavior_component.behavior
                if isinstance(behavior, ProximityPursuitBehavior) and behavior.target_entity_id == "$agent":
                    behavior.target_entity_id = agent_entity_id
                elif isinstance(behavior, GuardBehavior):
                    if behavior.target_entity_id == "$agent":
                        behavior.target_entity_id = agent_entity_id
                    if behavior.protected_entity_id == "$agent":
                        behavior.protected_entity_id = agent_entity_id
            objective_component = entity.components.try_get(ObjectiveComponent)
            if objective_component is not None:
                for objective in objective_component.objectives:
                    if objective.target_entity_id == "$agent":
                        objective.target_entity_id = agent_entity_id

    def _create_entity(self, definition: PhaseEntity) -> WorldEntity:
        properties = definition.properties
        entity = ScenarioEntity(
            entity_id=definition.entity_id,
            entity_type=definition.entity_type,
            transform=definition.transform,
        )
        entity.add_component(ScenarioStateComponent())
        if properties.get("rules"):
            entity.add_component(ScenarioRuleFactory().build(properties["rules"]))
        entity_type = definition.entity_type
        color = str(properties.get("color", "#697586"))

        if entity_type in {"floor", "path", "wall", "obstacle", "moving_obstacle", "door", "platform", "crate"}:
            width = float(properties.get("width", 1.0))
            height = float(properties.get("height", 1.0))
            entity.add_component(RectangleVisual(width, height, color))

        if entity_type in {"wall", "obstacle", "platform", "crate"}:
            entity.add_component(RectangleCollider(
                float(properties.get("width", 1.0)),
                float(properties.get("height", 1.0)),
            ))
            entity.add_component(PhysicsBody(is_static=entity_type != "crate"))
            if entity_type == "crate":
                entity.add_component(Carryable(
                    auto_pickup=bool(properties.get("auto_pickup", False))
                ))
                entity.add_component(Pushable(
                    maximum_impulse=float(properties.get("maximum_impulse", 5.0))
                ))

        elif entity_type == "moving_obstacle":
            entity.add_component(RectangleCollider(
                float(properties.get("width", 1.0)),
                float(properties.get("height", 1.0)),
            ))
            entity.add_component(PhysicsBody())
            route = tuple(
                Vector2(float(point["x"]), float(point["y"]))
                for point in properties.get("route", [])
            )
            loop = bool(properties.get("loop", False))
            patrol_path = PatrolPath(route, float(properties.get("speed", 1.0)), loop=loop)
            entity.add_component(patrol_path)
            entity.add_component(
                BehaviorComponent(
                    PatrolBehavior(route, float(properties.get("speed", 1.0)), loop=loop)
                )
            )

        elif entity_type == "door":
            door = DoorState(
                is_open=bool(properties.get("is_open", False)),
                required_key_id=str(properties.get("key_id", "")),
            )
            entity.add_component(door)
            if not door.is_open:
                entity.add_component(RectangleCollider(
                    float(properties.get("width", 1.0)),
                    float(properties.get("height", 1.0)),
                ))
                entity.add_component(PhysicsBody(is_static=True))

        elif entity_type in {"trap", "damage_zone"}:
            radius = float(properties.get("radius", 0.5))
            entity.add_component(CircleVisual(radius, color))
            entity.add_component(CircularZone(radius, ZoneKind.DANGER))
            entity.add_component(
                TrapState(
                    damage=float(properties.get("damage", 1.0)),
                    trigger_mode=str(properties.get("trigger", "contact")),
                    trigger_range=float(properties.get("trigger_range", 1.0)),
                    delay_seconds=float(properties.get("delay_seconds", 1.0)),
                )
            )

        elif entity_type == "safe_zone":
            radius = float(properties.get("radius", 0.75))
            entity.add_component(CircleVisual(radius, color))
            entity.add_component(CircularZone(radius, ZoneKind.SAFE))

        elif entity_type == "goal":
            radius = float(properties.get("radius", 0.6))
            entity.add_component(CircleVisual(radius, color))
            entity.add_component(CircularZone(radius, ZoneKind.GOAL))

        elif entity_type == "start":
            entity.add_component(CircleVisual(float(properties.get("radius", 0.25)), color))

        elif entity_type == "key":
            radius = float(properties.get("radius", 0.2))
            entity.add_component(CircleVisual(radius, color))
            entity.add_component(CircleCollider(radius))
            entity.add_component(Collectible(str(properties.get("key_id", "main-key"))))
            # D1: a chave é carregável para a ação ``pickup`` de cenário.
            # ``auto_pickup=False`` é obrigatório: com True, o CarrySystem
            # a agarraria a 1,0 de distância e a seguraria a 0,8 do agente
            # — fora do alcance de toque do COLLECT (0,5 + 0,2 = 0,7) — e
            # a chave nunca entraria no inventário nem abriria a porta.
            entity.add_component(Carryable(auto_pickup=False))

        elif entity_type == "enemy":
            radius = float(properties.get("radius", 0.4))
            entity.add_component(CircleVisual(radius, color))
            entity.add_component(CircleCollider(radius))
            entity.add_component(PhysicsBody())
            behavior_type = str(properties.get("behavior", "patrol"))
            route = tuple(
                Vector2(float(point["x"]), float(point["y"]))
                for point in properties.get("route", [])
            )
            speed = float(properties.get("speed", 1.0))
            if behavior_type == "patrol":
                loop = bool(properties.get("loop", False))
                patrol = PatrolPath(route, speed, loop=loop)
                entity.add_component(patrol)
                behavior = PatrolBehavior(route, speed, loop=loop)
            elif behavior_type == "pursue":
                fallback = PatrolBehavior(route, speed) if len(route) >= 2 else None
                behavior = ProximityPursuitBehavior(
                    target_entity_id=str(properties["target_entity_id"]),
                    detection_range=float(properties.get("detection_range", 5.0)),
                    speed=speed,
                    field_of_view_degrees=float(properties.get("fov_degrees", 360.0)),
                    fallback=fallback,
                )
            elif behavior_type == "guard":
                behavior = GuardBehavior(
                    protected_entity_id=str(properties["guard_target_id"]),
                    target_entity_id=str(properties["target_entity_id"]),
                    guard_radius=float(properties.get("guard_radius", 2.0)),
                    detection_range=float(properties.get("detection_range", 4.0)),
                    speed=speed,
                )
            else:
                raise ValueError(f"Comportamento de inimigo desconhecido: {behavior_type}")
            entity.add_component(BehaviorComponent(behavior))
            entity.add_component(
                ObjectiveComponent(
                    [EntityObjective(
                        objective_type=str(properties.get("objective", "protect")),
                        target_entity_id=properties.get("guard_target_id") or properties.get("target_entity_id") or None,
                    )]
                )
            )

        elif entity_type == "teleporter":
            radius = float(properties.get("radius", 0.4))
            entity.add_component(CircleVisual(radius, color))
            entity.add_component(CircularZone(radius, ZoneKind.SAFE))
            entity.add_component(TeleporterLink(
                str(properties["target_entity_id"]),
                dangerous=bool(properties.get("dangerous", False)),
                cooldown_steps=int(properties.get("cooldown_steps", 1)),
            ))

        else:
            raise ValueError(f"Tipo de elemento sem factory: {entity_type}")

        return entity
