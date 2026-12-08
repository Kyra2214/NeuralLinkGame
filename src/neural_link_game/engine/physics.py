"""Sistema físico 2D com corpos circulares e retangulares."""

from dataclasses import dataclass
from math import hypot, isfinite

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import DoorState, TrapState
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.domain.zones import CircularZone, ZoneKind
from neural_link_game.engine.events import AccessClass, EvaluatorAuthorization
from neural_link_game.engine.world import World


# Autorização da física (módulo 20): o PhysicsSystem precisa ver TODAS as
# entidades — inclusive a zona de objetivo — para detectar a entrada na
# zona e emitir ``goal.reached``. É função do avaliador (a física define
# o mundo, não alimenta o cérebro): a decisão sai como evento
# MISSION_SECRET e estado, nunca como posição. A visão padrão de
# ``world.entities`` exclui B; a física declara a autorização completa
# em cada ponto de leitura, como o runner, os objetivos e o cenário.
_EVALUATOR_ACCESS = frozenset(AccessClass)


@dataclass(frozen=True, slots=True)
class WorldBounds:
    min_x: float
    min_y: float
    max_x: float
    max_y: float

    def __post_init__(self) -> None:
        if not all(isfinite(value) for value in (self.min_x, self.min_y, self.max_x, self.max_y)):
            raise ValueError("Os limites do mundo devem ser finitos.")
        if self.max_x <= self.min_x or self.max_y <= self.min_y:
            raise ValueError("Os limites do mundo devem ter área positiva.")


@dataclass(frozen=True, slots=True)
class Contact:
    entity_a: str
    entity_b: str | None
    normal: Vector2
    penetration: float
    cause: str


class PhysicsSystem:
    """Integra movimento e resolve contatos de círculos com círculos/retângulos."""

    def __init__(
        self,
        bounds: WorldBounds | None = None,
        authorization: EvaluatorAuthorization | None = None,
    ) -> None:
        self.bounds = bounds
        # Capability do avaliador (módulo 23): sem ela, o sistema não
        # assina MISSION_SECRET (``goal.reached``) — o runner a entrega
        # na construção; construído sem ela, só publica
        # PUBLIC/INDIVIDUAL/RESTRICTED.
        self._authorization = authorization
        self._active_zone_contacts: set[tuple[str, str]] = set()
        self.last_contacts: tuple[Contact, ...] = ()
        self.last_candidate_pairs = 0
        self.last_possible_pairs = 0

    def update(self, world: World, delta_seconds: float) -> None:
        """Avança um tick em subpassos para impedir atravessar obstáculos."""
        if not isfinite(delta_seconds) or delta_seconds < 0:
            raise ValueError("delta_seconds deve ser finito e não negativo.")
        entities = tuple(
            entity for entity in world.entities_for(_EVALUATOR_ACCESS) if entity.enabled
        )
        max_displacement = 0.0
        for entity in entities:
            body = entity.components.try_get(PhysicsBody)
            if body is None or body.is_static:
                continue
            speed = hypot(body.velocity.x, body.velocity.y)
            acceleration = hypot(body.acceleration.x, body.acceleration.y)
            max_displacement = max(max_displacement, speed * delta_seconds + acceleration * delta_seconds * delta_seconds)
        # Subpassos de no máximo 0,2 célula mantêm a detecção de colisão no caminho.
        substeps = max(1, int(max_displacement / 0.2) + (1 if max_displacement % 0.2 > 1e-12 else 0))
        sub_delta = delta_seconds / substeps
        all_contacts: list[Contact] = []
        for _ in range(substeps):
            self._update_substep(world, sub_delta)
            all_contacts.extend(self.last_contacts)
        self.last_contacts = tuple(all_contacts)

    def _update_substep(self, world: World, delta_seconds: float) -> None:
        entities = tuple(
            entity for entity in world.entities_for(_EVALUATOR_ACCESS) if entity.enabled
        )

        for entity in entities:
            body = entity.components.try_get(PhysicsBody)
            if body is None or body.is_static:
                continue
            velocity = body.velocity + body.acceleration.scaled(delta_seconds)
            body.velocity = velocity
            entity.transform = Transform2D(
                position=entity.transform.position + velocity.scaled(delta_seconds),
                rotation_radians=entity.transform.rotation_radians,
                scale=entity.transform.scale,
            )

        contacts: list[Contact] = []
        circles = [
            entity for entity in entities
            if entity.components.try_get(CircleCollider) is not None
        ]
        rectangles = [
            entity for entity in entities
            if entity.components.try_get(RectangleCollider) is not None
            and not (
                (door := entity.components.try_get(DoorState)) is not None
                and door.is_open
            )
        ]

        candidate_pairs = self._build_candidate_pairs(circles, rectangles)
        self.last_candidate_pairs = len(candidate_pairs)
        collider_count = len(circles) + len(rectangles)
        self.last_possible_pairs = collider_count * (collider_count - 1) // 2

        adjacency = self._adjacency(candidate_pairs)
        circle_pos = {entity.entity_id: position for position, entity in enumerate(circles)}
        rectangle_pos = {entity.entity_id: position for position, entity in enumerate(rectangles)}

        for index, first in enumerate(circles):
            neighbors = adjacency.get(first.entity_id, ())
            # Mesma ordem do laço O(n²) original, visitando só os candidatos do broadphase.
            for second_id in sorted(
                (other for other in neighbors if circle_pos.get(other, -1) > index),
                key=circle_pos.__getitem__,
            ):
                second = circles[circle_pos[second_id]]
                contact = self._resolve_circle_circle(first, second)
                if contact is not None:
                    contacts.append(contact)
            for rectangle_id in sorted(
                (other for other in neighbors if other in rectangle_pos and other != first.entity_id),
                key=rectangle_pos.__getitem__,
            ):
                rectangle = rectangles[rectangle_pos[rectangle_id]]
                circle_body = first.components.try_get(PhysicsBody)
                rectangle_body = rectangle.components.try_get(PhysicsBody)
                if circle_body is not None and not circle_body.is_static and rectangle_body is not None and not rectangle_body.is_static:
                    continue
                contact = self._resolve_circle_rectangle(first, rectangle)
                if contact is not None:
                    contacts.append(contact)
            contacts.extend(self._resolve_bounds(first))

        for first in rectangles:
            first_body = first.components.try_get(PhysicsBody)
            if first_body is None or first_body.is_static:
                continue
            neighbors = adjacency.get(first.entity_id, ())
            for circle_id in sorted(
                (other for other in neighbors if other in circle_pos),
                key=circle_pos.__getitem__,
            ):
                circle_entity = circles[circle_pos[circle_id]]
                contact = self._resolve_rectangle_circle(first, circle_entity)
                if contact is not None:
                    contacts.append(contact)
            for second_id in sorted(
                (other for other in neighbors if other in rectangle_pos and other != first.entity_id),
                key=rectangle_pos.__getitem__,
            ):
                second = rectangles[rectangle_pos[second_id]]
                second_body = second.components.try_get(PhysicsBody)
                if second_body is not None and not second_body.is_static and first.entity_id > second.entity_id:
                    continue
                contact = self._resolve_rectangle_rectangle(first, second)
                if contact is not None:
                    contacts.append(contact)
            contacts.extend(self._resolve_rectangle_bounds(first))

        zone_actors = circles + [
            entity for entity in rectangles
            if (body := entity.components.try_get(PhysicsBody)) is not None and not body.is_static
        ]
        self._process_zones(world, zone_actors, entities)
        self.last_contacts = tuple(contacts)
        for contact in contacts:
            # Módulo 23: o payload carrega só a identidade da colisão
            # (participantes, penetração, causa — conteúdo PUBLIC); a
            # geometria (vetor normal, lista de 2 floats) vive na
            # consequence — a classificação unificada trata qualquer lista
            # de 2 números como forma sensível (falha fechada, módulo 01),
            # então o normal no payload tornava o evento inteiro secreto e
            # o ContactSensor (lado do indivíduo, sem capability) deixava
            # de detectar a colisão. A redação é por metade (módulo 16):
            # sem capability, o sensor vê os participantes e o avaliador
            # (com capability) vê também a geometria. Nenhum leitor em
            # src lia payload["normal"] — o ScoreTracker só lê
            # entity_a/entity_b.
            world.emit_event(
                "collision.resolved",
                {
                    "entity_a": contact.entity_a,
                    "entity_b": contact.entity_b,
                    "penetration": contact.penetration,
                    "cause": contact.cause,
                },
                consequence={"normal": [contact.normal.x, contact.normal.y]},
                access_class=AccessClass.RESTRICTED,
            )

    def reset(self) -> None:
        self._active_zone_contacts.clear()
        self.last_contacts = ()
        self.last_candidate_pairs = 0
        self.last_possible_pairs = 0

    def reset_entity(self, entity, transform: Transform2D) -> None:
        entity.transform = transform
        body = entity.components.try_get(PhysicsBody)
        if body is not None:
            body.velocity = Vector2()
            body.acceleration = Vector2()
        movement = entity.components.try_get(DirectionalMovement)
        if movement is not None:
            movement.direction = Vector2()
        differential = entity.components.try_get(DifferentialDriveMovement)
        if differential is not None:
            differential.left_command = 0.0
            differential.right_command = 0.0
        self._active_zone_contacts = {
            pair for pair in self._active_zone_contacts if entity.entity_id not in pair
        }

    @staticmethod
    def _pair_key(first, second) -> tuple[str, str]:
        first_id = first.entity_id
        second_id = second.entity_id
        return (first_id, second_id) if first_id <= second_id else (second_id, first_id)

    @staticmethod
    def _adjacency(pairs: set[tuple[str, str]]) -> dict[str, set[str]]:
        adjacency: dict[str, set[str]] = {}
        for first_id, second_id in pairs:
            adjacency.setdefault(first_id, set()).add(second_id)
            adjacency.setdefault(second_id, set()).add(first_id)
        return adjacency

    def _build_candidate_pairs(self, circles, rectangles) -> set[tuple[str, str]]:
        """Sweep-and-prune por AABB; narrow phase permanece inalterada."""
        bounds = []
        for entity in (*circles, *rectangles):
            circle = entity.components.try_get(CircleCollider)
            rectangle = entity.components.try_get(RectangleCollider)
            if circle is not None:
                center = circle.world_center(entity.transform)
                radius = circle.world_radius(entity.transform)
                aabb = (center.x - radius, center.y - radius, center.x + radius, center.y + radius)
            elif rectangle is not None:
                corners = rectangle.world_corners(entity.transform)
                xs = [point.x for point in corners]
                ys = [point.y for point in corners]
                aabb = (min(xs), min(ys), max(xs), max(ys))
            else:
                continue
            bounds.append((aabb[0], aabb[1], aabb[2], aabb[3], entity))
        bounds.sort(key=lambda item: (item[0], item[4].entity_id))
        candidates: set[tuple[str, str]] = set()
        for index, first in enumerate(bounds):
            for second in bounds[index + 1:]:
                if second[0] > first[2]:
                    break
                if second[1] > first[3] or second[3] < first[1]:
                    continue
                candidates.add(self._pair_key(first[4], second[4]))
        return candidates

    def _resolve_circle_circle(self, first, second) -> Contact | None:
        collider_a = first.components.get(CircleCollider)
        collider_b = second.components.get(CircleCollider)
        center_a = collider_a.world_center(first.transform)
        center_b = collider_b.world_center(second.transform)
        delta = center_b - center_a
        distance = hypot(delta.x, delta.y)
        overlap = collider_a.world_radius(first.transform) + collider_b.world_radius(second.transform) - distance
        if overlap <= 0:
            return None
        normal = Vector2(1.0, 0.0) if distance == 0 else delta.scaled(1.0 / distance)
        self._resolve_impulse(first, second, normal, overlap)
        return Contact(first.entity_id, second.entity_id, normal, overlap, "circle_circle")

    def _circle_rectangle_geometry(self, circle_entity, rectangle_entity):
        """Retorna normal retângulo→círculo e penetração em unidades do mundo."""
        circle = circle_entity.components.get(CircleCollider)
        rectangle = rectangle_entity.components.get(RectangleCollider)
        center = circle.world_center(circle_entity.transform)
        radius = circle.world_radius(circle_entity.transform)
        local_center = rectangle_entity.transform.world_to_local(center)
        left, top, right, bottom = rectangle.local_bounds()
        inside = left <= local_center.x <= right and top <= local_center.y <= bottom
        corners = rectangle.world_corners(rectangle_entity.transform)

        nearest = None
        nearest_distance_sq = float("inf")
        nearest_edge = None
        nearest_edge_points = None
        for index, first in enumerate(corners):
            second = corners[(index + 1) % len(corners)]
            edge = second - first
            edge_length_sq = edge.x * edge.x + edge.y * edge.y
            if edge_length_sq <= 1e-18:
                continue
            relative = center - first
            projection = max(
                0.0,
                min(1.0, (relative.x * edge.x + relative.y * edge.y) / edge_length_sq),
            )
            point = first + edge.scaled(projection)
            delta = center - point
            distance_sq = delta.x * delta.x + delta.y * delta.y
            if distance_sq < nearest_distance_sq:
                nearest_distance_sq = distance_sq
                nearest = point
                nearest_edge = edge
                nearest_edge_points = (first, second)

        if nearest is None or nearest_edge is None:
            return None
        distance = nearest_distance_sq ** 0.5
        if inside:
            penetration = radius + distance
            outward = nearest - center
            if distance > 1e-12:
                normal = outward.scaled(1.0 / distance)
            else:
                # Centro exatamente sobre a aresta: calcula a normal no mundo
                # e orienta-a para fora usando o centroide do retângulo.
                first, second = nearest_edge_points
                normal = Vector2(nearest_edge.y, -nearest_edge.x)
                midpoint = first + (second - first).scaled(0.5)
                centroid = Vector2(
                    sum(point.x for point in corners) / len(corners),
                    sum(point.y for point in corners) / len(corners),
                )
                if (
                    (midpoint.x - centroid.x) * normal.x
                    + (midpoint.y - centroid.y) * normal.y
                ) < 0:
                    normal = normal.scaled(-1.0)
                length = (normal.x * normal.x + normal.y * normal.y) ** 0.5
                if length <= 1e-12:
                    return None
                normal = normal.scaled(1.0 / length)
        else:
            penetration = radius - distance
            if penetration <= 0:
                return None
            normal = (center - nearest).scaled(1.0 / distance)
        return normal, penetration

    def _resolve_circle_rectangle(self, circle_entity, rectangle_entity) -> Contact | None:
        geometry = self._circle_rectangle_geometry(circle_entity, rectangle_entity)
        if geometry is None:
            return None
        normal, penetration = geometry
        body = circle_entity.components.try_get(PhysicsBody)
        if body is not None and body.inverse_mass > 0:
            self._move_entity(circle_entity, normal.scaled(penetration))
        if body is not None:
            velocity_dot = body.velocity.x * normal.x + body.velocity.y * normal.y
            if velocity_dot < 0:
                body.velocity = body.velocity - normal.scaled((1 + body.restitution) * velocity_dot)
        return Contact(
            circle_entity.entity_id, rectangle_entity.entity_id,
            normal, penetration, "circle_rectangle",
        )

    def _resolve_rectangle_circle(self, rectangle_entity, circle_entity) -> Contact | None:
        geometry = self._circle_rectangle_geometry(circle_entity, rectangle_entity)
        if geometry is None:
            return None
        normal, penetration = geometry
        self._resolve_impulse(rectangle_entity, circle_entity, normal, penetration)
        return Contact(
            rectangle_entity.entity_id, circle_entity.entity_id,
            normal, penetration, "rectangle_circle",
        )

    def _resolve_rectangle_rectangle(self, first, second) -> Contact | None:
        collider_a = first.components.get(RectangleCollider)
        collider_b = second.components.get(RectangleCollider)
        corners_a = collider_a.world_corners(first.transform)
        corners_b = collider_b.world_corners(second.transform)
        axes = []
        for corners in (corners_a, corners_b):
            for index in range(2):
                edge = corners[(index + 1) % 4] - corners[index]
                length = hypot(edge.x, edge.y)
                if length > 1e-12:
                    axes.append(Vector2(-edge.y / length, edge.x / length))
        minimum_overlap = float("inf")
        best_axis = Vector2(1.0, 0.0)
        for axis in axes:
            projection_a = [point.x * axis.x + point.y * axis.y for point in corners_a]
            projection_b = [point.x * axis.x + point.y * axis.y for point in corners_b]
            overlap = min(max(projection_a), max(projection_b)) - max(min(projection_a), min(projection_b))
            if overlap <= 0:
                return None
            if overlap < minimum_overlap:
                minimum_overlap = overlap
                best_axis = axis
        center_a = Vector2(
            sum(point.x for point in corners_a) / 4.0,
            sum(point.y for point in corners_a) / 4.0,
        )
        center_b = Vector2(
            sum(point.x for point in corners_b) / 4.0,
            sum(point.y for point in corners_b) / 4.0,
        )
        if (center_b.x - center_a.x) * best_axis.x + (center_b.y - center_a.y) * best_axis.y < 0:
            best_axis = best_axis.scaled(-1.0)
        self._resolve_impulse(first, second, best_axis, minimum_overlap)
        return Contact(first.entity_id, second.entity_id, best_axis, minimum_overlap, "rectangle_rectangle")

    def _resolve_rectangle_bounds(self, entity) -> tuple[Contact, ...]:
        if self.bounds is None:
            return ()
        collider = entity.components.get(RectangleCollider)
        corners = collider.world_corners(entity.transform)
        min_x, max_x = min(p.x for p in corners), max(p.x for p in corners)
        min_y, max_y = min(p.y for p in corners), max(p.y for p in corners)
        violations = []
        if min_x < self.bounds.min_x:
            violations.append((Vector2(1, 0), self.bounds.min_x - min_x))
        if max_x > self.bounds.max_x:
            violations.append((Vector2(-1, 0), max_x - self.bounds.max_x))
        if min_y < self.bounds.min_y:
            violations.append((Vector2(0, 1), self.bounds.min_y - min_y))
        if max_y > self.bounds.max_y:
            violations.append((Vector2(0, -1), max_y - self.bounds.max_y))
        body = entity.components.try_get(PhysicsBody)
        contacts = []
        for normal, penetration in violations:
            if body is not None and body.inverse_mass > 0:
                self._move_entity(entity, normal.scaled(penetration))
            if body is not None:
                velocity_dot = body.velocity.x * normal.x + body.velocity.y * normal.y
                if velocity_dot < 0:
                    body.velocity = body.velocity - normal.scaled(
                        (1 + body.restitution) * velocity_dot
                    )
            contacts.append(Contact(
                entity.entity_id, None, normal, penetration, "world_bounds_rectangle"
            ))
        return tuple(contacts)

    def _resolve_bounds(self, entity) -> tuple[Contact, ...]:
        if self.bounds is None:
            return ()
        collider = entity.components.get(CircleCollider)
        center = collider.world_center(entity.transform)
        radius = collider.world_radius(entity.transform)
        violations: list[tuple[Vector2, float]] = []
        if center.x - radius < self.bounds.min_x:
            violations.append((Vector2(1, 0), self.bounds.min_x - (center.x - radius)))
        if center.x + radius > self.bounds.max_x:
            violations.append((Vector2(-1, 0), center.x + radius - self.bounds.max_x))
        if center.y - radius < self.bounds.min_y:
            violations.append((Vector2(0, 1), self.bounds.min_y - (center.y - radius)))
        if center.y + radius > self.bounds.max_y:
            violations.append((Vector2(0, -1), center.y + radius - self.bounds.max_y))

        body = entity.components.try_get(PhysicsBody)
        contacts = []
        for normal, penetration in violations:
            if body is not None and body.inverse_mass > 0:
                self._move_entity(entity, normal.scaled(penetration))
            if body is not None:
                velocity_dot = body.velocity.x * normal.x + body.velocity.y * normal.y
                if velocity_dot < 0:
                    body.velocity = body.velocity - normal.scaled(
                        (1 + body.restitution) * velocity_dot
                    )
            contacts.append(Contact(
                entity.entity_id, None, normal, penetration, "world_bounds"
            ))
        return tuple(contacts)

    def _resolve_impulse(self, first, second, normal: Vector2, penetration: float) -> None:
        body_a = first.components.try_get(PhysicsBody)
        body_b = second.components.try_get(PhysicsBody)
        inv_a = body_a.inverse_mass if body_a is not None else 0.0
        inv_b = body_b.inverse_mass if body_b is not None else 0.0
        total_inverse = inv_a + inv_b
        if total_inverse == 0:
            return

        correction = normal.scaled(penetration / total_inverse)
        self._move_entity(first, correction.scaled(-inv_a))
        self._move_entity(second, correction.scaled(inv_b))

        velocity_a = body_a.velocity if body_a is not None else Vector2()
        velocity_b = body_b.velocity if body_b is not None else Vector2()
        relative = velocity_b - velocity_a
        along_normal = relative.x * normal.x + relative.y * normal.y
        if along_normal > 0:
            return

        restitution_a = body_a.restitution if body_a is not None else 0.0
        restitution_b = body_b.restitution if body_b is not None else 0.0
        restitution = min(restitution_a, restitution_b)
        impulse_magnitude = -(1 + restitution) * along_normal / total_inverse
        impulse = normal.scaled(impulse_magnitude)

        if body_a is not None and inv_a:
            body_a.velocity = body_a.velocity - impulse.scaled(inv_a)
        if body_b is not None and inv_b:
            body_b.velocity = body_b.velocity + impulse.scaled(inv_b)

        relative = (body_b.velocity if body_b is not None else Vector2()) - (
            body_a.velocity if body_a is not None else Vector2()
        )
        tangent_projection = relative.x * normal.x + relative.y * normal.y
        tangent = relative - normal.scaled(tangent_projection)
        tangent_length = hypot(tangent.x, tangent.y)
        if tangent_length > 1e-12:
            tangent = tangent.scaled(1.0 / tangent_length)
            friction_impulse = -(
                relative.x * tangent.x + relative.y * tangent.y
            ) / total_inverse
            friction_a = body_a.friction if body_a is not None else 0.5
            friction_b = body_b.friction if body_b is not None else 0.5
            coefficient = (friction_a * friction_b) ** 0.5
            friction_impulse = max(
                -impulse_magnitude * coefficient,
                min(impulse_magnitude * coefficient, friction_impulse),
            )
            friction = tangent.scaled(friction_impulse)
            if body_a is not None and inv_a:
                body_a.velocity = body_a.velocity - friction.scaled(inv_a)
            if body_b is not None and inv_b:
                body_b.velocity = body_b.velocity + friction.scaled(inv_b)

    def _move_entity(self, entity, displacement: Vector2) -> None:
        entity.transform = Transform2D(
            position=entity.transform.position + displacement,
            rotation_radians=entity.transform.rotation_radians,
            scale=entity.transform.scale,
        )

    def _process_zones(self, world: World, circles, entities) -> None:
        zones = [
            entity for entity in entities
            if entity.components.try_get(CircularZone) is not None
        ]
        current_contacts: set[tuple[str, str]] = set()
        for individual in circles:
            circle = individual.components.try_get(CircleCollider)
            rectangle = individual.components.try_get(RectangleCollider)
            if circle is not None:
                center = circle.world_center(individual.transform)
                radius = circle.world_radius(individual.transform)
            elif rectangle is not None:
                corners = rectangle.world_corners(individual.transform)
                center = individual.transform.position
                radius = max(hypot(point.x - center.x, point.y - center.y) for point in corners)
            else:
                continue
            for zone_entity in zones:
                zone = zone_entity.components.get(CircularZone)
                zone_radius = zone.radius * max(
                    abs(zone_entity.transform.scale.x),
                    abs(zone_entity.transform.scale.y),
                )
                zone_center = zone_entity.transform.position
                delta = center - zone_center
                if hypot(delta.x, delta.y) > radius + zone_radius:
                    continue
                pair = (individual.entity_id, zone_entity.entity_id)
                current_contacts.add(pair)
                if pair in self._active_zone_contacts:
                    continue
                world.emit_event(
                    "zone.enter",
                    {
                        "entity_id": individual.entity_id,
                        "zone_id": zone_entity.entity_id,
                        "zone_kind": zone.kind.value,
                    },
                    access_class=(
                        AccessClass.MISSION_SECRET
                        if zone.kind == ZoneKind.GOAL
                        else AccessClass.RESTRICTED
                    ),
                    # Módulo 23: "zone.enter" numa zona GOAL é assinado
                    # MISSION_SECRET — exige a capability do avaliador.
                    authorization=self._authorization,
                )
                if zone.kind == ZoneKind.DANGER and zone_entity.components.try_get(TrapState) is None:
                    world.emit_event(
                        "entity.died",
                        {"entity_id": individual.entity_id, "cause": "danger_zone", "zone_id": zone_entity.entity_id},
                        access_class=AccessClass.RESTRICTED,
                    )
                elif zone.kind == ZoneKind.GOAL:
                    world.emit_event(
                        "goal.reached",
                        {"entity_id": individual.entity_id, "zone_id": zone_entity.entity_id},
                        access_class=AccessClass.MISSION_SECRET,
                        authorization=self._authorization,
                    )
        self._active_zone_contacts = current_contacts
