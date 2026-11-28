"""Máscaras determinísticas de observação para experimentos de percepção parcial."""
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import random
from typing import Any


@dataclass(frozen=True, slots=True)
class ObservationMask:
    input_size: int
    visible_indices: tuple[int, ...] | None = None
    dropout_probability: float = 0.0
    seed: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.input_size, bool) or not isinstance(self.input_size, int) or self.input_size < 1:
            raise ValueError("input_size deve ser inteiro positivo.")
        if self.visible_indices is not None:
            if len(self.visible_indices) != len(set(self.visible_indices)):
                raise ValueError("visible_indices contém índices duplicados.")
            if any(
                isinstance(index, bool) or not isinstance(index, int)
                or index < 0 or index >= self.input_size
                for index in self.visible_indices
            ):
                raise ValueError("visible_indices contém índice fora da observação.")
        if (
            isinstance(self.dropout_probability, bool)
            or not isinstance(self.dropout_probability, (int, float))
            or not isfinite(self.dropout_probability)
            or not 0 <= self.dropout_probability <= 1
        ):
            raise ValueError("dropout_probability deve estar entre 0 e 1.")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ValueError("seed deve ser inteiro.")

    def apply(
        self, values: tuple[float, ...], *, tick: int, member_id: str
    ) -> tuple[float, ...]:
        if len(values) != self.input_size:
            raise ValueError("Dimensão da observação incompatível com a máscara.")
        if tick < 0 or not member_id.strip():
            raise ValueError("tick/member_id inválidos.")
        seed_material = f"{self.seed}:{tick}:{member_id}".encode("utf-8")
        local_seed = int.from_bytes(sha256(seed_material).digest()[:8], "big")
        rng = random.Random(local_seed)
        visible = (
            set(range(self.input_size))
            if self.visible_indices is None else set(self.visible_indices)
        )
        masked = []
        for index, value in enumerate(values):
            numeric = float(value)
            if not isfinite(numeric):
                raise ValueError("Observação contém valor não finito.")
            if index not in visible or rng.random() < self.dropout_probability:
                masked.append(0.0)
            else:
                masked.append(numeric)
        return tuple(masked)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_size": self.input_size,
            "visible_indices": (
                list(self.visible_indices) if self.visible_indices is not None else None
            ),
            "dropout_probability": self.dropout_probability,
            "seed": self.seed,
        }
