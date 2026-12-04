"""Geração determinística de variações de fases para curriculum e generalização."""

from copy import deepcopy
from dataclasses import dataclass
from math import isfinite
import random

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.phase import PhaseDocument


@dataclass(frozen=True, slots=True)
class PhaseVariation:
    source_phase_id: str
    variant: PhaseDocument
    seed: int
    difficulty: float
    variation_index: int

    def to_dict(self) -> dict[str, object]:
        return {
            "source_phase_id": self.source_phase_id,
            "variant_phase_id": self.variant.phase_id,
            "variant_revision": self.variant.revision,
            "seed": self.seed,
            "difficulty": self.difficulty,
            "variation_index": self.variation_index,
        }


@dataclass(frozen=True, slots=True)
class PhaseVariationConfig:
    goal_position_radius: float = 0.2
    geometry_scale_range: float = 0.15
    vary_goal_position: bool = True
    vary_obstacle_geometry: bool = True

    def __post_init__(self) -> None:
        for name, value in (
            ("goal_position_radius", self.goal_position_radius),
            ("geometry_scale_range", self.geometry_scale_range),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} deve ser numérico.")
            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} deve ser finito e não negativo.")
        if not isinstance(self.vary_goal_position, bool) or not isinstance(
            self.vary_obstacle_geometry, bool
        ):
            raise TypeError("As opções de variação devem ser booleanas.")


class PhaseVariationGenerator:
    """Cria mapas inéditos sem alterar a fase-fonte nem os IDs lógicos dos objetivos."""

    _GEOMETRY_TYPES = {"wall", "obstacle", "moving_obstacle", "platform", "door"}

    def __init__(self, config: PhaseVariationConfig | None = None) -> None:
        self.config = config or PhaseVariationConfig()

    def generate(
        self,
        phase: PhaseDocument,
        *,
        seed: int,
        variation_index: int,
        difficulty: float = 0.0,
    ) -> PhaseVariation:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        if (
            isinstance(variation_index, bool)
            or not isinstance(variation_index, int)
            or variation_index < 0
        ):
            raise ValueError("variation_index deve ser inteiro não negativo.")
        if isinstance(difficulty, bool) or not isinstance(difficulty, (int, float)):
            raise TypeError("difficulty deve ser numérico.")
        difficulty = float(difficulty)
        if not isfinite(difficulty) or not 0.0 <= difficulty <= 1.0:
            raise ValueError("difficulty deve estar entre 0 e 1.")

        rng = random.Random(seed)
        variant = deepcopy(phase)
        variant.phase_id = f"{phase.phase_id}-variant-{seed}-{variation_index}"
        variant.name = f"{phase.name} (variação {variation_index + 1})"
        variant.revision = 1
        existing_curriculum = variant.metadata.get("curriculum", {})
        if not isinstance(existing_curriculum, dict):
            raise ValueError("phase.metadata['curriculum'] deve ser um objeto.")
        variant.metadata = {
            **variant.metadata,
            "curriculum": {
                **existing_curriculum,
                "source_phase_id": phase.phase_id,
                "source_revision": phase.revision,
                "seed": seed,
                "variation_index": variation_index,
                "difficulty": difficulty,
            },
        }

        for entity in variant.entities:
            if entity.entity_type == "goal" and self.config.vary_goal_position:
                radius = float(entity.properties.get("radius", 0.6))
                span = self.config.goal_position_radius * difficulty
                original = entity.transform.position
                max_x = max(radius, variant.world_width - radius)
                max_y = max(radius, variant.world_height - radius)
                min_x = min(radius, max_x)
                min_y = min(radius, max_y)
                x = min(max(original.x + rng.uniform(-span, span), min_x), max_x)
                y = min(max(original.y + rng.uniform(-span, span), min_y), max_y)
                entity.transform = Transform2D(
                    position=Vector2(x, y),
                    rotation_radians=entity.transform.rotation_radians,
                    scale=entity.transform.scale,
                )
            elif (
                entity.entity_type in self._GEOMETRY_TYPES
                and self.config.vary_obstacle_geometry
                and difficulty > 0
            ):
                scale_range = self.config.geometry_scale_range * difficulty
                factor = rng.uniform(1.0 - scale_range, 1.0 + scale_range)
                for dimension in ("width", "height"):
                    if dimension in entity.properties:
                        entity.properties[dimension] = max(
                            0.05, float(entity.properties[dimension]) * factor
                        )

        variant.validate()
        return PhaseVariation(
            source_phase_id=phase.phase_id,
            variant=variant,
            seed=seed,
            difficulty=difficulty,
            variation_index=variation_index,
        )
