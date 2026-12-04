"""Separação determinística de fases para treino e avaliação sem vazamento."""

from dataclasses import dataclass
import random
from typing import Sequence

from neural_link_game.domain.phase import PhaseDocument


@dataclass(frozen=True, slots=True)
class PhaseDatasetSplit:
    training: tuple[PhaseDocument, ...]
    evaluation: tuple[PhaseDocument, ...]
    training_source_ids: tuple[str, ...]
    evaluation_source_ids: tuple[str, ...]
    seed: int
    evaluation_ratio: float

    def to_dict(self) -> dict[str, object]:
        return {
            "training_phase_ids": [phase.phase_id for phase in self.training],
            "evaluation_phase_ids": [phase.phase_id for phase in self.evaluation],
            "training_source_ids": list(self.training_source_ids),
            "evaluation_source_ids": list(self.evaluation_source_ids),
            "seed": self.seed,
            "evaluation_ratio": self.evaluation_ratio,
        }


class PhaseDatasetSplitter:
    """Agrupa variantes pela fase-fonte antes de separar treino e avaliação."""

    @staticmethod
    def source_id(phase: PhaseDocument) -> str:
        curriculum = phase.metadata.get("curriculum", {})
        source_id = curriculum.get("source_phase_id") if isinstance(curriculum, dict) else None
        return str(source_id or phase.phase_id)

    def split(
        self,
        phases: Sequence[PhaseDocument],
        *,
        seed: int,
        evaluation_ratio: float = 0.2,
    ) -> PhaseDatasetSplit:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        if (
            isinstance(evaluation_ratio, bool)
            or not isinstance(evaluation_ratio, (int, float))
            or not 0.0 < float(evaluation_ratio) < 1.0
        ):
            raise ValueError("evaluation_ratio deve estar entre 0 e 1.")
        if not phases:
            raise ValueError("É necessário fornecer ao menos uma fase.")

        grouped: dict[str, list[PhaseDocument]] = {}
        source_by_phase_id: dict[str, str] = {}
        phase_revisions: set[tuple[str, int]] = set()
        for phase in phases:
            if not isinstance(phase, PhaseDocument):
                raise TypeError("O conjunto aceita somente PhaseDocument.")
            source_id = self.source_id(phase)
            previous_source = source_by_phase_id.setdefault(phase.phase_id, source_id)
            if previous_source != source_id:
                raise ValueError(
                    f"A fase {phase.phase_id!r} aponta para fontes diferentes no mesmo conjunto."
                )
            identity = (phase.phase_id, phase.revision)
            if identity in phase_revisions:
                raise ValueError(
                    f"A fase {phase.phase_id!r} revisão {phase.revision} está duplicada."
                )
            phase_revisions.add(identity)
            grouped.setdefault(source_id, []).append(phase)
        source_ids = sorted(grouped)
        if len(source_ids) < 2:
            raise ValueError(
                "São necessárias ao menos duas fases-fonte distintas para evitar "
                "vazamento entre treino e avaliação."
            )

        shuffled = list(source_ids)
        random.Random(seed).shuffle(shuffled)
        evaluation_count = max(1, round(len(shuffled) * float(evaluation_ratio)))
        evaluation_count = min(evaluation_count, len(shuffled) - 1)
        evaluation_sources = set(shuffled[:evaluation_count])
        training_sources = set(shuffled[evaluation_count:])

        training = tuple(
            phase for source in sorted(training_sources) for phase in grouped[source]
        )
        evaluation = tuple(
            phase for source in sorted(evaluation_sources) for phase in grouped[source]
        )
        return PhaseDatasetSplit(
            training=training,
            evaluation=evaluation,
            training_source_ids=tuple(sorted(training_sources)),
            evaluation_source_ids=tuple(sorted(evaluation_sources)),
            seed=seed,
            evaluation_ratio=float(evaluation_ratio),
        )
