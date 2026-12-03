from neural_link_game.domain.interactions import DoorState
from neural_link_game.domain.scenario_components import BehaviorComponent, RuleSetComponent
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.examples.exp005_maps import (
    MAP_SIZE,
    create_exp005_combined_map,
    create_exp005_door_map,
    create_exp005_guard_map,
    create_exp005_open_map,
    create_exp005_pursuer_map,
    create_exp005_scenarios,
    create_exp005_walls_map,
)


def test_exp005_official_scenarios_are_five_100_by_100_maps():
    scenarios = create_exp005_scenarios()
    assert len(scenarios) == 5
    assert [phase.metadata["scenario"] for phase in scenarios] == [
        "open", "walls", "door_switch", "guard", "combined"
    ]
    for phase in scenarios:
        assert (phase.width_cells, phase.height_cells) == (MAP_SIZE, MAP_SIZE)
        assert phase.metadata["grid"]["mini_cells"] == [100, 100]
        assert phase.metadata["route_guidance"] is False
        assert next(e for e in phase.entities if e.entity_id == "start").transform.position.x == 3.0
        assert next(e for e in phase.entities if e.entity_id == "goal").transform.position.x == 97.0
        assert len([e for e in phase.entities if e.entity_type == "goal"]) == 1


def test_open_map_contains_no_internal_obstacles():
    phase = create_exp005_open_map()
    internal = [e for e in phase.entities if e.entity_type in {"wall", "obstacle", "door", "enemy"}]
    assert len(internal) == 4  # somente os quatro limites externos


def test_walls_map_has_detours_without_covering_full_map():
    phase = create_exp005_walls_map()
    walls = [e for e in phase.entities if e.entity_id.startswith("wall-")]
    assert len(walls) == 3
    assert all(e.properties["height"] < MAP_SIZE for e in walls)


def test_door_map_has_closed_door_and_real_proximity_switch_rule():
    phase = create_exp005_door_map()
    loaded = PhaseLoader().load(phase, spawn_individual=True, individual_id="exp005-door-agent")
    door = loaded.world.get_entity("locked-door")
    assert door.components.get(DoorState).is_open is False
    switch = loaded.world.get_entity("door-switch")
    rules = switch.components.get(RuleSetComponent).rules
    assert len(rules) == 1
    assert rules[0].once is True
    agent = loaded.world.get_entity(loaded.agent_entity_id)
    agent.transform = Transform2D(position=Vector2(27.0, 50.0))
    ScenarioSystem().update(loaded.world, 0.016)
    assert door.components.get(DoorState).is_open is True


def test_guard_map_loads_patrol_behavior():
    phase = create_exp005_guard_map()
    loaded = PhaseLoader().load(phase, spawn_individual=True, individual_id="exp005-guard-agent")
    guard = loaded.world.get_entity("guard")
    behavior = guard.components.get(BehaviorComponent).behavior
    assert len(behavior.route) == 2


def test_pursuer_resolves_the_active_agent_dynamically():
    phase = create_exp005_pursuer_map()
    loaded = PhaseLoader().load(phase, spawn_individual=True, individual_id="exp005-pursuer-agent")
    pursuer = loaded.world.get_entity("pursuer")
    behavior = pursuer.components.get(BehaviorComponent).behavior
    assert behavior._find_target(loaded.world) is loaded.world.get_entity(loaded.agent_entity_id)


def test_combined_map_contains_every_required_element():
    phase = create_exp005_combined_map()
    kinds = [entity.entity_type for entity in phase.entities]
    assert "door" in kinds
    assert "safe_zone" in kinds  # dispositivo que abre a porta
    assert kinds.count("enemy") == 2  # vigia + perseguidor
    assert sum(1 for entity in phase.entities if entity.entity_type == "wall") >= 7
    loaded = PhaseLoader().load(phase, spawn_individual=True, individual_id="exp005-combined-agent")
    pursuer = loaded.world.get_entity("pursuer")
    behavior = pursuer.components.get(BehaviorComponent).behavior
    assert behavior._find_target(loaded.world) is loaded.world.get_entity(loaded.agent_entity_id)
