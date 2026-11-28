"""Geração determinística de mapas inéditos para avaliação fora do mapa-fonte."""

from dataclasses import dataclass, field
from math import hypot, isfinite
import random

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.curriculum.variants import PhaseVariationGenerator


@dataclass(frozen=True, slots=True)
class NovelPhaseGenerator:
    variation_generator: PhaseVariationGenerator = field(default_factory=PhaseVariationGenerator)
    corridor_clearance: float = 1.0
    maximum_attempts_per_obstacle: int = 100

    @staticmethod
    def _distance_to_segment(point: Vector2, start: Vector2, end: Vector2) -> float:
        dx = end.x - start.x
        dy = end.y - start.y
        length_squared = dx * dx + dy * dy
        if length_squared <= 1e-12:
            return hypot(point.x - start.x, point.y - start.y)
        projection = ((point.x - start.x) * dx + (point.y - start.y) * dy) / length_squared
        projection = min(1.0, max(0.0, projection))
        nearest_x = start.x + projection * dx
        nearest_y = start.y + projection * dy
        return hypot(point.x - nearest_x, point.y - nearest_y)

    def generate(self, phase: PhaseDocument, *, seed: int) -> PhaseDocument:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        if (
            isinstance(self.corridor_clearance, bool)
            or not isinstance(self.corridor_clearance, (int, float))
            or not isfinite(self.corridor_clearance)
            or self.corridor_clearance < 0
        ):
            raise ValueError("corridor_clearance deve ser não negativo.")
        if (
            isinstance(self.maximum_attempts_per_obstacle, bool)
            or not isinstance(self.maximum_attempts_per_obstacle, int)
            or self.maximum_attempts_per_obstacle < 1
        ):
            raise ValueError("maximum_attempts_per_obstacle deve ser inteiro positivo.")

        result = self.variation_generator.generate(
            phase,
            seed=seed,
            variation_index=0,
            difficulty=0.0,
        ).variant
        start_entity = next((item for item in result.entities if item.entity_type == "start"), None)
        goal_entity = next((item for item in result.entities if item.entity_type == "goal"), None)
        if start_entity is None or goal_entity is None:
            raise ValueError("A fase-fonte precisa conter início e chegada.")
        obstacles = [item for item in result.entities if item.entity_type == "obstacle"]
        if not obstacles:
            raise ValueError("A fase-fonte precisa conter ao menos um obstáculo.")

        start = start_entity.transform.position
        goal = goal_entity.transform.position
        rng = random.Random(seed)
        placed: list[tuple[Vector2, float]] = []
        for index, obstacle in enumerate(obstacles):
            width = float(obstacle.properties.get("width", 1.0)) * obstacle.transform.scale.x
            height = float(obstacle.properties.get("height", 1.0)) * obstacle.transform.scale.y
            clearance_radius = hypot(width, height) / 2 + float(self.corridor_clearance)
            half_width = width / 2
            half_height = height / 2
            if width > result.world_width or height > result.world_height:
                raise ValueError(f"Obstáculo {obstacle.entity_id!r} maior que o mapa.")
            position: Vector2 | None = None
            for _ in range(self.maximum_attempts_per_obstacle):
                candidate = Vector2(
                    rng.uniform(half_width, max(half_width, result.world_width - half_width)),
                    rng.uniform(half_height, max(half_height, result.world_height - half_height)),
                )
                if self._distance_to_segment(candidate, start, goal) <= clearance_radius:
                    continue
                if hypot(candidate.x - start.x, candidate.y - start.y) <= clearance_radius:
                    continue
                if hypot(candidate.x - goal.x, candidate.y - goal.y) <= clearance_radius:
                    continue
                if any(
                    hypot(candidate.x - other.x, candidate.y - other.y)
                    <= clearance_radius + other_radius
                    for other, other_radius in placed
                ):
                    continue
                position = candidate
                break
            if position is None:
                raise ValueError(
                    f"Não foi possível posicionar com segurança o obstáculo {obstacle.entity_id!r}; "
                    "aumente o mapa ou reduza obstáculos/clearance."
                )
            obstacle.transform = Transform2D(
                position=position,
                rotation_radians=obstacle.transform.rotation_radians,
                scale=obstacle.transform.scale,
            )
            placed.append((position, clearance_radius))

        result.phase_id = f"{phase.phase_id}-novel-{seed}"
        result.name = f"{phase.name} (mapa inédito {seed})"
        result.revision = 1
        result.metadata["curriculum"].update({
            "novel_evaluation_map": True,
            "generator": "randomized-obstacle-layout-v1",
        })
        result.validate()
        return result
