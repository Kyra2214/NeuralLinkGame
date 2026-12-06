"""Regressão: attach_shared_board não deixa estado parcial quando a validação falha."""
import pytest

from neural_link_game.cooperation import SharedObjectiveBoard
from neural_link_game.domain.objectives import ObjectiveDefinition, ObjectiveGraph, ObjectiveKind
from neural_link_game.engine.objectives import ObjectiveSystem


def _system(*ids):
    graph = ObjectiveGraph(objectives=[
        ObjectiveDefinition(i, ObjectiveKind.SURVIVE, duration_seconds=1.0) for i in ids
    ])
    return ObjectiveSystem(graph, "agent")


@pytest.mark.parametrize("blank", ["", " ", "\t"])
def test_blank_member_id_does_not_attach_the_board(blank):
    system = _system("a")
    with pytest.raises(ValueError, match="member_id"):
        system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id=blank)
    assert getattr(system, "shared_objective_board", None) is None


def test_blank_member_id_keeps_previously_attached_board_and_member():
    system = _system("a")
    first = SharedObjectiveBoard(["a"])
    system.attach_shared_board(first, member_id="scout")
    with pytest.raises(ValueError, match="member_id"):
        system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id=" ")
    assert system.shared_objective_board is first
    assert system.member_id == "scout"


def test_missing_objectives_keeps_previous_board_and_member():
    system = _system("a", "b")
    first = SharedObjectiveBoard(["a", "b"])
    system.attach_shared_board(first, member_id="scout")
    with pytest.raises(ValueError, match="objetivos"):
        system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id="other")
    assert system.shared_objective_board is first
    assert system.member_id == "scout"


def test_objectives_error_takes_precedence_over_member_id_error():
    system = _system("a", "b")
    with pytest.raises(ValueError, match="objetivos"):
        system.attach_shared_board(SharedObjectiveBoard(["a"]), member_id=" ")


def test_valid_call_still_attaches_board_and_member():
    system = _system("a")
    board = SharedObjectiveBoard(["a"])
    system.attach_shared_board(board, member_id="scout")
    assert system.shared_objective_board is board and system.member_id == "scout"
