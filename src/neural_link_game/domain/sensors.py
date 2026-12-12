"""Sensores e composição de observações com dimensões estáveis."""

from dataclasses import dataclass, field
from math import cos, hypot, isfinite, radians, sin, sqrt
from typing import Any, Protocol

from neural_link_game.contracts import EntityId, WorldPort
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import DoorState
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.rectangle_body import RectangleVisual
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.zones import CircularZone
from neural_link_game.domain.interface_contract import InterfaceContract
from neural_link_game.engine.entity import is_goal_entity
from neural_link_game.engine.events import AccessClass


@dataclass(frozen=True, slots=True)
class SensorDescriptor:
    name: str
    output_size: int
    description: str
    semantic_version: int = 1
    unit: str = "normalized"
    normalization: str = ""
    parameters: tuple[tuple[str, str], ...] = ()
    access_class: str = "public"

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("Nome do sensor não pode ser vazio.")
        if isinstance(self.output_size, bool) or not isinstance(self.output_size, int) or self.output_size < 1:
            raise ValueError("output_size do sensor deve ser inteiro positivo.")
        self.contract  # validação centralizada e falha observável

    @property
    def contract(self) -> InterfaceContract:
        return InterfaceContract(
            kind="sensor",
            contract_id=self.name,
            version=self.semantic_version,
            width=self.output_size,
            semantics=self.description,
            unit=self.unit,
            normalization=self.normalization,
            parameters=self.parameters,
            access_class=self.access_class,
        )


class Sensor(Protocol):
    @property
    def descriptor(self) -> SensorDescriptor: ...

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]: ...


@dataclass(slots=True)
class SensorSuite:
    sensors: tuple[Sensor, ...] = ()
    entity_id: EntityId | None = field(default=None, init=False)

    def on_attach(self, entity_id: EntityId) -> None:
        self.entity_id = entity_id

    def on_detach(self) -> None:
        self.entity_id = None

    @property
    def input_size(self) -> int:
        return sum(sensor.descriptor.output_size for sensor in self.sensors)

    @property
    def descriptors(self) -> tuple[SensorDescriptor, ...]:
        return tuple(sensor.descriptor for sensor in self.sensors)

    @property
    def contracts(self) -> tuple[InterfaceContract, ...]:
        return tuple(descriptor.contract for descriptor in self.descriptors)

    def observe(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        values: list[float] = []
        for sensor in self.sensors:
            output = sensor.read(world, observer_id)
            # A largura é consultada no contrato do sensor, não na dimensão
            # declarada isoladamente: o contrato é a identidade semântica
            # do canal (nome, versão, significado, unidade, normalização).
            if len(output) != sensor.descriptor.contract.width:
                raise ValueError(
                    f"Sensor {sensor.descriptor.name} retornou dimensão inesperada "
                    f"para o contrato {sensor.descriptor.contract.contract_id} "
                    f"v{sensor.descriptor.contract.version}."
                )
            for value in output:
                if not isfinite(value):
                    raise ValueError(
                        f"Sensor {sensor.descriptor.name} retornou valor não finito."
                    )
                values.append(float(value))
        return tuple(values)



@dataclass(frozen=True, slots=True)
class SemanticMemorySensor:
    """Converte evidência semântica coletiva do contexto atual em três sinais neurais."""

    memory: Any
    context_sensors: tuple[Sensor, ...]

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor(
            "semantic_memory",
            3,
            "Confiança, resultado médio e tendência de resultados do contexto sensorial.",
        )

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        context: list[float] = []
        for sensor in self.context_sensors:
            context.extend(sensor.read(world, observer_id))
        return self.memory.features(tuple(context))


@dataclass(frozen=True, slots=True)
class LearnedSkillSensor:
    """Expõe evidência de habilidade validada como contexto, sem impor a ação."""

    memory: Any
    context_sensors: tuple[Sensor, ...]

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor(
            "learned_skill",
            3,
            "Confiança e ação associada à habilidade validada mais forte; apenas sinais para decisão neural.",
        )

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        context: list[float] = []
        for sensor in self.context_sensors:
            context.extend(sensor.read(world, observer_id))
        skills = self.memory.query(tuple(context), limit=1)
        if not skills:
            return (0.0, 0.0, 0.0)
        skill = skills[0]
        action = skill["action"]
        return (
            max(0.0, min(1.0, float(skill["confidence"]))),
            max(-1.0, min(1.0, float(action[0]))),
            max(-1.0, min(1.0, float(action[1]))),
        )


@dataclass(frozen=True, slots=True)
class CollectiveSemanticSensor:
    """Entrega ao cérebro sinais agregados do conhecimento interpretado pela população."""

    memory: Any

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor(
            "collective_semantic_knowledge", 4,
            "Presença, proporção de sucessos/falhas e confiança das evidências semânticas coletivas.",
        )

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        return self.memory.features()


@dataclass(frozen=True, slots=True)
class SelfStateSensor:
    max_speed: float | None = None

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor("self_state", 4, "Velocidade normalizada e orientação.")

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        entity = world.get_entity(observer_id)
        body = entity.components.try_get(PhysicsBody)
        velocity = body.velocity if body is not None else Vector2()
        movement = entity.components.try_get(DirectionalMovement)
        differential = entity.components.try_get(DifferentialDriveMovement)
        if self.max_speed is not None:
            configured_speed = self.max_speed
        elif movement is not None:
            configured_speed = movement.max_speed
        elif differential is not None:
            configured_speed = differential.max_wheel_speed
        else:
            configured_speed = 1.0
        speed = max(configured_speed, 1e-9)
        return (
            max(-1.0, min(1.0, velocity.x / speed)),
            max(-1.0, min(1.0, velocity.y / speed)),
            sin(entity.transform.rotation_radians),
            cos(entity.transform.rotation_radians),
        )


# Autorização do ContactSensor (módulo 17): o sensor só lê dois nomes —
# ``entity.died`` e ``collision.resolved`` — e só dois identificadores
# (``entity_id``, ``entity_a``/``entity_b``). Os dois são emitidos com
# classe declarada RESTRICTED (física e cenário), e o conteúdo de
# ``collision.resolved`` é MISSION_SECRET por causa do vetor numérico
# ``"normal"`` — por isso o conjunto mínimo é {RESTRICTED,
# MISSION_SECRET}: sem MISSION_SECRET o sensor deixaria de ver as
# colisões (a redação por metade esconderia ``entity_a``/``entity_b``
# junto com o vetor). É autorização do CÓDIGO do sensor, não do
# indivíduo: a saída é um único bit (contato ou não), nenhum campo do
# payload é encaminhado ao cérebro. Um evento declarado PUBLIC com
# conteúdo secreto NÃO chega inteiro aqui (PUBLIC não está no
# conjunto) — a regra do módulo 10 continua valendo. Estreitar mais
# exigiria redação por campo (só os identificadores de um evento de
# conteúdo secreto), o que a redação por metade reutilizada não
# expressa; fica como follow-up, não como bypass silencioso.
_CONTACT_SENSOR_ACCESS = frozenset({AccessClass.RESTRICTED, AccessClass.MISSION_SECRET})


@dataclass(frozen=True, slots=True)
class ContactSensor:
    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor("contact", 1, "Indica contato ou morte no passo anterior.")

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        for event in world.recent_events_for(_CONTACT_SENSOR_ACCESS):
            if event.name == "entity.died" and event.payload.get("entity_id") == observer_id:
                return (1.0,)
            if event.name == "collision.resolved" and observer_id in {
                event.payload.get("entity_a"),
                event.payload.get("entity_b"),
            }:
                return (1.0,)
        return (0.0,)


class TeleportedSensor:
    """1 bit: o observador foi teletransportado no passo anterior (Fase E).

    Sensor próprio, separado do ``ContactSensor``: teleporte não é
    contato nem morte — é deslocamento. Confundir os três num só bit
    ensinaria ao cérebro uma equivalência falsa (teleportar = bater).
    O bit diz SÓ que o teleporte aconteceu; origem, destino e relação
    são aprendidos pela memória (evento ``entity.teleported`` como
    consequência) e pela descoberta da ligação na memória coletiva —
    o sensor não carrega coordenadas nem direção.
    """

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor("teleported", 1, "Indica teleporte no passo anterior.")

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        for event in world.recent_events_for(_CONTACT_SENSOR_ACCESS):
            if event.name == "entity.teleported" and event.payload.get("entity_id") == observer_id:
                return (1.0,)
        return (0.0,)


def _is_goal_entity(entity) -> bool:
    """Reconhece GOAL pela semântica da zona, não apenas pelo tipo textual.

    Alias local da definição única em :func:`engine.entity.is_goal_entity`
    (módulo 20): os sensores e o ponto de acesso do ``World`` usam a
    mesma regra, para não haver duas definições divergentes de "o que é B".
    """
    return is_goal_entity(entity)


@dataclass(frozen=True, slots=True)
class GoalVectorSensor:
    max_distance: float = 8.0

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor("goal_vector", 3, "Direção relativa da chegada somente dentro do alcance.")

    def nearest_target(self, world: WorldPort, observer_id: EntityId):
        """Desativado: uma consulta direta também não pode revelar a localização de B."""
        raise ValueError("GoalVectorSensor é proibido: B não pode orientar a exploração.")

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        raise ValueError("GoalVectorSensor é proibido: B não pode orientar a exploração.")


@dataclass(frozen=True, slots=True)
class ProximitySensor:
    target_types: tuple[str, ...]
    max_distance: float = 8.0

    @property
    def descriptor(self) -> SensorDescriptor:
        # Onda 2 (D5.4, v2): UM CANAL POR TIPO, na ordem configurada —
        # 2 saídas por tipo (distância normalizada, presença). Antes (v1)
        # o sensor via só UM alvo: o mais próximo entre todos os tipos,
        # e chave e porta nunca eram sentidas simultaneamente. A categoria
        # por canal é redundante (o tipo é a posição do canal) e dá lugar
        # à presença (1,0) / ausência (0,0); ``nearest_target`` (um só
        # alvo, o mais próximo de todos os tipos) continua a existir como
        # diagnóstico/compatibilidade.
        return SensorDescriptor(
            "proximity_" + "_".join(self.target_types),
            2 * len(self.target_types),
            "Por tipo de alvo: distância normalizada ao mais próximo do tipo e presença.",
            semantic_version=2,
        )

    def nearest_target_of_type(self, world: WorldPort, observer_id: EntityId, target_type: str):
        """Alvo mais próximo de UM tipo, ignorando o alcance."""
        observer = world.get_entity(observer_id)
        candidates = [
            entity for entity in world.entities
            if entity.enabled
            and entity.entity_id != observer_id
            and entity.entity_type == target_type
            and not _is_goal_entity(entity)
        ]
        if not candidates:
            return None
        return min(
            candidates,
            key=lambda entity: hypot(
                entity.transform.position.x - observer.transform.position.x,
                entity.transform.position.y - observer.transform.position.y,
            ),
        )

    def nearest_target(self, world: WorldPort, observer_id: EntityId):
        """Alvo mais próximo entre os tipos configurados, ignorando o alcance."""
        observer = world.get_entity(observer_id)
        candidates = [
            entity for entity in world.entities
            if entity.enabled
            and entity.entity_id != observer_id
            and entity.entity_type in self.target_types
            and not _is_goal_entity(entity)
        ]
        if not candidates:
            return None
        return min(
            candidates,
            key=lambda entity: hypot(
                entity.transform.position.x - observer.transform.position.x,
                entity.transform.position.y - observer.transform.position.y,
            ),
        )

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        observer = world.get_entity(observer_id)
        values: list[float] = []
        for target_type in self.target_types:
            target = self.nearest_target_of_type(world, observer_id, target_type)
            if target is None:
                values.extend((1.0, 0.0))
                continue
            delta = target.transform.position - observer.transform.position
            distance = hypot(delta.x, delta.y)
            if distance > self.max_distance:
                values.extend((1.0, 0.0))
                continue
            values.extend((distance / max(self.max_distance, 1e-9), 1.0))
        return tuple(values)


@dataclass(frozen=True, slots=True)
class RayHit:
    """Resultado geométrico de um raio: segmento percorrido e categoria atingida."""

    index: int
    origin: Vector2
    end: Vector2
    distance: float
    max_distance: float
    category: int

    @property
    def hit(self) -> bool:
        """Verdadeiro quando o raio terminou em um colisor/zona antes do alcance máximo."""
        return self.category != 0


@dataclass(frozen=True, slots=True)
class _RayTarget:
    """Geometria imutável preparada uma vez por observação do sensor."""

    kind: str
    geometry: object
    secondary: object
    category: int
    constant: float = 0.0


@dataclass(frozen=True, slots=True)
class RaySensor:
    ray_count: int = 8
    max_distance: float = 6.0
    field_of_view_degrees: float = 360.0
    # B é a missão, não uma pista de exploração; o default seguro não o expõe.
    ignored_entity_types: tuple[str, ...] = ("goal",)

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor(
            "rays",
            self.ray_count * 2,
            "Cada raio retorna distância normalizada e categoria do primeiro colisor.",
        )

    def trace(self, world: WorldPort, observer_id: EntityId) -> tuple["RayHit", ...]:
        """Geometria de cada raio; é a única fonte usada por ``read`` e pela depuração."""
        if self.ray_count < 1 or self.max_distance <= 0:
            raise ValueError("RaySensor requer ray_count e max_distance positivos.")
        observer = world.get_entity(observer_id)
        origin = observer.transform.position
        targets = self._prepare_targets(world, observer_id, origin)
        hits: list[RayHit] = []
        for index in range(self.ray_count):
            if self.ray_count == 1:
                relative_angle = 0.0
            else:
                fraction = index / (self.ray_count - 1)
                relative_angle = radians(
                    (fraction - 0.5) * self.field_of_view_degrees
                )
            angle = observer.transform.rotation_radians + relative_angle
            direction = Vector2(cos(angle), sin(angle))
            hit_distance, category = self._cast_targets(targets, origin, direction)
            hits.append(RayHit(
                index=index,
                origin=origin,
                end=origin + direction.scaled(hit_distance),
                distance=hit_distance,
                max_distance=self.max_distance,
                category=category,
            ))
        return tuple(hits)

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        outputs: list[float] = []
        for hit in self.trace(world, observer_id):
            outputs.extend((
                max(0.0, min(1.0, hit.distance / self.max_distance)),
                hit.category / _CATEGORY_SCALE,
            ))
        return tuple(outputs)

    def _prepare_targets(
        self,
        world: WorldPort,
        observer_id: EntityId,
        origin: Vector2,
    ) -> tuple[_RayTarget, ...]:
        """Resolve componentes e geometria estática uma vez para todos os raios."""
        targets: list[_RayTarget] = []
        for entity in world.entities:
            if (
                not entity.enabled
                or entity.entity_id == observer_id
                or entity.entity_type in self.ignored_entity_types
                or _is_goal_entity(entity)
            ):
                continue
            circle = entity.components.try_get(CircleCollider)
            rectangle = entity.components.try_get(RectangleCollider)
            zone = entity.components.try_get(CircularZone)
            if circle is not None:
                center = circle.world_center(entity.transform)
                radius = circle.world_radius(entity.transform)
                offset = origin - center
                targets.append(_RayTarget(
                    "circle", offset, radius,
                    _entity_category_code(entity.entity_type),
                    offset.x * offset.x + offset.y * offset.y - radius * radius,
                ))
            elif zone is not None:
                radius = zone.radius * max(
                    abs(entity.transform.scale.x),
                    abs(entity.transform.scale.y),
                )
                offset = origin - entity.transform.position
                targets.append(_RayTarget(
                    "circle", offset, radius,
                    _entity_category_code(entity.entity_type),
                    offset.x * offset.x + offset.y * offset.y - radius * radius,
                ))
            elif rectangle is not None:
                # D6: a física exclui portas ABERTAS da colisão
                # (``engine/physics.py``) — os raios aplicam a MESMA
                # condição: o retângulo de uma porta aberta não é alvo.
                # Porta fechada continua a ser vista (categoria própria,
                # D5.5). Sem o ``DoorState``, o retângulo é parede/obstáculo.
                door = entity.components.try_get(DoorState)
                if door is not None and door.is_open:
                    continue
                targets.append(_RayTarget(
                    "rectangle",
                    entity.transform,
                    rectangle.local_bounds(),
                    _entity_category_code(entity.entity_type),
                ))
        return tuple(targets)

    def _cast(
        self,
        world: WorldPort,
        observer_id: EntityId,
        origin: Vector2,
        direction: Vector2,
    ) -> tuple[float, int]:
        """Compatibilidade para chamadas isoladas; trace prepara alvos uma só vez."""
        return self._cast_targets(
            self._prepare_targets(world, observer_id, origin), origin, direction
        )

    def _cast_targets(
        self,
        targets: tuple[_RayTarget, ...],
        origin: Vector2,
        direction: Vector2,
    ) -> tuple[float, int]:
        nearest = self.max_distance
        category = 0
        for target in targets:
            if target.kind == "circle":
                distance = self._ray_circle_prepared(
                    direction, target.geometry, target.secondary, target.constant
                )
            else:
                distance = self._ray_rectangle(
                    origin, direction, target.geometry, target.secondary
                )
            if distance is not None and 0 <= distance < nearest:
                nearest = distance
                category = target.category
        return nearest, category

    def _ray_circle_prepared(
        self,
        direction: Vector2,
        offset: Vector2,
        radius: float,
        constant: float,
    ) -> float | None:
        """Interseção com offset e termo constante pré-calculados por trace."""
        b = offset.x * direction.x + offset.y * direction.y
        discriminant = b * b - constant
        if discriminant < 0:
            return None
        root = sqrt(discriminant)
        first = -b - root
        second = -b + root
        if first >= 0:
            return first
        return second if second >= 0 else None

    def _ray_circle(
        self,
        origin: Vector2,
        direction: Vector2,
        center: Vector2,
        radius: float,
    ) -> float | None:
        offset = origin - center
        b = offset.x * direction.x + offset.y * direction.y
        c = offset.x * offset.x + offset.y * offset.y - radius * radius
        discriminant = b * b - c
        if discriminant < 0:
            return None
        root = sqrt(discriminant)
        first = -b - root
        second = -b + root
        if first >= 0:
            return first
        return second if second >= 0 else None

    def _ray_rectangle(
        self,
        origin: Vector2,
        direction: Vector2,
        transform,
        bounds: tuple[float, float, float, float],
    ) -> float | None:
        local_origin = transform.world_to_local(origin)
        local_direction = direction.rotated(-transform.rotation_radians)
        local_direction = Vector2(
            local_direction.x / transform.scale.x,
            local_direction.y / transform.scale.y,
        )
        left, top, right, bottom = bounds
        t_min, t_max = 0.0, self.max_distance
        for origin_value, direction_value, minimum, maximum in (
            (local_origin.x, local_direction.x, left, right),
            (local_origin.y, local_direction.y, top, bottom),
        ):
            if abs(direction_value) < 1e-12:
                if origin_value < minimum or origin_value > maximum:
                    return None
                continue
            first = (minimum - origin_value) / direction_value
            second = (maximum - origin_value) / direction_value
            if first > second:
                first, second = second, first
            t_min = max(t_min, first)
            t_max = min(t_max, second)
            if t_min > t_max:
                return None
        return t_min if t_min <= self.max_distance else None


@dataclass(frozen=True, slots=True)
class WorldBoundarySensor:
    """Distância normalizada às quatro bordas do mundo, em eixos globais."""

    bounds: tuple[float, float, float, float]
    max_distance: float = 8.0

    def __post_init__(self) -> None:
        if len(self.bounds) != 4 or any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value)
            for value in self.bounds
        ):
            raise ValueError("bounds deve conter quatro coordenadas finitas.")
        min_x, min_y, max_x, max_y = self.bounds
        if max_x <= min_x or max_y <= min_y:
            raise ValueError("bounds deve descrever uma área positiva.")
        if (
            isinstance(self.max_distance, bool)
            or not isinstance(self.max_distance, (int, float))
            or not isfinite(self.max_distance)
            or self.max_distance <= 0
        ):
            raise ValueError("max_distance deve ser positivo e finito.")

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor(
            "world_bounds", 4,
            "Distância normalizada às bordas esquerda, superior, direita e inferior do mundo.",
        )

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        position = world.get_entity(observer_id).transform.position
        min_x, min_y, max_x, max_y = self.bounds
        scale = self.max_distance
        return tuple(
            max(0.0, min(1.0, distance / scale))
            for distance in (
                position.x - min_x,
                position.y - min_y,
                max_x - position.x,
                max_y - position.y,
            )
        )

@dataclass(frozen=True, slots=True)
class BodyDimensionsSensor:
    maximum_dimension: float = 4.0

    def __post_init__(self) -> None:
        if not isfinite(self.maximum_dimension) or self.maximum_dimension <= 0:
            raise ValueError("maximum_dimension deve ser positivo e finito.")

    @property
    def descriptor(self) -> SensorDescriptor:
        return SensorDescriptor("body_dimensions", 2, "Largura e altura normalizadas do corpo.")

    def read(self, world: WorldPort, observer_id: EntityId) -> tuple[float, ...]:
        entity = world.get_entity(observer_id)
        visual = entity.components.try_get(RectangleVisual)
        collider = entity.components.try_get(RectangleCollider)
        width = visual.width if visual is not None else (collider.width if collider else 0.0)
        height = visual.height if visual is not None else (collider.height if collider else 0.0)
        scale = max(self.maximum_dimension, 1e-9)
        return (min(1.0, width / scale), min(1.0, height / scale))


def default_rectangle_sensors(width: float = 0.9, height: float = 0.55) -> tuple[Sensor, ...]:
    return (
        SelfStateSensor(),
        RaySensor(ray_count=8, max_distance=6.0, field_of_view_degrees=270.0),
        ContactSensor(),
        ProximitySensor(("enemy", "key", "door", "trap"), max_distance=8.0),
        BodyDimensionsSensor(),
    )


def build_sensors_from_config(
    config: list[dict] | None,
    *,
    world_bounds: tuple[float, float, float, float] | None = None,
    allow_goal_guidance: bool = False,
) -> tuple[Sensor, ...]:
    """Constrói sensores configuráveis a partir de metadata versionada da fase."""
    if type(allow_goal_guidance) is not bool:
        raise ValueError("allow_goal_guidance deve ser booleano explícito.")
    if allow_goal_guidance:
        raise ValueError("allow_goal_guidance=true é proibido: B não pode orientar a entrada neural.")
    if config is None:
        return default_agent_sensors()
    if not isinstance(config, list) or not config:
        raise ValueError("agent_sensors deve ser uma lista não vazia.")
    sensors: list[Sensor] = []
    for item in config:
        if not isinstance(item, dict):
            raise TypeError("Cada sensor deve ser configurado por um objeto.")
        sensor_type = item.get("type")
        if sensor_type == "self_state":
            max_speed = item.get("max_speed")
            if max_speed is not None and (
                isinstance(max_speed, bool) or not isinstance(max_speed, (int, float))
                or not isfinite(max_speed) or max_speed <= 0
            ):
                raise ValueError("max_speed do sensor self_state deve ser positivo e finito.")
            sensors.append(SelfStateSensor(max_speed=max_speed))
        elif sensor_type == "rays":
            ray_count = item.get("ray_count", 8)
            max_distance = item.get("max_distance", 6.0)
            field_of_view = item.get("field_of_view_degrees", 360.0)
            if isinstance(ray_count, bool) or not isinstance(ray_count, int) or ray_count < 1:
                raise ValueError("ray_count deve ser inteiro positivo.")
            if (
                isinstance(max_distance, bool) or not isinstance(max_distance, (int, float))
                or not isfinite(max_distance) or max_distance <= 0
            ):
                raise ValueError("max_distance dos raios deve ser positivo e finito.")
            if (
                isinstance(field_of_view, bool) or not isinstance(field_of_view, (int, float))
                or not isfinite(field_of_view) or not 0 < field_of_view <= 360
            ):
                raise ValueError("field_of_view_degrees deve estar entre 0 e 360.")
            sensors.append(RaySensor(
                ray_count=ray_count,
                max_distance=float(max_distance),
                field_of_view_degrees=float(field_of_view),
                ignored_entity_types=("goal",),
            ))
        elif sensor_type == "world_bounds":
            if world_bounds is None:
                raise ValueError("O sensor world_bounds exige os limites da fase.")
            max_distance = item.get("max_distance", 8.0)
            sensors.append(WorldBoundarySensor(world_bounds, max_distance=max_distance))
        elif sensor_type == "contact":
            sensors.append(ContactSensor())
        elif sensor_type == "teleported":
            sensors.append(TeleportedSensor())
        elif sensor_type == "body_dimensions":
            maximum_dimension = item.get("maximum_dimension", 4.0)
            if isinstance(maximum_dimension, bool) or not isinstance(maximum_dimension, (int, float)) or not isfinite(maximum_dimension) or maximum_dimension <= 0:
                raise ValueError("maximum_dimension deve ser positivo e finito.")
            sensors.append(BodyDimensionsSensor(float(maximum_dimension)))
        elif sensor_type == "goal_vector":
            raise ValueError("goal_vector é proibido: B não pode orientar a entrada neural.")
        elif sensor_type == "proximity":
            target_types = item.get("target_types", [])
            if not isinstance(target_types, list) or not target_types or any(
                not isinstance(value, str) or not value for value in target_types
            ):
                raise ValueError("O sensor proximity exige target_types não vazio.")
            if "goal" in target_types:
                raise ValueError("proximity para goal é proibido: B não pode orientar a entrada neural.")
            max_distance = item.get("max_distance", 8.0)
            if isinstance(max_distance, bool) or not isinstance(max_distance, (int, float)) or not isfinite(max_distance) or max_distance <= 0:
                raise ValueError("max_distance do proximity deve ser positivo e finito.")
            sensors.append(ProximitySensor(
                tuple(target_types),
                max_distance=float(max_distance),
            ))
        else:
            raise ValueError(f"Tipo de sensor desconhecido: {sensor_type!r}.")
    return tuple(sensors)


def default_agent_sensor_config() -> list[dict]:
    return [
        {"type": "self_state"},
        {"type": "rays", "ray_count": 8, "max_distance": 6.0, "field_of_view_degrees": 360.0},
        {"type": "contact"},
        {"type": "teleported"},
        {"type": "proximity", "target_types": ["enemy", "key", "door", "trap", "teleporter"], "max_distance": 8.0},
    ]


def default_agent_sensors() -> tuple[Sensor, ...]:
    # Onda 2 (D5.4): 32 entradas (era 24). O ProximitySensor passa de
    # 2 saídas (só o alvo mais próximo) para 2 por tipo (5 tipos → 10):
    # chave e porta passam a ser sentidas simultaneamente. A escala de
    # categorias também muda (7 → 8, porta = 8, D5.5). O tamanho do
    # cérebro é derivado da suíte (population.py), então nada no núcleo
    # fixa 32 — mas os testes de interface que fixavam 24 foram
    # atualizados junto (ver test_fase_e_mundo_interacoes.py e
    # test_fase2_brain_perceives_shared_landmarks.py).
    return (
        SelfStateSensor(),
        RaySensor(ray_count=8, max_distance=6.0, field_of_view_degrees=360.0),
        ContactSensor(),
        TeleportedSensor(),
        ProximitySensor(("enemy", "key", "door", "trap", "teleporter"), max_distance=8.0),
    )


def _entity_category_code(entity_type: str) -> int:
    categories = {
        "wall": 1,
        "obstacle": 1,
        "moving_obstacle": 1,
        "platform": 1,
        # Onda 2 (D5.5): a porta tem categoria PRÓPRIA (8) — antes caía
        # em "parede/obstáculo" (1) e era indistinguível de uma parede.
        # A porta não é B: a categoria é da porta, não do objetivo.
        "door": 8,
        "enemy": 2,
        "goal": 3,
        "key": 4,
        "trap": 5,
        "damage_zone": 5,
        # Fase E: o teleporte tem categoria própria (7) — antes caía em
        # "outro" (6) e era indistinguível de qualquer entidade sem
        # categoria; sem ela, o agente não podia aprender que existe um
        # teleporte, nem onde ele está.
        "teleporter": 7,
    }
    return categories.get(entity_type, 6)


# Escala de normalização das categorias (Onda 2): o maior código é 8
# (porta), então a categoria é dividida por 8 — o teleporte passa de
# 7/7 = 1,0 para 7/8, "outro" de 6/7 para 6/8 e a armadilha de 5/7 para
# 5/8 (mesmo precedente da Fase E, 6 → 7). A codificação muda junto
# com a interface de observação; cérebros treinados sob a escala antiga
# não são reutilizáveis sem retratamento.
_CATEGORY_SCALE = 8.0
