"""Checkpoint preserva todos os limites temporais do episódio."""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)


def test_generation_checkpoint_round_trip_preserves_max_duration_seconds(tmp_path):
    phase = create_simple_route_phase()
    config = SimulationConfig(
        seed=17,
        fixed_delta_seconds=0.02,
        max_steps_per_episode=321,
        max_duration_seconds=4.5,
    )
    population = PopulationFactory().create(
        phase,
        population_size=2,
        seed=17,
        simulation_config=config,
    )
    repository = FileGenerationCheckpointRepository(tmp_path)

    repository.save("generation-0000", population)
    restored, document = repository.load("generation-0000", phase)

    assert document["simulation_config"]["max_duration_seconds"] == 4.5
    assert restored.members[0].episode.config == config
    assert restored.members[1].episode.config == config


def test_legacy_checkpoint_without_duration_keeps_unbounded_duration(tmp_path):
    phase = create_simple_route_phase()
    config = SimulationConfig(seed=18, max_steps_per_episode=222)
    population = PopulationFactory().create(
        phase,
        population_size=1,
        seed=18,
        simulation_config=config,
    )
    repository = FileGenerationCheckpointRepository(tmp_path)

    repository.save("generation-0000", population)
    restored, document = repository.load("generation-0000", phase)

    assert document["simulation_config"]["max_duration_seconds"] is None
    assert restored.members[0].episode.config.max_duration_seconds is None
