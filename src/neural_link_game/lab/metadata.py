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
            "memory": {
                "replay_enabled": coordinator.memory_replay_enabled,
                "maximum_state_distance": coordinator.memory_replay_maximum_state_distance,
                "knowledge_version": memory_version,
            },
        }
