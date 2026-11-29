from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def test_single_goal_phase_has_one_start_one_goal_and_one_rule():
    phase = create_single_goal_400_phase()

    assert (phase.width_cells, phase.height_cells) == (400, 400)
    assert phase.world_width == 400.0
    assert phase.world_height == 400.0
    assert len(phase.entities) == 2
    assert phase.entities[0].entity_type == "start"
    assert phase.entities[0].transform.position == Vector2(0.0, 200.0)
    assert phase.entities[1].entity_type == "goal"
    assert phase.entities[1].transform.position == Vector2(300.0, 200.0)
    assert len(phase.objectives.objectives) == 1
    assert phase.objectives.objectives[0].description == "Saia do ponto A e chegue ao ponto B."


def test_single_goal_phase_spawns_one_agent_with_one_unit_per_tick_max_speed():
    phase = create_single_goal_400_phase()
    runner = EpisodeRunner(phase, individual_id="test-single-agent")

    assert runner.agent.transform.position == Vector2(0.0, 200.0)
    movement = runner.agent.get_component(DirectionalMovement)
    assert movement.max_speed == 60.0
