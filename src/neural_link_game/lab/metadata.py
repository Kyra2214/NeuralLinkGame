"""Captura declarativa dos parâmetros que identificam um experimento."""

import hashlib
import json
from typing import Any


class ExperimentMetadataBuilder:
    @staticmethod
    def build(
        population,
        coordinator,
        *,
        name: str,
        notes: str = "",
    ) -> dict[str, Any]:
        if not population.members:
            raise ValueError("A população inicial não pode estar vazia.")
        member = population.members[0]
        phase = member.episode.phase
        simulation = member.episode.config
        network = member.brain.config
        phase_json = json.dumps(
            phase.to_dict(), ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
        memory_version = (
            coordinator.collective_memory.knowledge_version
            if coordinator.collective_memory is not None else "no-collective-memory"
        )
        return {
            "name": name,
            "notes": notes,
            "code_version": "0.1.0",
            "knowledge_version": memory_version,
            "phase": {
                "phase_id": phase.phase_id,
                "revision": phase.revision,
                "sha256": hashlib.sha256(phase_json.encode("utf-8")).hexdigest(),
            },
            "chat_decision": bool(
                (population.metadata.get("neural_interface") or {}).get("chat_decision", False)
            ),
            "population": {
                "population_id": population.population_id,
                "generation": population.generation,
                "size": population.size,
            },
            "simulation": {
                "seed": simulation.seed,
                "fixed_delta_seconds": simulation.fixed_delta_seconds,
                "max_steps_per_episode": simulation.max_steps_per_episode,
            },
            "network": {
                "input_size": network.input_size,
                "hidden_layers": list(network.hidden_layers),
                "output_size": network.output_size,
                "hidden_activation": network.hidden_activation,
                "output_activation": network.output_activation,
                "parameter_count": member.brain.parameter_count,
            },
            "evolution": {
                "selection_policy": {
                    "survival_ratio": coordinator.selection.policy.survival_ratio,
                    "minimum_survivors": coordinator.selection.policy.minimum_survivors,
                    "elite_count": coordinator.selection.policy.elite_count,
                },
                "mutation_config": {
                    "parameter_probability": coordinator.breeder.mutation.config.parameter_probability,
                    "gaussian_sigma": coordinator.breeder.mutation.config.gaussian_sigma,
                    "ensure_at_least_one": coordinator.breeder.mutation.config.ensure_at_least_one,
                },
                "diversity_policy": {
                    "parent_pool_size": coordinator.breeder.diversity.policy.parent_pool_size,
                },
                "stagnation_patience": coordinator.stagnation.patience,
                "stagnation_minimum_improvement": coordinator.stagnation.minimum_improvement,
            },
            "execution_budget": (
                {
                    "max_population_steps": coordinator.execution_budget.max_population_steps,
                    "max_wall_seconds": coordinator.execution_budget.max_wall_seconds,
                    "max_workers": coordinator.execution_budget.max_workers,
                    "max_population_size": coordinator.execution_budget.max_population_size,
                    "max_entities_per_world": coordinator.execution_budget.max_entities_per_world,
                    "max_memory_bytes": coordinator.execution_budget.max_memory_bytes,
                    "hard_memory_limit_bytes": coordinator.execution_budget.hard_memory_limit_bytes,
                    "hard_memory_limit_bytes": coordinator.execution_budget.hard_memory_limit_bytes,
                }
                if coordinator.execution_budget is not None else None
            ),
            "life_policy": (
                {
                    "max_steps": coordinator.life_policy.max_steps,
                    "minimum_score": coordinator.life_policy.minimum_score,
                }
                if getattr(coordinator, "life_policy", None) is not None else None
            ),
            "memory": {
                "replay_enabled": coordinator.memory_replay_enabled,
                "maximum_state_distance": coordinator.memory_replay_maximum_state_distance,
                "knowledge_version": memory_version,
                "retention_policy": (
                    {
                        "max_age_generations": coordinator.memory_retention_policy.max_age_generations,
                        "max_records_per_context": coordinator.memory_retention_policy.max_records_per_context,
                        "minimum_confidence": coordinator.memory_retention_policy.minimum_confidence,
                        "validated_only": coordinator.memory_retention_policy.validated_only,
                        "successful_episodes_only": coordinator.memory_retention_policy.successful_episodes_only,
                        "consolidate_exact_duplicates": coordinator.memory_retention_policy.consolidate_exact_duplicates,
                        "deletes_persisted_records": False,
                    }
                    if coordinator.memory_retention_policy is not None else None
                ),
            },
        }
