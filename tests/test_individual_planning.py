"""Testes do planejamento individual integrado ao EpisodeRunner (D8/D9)."""
import json
from math import floor
from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.engine.spatial_grid import world_to_cell
from neural_link_game.engine.individual_planning import (
    PLAN_MODE_EXPLORE,
    PLAN_MODE_FOLLOW_KNOWN,
    PLAN_MODE_FREE,
    IndividualPlanner,
    decode_plan_mode,
    target_cell,
    produced_information,
)
from neural_link_game.evolution.planning import TargetKnowledge
from neural_link_game.evolution.repetition import RepetitionKind, RepetitionTracker
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


class _ScriptedBrain:
    def __init__(self, input_size, output_size, script):
        self.input_size = input_size
        self.output_size = output_size
        self._script = script
        self._tick = 0

    def decide(self, observation):
        self._tick += 1
        return self._script(self._tick)


def _runner(script, *, contextual=True, chat=False):
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig(), individual_id="plan-life")
    runner.contextual_planning_enabled = True
    runner.spatial_chat_decision_enabled = chat
    if contextual:
        runner.penalty_regime = "contextual"
    brain = _ScriptedBrain(
        len(runner.observe()), runner.agent.action_size + runner.extra_output_size, script
    )
    runner.attach_brain(brain)
    return runner


def _advance(runner, steps):
    cells = []
    for _ in range(steps):
        if runner.status != "running":
            break
        runner.step(runner.decide(runner.observe()))
        position = runner.agent.transform.position
        cells.append(world_to_cell(position.x, position.y))
    return cells


def test_plan_mode_bands():
    assert decode_plan_mode(-1.0) == PLAN_MODE_EXPLORE
    assert decode_plan_mode(-0.34) == PLAN_MODE_EXPLORE
    assert decode_plan_mode(0.0) == PLAN_MODE_FREE
    assert decode_plan_mode(0.34) == PLAN_MODE_FOLLOW_KNOWN
    with pytest.raises(ValueError):
        decode_plan_mode(float("nan"))


def test_extra_output_size_counts_chat_and_plan_mode():
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig(), individual_id="sizes")
    assert runner.extra_output_size == 0
    runner.contextual_planning_enabled = True
    assert runner.extra_output_size == 1
    runner.spatial_chat_decision_enabled = True
    assert runner.extra_output_size == 2


def test_brain_with_wrong_output_count_is_rejected():
    runner = _runner(lambda t: (0.0, 0.0, 0.0))
    runner.agent.brain = _ScriptedBrain(0, 0, lambda t: (0.0, 0.0))
    with pytest.raises(RuntimeError):
        runner.decide(runner.observe())


def test_target_follows_action_direction_without_command_gives_none():
    assert target_cell((5, 5), (1.0, 0.0)) == (8, 5)
    assert target_cell((5, 5), (0.0, -1.0)) == (5, 2)
    assert target_cell((5, 5), (0.0, 0.0)) is None


def test_exploring_unknown_cells_is_never_penalized():
    runner = _runner(lambda t: (1.0, 0.0, -1.0))
    cells = _advance(runner, 40)
    assert len(set(cells)) > 10
    summary = runner.planning_summary
    assert summary["penalties"] == 0
    assert summary["plans_by_mode"] == {PLAN_MODE_EXPLORE: summary["plans_declared"]}
    assert runner.score_tracker.score == 0


def test_stationary_steps_do_not_count_as_d9_without_contextual_proof():
    runner = _runner(lambda t: (0.0, 0.0, 0.0))
    _advance(runner, 10)
    assert runner.planning_summary["penalties"] == 0
    assert runner.planning_summary["penalty_ticks"] == []
    assert runner.score_tracker.score == -50
    assert not [e for e in runner.score_tracker.events if e.kind == "aimless_repetition"]
    assert len([e for e in runner.score_tracker.events if e.kind == "inactivity.penalty"]) == 1


def test_recent_cell_reentry_is_neutral_without_independent_evidence():
    tracker = RepetitionTracker((0, 0))
    tracker.observe(
        (1, 0), movement_command=True, novel_for_individual=False
    )
    verdict = tracker.observe(
        (0, 0), movement_command=True, novel_for_individual=False
    )

    assert verdict.kind == RepetitionKind.REENTRY
    assert not verdict.repeated_known_unproductive_behavior
    assert verdict.neutral


def test_idle_and_blocked_steps_cannot_be_promoted_to_d9():
    tracker = RepetitionTracker((0, 0))
    idle = tracker.observe(
        (0, 0), movement_command=False, novel_for_individual=False,
        confirmed_unproductive_repetition=True,
    )
    blocked = tracker.observe(
        (0, 0), movement_command=True, novel_for_individual=False,
        confirmed_unproductive_repetition=True,
    )

    assert idle.kind == RepetitionKind.STATIONARY
    assert blocked.kind == RepetitionKind.OBSTRUCTED
    assert not idle.repeated_known_unproductive_behavior
    assert not blocked.repeated_known_unproductive_behavior


def test_coherent_attempt_toward_unknown_target_overrides_repetition_signal():
    planner = IndividualPlanner((0, 0))
    spatial = IndividualSpatialMap(20.0, 20.0)
    planner.declare(
        tick_before=0, cell=(0, 0), action=(1.0, 0.0),
        mode=PLAN_MODE_EXPLORE, individual_map=spatial,
    )

    result = planner.assess(
        tick=1, cell_before=(0, 0), cell_after=(1, 0),
        action=(1.0, 0.0), novel_for_individual=False,
        produced_new_information=False, individual_map=spatial,
        confirmed_unproductive_repetition=True,
    )

    assert result.purposeful
    assert result.reason == "exploring_unknown_target"
    assert result.penalty_delta == 0


def test_d9_penalizes_only_explicitly_confirmed_repetition():
    planner = IndividualPlanner((0, 0))
    spatial = IndividualSpatialMap(20.0, 20.0)
    cell = (0, 0)
    result = None
    for tick in range(1, 11):
        next_cell = (1, 0) if cell == (0, 0) else (0, 0)
        action = (1.0, 0.0) if next_cell[0] > cell[0] else (-1.0, 0.0)
        if not planner.is_ready_for(tick - 1):
            planner.declare(
                tick_before=tick - 1, cell=cell, action=action,
                mode=PLAN_MODE_FREE, individual_map=spatial,
            )
        result = planner.assess(
            tick=tick, cell_before=cell, cell_after=next_cell,
            action=action, novel_for_individual=False,
            produced_new_information=False, individual_map=spatial,
            confirmed_unproductive_repetition=True,
        )
        cell = next_cell

    assert result is not None
    assert result.penalty_delta == -1
    assert planner.summary()["penalty_ticks"] == [10]


def test_changing_mode_mid_window_is_free_and_does_not_reset_streak_by_itself():
    modes = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.9}
    runner = _runner(lambda t: (0.0, 0.0, modes.get(t, 0.9)))
    _advance(runner, 9)
    summary = runner.planning_summary
    assert summary["plans_by_mode"][PLAN_MODE_FREE] == 1
    assert summary["plans_by_mode"][PLAN_MODE_FOLLOW_KNOWN] == 1
    assert summary["replans"] == 1
    assert summary["penalties"] == 0
    _advance(runner, 1)
    assert runner.planning_summary["penalties"] == 0  # replanejar não cria prova de repetição


def test_known_path_revisit_with_evidence_is_not_a_loop():
    planner = IndividualPlanner((0, 0))
    spatial = IndividualSpatialMap(20.0, 20.0)
    spatial.add_known_many([(1, 0), (2, 0), (3, 0)])
    assert planner.declare(
        tick_before=0, cell=(0, 0), action=(1.0, 0.0), mode=PLAN_MODE_FOLLOW_KNOWN,
        individual_map=spatial,
    )
    plan = planner.planning.current_plan
    assert plan.target_knowledge == TargetKnowledge.KNOWN and plan.has_known_basis
    result = planner.assess(
        tick=1, cell_before=(0, 0), cell_after=(1, 0), action=(1.0, 0.0),
        novel_for_individual=False, produced_new_information=False, individual_map=spatial,
    )
    assert result.purposeful and result.reason == "known_target_with_evidence"


def test_exploration_of_inherited_known_cells_remains_purposeful():
    planner = IndividualPlanner((0, 0))
    spatial = IndividualSpatialMap(20.0, 20.0)
    spatial.add_known_many([(1, 0), (2, 0), (3, 0)])
    planner.declare(
        tick_before=0, cell=(0, 0), action=(1.0, 0.0), mode=PLAN_MODE_EXPLORE,
        individual_map=spatial,
    )
    assert planner.planning.current_plan.target_knowledge == TargetKnowledge.KNOWN
    assert not planner.planning.current_plan.has_known_basis
    result = planner.assess(
        tick=1, cell_before=(0, 0), cell_after=(1, 0), action=(1.0, 0.0),
        novel_for_individual=False, produced_new_information=False, individual_map=spatial,
    )
    assert result.purposeful
    assert result.reason == "exploring_within_declared_plan"
    assert result.penalty_delta == 0


def test_confirmed_repetitive_cycle_is_not_protected_by_explore_intent():
    planner = IndividualPlanner((0, 0))
    spatial = IndividualSpatialMap(20.0, 20.0)
    planner.declare(
        tick_before=0, cell=(0, 0), action=(1.0, 0.0), mode=PLAN_MODE_EXPLORE,
        individual_map=spatial,
    )
    result = planner.assess(
        tick=1, cell_before=(0, 0), cell_after=(1, 0), action=(1.0, 0.0),
        novel_for_individual=False, produced_new_information=False,
        individual_map=spatial, confirmed_unproductive_repetition=True,
    )
    assert not result.purposeful
    assert result.reason == "repeated_known_behavior_without_purpose"


def test_planner_uses_only_individual_map_not_global_sources():
    runner = _runner(lambda t: (1.0, 0.0, -1.0))
    runner.world_knowledge_memory = None
    runner.collective_memory = None
    _advance(runner, 5)
    # A célula-alvo só vira "conhecida" pelo mapa individual da própria vida.
    assert runner.individual_map.knows((10, 2000))


def test_step_without_decide_declares_free_plan_and_does_not_crash():
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig(), individual_id="manual")
    runner.contextual_planning_enabled = True
    for _ in range(3):
        runner.step((1.0, 0.0))
    # O plano livre vale pela janela de 10 passos: uma única declaração cobre os 3.
    assert runner.planning_summary["plans_by_mode"] == {PLAN_MODE_FREE: 1}


def test_summary_is_recorded_in_life_log_and_reset_keeps_flags():
    runner = _runner(lambda t: (1.0, 0.0, -1.0))
    runner.planning_penalty = -1
    _advance(runner, 3)
    runner._finish()
    record = runner.recorder.to_dict()
    assert record["metadata"]["contextual_planning"]["plans_declared"] >= 1
    assert json.loads(runner.recorder.to_json())
    runner.reset()
    assert runner.contextual_planning_enabled and runner.planning_penalty == -1
    assert runner.extra_output_size == 1


def test_disabled_by_default_and_has_no_summary():
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig(), individual_id="off")
    assert not runner.contextual_planning_enabled
    assert runner.planning_summary is None
    runner.step((0.0, 0.0))
    assert runner.score_tracker.score == 0



def test_exploration_direction_change_remains_purposeful_before_old_target():
    planner = IndividualPlanner((0, 0))
    spatial = IndividualSpatialMap(20.0, 20.0)
    planner.declare(
        tick_before=0, cell=(0, 0), action=(1.0, 0.0), mode=PLAN_MODE_EXPLORE,
        individual_map=spatial,
    )
    # A intenção de explorar continua ativa, mas a direção muda antes de
    # alcançar o alvo provisório calculado pela ação anterior.
    result = planner.assess(
        tick=1, cell_before=(0, 0), cell_after=(0, 1), action=(0.0, 1.0),
        novel_for_individual=False, produced_new_information=False,
        individual_map=spatial,
    )
    assert result.purposeful
    assert result.reason == "exploring_within_declared_plan"
    assert result.penalty_delta == 0


def test_successful_carry_and_neutralization_events_are_relevant_actions():
    events = (
        SimpleNamespace(name="item.picked_up", payload={"agent_id": "agent-1"}),
        SimpleNamespace(name="item.dropped", payload={"agent_id": "agent-1"}),
        SimpleNamespace(name="item.pushed", payload={"agent_id": "agent-1"}),
        SimpleNamespace(name="entity.defeated", payload={"actor_entity_id": "agent-1"}),
    )

    assert produced_information(events, "agent-1")
    assert not produced_information(events, "another-agent")


def test_unrelated_actor_events_do_not_count_as_this_agents_action():
    events = (
        SimpleNamespace(name="entity.defeated", payload={"actor_entity_id": "another-agent"}),
    )
    assert not produced_information(events, "agent-1")
