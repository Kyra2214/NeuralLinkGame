"""Variações determinísticas de corredores por reposicionamento de obstáculos."""

from dataclasses import dataclass, field
from math import hypot, isfinite
import random

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.curriculum.variants import PhaseVariation, PhaseVariationGenerator


@dataclass(frozen=True, slots=True)
class AlternativeRouteGenerator:
    """Abre um corredor alternativo deslocando obstáculos móveis de rota."""

    variation_generator: PhaseVariationGenerator = field(default_factory=PhaseVariationGenerator)
    default_clearance: float = 1.5

    def generate(
        self,
        phase: PhaseDocument,
        *,
        seed: int,
        variation_index: int,
        side: int = 1,
        clearance: float | None = None,
    ) -> PhaseVariation:
        if isinstance(side, bool) or not isinstance(side, int) or side not in (-1, 1):
            raise ValueError("side deve ser -1 ou 1.")
        distance = self.default_clearance if clearance is None else clearance
        if (
            isinstance(distance, bool)
            or not isinstance(distance, (int, float))
            or not isfinite(distance)
            or distance <= 0
        ):
            raise ValueError("clearance deve ser positivo.")
        variation = self.variation_generator.generate(
            phase,
            seed=seed,
            variation_index=variation_index,
            difficulty=0.0,
        )
        variant = variation.variant
        start = next((item for item in variant.entities if item.entity_type == "start"), None)
        goal = next((item for item in variant.entities if item.entity_type == "goal"), None)
        if start is None or goal is None:
            raise ValueError("A fase precisa de início e chegada para gerar corredor alternativo.")

        dx = goal.transform.position.x - start.transform.position.x
        dy = goal.transform.position.y - start.transform.position.y
        length = hypot(dx, dy)
        if length <= 1e-9:
            raise ValueError("Início e chegada precisam ocupar posições diferentes.")
        perpendicular = Vector2((-dy / length) * side, (dx / length) * side)
        obstacles = [
            item for item in variant.entities
            if item.entity_type == "obstacle"
        ]
        if not obstacles:
            raise ValueError("A fase não possui obstáculos reposicionáveis.")

        rng = random.Random(seed ^ (variation_index << 16) ^ (side & 0xFFFF))
        for obstacle in obstacles:
            jitter = rng.uniform(0.85, 1.15)
            width = float(obstacle.properties.get("width", 1.0))
            height = float(obstacle.properties.get("height", 1.0))
            x = obstacle.transform.position.x + perpendicular.x * float(distance) * jitter
            y = obstacle.transform.position.y + perpendicular.y * float(distance) * jitter
            half_width = width * obstacle.transform.scale.x / 2
            half_height = height * obstacle.transform.scale.y / 2
            x = min(max(x, half_width), max(half_width, variant.world_width - half_width))
            y = min(max(y, half_height), max(half_height, variant.world_height - half_height))
            obstacle.transform = Transform2D(
                position=Vector2(x, y),
                rotation_radians=obstacle.transform.rotation_radians,
                scale=obstacle.transform.scale,
            )

        variant.metadata["curriculum"]["route_strategy"] = "perpendicular-obstacle-shift"
        variant.metadata["curriculum"]["route_side"] = side
        variant.metadata["curriculum"]["route_clearance"] = float(distance)
        variant.validate()
        return PhaseVariation(
            source_phase_id=phase.phase_id,
            variant=variant,
            seed=seed,
            difficulty=0.0,
            variation_index=variation_index,
        )
