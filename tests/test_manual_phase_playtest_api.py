import json

from neural_link_game.service.core_service import CoreService


def _draft():
    return {
        "name": "Teste interno",
        "cols": 10,
        "rows": 10,
        "start": {"col": 1, "row": 5},
        "goal": {"col": 8, "row": 5},
        "blocks": [
            {"type": "wall", "col": 4, "row": 0, "w": 1, "h": 4},
        ],
    }


def test_manual_phase_playtest_supports_move_step_inspection_restart_and_stop(tmp_path):
    service = CoreService(tmp_path)
    started = service.handle("phases.test.start", {"draft": _draft()})
    assert started["ok"], started
    initial = started["result"]
    session_id = initial["session_id"]
    assert initial["phase_id"] == "teste-interno"
    assert initial["agent_entity_id"] == "playtest-agent"
    assert initial["tick"] == 0
    assert initial["world_width"] == 10.0
    assert any(item["entity_id"] == "playtest-agent" for item in initial["entities"])

    moved = service.handle("phases.test.move", {
        "session_id": session_id, "dx": 0.5, "dy": 0.0,
    })
    assert moved["ok"], moved
    assert moved["result"]["agent_x"] == initial["agent_x"] + 0.5
    assert moved["result"]["tick"] == 1

    stepped = service.handle("phases.test.step", {"session_id": session_id, "count": 3})
    assert stepped["ok"] and stepped["result"]["tick"] == 4

    inspected = service.handle("phases.test.inspect", {
        "session_id": session_id, "entity_id": "playtest-agent",
    })
    assert inspected["ok"]
    assert inspected["result"]["selected_entity"]["entity_id"] == "playtest-agent"
    assert "CircleCollider" in inspected["result"]["selected_entity"]["components"]

    restarted = service.handle("phases.test.restart", {"session_id": session_id})
    assert restarted["ok"] and restarted["result"]["tick"] == 0
    assert restarted["result"]["agent_x"] == initial["agent_x"]

    stopped = service.handle("phases.test.stop", {"session_id": session_id})
    assert stopped["ok"] and stopped["result"]["stopped"] is True
    assert service.handle("phases.test.step", {"session_id": session_id})["ok"] is False


def test_manual_phase_playtest_rejects_invalid_movement_and_step_budget(tmp_path):
    service = CoreService(tmp_path)
    started = service.handle("phases.test.start", {"draft": _draft()})
    assert started["ok"]
    session_id = started["result"]["session_id"]

    outside = service.handle("phases.test.move", {
        "session_id": session_id, "dx": 100.0, "dy": 0.0,
    })
    assert outside["ok"] is False
    invalid = service.handle("phases.test.move", {
        "session_id": session_id, "dx": float("nan"), "dy": 0.0,
    })
    assert invalid["ok"] is False
    excessive = service.handle("phases.test.step", {
        "session_id": session_id, "count": 501,
    })
    assert excessive["ok"] is False
