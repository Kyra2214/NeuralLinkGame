"""Diagnóstico individual complementar (pacote 7): somente leitura, sem tocar no mapa global."""
from unittest.mock import MagicMock

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.individual_map import (
    ORIGIN_CHAT,
    ORIGIN_MEMORY,
    ORIGIN_OWN,
    IndividualSpatialMap,
)
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _runner():
    return EpisodeRunner(create_single_goal_400_phase(), SimulationConfig(), individual_id="diag")


def test_origin_counts_and_first_origin_wins():
    spatial = IndividualSpatialMap(20.0, 20.0)
    spatial.add_known((1, 1))
    spatial.add_known((2, 2), ORIGIN_CHAT)
    spatial.record_visit((3, 3))
    spatial.record_visit((1, 1))  # já conhecida por memória: origem não muda
    spatial.add_known((3, 3), ORIGIN_CHAT)  # já visitada: origem não muda
    assert spatial.origin((1, 1)) == ORIGIN_MEMORY
    assert spatial.origin((3, 3)) == ORIGIN_OWN
    assert spatial.origin((9, 9)) is None
    assert spatial.origin_counts() == {ORIGIN_MEMORY: 1, ORIGIN_CHAT: 1, ORIGIN_OWN: 1}
    assert spatial.visited_cells() == 2
    with pytest.raises(ValueError):
        spatial.add_known((5, 5), "global")
    spatial.clear()
    assert spatial.origin_counts() == {ORIGIN_MEMORY: 0, ORIGIN_CHAT: 0, ORIGIN_OWN: 0}


def test_diagnostics_report_own_cells_and_penalties_by_kind():
    runner = _runner()
    runner.contextual_planning_enabled = True
    runner.penalty_regime = "contextual"
    runner.agent.transform = Transform2D(position=Vector2(1.0, 200.0))
    for _ in range(10):
        runner.step((0.0, 0.0))
    runner.step((1.0, 0.0))
    diagnostics = runner.individual_diagnostics()
    assert diagnostics["known_cells_by_origin"][ORIGIN_OWN] >= 1
    assert diagnostics["known_cells"] == len(runner.individual_map)
    assert diagnostics["penalties_by_kind"]["aimless_repetition"] == {"count": 1, "total": -1}
    assert diagnostics["penalty_regime"] == "contextual"
    assert diagnostics["planning"]["penalties"] == 1


def test_diagnostics_do_not_read_or_write_global_sources():
    runner = _runner()
    runner.world_knowledge_memory = MagicMock()
    runner.collective_memory = MagicMock()
    runner.step((1.0, 0.0))
    runner.world_knowledge_memory.reset_mock()
    # Fase E: o passo semeia o mapa individual (e a semeadura consulta a
    # memória coletiva pela célula validada de B); o contrato aqui é sobre
    # o diagnóstico, por isso o mock coletivo também é zerado antes dele.
    runner.collective_memory.reset_mock()
    before = runner.individual_map.origin_counts()
    runner.individual_diagnostics()
    runner.individual_diagnostics()
    assert runner.individual_map.origin_counts() == before
    assert runner.world_knowledge_memory.mock_calls == []
    assert runner.collective_memory.mock_calls == []


def test_diagnostics_are_recorded_in_life_log_and_planning_is_none_when_off():
    runner = _runner()
    runner.step((1.0, 0.0))
    assert runner.individual_diagnostics()["planning"] is None
    runner._finish()
    logged = runner.recorder.to_dict()["metadata"]["individual_diagnostics"]
    assert logged["known_cells_by_origin"][ORIGIN_OWN] >= 1
