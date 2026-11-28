"""Consultas de alto nível para painel e comparação de experimentos."""

from collections import Counter
from typing import Any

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
        return tuple({
            "discovery_id": discovery_id,
            "occurrences": tuple(items),
            "first_generation": min(item["generation"] for item in items),
            "occurrence_count": len(items),
        } for discovery_id, items in sorted(origins.items()))
