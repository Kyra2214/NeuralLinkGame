"""Regressão de integração: descendentes precisam executar em gerações posteriores."""

from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.evolution.selection import SelectionPolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def test_descendants_execute_and_move_through_generations_one_and_two():
    population = PopulationFactory().create(
        create_single_goal_400_phase(),
        population_size=4,
        seed=710,
        population_id="multi-generation-regression",
    )
    coordinator = EvolutionCoordinator(
        selection_policy=SelectionPolicy(
            survival_ratio=0.5,
            minimum_survivors=2,
            elite_count=1,
        ),
        life_policy=IndividualLifePolicy(max_steps=3, minimum_score=-100_000),
    )

    first_cycle = coordinator.run_generation(population, seed=711)
    generation_one = first_cycle.next_population

    assert generation_one.generation == 1
    assert len(generation_one.members) == 4
    assert all(member.generation == 1 for member in generation_one.members)
    assert all(member.parent_ids for member in generation_one.members)

    second_cycle = coordinator.run_generation(generation_one, seed=712)
    generation_two = second_cycle.next_population

    assert second_cycle.execution_summary["all_finished"] is True
    assert second_cycle.execution_summary["population_steps"] >= 3
    assert all(member.episode.world.tick == 3 for member in generation_one.members)
    # Além de avançar ticks, a saída neural deve chegar à física e produzir
    # deslocamento observável em cada descendente desta amostra determinística.
    for member in generation_one.members:
        assert member.episode.last_neural_action is not None
        assert sum(value * value for value in member.episode.last_neural_action) > 1e-8
        assert member.episode.last_displacement is not None
        assert sum(value * value for value in member.episode.last_displacement) > 1e-12
    assert generation_two.generation == 2
    assert len(generation_two.members) == 4
    assert all(member.generation == 2 for member in generation_two.members)
    assert all(member.parent_ids for member in generation_two.members)

    third_cycle = coordinator.run_generation(generation_two, seed=713)
    generation_three = third_cycle.next_population

    assert third_cycle.execution_summary["all_finished"] is True
    assert third_cycle.execution_summary["population_steps"] >= 3
    assert all(member.episode.world.tick == 3 for member in generation_two.members)
    for member in generation_two.members:
        assert member.episode.last_neural_action is not None
        assert sum(value * value for value in member.episode.last_neural_action) > 1e-8
        assert member.episode.last_displacement is not None
        assert sum(value * value for value in member.episode.last_displacement) > 1e-12
    assert generation_three.generation == 3
    assert len(generation_three.members) == 4
    assert all(member.generation == 3 for member in generation_three.members)
    assert all(member.parent_ids for member in generation_three.members)
