"""Reprodução determinística de episódios por seed e revisão de fase."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.engine.episode import EpisodeResult, EpisodeRunner
from neural_link_game.persistence.json_document import decode_document


@dataclass(frozen=True, slots=True)
class ReplayResult:
    original_episode_id: str
    replay: EpisodeResult
    action_count: int
    phase_id: str
    phase_revision: str
    seed: int
    trajectory_matches: bool | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_episode_id": self.original_episode_id,
            "replay_status": self.replay.status,
            "replay_score": self.replay.score,
            "replay_final_tick": self.replay.final_tick,
            "action_count": self.action_count,
            "phase_id": self.phase_id,
            "phase_revision": self.phase_revision,
            "seed": self.seed,
            "trajectory_matches": self.trajectory_matches,
        }


class EpisodeReplay:
    def replay(
        self,
        record_json: str,
        phase: PhaseDocument,
        *,
        original_trajectory: tuple[dict[str, float], ...] | list[dict[str, float]] | None = None,
    ) -> ReplayResult:
        document = decode_document(
            record_json,
            expected_kind="episode_record",
            # Versão 2 (módulo 16): eventos redigidos na escrita. A versão 1
            # continua aceita (arquivos legados, sem redação na origem) —
            # o replay só usa metadados e ações, que a redação não toca.
            supported_schema_versions={1, 2},
        )
        metadata = document["metadata"]
        phase_id = str(metadata["phase_id"])
        phase_revision = str(metadata["phase_version"])
        if phase.phase_id != phase_id:
            raise ValueError(
                f"Fase incompatível: registro={phase_id!r}, fornecida={phase.phase_id!r}."
            )
        if str(phase.revision) != phase_revision:
            raise ValueError(
                f"Revisão incompatível: registro={phase_revision!r}, fornecida={phase.revision!r}."
            )
        expected_fingerprint = metadata.get("phase_sha256")
        actual_fingerprint = hashlib.sha256(json.dumps(
            phase.to_dict(), ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")).hexdigest()
        if expected_fingerprint and expected_fingerprint != actual_fingerprint:
            raise ValueError("O conteúdo da fase diverge do fingerprint registrado.")
        actions = sorted(document.get("actions", []), key=lambda item: int(item["tick"]))
        if not actions:
            raise ValueError("O registro não contém ações para reprodução.")
        individual_id = str(actions[0]["individual_id"])
        seed = int(metadata["seed"])
        config = SimulationConfig(
            seed=seed,
            fixed_delta_seconds=float(metadata.get("fixed_delta_seconds", 1.0 / 60.0)),
            max_steps_per_episode=int(metadata.get("max_steps_per_episode", 10_000)),
        )
        runner = EpisodeRunner(phase, config, individual_id=individual_id)
        for expected_tick, action_record in enumerate(actions, start=1):
            tick = int(action_record["tick"])
            if tick != expected_tick:
                raise ValueError("A sequência de ações possui ticks ausentes ou duplicados.")
            if action_record.get("individual_id") != individual_id:
                raise ValueError("O registro mistura ações de mais de um indivíduo.")
            action = tuple(float(value) for value in action_record["values"])
            if len(action) != 2:
                raise ValueError("O replay atual exige ações 2D.")
            runner.step(action)
            if runner.status != "running" and expected_tick != len(actions):
                raise ValueError("O episódio reproduzido terminou antes do último comando.")
        if runner.status == "running":
            raise RuntimeError(
                "As ações registradas terminaram antes de produzir um estado terminal."
            )
        replay_result = runner.result()
        trajectory_matches = None
        if original_trajectory is not None:
            original = tuple(
                (float(item["x"]), float(item["y"]))
                for item in original_trajectory
            )
            replayed = tuple(
                (point.x, point.y) for point in replay_result.trajectory
            )
            trajectory_matches = len(original) == len(replayed) and all(
                abs(left[0] - right[0]) <= 1e-9
                and abs(left[1] - right[1]) <= 1e-9
                for left, right in zip(original, replayed)
            )
        return ReplayResult(
            original_episode_id=str(metadata.get("episode_id", "")),
            replay=replay_result,
            action_count=len(actions),
            phase_id=phase_id,
            phase_revision=phase_revision,
            seed=seed,
            trajectory_matches=trajectory_matches,
        )
