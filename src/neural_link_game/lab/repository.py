"""Persistência de experimentos, métricas, trajetórias e artefatos brutos."""

from datetime import datetime, timezone
import csv
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.recording import redacted_episode_document
from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


class ExperimentRepository:
    SCHEMA_VERSION = 1

    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve() / "experiments"
        self.root.mkdir(parents=True, exist_ok=True)
        # Serviço do operador (módulo 33): o repositório do laboratório é
        # quem grava o snapshot bruto do conhecimento coletivo; ele detém
        # a capability do avaliador e a apresenta em export_json().
        # Cérebros/sensores nunca recebem esta capability.
        self._authorization = issue_evaluator_authorization()

    def create_experiment(
        self,
        experiment_id: str,
        *,
        name: str,
        metadata: dict[str, Any],
    ) -> Path:
        self._validate_id(experiment_id)
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name do experimento não pode ser vazio.")
        if not isinstance(metadata, dict):
            raise TypeError("metadata deve ser um objeto.")
        directory = self.root / experiment_id
        if directory.exists():
            raise FileExistsError(f"Experimento {experiment_id!r} já existe.")
        manifest = {
            "schema_version": self.SCHEMA_VERSION,
            "experiment_id": experiment_id,
            "name": name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "running",
            "metadata": metadata,
            "generations": [],
        }
        directory.mkdir(parents=True)
        try:
            self._write_json(directory / "manifest.json", manifest)
            (directory / "generations").mkdir()
            (directory / "episodes").mkdir()
            (directory / "brains").mkdir()
        except Exception:
            import shutil
            shutil.rmtree(directory, ignore_errors=True)
            raise
        return directory

    def record_generation(
        self,
        experiment_id: str,
        *,
        population,
        evaluation,
        report,
        selection,
        diversity,
        next_population,
        collective_memory=None,
    ) -> Path:
        manifest = self._read_manifest(experiment_id)
        generation = population.generation
        path = self.root / experiment_id / "generations" / f"{generation:06d}.json"
        sidecar_writes: list[tuple[str, Path, Any]] = []

        members = {member.member_id: member for member in population.members}
        individuals: list[dict[str, Any]] = []
        for member in population.members:
            result = member.episode.result()
            record = json.loads(result.record_json)
            payload = record.get("payload", record)
            episode_path = self.root / experiment_id / "episodes" / f"{member.episode.episode_id}.json"
            sidecar_writes.append(("text", episode_path, result.record_json))
            brain_document = member.brain.to_dict()
            brain_path = (
                self.root / experiment_id / "brains"
                / f"{member.brain_id}-g{member.generation:06d}.json"
            )
            sidecar_writes.append(("json", brain_path, brain_document))
            events = list(result.events)
            new_discoveries = [
                item for item in events if item.get("name") == "discovery.new"
            ]
            known_discoveries = [
                item for item in events if item.get("name") == "discovery.known"
            ]
            metrics = dict(result.metrics)
            individuals.append({
                "member_id": member.member_id,
                "brain_id": member.brain_id,
                "generation": member.generation,
                "parent_ids": list(member.parent_ids),
                "status": result.status,
                "reason": result.reason,
                "score": result.score,
                "metrics": metrics,
                "actions": len(payload.get("actions", [])),
                "observations": len(payload.get("observations", [])),
                "episode_seed": payload.get("metadata", {}).get("seed"),
                "experiment_seed": payload.get("metadata", {}).get("experiment_seed"),
                "code_version": payload.get("metadata", {}).get("code_version"),
                "knowledge_version": payload.get("metadata", {}).get("knowledge_version"),
                "network_trace_count": len(payload.get("network_traces", [])),
                # Diagnóstico da vida (origem das células, penalidades) e comunicação coletiva:
                # alimentam os indicadores de aprendizado; ausentes em gerações antigas.
                "diagnostics": payload.get("metadata", {}).get("individual_diagnostics"),
                "collective_communication": dict(member.episode.collective_communication_stats),
                "collective_publication": member.episode.collective_publication_report(),
                "collective_query": {
                    "interval_ticks": member.episode.collective_query_interval_ticks,
                    **member.episode.collective_query_stats,
                },
                "new_discoveries": len(new_discoveries),
                "known_discoveries": len(known_discoveries),
                "discoveries": new_discoveries + known_discoveries,
                "trajectory": [
                    {"x": point.x, "y": point.y} for point in result.trajectory
                ],
                "episode_record": str(episode_path.relative_to(self.root / experiment_id)),
                "brain_snapshot": str(brain_path.relative_to(self.root / experiment_id)),
                "network_config": {
                    "input_size": member.brain.config.input_size,
                    "hidden_layers": list(member.brain.config.hidden_layers),
                    "output_size": member.brain.config.output_size,
                    "hidden_activation": member.brain.config.hidden_activation,
                    "output_activation": member.brain.config.output_activation,
                },
                "parameter_count": member.brain.parameter_count,
                "genome_sha256": hashlib.sha256(
                    json.dumps(member.brain.flatten_parameters(), separators=(",", ":")).encode()
                ).hexdigest(),
            })

        offspring_deltas = []
        for child in next_population.members:
            child_genome = tuple(child.brain.flatten_parameters())
            for parent_id in child.parent_ids:
                parent = members.get(parent_id)
                if parent is None:
                    continue
                parent_genome = tuple(parent.brain.flatten_parameters())
                if len(parent_genome) != len(child_genome):
                    continue
                differences = [
                    abs(left - right)
                    for left, right in zip(parent_genome, child_genome)
                ]
                offspring_deltas.append({
                    "child_member_id": child.member_id,
                    "parent_member_id": parent_id,
                    "changed_parameters": sum(value > 0 for value in differences),
                    "mean_absolute_delta": sum(differences) / len(differences) if differences else 0.0,
                    "maximum_absolute_delta": max(differences, default=0.0),
                })

        knowledge_snapshot_path = None
        if collective_memory is not None:
            knowledge_snapshot = collective_memory.export_json(
                authorization=self._authorization
            )
            knowledge_path = (
                self.root / experiment_id / "knowledge"
                / f"generation-{generation:06d}.json"
            )
            sidecar_writes.append(("text", knowledge_path, knowledge_snapshot))
            knowledge_snapshot_path = str(
                knowledge_path.relative_to(self.root / experiment_id)
            )

        document = {
            "schema_version": self.SCHEMA_VERSION,
            "experiment_id": experiment_id,
            "generation": generation,
            "population_id": population.population_id,
            "population_size": population.size,
            "phase_ids": sorted({member.episode.phase.phase_id for member in population.members}),
            "phase_revisions": sorted({member.episode.phase.revision for member in population.members}),
            "seed": population.members[0].episode.config.seed if population.members else None,
            "code_version": (
                individuals[0]["code_version"] if individuals else None
            ),
            "knowledge_versions": sorted({
                item["knowledge_version"] for item in individuals
                if item["knowledge_version"] is not None
            }),
            "knowledge_snapshot": knowledge_snapshot_path,
            "report": report.to_dict(),
            "evaluation": evaluation.to_dict(),
            "selection": selection.to_dict(),
            "diversity": diversity.to_dict(),
            "individuals": individuals,
            "offspring_weight_deltas": offspring_deltas,
            "aggregate": {
                "completion_rate": report.completion_rate,
                "survival_rate": report.survival_rate,
                "best_score": report.best_score,
                "mean_score": report.mean_score,
                "mean_steps": self._mean(item["metrics"].get("steps", 0) for item in individuals),
                "mean_elapsed_seconds": self._mean(item["metrics"].get("elapsed_seconds", 0.0) for item in individuals),
                "collisions": sum(item["metrics"].get("collisions", 0) for item in individuals),
                "deaths": sum(item["metrics"].get("deaths", 0) for item in individuals),
                "new_discoveries": sum(item["new_discoveries"] for item in individuals),
                "known_discoveries": sum(item["known_discoveries"] for item in individuals),
            },
        }
        # Sidecars e o registro final são imutáveis: uma repetição idêntica é
        # aceita para recuperar uma geração cujo registro foi publicado antes
        # do checkpoint; conteúdo divergente nunca sobrescreve o histórico.
        for write_kind, sidecar_path, content in sidecar_writes:
            if write_kind == "text":
                self._write_text_no_overwrite(sidecar_path, content)
            else:
                self._write_json_no_overwrite(sidecar_path, content)
        try:
            self._write_json_no_overwrite(path, document)
        except FileExistsError as exc:
            raise FileExistsError(
                f"Geração {generation} já foi registrada no experimento {experiment_id!r} com conteúdo diferente."
            ) from exc
        # O manifesto é um índice lido-modificado-gravado. Os sidecars e o
        # registro da geração são imutáveis e podem ser publicados fora do
        # lock; a atualização do índice precisa serializar escritores
        # concorrentes e reler o estado mais recente dentro da seção crítica.
        with self._manifest_lock(experiment_id):
            manifest = self._read_manifest(experiment_id)
            manifest["generations"].append(generation)
            manifest["generations"] = sorted(set(manifest["generations"]))
            manifest["latest_generation"] = generation
            self._write_json(self.root / experiment_id / "manifest.json", manifest)
        return path

    def list_experiments(self) -> tuple[dict[str, Any], ...]:
        results = []
        for path in sorted(self.root.glob("*/manifest.json")):
            try:
                manifest = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            results.append({
                "experiment_id": manifest["experiment_id"],
                "name": manifest["name"],
                "status": manifest.get("status", "unknown"),
                "latest_generation": manifest.get("latest_generation", 0),
                "created_at": manifest.get("created_at"),
                "metadata": manifest.get("metadata", {}),
            })
        return tuple(results)

    def delete_experiment(self, experiment_id: str) -> None:
        """Remove somente o diretório documental do experimento informado."""
        self._validate_id(experiment_id)
        directory = self.root / experiment_id
        manifest_path = directory / "manifest.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(f"Experimento {experiment_id!r} não encontrado.")
        # Validar o manifesto antes de remover evita apagar diretórios arbitrários ou corrompidos.
        manifest = self._read_manifest(experiment_id)
        if manifest.get("experiment_id") != experiment_id:
            raise ValueError("O identificador do manifesto não corresponde ao diretório.")
        shutil.rmtree(directory)

    def read_manifest(self, experiment_id: str) -> dict[str, Any]:
        return self._read_manifest(experiment_id)

    def update_metadata(self, experiment_id: str, values: dict[str, Any]) -> dict[str, Any]:
        """Mescla metadados de configuração sob o lock do manifesto."""
        if not isinstance(values, dict):
            raise TypeError("values deve ser um objeto.")
        with self._manifest_lock(experiment_id):
            manifest = self._read_manifest(experiment_id)
            metadata = manifest.setdefault("metadata", {})
            if not isinstance(metadata, dict):
                raise ValueError("metadata do manifesto não é um objeto.")
            metadata.update(values)
            self._write_json(self.root / experiment_id / "manifest.json", manifest)
            return dict(metadata)

    def read_generation(self, experiment_id: str, generation: int) -> dict[str, Any]:
        self._validate_id(experiment_id)
        path = self.root / experiment_id / "generations" / f"{generation:06d}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def read_episode(self, experiment_id: str, episode_id: str) -> dict[str, Any]:
        self._validate_id(experiment_id)
        self._validate_id(episode_id)
        path = self.root / experiment_id / "episodes" / f"{episode_id}.json"
        # Leitura com a política do módulo 16: envelopes episode_record
        # voltam pela visão redigida — arquivos da versão 2 já nascem
        # redigidos (releitura idempotente) e arquivos legados (versão 1)
        # têm os eventos redigidos aqui e o payload marcado como legado.
        # Documentos sem envelope voltam como estão. O arquivo em disco
        # nunca é alterado por esta leitura.
        return redacted_episode_document(json.loads(path.read_text(encoding="utf-8")))

    def history(self, experiment_id: str) -> dict[str, list[Any]]:
        manifest = self._read_manifest(experiment_id)
        rows = [
            self.read_generation(experiment_id, generation)
            for generation in manifest.get("generations", [])
        ]
        return {
            "generations": [item["generation"] for item in rows],
            "best_score": [item["aggregate"]["best_score"] for item in rows],
            "mean_score": [item["aggregate"]["mean_score"] for item in rows],
            "completion_rate": [item["aggregate"]["completion_rate"] for item in rows],
            "survival_rate": [item["aggregate"]["survival_rate"] for item in rows],
            "diversity": [item["diversity"]["mean_distance"] for item in rows],
            "new_discoveries": [item["aggregate"]["new_discoveries"] for item in rows],
            "known_discoveries": [item["aggregate"]["known_discoveries"] for item in rows],
        }

    def compare(self, experiment_ids: tuple[str, ...] | list[str]) -> dict[str, Any]:
        comparisons = []
        for experiment_id in experiment_ids:
            manifest = self._read_manifest(experiment_id)
            history = self.history(experiment_id)
            latest = (
                self.read_generation(experiment_id, manifest["generations"][-1])
                if manifest.get("generations") else None
            )
            comparisons.append({
                "experiment_id": experiment_id,
                "name": manifest["name"],
                "metadata": manifest.get("metadata", {}),
                "latest_generation": latest["generation"] if latest else None,
                "best_score": latest["aggregate"]["best_score"] if latest else None,
                "completion_rate": latest["aggregate"]["completion_rate"] if latest else None,
                "history": history,
            })
        return {"experiments": comparisons}

    def finish_experiment(self, experiment_id: str, *, status: str = "completed") -> None:
        if status not in {"completed", "failed", "cancelled"}:
            raise ValueError("status deve ser completed, failed ou cancelled.")
        with self._manifest_lock(experiment_id):
            manifest = self._read_manifest(experiment_id)
            manifest["status"] = status
            manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
            self._write_json(self.root / experiment_id / "manifest.json", manifest)

    def export_episode_json(
        self,
        experiment_id: str,
        episode_id: str,
        destination: str | Path,
    ) -> Path:
        episode = self.read_episode(experiment_id, episode_id)
        path = Path(destination).expanduser().resolve()
        self._write_json(path, episode)
        return path

    def export_raw_csv(self, experiment_id: str, destination: str | Path) -> Path:
        manifest = self._read_manifest(experiment_id)
        path = Path(destination).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = [
            "generation", "member_id", "brain_id", "status", "score",
            "steps", "elapsed_seconds", "distance_traveled", "collisions",
            "wrong_paths", "deaths", "new_discoveries", "known_discoveries",
        ]
        temporary = path.with_name(f".{path.name}.tmp")
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for generation in manifest.get("generations", []):
                document = self.read_generation(experiment_id, generation)
                for individual in document["individuals"]:
                    metrics = individual["metrics"]
                    writer.writerow({
                        "generation": generation,
                        "member_id": individual["member_id"],
                        "brain_id": individual["brain_id"],
                        "status": individual["status"],
                        "score": individual["score"],
                        "steps": metrics.get("steps", 0),
                        "elapsed_seconds": metrics.get("elapsed_seconds", 0.0),
                        "distance_traveled": metrics.get("distance_traveled", 0.0),
                        "collisions": metrics.get("collisions", 0),
                        "wrong_paths": metrics.get("wrong_paths", 0),
                        "deaths": metrics.get("deaths", 0),
                        "new_discoveries": individual["new_discoveries"],
                        "known_discoveries": individual["known_discoveries"],
                    })
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        return path

    def export_json(
        self,
        experiment_id: str,
        destination: str | Path,
        *,
        include_raw_episodes: bool = True,
    ) -> Path:
        manifest = self._read_manifest(experiment_id)
        generations = [
            self.read_generation(experiment_id, generation)
            for generation in manifest.get("generations", [])
        ]
        document = {
            "manifest": manifest,
            "generations": generations,
        }
        if include_raw_episodes:
            episode_ids = {
                Path(individual["episode_record"]).stem
                for generation in generations
                for individual in generation["individuals"]
            }
            document["episodes"] = {
                episode_id: self.read_episode(experiment_id, episode_id)
                for episode_id in sorted(episode_ids)
            }
        path = Path(destination).expanduser().resolve()
        self._write_json(path, document)
        return path

    def _read_manifest(self, experiment_id: str) -> dict[str, Any]:
        self._validate_id(experiment_id)
        path = self.root / experiment_id / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("Versão do experimento não suportada.")
        return manifest

    @contextmanager
    def _manifest_lock(self, experiment_id: str):
        """Serializa atualizações read-modify-write de um experimento."""
        self._validate_id(experiment_id)
        lock_path = self.root / experiment_id / ".manifest.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _mean(values) -> float:
        values = tuple(float(value) for value in values)
        return sum(values) / len(values) if values else 0.0

    @staticmethod
    def _validate_id(value: str) -> None:
        if not isinstance(value, str) or not value or any(
            char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
            for char in value
        ):
            raise ValueError("ID deve conter somente letras, números, '_' ou '-'.")

    @staticmethod
    def _write_text(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.tmp")
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    @classmethod
    def _write_bytes_no_overwrite(cls, path: Path, content: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if path.read_bytes() == content:
                return
            raise FileExistsError(f"Artefato imutável já existe com conteúdo diferente: {path}")
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                link_or_copy_no_overwrite(temporary, path)
            except FileExistsError:
                if path.read_bytes() != content:
                    raise
            cls._fsync_directory(path.parent)
        finally:
            temporary.unlink(missing_ok=True)

    @classmethod
    def _write_text_no_overwrite(cls, path: Path, content: str) -> None:
        cls._write_bytes_no_overwrite(path, content.encode("utf-8"))

    @classmethod
    def _write_json_no_overwrite(cls, path: Path, document: dict[str, Any]) -> None:
        content = json.dumps(
            document, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
        ).encode("utf-8")
        cls._write_bytes_no_overwrite(path, content)

    @classmethod
    def _write_json(cls, path: Path, document: dict[str, Any]) -> None:
        cls._write_text(
            path,
            json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False),
        )
