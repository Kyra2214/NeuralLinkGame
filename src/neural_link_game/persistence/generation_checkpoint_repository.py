"""Checkpoints atômicos de populações em fronteiras de geração."""

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.brain import NeuralNetwork
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.evolution.population import Population, PopulationFactory


_CHECKPOINT_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class FileGenerationCheckpointRepository:
    SCHEMA_VERSION = 1

    def __init__(self, project_root: str | Path) -> None:
        self.directory = Path(project_root).expanduser().resolve() / "generations"

    def exists(self, checkpoint_id: str) -> bool:
        self._validate_id(checkpoint_id)
        return (self.directory / f"{checkpoint_id}.json").is_file()

    def save(
        self,
        checkpoint_id: str,
        population: Population,
        *,
        evaluation: Any | None = None,
        selection: Any | None = None,
        diversity: Any | None = None,
        genealogy: Any | None = None,
        stagnation: Any | None = None,
        history: Any | None = None,
    ) -> Path:
        self._validate_id(checkpoint_id)
        if not population.members:
            raise ValueError("Não é possível salvar uma população vazia.")
        if any(
            member.episode.world.tick != 0 or member.episode.experience.steps
            for member in population.members
        ):
            raise ValueError("Checkpoint de geração deve ser salvo no início de cada geração.")
        first_episode = population.members[0].episode
        config = first_episode.config
        document = {
            "kind": "generation_checkpoint",
            "schema_version": self.SCHEMA_VERSION,
            "checkpoint_id": checkpoint_id,
            "population_id": population.population_id,
            "generation": population.generation,
            "phase_id": first_episode.phase.phase_id,
            "phase_revision": first_episode.phase.revision,
            "simulation_config": {
                "seed": config.seed,
                "fixed_delta_seconds": config.fixed_delta_seconds,
                "max_steps_per_episode": config.max_steps_per_episode,
            },
            "metadata": population.metadata,
            "members": [
                {
                    "member_id": member.member_id,
                    "brain_id": member.brain_id,
                    "generation": member.generation,
                    "parent_ids": list(member.parent_ids),
                    "history": member.history,
                    "eliminated": member.eliminated,
                    "brain": member.brain.to_dict(),
                }
                for member in population.members
            ],
            "evaluation": _as_dict(evaluation),
            "selection": _as_dict(selection),
            "diversity": _as_dict(diversity),
            "genealogy": _as_dict(genealogy),
            "stagnation": _as_dict(stagnation),
            "history": _as_dict(history),
        }
        self.directory.mkdir(parents=True, exist_ok=True)
        destination = self.directory / f"{checkpoint_id}.json"
        if destination.exists():
            raise PersistenceError(
                f"O checkpoint {checkpoint_id!r} já existe; checkpoints anteriores não são sobrescritos."
            )
        content = json.dumps(
            document,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=self.directory,
                prefix=f".{checkpoint_id}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary.write(content)
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, destination)
        except OSError as exc:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise PersistenceError(f"Não foi possível salvar checkpoint: {exc}") from exc
        return destination

    def load(
        self,
        checkpoint_id: str,
        phase: PhaseDocument,
    ) -> tuple[Population, dict[str, Any]]:
        self._validate_id(checkpoint_id)
        source = self.directory / f"{checkpoint_id}.json"
        try:
            document = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PersistenceError(
                f"Não foi possível carregar checkpoint {checkpoint_id!r}: {exc}"
            ) from exc

        if (
            not isinstance(document, dict)
            or document.get("kind") != "generation_checkpoint"
            or document.get("schema_version") != self.SCHEMA_VERSION
            or document.get("checkpoint_id") != checkpoint_id
        ):
            raise PersistenceError("Formato ou identidade de checkpoint incompatível.")
        if (
            document.get("phase_id") != phase.phase_id
            or document.get("phase_revision") != phase.revision
        ):
            raise PersistenceError("O checkpoint pertence a outra fase ou revisão.")

        try:
            members_data = document["members"]
            if not isinstance(members_data, list) or not members_data:
                raise ValueError("Checkpoint sem indivíduos.")
            saved_member_ids = [str(item["member_id"]) for item in members_data]
            saved_brain_ids = [str(item["brain_id"]) for item in members_data]
            if len(saved_member_ids) != len(set(saved_member_ids)):
                raise ValueError("Checkpoint contém member_id duplicado.")
            if len(saved_brain_ids) != len(set(saved_brain_ids)):
                raise ValueError("Checkpoint contém brain_id duplicado.")

            metadata = document["metadata"]
            if not isinstance(metadata, dict) or "seed" not in metadata:
                raise ValueError("Metadados do checkpoint não contêm seed.")
            first_brain = NeuralNetwork.from_dict(members_data[0]["brain"])
            simulation_data = document["simulation_config"]
            simulation_config = SimulationConfig(**simulation_data)
            population = PopulationFactory().create(
                phase,
                population_size=len(members_data),
                seed=int(metadata["seed"]),
                population_id=str(document["population_id"]),
                simulation_config=simulation_config,
                brain_config=first_brain.config,
                generation=int(document["generation"]),
            )
            by_id = {member.member_id: member for member in population.members}
            if set(saved_member_ids) != set(by_id):
                raise ValueError("IDs dos indivíduos não correspondem à população reconstruída.")

            for saved in members_data:
                member = by_id[str(saved["member_id"])]
                brain = NeuralNetwork.from_dict(saved["brain"])
                if brain.config != first_brain.config:
                    raise ValueError("Checkpoint contém topologias neurais incompatíveis.")
                member.brain_id = str(saved["brain_id"])
                member.generation = int(saved["generation"])
                member.episode.attach_brain(
                    brain,
                    brain_id=member.brain_id,
                    generation=member.generation,
                )
                member.parent_ids = tuple(str(value) for value in saved.get("parent_ids", ()))
                member.history = list(saved.get("history", ()))
                member.eliminated = bool(saved.get("eliminated", False))
            population.metadata = dict(metadata)
        except (KeyError, TypeError, ValueError) as exc:
            raise PersistenceError(f"Checkpoint inconsistente: {exc}") from exc

        return population, document

    @staticmethod
    def _validate_id(checkpoint_id: str) -> None:
        if not isinstance(checkpoint_id, str) or not _CHECKPOINT_ID.fullmatch(checkpoint_id):
            raise PersistenceError("checkpoint_id contém caracteres não permitidos.")


def _as_dict(value: Any | None) -> Any:
    if value is None:
        return None
    converter = getattr(value, "to_dict", None)
    if callable(converter):
        return converter()
    if isinstance(value, dict):
        return value
    raise TypeError("Checkpoint metadata precisa ser dict ou oferecer to_dict().")
