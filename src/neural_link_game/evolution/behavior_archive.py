"""Arquivo de diversidade comportamental inspirado em MAP-Elites.

Preserva um representante neural por padrão de deslocamento observado.
O descritor não armazena um mapa espacial nem é uma entrada sensorial.
"""
from __future__ import annotations

import json
import random
from math import atan2, hypot, pi
from pathlib import Path
from typing import Any

from neural_link_game.domain.brain import NeuralNetwork


class BehaviorArchive:
    def __init__(
        self,
        path: str | Path,
        *,
        direction_sectors: int = 8,
        distance_bands: int = 4,
    ) -> None:
        if direction_sectors < 2 or distance_bands < 1:
            raise ValueError("Descritores comportamentais inválidos.")
        self.path = Path(path)
        self.direction_sectors = int(direction_sectors)
        self.distance_bands = int(distance_bands)
        self.entries: dict[str, dict[str, Any]] = {}
        self._load()

    def __len__(self) -> int:
        return len(self.entries)

    def record(
        self,
        *,
        brain: NeuralNetwork,
        individual_id: str,
        position_x: float,
        position_y: float,
        score: int,
        discoveries: int,
        generation: int,
        curiosity_score: float = 0.0,
    ) -> bool:
        dx = float(position_x)
        dy = float(position_y) - 200.0
        angle = atan2(dy, dx)
        direction = int(((angle + pi) / (2.0 * pi)) * self.direction_sectors) % self.direction_sectors
        distance_band = min(self.distance_bands - 1, int(hypot(dx, dy) / 100.0))
        key = f"{direction}:{distance_band}"
        curiosity_value = max(0.0, float(curiosity_score))
        quality = int(discoveries) * 10 + int(score) + min(0.99, curiosity_value / 100.0)
        previous = self.entries.get(key)
        if previous is not None and quality <= float(previous["quality"]):
            return False
        self.entries[key] = {
            "behavior_descriptor": {"direction_sector": direction, "distance_band": distance_band},
            "individual_id": individual_id,
            "quality": quality,
            "score": int(score),
            "discoveries": int(discoveries),
            "curiosity_score": curiosity_value,
            "generation": int(generation),
            "brain": brain.to_dict(),
        }
        self._save()
        return True

    def sample_parent(self, *, seed: int) -> tuple[NeuralNetwork, dict[str, Any]] | None:
        if not self.entries:
            return None
        rng = random.Random(seed)
        candidates = list(self.entries.values())
        selected = rng.choice(candidates)
        return NeuralNetwork.from_dict(selected["brain"]), {
            "individual_id": selected["individual_id"],
            "generation": selected["generation"],
            "quality": selected["quality"],
            "score": selected["score"],
            "curiosity_score": selected.get("curiosity_score", 0.0),
            "behavior_descriptor": selected["behavior_descriptor"],
        }

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if data.get("schema_version") != 1 or not isinstance(data.get("entries"), dict):
            return
        self.entries = data["entries"]

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(
                {"schema_version": 1, "direction_sectors": self.direction_sectors, "distance_bands": self.distance_bands, "entries": self.entries},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        temporary.replace(self.path)
