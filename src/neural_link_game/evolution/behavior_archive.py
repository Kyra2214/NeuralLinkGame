"""Arquivo de diversidade comportamental inspirado em MAP-Elites.

Preserva um representante neural por região de comportamento observada.
O arquivo é memória de evolução, não um mapa visual nem uma entrada sensorial.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from neural_link_game.domain.brain import NeuralNetwork


class BehaviorArchive:
    def __init__(
        self,
        path: str | Path,
        *,
        world_width: float = 400.0,
        world_height: float = 400.0,
        bins: int = 8,
    ) -> None:
        if world_width <= 0 or world_height <= 0 or bins < 1:
            raise ValueError("Dimensões do arquivo comportamental inválidas.")
        self.path = Path(path)
        self.world_width = float(world_width)
        self.world_height = float(world_height)
        self.bins = int(bins)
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
    ) -> bool:
        x_bin = min(self.bins - 1, max(0, int(position_x / self.world_width * self.bins)))
        y_bin = min(self.bins - 1, max(0, int(position_y / self.world_height * self.bins)))
        key = f"{x_bin}:{y_bin}"
        quality = int(discoveries) * 10 + int(score)
        previous = self.entries.get(key)
        if previous is not None and quality <= int(previous["quality"]):
            return False
        self.entries[key] = {
            "behavior_cell": [x_bin, y_bin],
            "individual_id": individual_id,
            "quality": quality,
            "score": int(score),
            "discoveries": int(discoveries),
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
            "behavior_cell": selected["behavior_cell"],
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
                {"schema_version": 1, "bins": self.bins, "entries": self.entries},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        temporary.replace(self.path)
