"""Testes de run_headless, attach_shared_board, reset_entity, PopulationRunner.reset e SemanticMemory.stats."""
from types import SimpleNamespace

import pytest

from neural_link_game.cooperation import SharedObjectiveBoard
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.headless import run_headless
from neural_link_game.engine.objectives import ObjectiveSystem
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.engine.world import World
from neural_link_game.memory.semantic_memory import SemanticMemory


# ---------------------------------------------------------------- run_headless
def _world_with_prop():
    world = World()
    world.add_entity(WorldEntity(entity_id="prop", entity_type="prop"))
    return world


def test_run_headless_returns_same_world_and_advances_one_tick_per_step():
    world = _world_with_prop()
    assert run_headless(world, 5, 0.125) is world
    assert world.tick == 5


def test_run_headless_zero_steps_does_nothing_and_never_calls_update():
    calls = []
    world = _world_with_prop()
    run_headless(world, 0, 0.125, update=lambda w, d: calls.append(d))
    assert world.tick == 0
    assert calls == []


@pytest.mark.parametrize("steps", [-1, -10])
def test_run_headless_negative_steps_rejected_before_any_step(steps):
    calls = []
    world = _world_with_prop()
    with pytest.raises(ValueError, match="negativo"):
        run_headless(world, steps, 0.125, update=lambda w, d: calls.append(d))
    assert calls == [] and world.tick == 0


def test_run_headless_calls_update_once_per_step_with_world_and_fixed_delta():
    seen = []
    world = _world_with_prop()
    run_headless(world, 3, 0.25, update=lambda w, d: seen.append((w, d, w.tick)))
    assert [item[1] for item in seen] == [0.25, 0.25, 0.25]
    assert all(item[0] is world for item in seen)
    # o tick avança em begin_step, antes do update
    assert [item[2] for item in seen] == [1, 2, 3]
    assert world.tick == 3


def test_run_headless_without_update_still_advances():
    world = _world_with_prop()
    run_headless(world, 2, 0.5, update=None)
    assert world.tick == 2


def test_run_headless_invalid_delta_is_rejected_by_runner():
    with pytest.raises(ValueError):
        run_headless(_world_with_prop(), 1, 0.0)


def test_run_headless_update_exception_propagates_and_stops():
    calls = []

    def boom(world, delta):
        calls.append(delta)
        if len(calls) == 2:
            raise RuntimeError("falha")

    with pytest.raises(RuntimeError, match="falha"):
        run_headless(_world_with_prop(), 5, 0.125, update=boom)
    assert len(calls) == 2


# ----------------------------------------------------- attach_shared_board
def _system(*objective_ids):
    graph = ObjectiveGraph(objectives=[
        ObjectiveDefinition(oid, ObjectiveKind.SURVIVE, duration_seconds=1.0)
        for oid in objective_ids
    ])
    return ObjectiveSystem(graph, "agent")


def test_attach_shared_board_stores_board():
    system = _system("a", "b")
    board = SharedObjectiveBoard(["a", "b"])
    system.attach_shared_board(board)
    assert system.shared_objective_board is board


def test_attach_shared_board_accepts_board_with_extra_objectives():
    system = _system("a")
    board = SharedObjectiveBoard(["a", "extra"])
    system.attach_shared_board(board)
    assert system.shared_objective_board is board


def test_attach_shared_board_rejects_board_missing_objectives():
    system = _system("a", "b")
    with pytest.raises(ValueError, match="todos os objetivos"):
        system.attach_shared_board(SharedObjectiveBoard(["a"]))
    assert getattr(system, "shared_objective_board", None) is None


def test_attach_shared_board_sets_member_id_when_given():
    system = _system("a")
    system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id="scout")
    assert system.member_id == "scout"


def test_attach_shared_board_without_member_id_keeps_previous_one():
    system = _system("a")
    system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id="scout")
    system.attach_shared_board(SharedObjectiveBoard(["a"]))
    assert system.member_id == "scout"


@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_attach_shared_board_rejects_blank_member_id(blank):
    system = _system("a")
    previous = system.member_id
    with pytest.raises(ValueError, match="member_id"):
        system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id=blank)
    assert system.member_id == previous


def test_attach_shared_board_replaces_a_previous_board():
    system = _system("a")
    first, second = SharedObjectiveBoard(["a"]), SharedObjectiveBoard(["a"])
    system.attach_shared_board(first)
    system.attach_shared_board(second)
    assert system.shared_objective_board is second


# ------------------------------------------------------------- reset_entity
def _entity(entity_id="e", with_body=True, with_move=True, with_diff=True):
    entity = WorldEntity(
        entity_id=entity_id, entity_type="individual",
        transform=Transform2D(position=Vector2(5.0, 6.0)),
    )
    if with_body:
        entity.components.add(PhysicsBody(velocity=Vector2(3.0, 4.0), acceleration=Vector2(1.0, 2.0)))
    if with_move:
        entity.components.add(DirectionalMovement(direction=Vector2(1.0, 0.0)))
    if with_diff:
        diff = entity.components.add(DifferentialDriveMovement())
        diff.left_command, diff.right_command = 0.5, -0.5
    return entity


def test_reset_entity_sets_transform_and_clears_all_motion_state():
    entity = _entity()
    target = Transform2D(position=Vector2(-1.0, 9.0))
    PhysicsSystem().reset_entity(entity, target)
    assert entity.transform is target
    body = entity.components.try_get(PhysicsBody)
    assert (body.velocity.x, body.velocity.y) == (0.0, 0.0)
    assert (body.acceleration.x, body.acceleration.y) == (0.0, 0.0)
    move = entity.components.try_get(DirectionalMovement)
    assert (move.direction.x, move.direction.y) == (0.0, 0.0)
    diff = entity.components.try_get(DifferentialDriveMovement)
    assert (diff.left_command, diff.right_command) == (0.0, 0.0)


def test_reset_entity_without_optional_components_only_moves_it():
    entity = _entity(with_body=False, with_move=False, with_diff=False)
    target = Transform2D(position=Vector2(2.0, 2.0))
    PhysicsSystem().reset_entity(entity, target)
    assert entity.transform is target


@pytest.mark.parametrize("flags", [
    (True, False, False), (False, True, False), (False, False, True),
])
def test_reset_entity_clears_each_component_independently(flags):
    entity = _entity(with_body=flags[0], with_move=flags[1], with_diff=flags[2])
    PhysicsSystem().reset_entity(entity, Transform2D())
    body = entity.components.try_get(PhysicsBody)
    move = entity.components.try_get(DirectionalMovement)
    diff = entity.components.try_get(DifferentialDriveMovement)
    if flags[0]:
        assert body.velocity.x == 0.0 and body.acceleration.y == 0.0
    if flags[1]:
        assert move.direction.x == 0.0
    if flags[2]:
        assert diff.left_command == 0.0 and diff.right_command == 0.0


def test_reset_entity_drops_only_zone_contacts_of_that_entity():
    system = PhysicsSystem()
    system._active_zone_contacts = {("a", "z1"), ("b", "z1"), ("a", "b"), ("c", "d")}
    system.reset_entity(_entity("a"), Transform2D())
    assert system._active_zone_contacts == {("b", "z1"), ("c", "d")}


def test_reset_entity_matches_ids_exactly_not_by_substring():
    system = PhysicsSystem()
    system._active_zone_contacts = {("ab", "z"), ("a", "z")}
    system.reset_entity(_entity("a"), Transform2D())
    assert system._active_zone_contacts == {("ab", "z")}


def test_reset_entity_leaves_physics_system_contact_summary_untouched():
    system = PhysicsSystem()
    system.last_candidate_pairs = 7
    system.reset_entity(_entity("a"), Transform2D())
    assert system.last_candidate_pairs == 7


# --------------------------------------------------- PopulationRunner.reset
class _Episode:
    def __init__(self, board=None):
        self.shared_objective_board = board
        self.reset_calls = 0

    def reset(self):
        self.reset_calls += 1


def _runner(episodes, recorded=True):
    members = [
        SimpleNamespace(member_id=f"m{i}", episode=ep, episode_recorded=recorded)
        for i, ep in enumerate(episodes)
    ]
    population = SimpleNamespace(members=members, size=len(members), active_members=tuple(members))
    return PopulationRunner(population), members


def test_population_reset_resets_every_episode_and_clears_recorded_flag():
    episodes = [_Episode(), _Episode(), _Episode()]
    runner, members = _runner(episodes)
    runner.reset()
    assert [ep.reset_calls for ep in episodes] == [1, 1, 1]
    assert all(member.episode_recorded is False for member in members)


def test_population_reset_resets_a_shared_board_once_and_before_episodes():
    order = []
    board = SharedObjectiveBoard(["a"])
    board.reset = lambda: order.append("board")
    episodes = [_Episode(board), _Episode(board)]
    for ep in episodes:
        ep.reset = lambda order=order: order.append("episode")
    runner, _ = _runner(episodes)
    runner.reset()
    assert order == ["board", "episode", "episode"]


def test_population_reset_clears_claims_of_the_real_board():
    board = SharedObjectiveBoard(["a"])
    board.claim("a", "m0", tick=1, lease_ticks=5)
    runner, _ = _runner([_Episode(board), _Episode(board)])
    runner.reset()
    assert board.claim("a", "m1", tick=2) is True


def test_population_reset_rejects_different_boards_before_resetting_anything():
    first, second = SharedObjectiveBoard(["a"]), SharedObjectiveBoard(["a"])
    episodes = [_Episode(first), _Episode(second)]
    runner, members = _runner(episodes)
    with pytest.raises(ValueError, match="diferentes"):
        runner.reset()
    assert [ep.reset_calls for ep in episodes] == [0, 0]
    assert all(member.episode_recorded is True for member in members)


def test_population_reset_ignores_members_without_board_mixed_with_one_board():
    board = SharedObjectiveBoard(["a"])
    board.claim("a", "x", tick=1, lease_ticks=5)
    episodes = [_Episode(board), _Episode(None)]
    runner, _ = _runner(episodes)
    runner.reset()
    assert [ep.reset_calls for ep in episodes] == [1, 1]
    assert board.claim("a", "y", tick=2) is True


def test_population_reset_propagates_episode_failure():
    class Boom(_Episode):
        def reset(self):
            raise RuntimeError("falha no reset")

    runner, _ = _runner([_Episode(), Boom()])
    with pytest.raises(RuntimeError, match="falha no reset"):
        runner.reset()


# -------------------------------------------------------- SemanticMemory.stats
def _record(memory, observation, reward, tick):
    memory.record_outcome(
        observation=observation, reward=reward, individual_id="i",
        generation=0, episode_id="ep", tick=tick,
    )


def test_semantic_stats_empty_memory_is_all_zero(tmp_path):
    assert SemanticMemory(tmp_path / "s.sqlite3").stats() == {
        "known_contexts": 0, "consolidated_evidence": 0,
    }


def test_semantic_stats_counts_one_context_and_one_evidence(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    _record(memory, (0.1, 0.2, 0.3), 1.0, 1)
    assert memory.stats() == {"known_contexts": 1, "consolidated_evidence": 1}


def test_semantic_stats_same_context_adds_evidence_not_contexts(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    for tick in (1, 2, 3):
        _record(memory, (0.1, 0.2, 0.3), 1.0, tick)
    assert memory.stats() == {"known_contexts": 1, "consolidated_evidence": 3}


def test_semantic_stats_distinct_contexts_are_counted_separately(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    _record(memory, (0.1, 0.2, 0.3), 1.0, 1)
    _record(memory, (0.9, 0.8, 0.7), -1.0, 2)
    _record(memory, (0.9, 0.8, 0.7), 2.0, 3)
    assert memory.stats() == {"known_contexts": 2, "consolidated_evidence": 3}


def test_semantic_stats_ignores_zero_reward(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    _record(memory, (0.1, 0.2, 0.3), 0.0, 1)
    assert memory.stats() == {"known_contexts": 0, "consolidated_evidence": 0}


def test_semantic_stats_values_are_plain_ints(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    _record(memory, (0.1, 0.2, 0.3), 1.0, 1)
    assert all(type(value) is int for value in memory.stats().values())


def test_semantic_stats_survive_reopening_the_database(tmp_path):
    path = tmp_path / "s.sqlite3"
    _record(SemanticMemory(path), (0.1, 0.2, 0.3), 1.0, 1)
    assert SemanticMemory(path).stats() == {"known_contexts": 1, "consolidated_evidence": 1}


def test_semantic_stats_does_not_change_the_database(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    _record(memory, (0.1, 0.2, 0.3), 1.0, 1)
    assert memory.stats() == memory.stats()
