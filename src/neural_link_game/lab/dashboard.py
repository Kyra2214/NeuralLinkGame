"""Consultas de alto nível para painel e comparação de experimentos."""

from collections import Counter
from typing import Any

from neural_link_game.lab import observability
from neural_link_game.lab.repository import ExperimentRepository


class ExperimentDashboard:
    def __init__(self, repository: ExperimentRepository) -> None:
        self.repository = repository

    def overview(self) -> tuple[dict[str, Any], ...]:
        rows = []
        for item in self.repository.list_experiments():
            experiment_id = item["experiment_id"]
            manifest = self.repository.read_manifest(experiment_id)
            generations = manifest.get("generations", [])
            latest = (
                self.repository.read_generation(experiment_id, generations[-1])
                if generations else None
            )
            rows.append({
                **item,
                "generation_count": len(generations),
                "population_size": latest.get("population_size") if latest else 0,
                "best_score": latest["aggregate"]["best_score"] if latest else None,
                "mean_score": latest["aggregate"]["mean_score"] if latest else None,
                "completion_rate": latest["aggregate"]["completion_rate"] if latest else None,
                "survival_rate": latest["aggregate"]["survival_rate"] if latest else None,
                "diversity": latest["diversity"]["mean_distance"] if latest else None,
                "new_discoveries": latest["aggregate"]["new_discoveries"] if latest else 0,
                "known_discoveries": latest["aggregate"]["known_discoveries"] if latest else 0,
            })
        return tuple(rows)

    def generation_detail(self, experiment_id: str, generation: int) -> dict[str, Any]:
        document = self.repository.read_generation(experiment_id, generation)
        discoveries = [
            discovery
            for member in document["individuals"]
            for discovery in member["discoveries"]
        ]
        counts = Counter(item.get("name", "unknown") for item in discoveries)
        return {
            **document,
            "event_counts": dict(counts),
            "trajectory_count": sum(bool(item["trajectory"]) for item in document["individuals"]),
            "network_trace_count": sum(item["network_trace_count"] for item in document["individuals"]),
        }

    def individual_detail(
        self,
        experiment_id: str,
        generation: int,
        member_id: str,
    ) -> dict[str, Any]:
        document = self.repository.read_generation(experiment_id, generation)
        individual = next(
            (item for item in document["individuals"] if item["member_id"] == member_id),
            None,
        )
        if individual is None:
            raise KeyError(f"Indivíduo {member_id!r} não encontrado na geração {generation}.")
        episode = self.repository.read_episode(
            experiment_id,
            individual["episode_record"].split("/")[-1].removesuffix(".json"),
        )
        brain_path = (
            self.repository.root / experiment_id / individual["brain_snapshot"]
        )
        import json
        brain = json.loads(brain_path.read_text(encoding="utf-8"))
        return {
            "individual": individual,
            "episode": episode.get("payload", episode),
            "brain": brain,
        }

    def compare(self, experiment_ids: tuple[str, ...] | list[str]) -> dict[str, Any]:
        return self.repository.compare(experiment_ids)

    def historical_series(self, experiment_id: str) -> dict[str, list[Any]]:
        return self.repository.history(experiment_id)

    def discovery_origins(self, experiment_id: str) -> tuple[dict[str, Any], ...]:
        manifest = self.repository.read_manifest(experiment_id)
        origins: dict[str, list[dict[str, Any]]] = {}
        collective_records: dict[str, dict[str, Any]] = {}
        for generation in manifest.get("generations", []):
            document = self.repository.read_generation(experiment_id, generation)
            for member in document["individuals"]:
                for event in member["discoveries"]:
                    payload = event.get("payload", {})
                    discovery_id = str(payload.get("discovery_id", "unknown"))
                    origins.setdefault(discovery_id, []).append({
                        "generation": generation,
                        "member_id": member["member_id"],
                        "brain_id": member["brain_id"],
                        "event": event.get("name"),
                        "tick": event.get("tick"),
                        "context_id": payload.get("context_id"),
                        "metadata": payload.get("metadata", {}),
                    })
            snapshot = document.get("knowledge_snapshot")
            if snapshot:
                import json
                from pathlib import Path
                path = self.repository.root / experiment_id / snapshot
                knowledge = json.loads(path.read_text(encoding="utf-8"))
                for record in knowledge.get("discoveries", []):
                    discovery_id = str(record.get("discovery_id", "unknown"))
                    collective_records[discovery_id] = {
                        "record_id": record.get("record_id"),
                        "status": record.get("status"),
                        "confidence": record.get("confidence"),
                        "phase_id": record.get("phase_id"),
                        "phase_revision": record.get("phase_revision"),
                        "context_id": record.get("context_id"),
                        "observation_count": record.get("observation_count"),
                        "payload": record.get("payload", {}),
                        "evidence": record.get("evidence", []),
                        "validation_history": record.get("validation_history", []),
                        "reward_claim": record.get("reward_claim"),
                    }
        discovery_ids = sorted(set(origins) | set(collective_records))
        return tuple({
            "discovery_id": discovery_id,
            "occurrences": tuple(origins.get(discovery_id, [])),
            "collective_memory": collective_records.get(discovery_id),
            "first_generation": min(
                (item["generation"] for item in origins.get(discovery_id, [])),
                default=None,
            ),
            "occurrence_count": len(origins.get(discovery_id, [])),
        } for discovery_id in discovery_ids)

    # ------------------------------------------------ observabilidade (Fase 19)
    def observations(self, experiment_id: str, generation: int, member_id: str, **window: Any) -> dict[str, Any]:
        return observability.episode_observations(
            self.repository, experiment_id, generation, member_id, **window
        )

    def neural_activity(self, experiment_id: str, generation: int, member_id: str, **window: Any) -> dict[str, Any]:
        return observability.neural_activity(
            self.repository, experiment_id, generation, member_id, **window
        )

    def weight_changes(self, experiment_id: str, generation: int | None = None) -> dict[str, Any]:
        return observability.weight_changes(self.repository, experiment_id, generation)

    def brain_diff(self, experiment_id: str, **selection: Any) -> dict[str, Any]:
        return observability.brain_diff(self.repository, experiment_id, **selection)

    def provenance(self, experiment_id: str) -> dict[str, Any]:
        return observability.provenance(self.repository, experiment_id)

    def replay_spec(self, experiment_id: str, generation: int, member_id: str) -> dict[str, Any]:
        return observability.replay_spec(self.repository, experiment_id, generation, member_id)

    def report(self, experiment_id: str) -> dict[str, Any]:
        return observability.build_report(self.repository, experiment_id)
