"""Checkpoints atômicos de populações em fronteiras de geração."""

import hashlib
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
from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


_CHECKPOINT_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class FileGenerationCheckpointRepository:
    SCHEMA_VERSION = 2

    def __init__(
        self,
        project_root: str | Path,
        *,
        experiment_id: str | None = None,
        allow_legacy: bool = False,
    ) -> None:
        # allow_legacy=True é um escape hatch de RECUPERAÇÃO EXPLÍCITA
        # (módulo 34): com ele, load()/load_latest() aceitam checkpoints sem
        # experiment_id — incluindo populações de outro experimento. A
        # produção (CoreService) usa o padrão False; a recuperação de um
        # arquivo legado deve passar por adopt_legacy_checkpoint(), que
        # carimba a adoção. Manter o parâmetro preserva o caminho explícito
        # para ferramentas de operador que já o usam com conhecimento.
        self.directory = Path(project_root).expanduser().resolve() / "generations"
        self.experiment_id = experiment_id
        self.allow_legacy = allow_legacy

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
            "experiment_id": self.experiment_id,
            "provenance": {
                "experiment_id": self.experiment_id,
                "source": "FileGenerationCheckpointRepository",
            },
            "population_id": population.population_id,
            "generation": population.generation,
            "phase_id": first_episode.phase.phase_id,
            "phase_revision": first_episode.phase.revision,
            "simulation_config": {
                "seed": config.seed,
                "fixed_delta_seconds": config.fixed_delta_seconds,
                "max_steps_per_episode": config.max_steps_per_episode,
                "max_duration_seconds": config.max_duration_seconds,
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
                    "role_id": member.role_id,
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
        document["payload_sha256"] = self._document_digest(document)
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
            link_or_copy_no_overwrite(temporary_path, destination)
            temporary_path.unlink(missing_ok=True)
            temporary_path = None
            self._fsync_directory(self.directory)
        except FileExistsError as exc:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise PersistenceError(
                f"O checkpoint {checkpoint_id!r} já existe; checkpoints anteriores não são sobrescritos."
            ) from exc
        except (OSError, NotImplementedError) as exc:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise PersistenceError(f"Não foi possível salvar checkpoint: {exc}") from exc
        return destination

    def load(
        self,
        checkpoint_id: str,
        phase: PhaseDocument,
    ) -> tuple[Population, dict[str, Any]]:
        document = self._read_checkpoint_document(checkpoint_id, phase)
        self._validate_experiment(document.get("experiment_id"))
        return self._population_from_document(document, phase)

    def adopt_legacy_checkpoint(
        self,
        checkpoint_id: str,
        phase: PhaseDocument,
    ) -> tuple[Population, dict[str, Any]]:
        """Adota explicitamente um checkpoint legado sem experiment_id (módulo 34).

        O caminho de produção (`load()`/`load_latest()`) recusa legados
        quando ``allow_legacy`` é False — a adoção silenciosa de uma
        população de outro experimento (N1) não acontece mais por acidente.
        A recuperação de um arquivo legado exige este passo explícito do
        operador: o documento devolvido carrega o carimbo da adoção
        (``adopted_from_legacy`` + ``adopted_experiment_id`` + proveniência)
        e a população reconstruída já nasce vinculada a ``self.experiment_id``;
        o próximo ``save()`` grava o vínculo. O arquivo em disco NÃO é
        reescrito (nada histórico é destruído nem alterado) — a adoção é
        um acto de leitura auditável, não uma migração destrutiva.
        Recusa checkpoints que já têm experiment_id (esses usam ``load()``)
        e repositórios sem experiment_id (não há para onde adotar).
        """
        document = self._read_checkpoint_document(checkpoint_id, phase)
        if document.get("experiment_id") is not None:
            raise PersistenceError(
                "Checkpoint já tem experiment_id; use load() em vez de "
                "adopt_legacy_checkpoint()."
            )
        if self.experiment_id is None:
            raise PersistenceError(
                "Repositório sem experiment_id não pode adotar um checkpoint "
                "legado; construa o repositório com o experiment_id de destino."
            )
        adopted = dict(document)
        adopted["experiment_id"] = self.experiment_id
        adopted["adopted_from_legacy"] = True
        adopted["adopted_experiment_id"] = self.experiment_id
        provenance = dict(document.get("provenance") or {})
        provenance["adopted_from_legacy"] = True
        provenance["adopted_into_experiment"] = self.experiment_id
        adopted["provenance"] = provenance
        return self._population_from_document(adopted, phase)

    def _read_checkpoint_document(
        self,
        checkpoint_id: str,
        phase: PhaseDocument,
    ) -> dict[str, Any]:
        """Lê e valida o envelope de um checkpoint (sem o vínculo de experimento)."""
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
            or document.get("schema_version") not in {1, self.SCHEMA_VERSION}
            or document.get("checkpoint_id") != checkpoint_id
        ):
            raise PersistenceError("Formato ou identidade de checkpoint incompatível.")
        if document.get("schema_version") == 2:
            expected_digest = document.get("payload_sha256")
            payload = dict(document)
            payload.pop("payload_sha256", None)
            if not isinstance(expected_digest, str) or expected_digest != self._document_digest(payload):
                raise PersistenceError("Integridade do checkpoint comprometida: SHA-256 divergente.")
        if (
            document.get("phase_id") != phase.phase_id
            or document.get("phase_revision") != phase.revision
        ):
            raise PersistenceError("O checkpoint pertence a outra fase ou revisão.")
        return document

    def _population_from_document(
        self,
        document: dict[str, Any],
        phase: PhaseDocument,
    ) -> tuple[Population, dict[str, Any]]:
        """Reconstrói a população de um documento já validado (envelope+fase)."""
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
            # Checkpoints anteriores à decisão por chat não têm a chave: valem como desligada.
            chat_decision = bool(
                (metadata.get("neural_interface") or {}).get("chat_decision", False)
            )
            simulation_data = document["simulation_config"]
            simulation_config = SimulationConfig(**simulation_data)
            population = PopulationFactory().create(
                phase,
                population_size=len(members_data),
                seed=int(metadata["seed"]),
                population_id=str(document["population_id"]),
                experiment_id=document.get("experiment_id"),
                simulation_config=simulation_config,
                brain_config=first_brain.config,
                generation=int(document["generation"]),
                cooperative_message_payload_size=int(
                    (metadata.get("cooperative_interface") or {}).get("message_payload_size", 0)
                ),
                cooperative_max_messages=int(
                    (metadata.get("cooperative_interface") or {}).get("max_messages", 0)
                    or 4
                ),
                cooperative_role_vocabulary=tuple(
                    (metadata.get("cooperative_interface") or {}).get("role_vocabulary", ())
                ),
                cooperative_role_ids=(
                    tuple(item.get("role_id") for item in members_data)
                    if (metadata.get("cooperative_interface") or {}).get("role_vocabulary")
                    else ()
                ),
                spatial_chat_decision=chat_decision,
            )
            by_id = {member.member_id: member for member in population.members}
            if set(saved_member_ids) != set(by_id):
                raise ValueError("IDs dos indivíduos não correspondem à população reconstruída.")

            for saved in members_data:
                member = by_id[str(saved["member_id"])]
                brain = NeuralNetwork.from_dict(saved["brain"])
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
                member.role_id = saved.get("role_id")
            population.metadata = dict(metadata)
        except (KeyError, TypeError, ValueError) as exc:
            raise PersistenceError(f"Checkpoint inconsistente: {exc}") from exc

        return population, document

    def list_checkpoints(
        self,
        *,
        phase_id: str | None = None,
        phase_revision: int | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Lista checkpoints sem ocultar arquivos corrompidos."""
        if not self.directory.exists():
            return ()
        results = []
        for path in sorted(self.directory.glob("*.json")):
            item: dict[str, Any] = {"checkpoint_id": path.stem, "path": str(path), "valid": False}
            try:
                self._validate_id(path.stem)
                document = json.loads(path.read_text(encoding="utf-8"))
                if (
                    not isinstance(document, dict)
                    or document.get("kind") != "generation_checkpoint"
                    or document.get("checkpoint_id") != path.stem
                    or document.get("schema_version") not in {1, self.SCHEMA_VERSION}
                ):
                    raise ValueError("Envelope ou identidade incompatível.")
                if document.get("schema_version") == 2:
                    expected = document.get("payload_sha256")
                    payload = dict(document)
                    payload.pop("payload_sha256", None)
                    if not isinstance(expected, str) or expected != self._document_digest(payload):
                        raise ValueError("SHA-256 divergente.")
                self._validate_experiment(document.get("experiment_id"))
                if phase_id is not None and document.get("phase_id") != phase_id:
                    continue
                if phase_revision is not None and document.get("phase_revision") != phase_revision:
                    continue
                item.update({
                    "valid": True,
                    "generation": int(document.get("generation", -1)),
                    "phase_id": document.get("phase_id"),
                    "phase_revision": document.get("phase_revision"),
                    "schema_version": document.get("schema_version"),
                    "experiment_id": document.get("experiment_id"),
                    "provenance": document.get("provenance"),
                })
            except (OSError, ValueError, TypeError, json.JSONDecodeError, PersistenceError) as exc:
                # Módulo 34: PersistenceError é a recusa de vínculo
                # (_validate_experiment) — um arquivo legado ou de outro
                # experimento é listado como inválido, não derruba a
                # listagem inteira (antes, com allow_legacy=False, um único
                # arquivo legado quebrava list_checkpoints() e, por ele,
                # latest_checkpoint_id() e restore_interrupted_run()).
                item["error"] = str(exc)
            results.append(item)
        return tuple(sorted(
            results,
            key=lambda item: (item.get("generation", -1), item["checkpoint_id"]),
            reverse=True,
        ))

    def latest_checkpoint_id(
        self,
        *,
        phase_id: str | None = None,
        phase_revision: int | None = None,
    ) -> str:
        valid = [item for item in self.list_checkpoints(
            phase_id=phase_id, phase_revision=phase_revision
        ) if item["valid"]]
        if not valid:
            raise PersistenceError("Nenhum checkpoint íntegro corresponde aos filtros informados.")
        return str(valid[0]["checkpoint_id"])

    def load_latest(
        self,
        phase: PhaseDocument,
    ) -> tuple[Population, dict[str, Any]]:
        """Recupera o checkpoint íntegro mais recente da mesma fase/revisão."""
        checkpoint_id = self.latest_checkpoint_id(
            phase_id=phase.phase_id,
            phase_revision=phase.revision,
        )
        return self.load(checkpoint_id, phase)

    def _validate_experiment(self, document_experiment_id: Any) -> None:
        # Módulo 27 (F5): um repositório sem experiment_id NÃO pode ler
        # checkpoints de um experimento — sem escopo próprio, ele não
        # consegue verificar o namespace. Só checkpoints sem
        # experiment_id (legados) passam; quem precisa ler dados de um
        # experimento constrói o repositório COM esse experiment_id.
        if self.experiment_id is None:
            if document_experiment_id is not None:
                raise PersistenceError(
                    "Checkpoint pertence a um experimento e não pode ser "
                    "lido por um repositório sem experiment_id; construa o "
                    "repositório com o experiment_id do checkpoint."
                )
            return
        if document_experiment_id is None:
            if self.allow_legacy:
                return
            raise PersistenceError(
                "Checkpoint legado sem experiment_id; use allow_legacy=True para recuperação explícita."
            )
        if document_experiment_id != self.experiment_id:
            raise PersistenceError("Checkpoint pertence a outro experiment_id.")

    @staticmethod
    def _document_digest(document: dict[str, Any]) -> str:
        canonical = json.dumps(
            document, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        if not hasattr(os, "O_DIRECTORY"):
            return
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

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
