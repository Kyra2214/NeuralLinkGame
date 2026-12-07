"""Domínio: buffer de experiência, comparação de episódios, ScoreTracker, movimento direcional e máscara."""

import math
from types import SimpleNamespace

import pytest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.experience import EpisodeComparison, ExperienceBuffer, ExperienceStep
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.observation import ObservationMask
from neural_link_game.domain.scoring import (
    IndividualMetrics,
    ScoreEventKind,
    ScorePolicy,
    ScoreTracker,
)
from neural_link_game.engine.events import WorldEvent


# ------------------------------------------------------------- ExperienceBuffer
def _step(tick=1, obs=(0.0, 1.0), action=(1.0, 0.0), reward=1.0, nxt=(1.0, 1.0), done=False, ctx=None):
    return ExperienceStep(tick, obs, action, reward, nxt, done, ctx)


def test_buffer_appends_and_sums_reward_and_serializes():
    buffer = ExperienceBuffer()
    buffer.append(_step(1, reward=1.5, ctx="c1"))
    buffer.append(_step(3, reward=-0.5, done=True))
    assert buffer.total_reward == 1.0
    data = buffer.to_dict()
    assert data["total_reward"] == 1.0
    assert data["steps"][0] == {
        "tick": 1, "observation": [0.0, 1.0], "action": [1.0, 0.0], "reward": 1.5,
        "next_observation": [1.0, 1.0], "done": False, "context_id": "c1",
    }
    assert data["steps"][1]["done"] is True and data["steps"][1]["context_id"] is None
    assert ExperienceBuffer().to_dict() == {"total_reward": 0, "steps": []}


@pytest.mark.parametrize(
    "step, message",
    [
        (_step(tick=0), "positivo"),
        (_step(tick=-2), "positivo"),
        (_step(obs=(0.0,), nxt=(0.0, 1.0)), "dimensões diferentes"),
        (_step(action=()), "ao menos uma ação"),
        (_step(ctx=""), "context_id"),
        (_step(ctx="   "), "context_id"),
        (_step(ctx=5), "context_id"),
        (_step(reward=float("nan")), "não finitos"),
        (_step(obs=(float("inf"), 0.0)), "não finitos"),
        (_step(action=(float("-inf"), 0.0)), "não finitos"),
        (_step(nxt=(0.0, float("nan"))), "não finitos"),
    ],
)
def test_buffer_rejects_invalid_steps(step, message):
    buffer = ExperienceBuffer()
    with pytest.raises(ValueError, match=message):
        buffer.append(step)
    assert buffer.steps == []


def test_buffer_requires_strictly_increasing_ticks_and_stable_dimensions():
    buffer = ExperienceBuffer()
    buffer.append(_step(5))
    with pytest.raises(ValueError, match="crescentes"):
        buffer.append(_step(5))
    with pytest.raises(ValueError, match="crescentes"):
        buffer.append(_step(4))
    with pytest.raises(ValueError, match="observações mudou"):
        buffer.append(_step(6, obs=(0.0,), nxt=(0.0,)))
    with pytest.raises(ValueError, match="ações mudou"):
        buffer.append(_step(7, action=(1.0,)))
    assert len(buffer.steps) == 1


def test_experience_step_is_frozen():
    with pytest.raises(AttributeError):
        _step().reward = 9.0  # type: ignore[misc]


def test_episode_comparison_from_results_and_defaults():
    before = SimpleNamespace(score=3, metrics={"completed": False, "steps": 10, "distance_traveled": 2.5})
    after = SimpleNamespace(score=11, metrics={"completed": True, "steps": 7, "distance_traveled": 4.0})
    comparison = EpisodeComparison.from_results(before, after)
    assert comparison.to_dict() == {
        "score_before": 3, "score_after": 11, "score_delta": 8,
        "completed_before": False, "completed_after": True,
        "steps_before": 10, "steps_after": 7,
        "distance_before": 2.5, "distance_after": 4.0,
    }
    empty = EpisodeComparison.from_results(SimpleNamespace(score=5, metrics={}), SimpleNamespace(score=2, metrics={}))
    assert empty.score_delta == -3
    assert empty.completed_before is False and empty.steps_after == 0 and empty.distance_after == 0.0


# ------------------------------------------------------------------ ScoreTracker
def _event(seq, name, tick=1, **payload):
    return WorldEvent(seq, tick, name, payload)


def test_default_policy_values():
    policy = ScorePolicy()
    assert (policy.new_discovery, policy.known_discovery, policy.wrong_path) == (2, 0, -1)
    assert policy.repeated_cell == -30  # legado serializável; não aplicável
    assert policy.death == -1


def test_consume_scores_only_own_events_and_counts_metrics():
    tracker = ScoreTracker("me")
    events = (
        _event(1, ScoreEventKind.NEW_DISCOVERY.value, individual_id="me"),
        _event(2, ScoreEventKind.NEW_DISCOVERY.value, individual_id="other"),
        _event(3, ScoreEventKind.KNOWN_DISCOVERY.value, individual_id="me"),
        _event(4, ScoreEventKind.WRONG_PATH.value, individual_id="me"),
        _event(5, ScoreEventKind.WRONG_PATH.value, individual_id="other"),
        _event(6, ScoreEventKind.DEATH.value, entity_id="me"),
        _event(7, ScoreEventKind.DEATH.value, entity_id="other"),
        _event(8, "collision.resolved", entity_a="me", entity_b="wall"),
        _event(9, "collision.resolved", entity_a="x", entity_b="y"),
        _event(10, "desconhecido", individual_id="me"),
    )
    assert tracker.consume(events, world=None) == 2 + 0 - 1 - 1
    assert tracker.score == 0
    assert [e.kind for e in tracker.events] == [
        "discovery.new", "discovery.known", "path.wrong", "entity.died",
    ]
    assert tracker.metrics.wrong_paths == 1
    assert tracker.metrics.deaths == 1
    assert tracker.metrics.collisions == 1
    assert tracker.events[0].tick == 1 and tracker.events[0].details == {"individual_id": "me"}


def test_consume_ignores_already_seen_sequences_and_respects_custom_policy():
    tracker = ScoreTracker("me", ScorePolicy(new_discovery=7, death=-5))
    first = _event(4, ScoreEventKind.NEW_DISCOVERY.value, individual_id="me")
    assert tracker.consume((first,), None) == 7
    assert tracker.consume((first,), None) == 0  # mesma sequência: ignorada
    assert tracker.consume((_event(3, ScoreEventKind.NEW_DISCOVERY.value, individual_id="me"),), None) == 0
    assert tracker.consume((_event(5, ScoreEventKind.DEATH.value, entity_id="me"),), None) == -5
    assert tracker.score == 2


def test_late_discovery_reward_is_idempotent_and_validated():
    tracker = ScoreTracker("me")
    assert tracker.apply_late_discovery_reward(record_id="r1", tick=4, delta=3) is True
    assert tracker.apply_late_discovery_reward(record_id="r1", tick=9, delta=3) is True
    assert tracker.score == 3
    (event,) = tracker.events
    assert event.kind == "discovery.new" and event.tick == 4
    assert event.details == {"record_id": "r1", "late_validation": True}
    assert tracker.apply_late_discovery_reward(record_id="r2", tick=0, delta=1)  # tick 0 é válido
    for kwargs in (
        dict(record_id="", tick=1, delta=1),
        dict(record_id="r", tick=-1, delta=1),
        dict(record_id="r", tick=True, delta=1),
        dict(record_id="r", tick=1, delta=0),
        dict(record_id="r", tick=1, delta=-1),
        dict(record_id="r", tick=1, delta=True),
    ):
        with pytest.raises(ValueError):
            tracker.apply_late_discovery_reward(**kwargs)
    assert tracker.score == 4


def test_repeated_cell_penalty_api_is_suspended_regardless_of_visit_count():
    tracker = ScoreTracker("me")
    for visits in (1, 2, 3, 4, 10):
        with pytest.raises(RuntimeError, match="suspensa"):
            tracker.apply_repeated_cell_penalty(
                cell_x=2, cell_y=3, visit_count=visits, tick=8
            )
    assert tracker.score == 0 and tracker.events == []
    custom = ScoreTracker("me", ScorePolicy(repeated_cell=-9))
    with pytest.raises(RuntimeError, match="suspensa"):
        custom.apply_repeated_cell_penalty(cell_x=0, cell_y=0, visit_count=3, tick=1)
    assert custom.score == 0 and custom.events == []


def test_apply_penalty_validation_and_copy_of_details():
    tracker = ScoreTracker("me")
    details = {"why": "x"}
    tracker.apply_penalty(kind="custom", delta=-4, tick=2, details=details)
    details["why"] = "alterado"
    assert tracker.score == -4
    assert tracker.events[0].details == {"why": "x"}  # cópia defensiva
    for kwargs in (
        dict(kind="", delta=-1, tick=1),
        dict(kind=3, delta=-1, tick=1),
        dict(kind="k", delta=0, tick=1),
        dict(kind="k", delta=2, tick=1),
        dict(kind="k", delta=True, tick=1),
        dict(kind="k", delta=-1, tick=0),
        dict(kind="k", delta=-1, tick=True),
    ):
        with pytest.raises(ValueError):
            tracker.apply_penalty(details={}, **kwargs)
    with pytest.raises(RuntimeError, match="suspensa"):
        tracker.apply_penalty(
            kind=ScoreEventKind.REPEATED_CELL.value,
            delta=-30,
            tick=3,
            details={"visit_count": 3},
        )
    assert tracker.score == -4


def test_progress_feedback_records_direction_and_validates():
    tracker = ScoreTracker("me")
    tracker.apply_progress_feedback(delta=1, tick=1, distance_before=5.0, distance_after=4.0)
    tracker.apply_progress_feedback(delta=-1, tick=2, distance_before=4.0, distance_after=4.0)
    assert tracker.score == 0
    assert tracker.events[0].details == {"distance_before": 5.0, "distance_after": 4.0, "progress": True}
    assert tracker.events[1].details["progress"] is False
    assert tracker.events[1].kind == "progress.feedback"
    good = dict(tick=1, distance_before=1.0, distance_after=1.0)
    for bad in (
        dict(delta=0, **good), dict(delta=2, **good), dict(delta=True, **good),
        dict(delta=1, tick=0, distance_before=1.0, distance_after=1.0),
        dict(delta=1, tick=1.5, distance_before=1.0, distance_after=1.0),
        dict(delta=1, tick=1, distance_before=-0.1, distance_after=1.0),
        dict(delta=1, tick=1, distance_before=1.0, distance_after=float("inf")),
        dict(delta=1, tick=1, distance_before=float("nan"), distance_after=1.0),
    ):
        with pytest.raises(ValueError):
            tracker.apply_progress_feedback(**bad)
    assert tracker.score == 0 and len(tracker.events) == 2


def test_update_motion_completion_and_serialization():
    tracker = ScoreTracker("me")
    tracker.update_motion(1.5, 0.25, 1)
    tracker.update_motion(-3.0, 0.25, 2)  # distância negativa não reduz o total
    assert tracker.metrics.steps == 2
    assert tracker.metrics.elapsed_seconds == 0.5
    assert tracker.metrics.distance_traveled == 1.5
    assert tracker.metrics.completed is False
    tracker.mark_completed()
    tracker.apply_penalty(kind="k", delta=-2, tick=3, details={"a": 1})
    data = tracker.to_dict()
    assert data["individual_id"] == "me" and data["score"] == -2
    assert data["policy"] == {
        "new_discovery": 2, "known_discovery": 0, "wrong_path": -1,
        "repeated_cell": None, "legacy_repeated_cell": -30,
        "repeated_cell_status": "suspended", "death": -1,
    }
    assert data["metrics"] == IndividualMetrics(
        steps=2, elapsed_seconds=0.5, distance_traveled=1.5, completed=True
    ).to_dict()
    assert data["events"] == [{"kind": "k", "tick": 3, "delta": -2, "details": {"a": 1}}]


# ------------------------------------------------------------ DirectionalMovement
def test_movement_validation_and_attach_detach():
    for speed in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="max_speed"):
            DirectionalMovement(max_speed=speed)
    movement = DirectionalMovement(max_speed=2.0)
    movement.on_attach("ent-1")
    assert movement.entity_id == "ent-1"
    movement.apply_action((1.0, 0.0))
    movement.on_detach()
    assert movement.entity_id is None and movement.direction == Vector2()


def test_movement_normalizes_actions():
    movement = DirectionalMovement()
    movement.apply_action((3.0, 4.0))
    assert movement.direction.x == pytest.approx(0.6) and movement.direction.y == pytest.approx(0.8)
    movement.apply_action((0.0, 0.0))
    assert movement.direction == Vector2(0.0, 0.0)
    movement.apply_action((1e-13, 0.0))  # abaixo do limiar: parado
    assert movement.direction == Vector2(0.0, 0.0)
    movement.apply_action((-0.1, 0.0))  # magnitude pequena mas acima do limiar: normaliza
    assert movement.direction == Vector2(-1.0, 0.0)


@pytest.mark.parametrize("action", [(), (1.0,), (1.0, 0.0, 0.0), (float("nan"), 0.0), (0.0, float("inf"))])
def test_movement_rejects_bad_actions(action):
    movement = DirectionalMovement()
    with pytest.raises(ValueError):
        movement.apply_action(action)


def test_movement_advance_scales_by_speed_and_time_keeping_rotation():
    movement = DirectionalMovement(max_speed=60.0)
    movement.apply_action((0.0, -2.0))
    start = Transform2D(position=Vector2(1.0, 1.0), rotation_radians=0.5, scale=Vector2(2.0, 2.0))
    moved = movement.advance(start, 1 / 60)  # 1 célula por tick
    assert moved.position.x == pytest.approx(1.0) and moved.position.y == pytest.approx(0.0)
    assert moved.rotation_radians == 0.5 and moved.scale == Vector2(2.0, 2.0)
    assert start.position == Vector2(1.0, 1.0)  # entrada intacta
    still = movement.advance(start, 0.0)
    assert still.position == start.position
    for delta in (-0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="delta_seconds"):
            movement.advance(start, delta)


# ------------------------------------------------------------- ObservationMask
def test_mask_to_dict_and_visibility():
    mask = ObservationMask(3, visible_indices=(0, 2), seed=4)
    assert mask.to_dict() == {
        "input_size": 3, "visible_indices": [0, 2], "dropout_probability": 0.0, "seed": 4,
    }
    assert ObservationMask(2).to_dict()["visible_indices"] is None
    assert mask.apply((1.0, 2.0, 3.0), tick=1, member_id="m") == (1.0, 0.0, 3.0)
    assert ObservationMask(2).apply((1.0, 2.0), tick=0, member_id="m") == (1.0, 2.0)


def test_mask_dropout_is_deterministic_per_tick_member_and_seed():
    mask = ObservationMask(64, dropout_probability=0.5, seed=7)
    values = tuple(float(i + 1) for i in range(64))
    first = mask.apply(values, tick=3, member_id="a")
    assert first == mask.apply(values, tick=3, member_id="a")
    assert first != mask.apply(values, tick=4, member_id="a")
    assert first != mask.apply(values, tick=3, member_id="b")
    assert first != ObservationMask(64, dropout_probability=0.5, seed=8).apply(values, tick=3, member_id="a")
    assert 0 < first.count(0.0) < 64
    assert all(v in (0.0, values[i]) for i, v in enumerate(first))
    assert ObservationMask(64, dropout_probability=1.0).apply(values, tick=0, member_id="a") == (0.0,) * 64


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(input_size=0), dict(input_size=True), dict(input_size=2.0),
        dict(input_size=2, visible_indices=(0, 0)),
        dict(input_size=2, visible_indices=(2,)),
        dict(input_size=2, visible_indices=(-1,)),
        dict(input_size=2, visible_indices=(True,)),
        dict(input_size=2, dropout_probability=-0.1),
        dict(input_size=2, dropout_probability=1.1),
        dict(input_size=2, dropout_probability=float("nan")),
        dict(input_size=2, dropout_probability=True),
        dict(input_size=2, seed=True),
        dict(input_size=2, seed=1.5),
    ],
)
def test_mask_rejects_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        ObservationMask(**kwargs)


def test_mask_apply_validations():
    mask = ObservationMask(2)
    with pytest.raises(ValueError, match="Dimensão"):
        mask.apply((1.0,), tick=0, member_id="m")
    with pytest.raises(ValueError, match="tick"):
        mask.apply((1.0, 2.0), tick=-1, member_id="m")
    with pytest.raises(ValueError, match="member_id"):
        mask.apply((1.0, 2.0), tick=0, member_id="  ")
    with pytest.raises(ValueError, match="não finito"):
        mask.apply((1.0, math.nan), tick=0, member_id="m")
