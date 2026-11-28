"""Testes de restauração de limites e retenção a partir de checkpoints."""

from types import SimpleNamespace

from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.memory.decision import MemoryRetentionPolicy


def test_restore_checkpoint_restores_execution_and_retention_policies():
    settings = {
        "execution_budget": {
            "max_population_steps": 500,
            "max_wall_seconds": 20.0,
            "max_workers": 2,
            "max_population_size": 40,
            "max_entities_per_world": 300,
            "max_memory_bytes": 1024 * 1024 * 1024,
        },
        "memory_retention_policy": {
            "max_age_generations": 4,
            "max_records_per_context": 25,
            "minimum_confidence": 0.75,
            "validated_only": True,
            "successful_episodes_only": True,
        },
    }
    population = SimpleNamespace(
        generation=8,
        metadata={"evolution_settings": settings},
    )
    repository = SimpleNamespace(load=lambda checkpoint_id, phase: (population, {}))
    coordinator = EvolutionCoordinator(checkpoint_repository=repository)

    restored = coordinator.restore_checkpoint("generation-0008", phase=object())

    assert restored is population
    assert coordinator.execution_budget == ExecutionBudget(**settings["execution_budget"])
    assert coordinator.memory_retention_policy == MemoryRetentionPolicy(
        **settings["memory_retention_policy"]
    )
