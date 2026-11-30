"""Testes de D1 (publicação separada de recebimento) e D5 (filtro de publicação)."""
import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _runner() -> EpisodeRunner:
    return EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())


def test_defaults_are_off():
    runner = _runner()
    assert runner.collective_publish_enabled is False
    assert runner.collective_receive_mode == "off"
    assert runner.collective_communication_enabled is False


def test_legacy_shortcut_sets_both_flags():
    runner = _runner()
    runner.collective_communication_enabled = True
    assert runner.collective_publish_enabled and runner.collective_receive_mode == "continuous"
    runner.collective_communication_enabled = False
    assert not runner.collective_publish_enabled and runner.collective_receive_mode == "off"


def test_publish_with_batch_receive_is_not_continuous():
    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_receive_mode = "batch"
    assert runner.collective_communication_enabled is False


def test_invalid_receive_mode_is_rejected():
    with pytest.raises(ValueError):
        _runner().collective_receive_mode = "sempre"


def test_reset_preserves_flags():
    runner = _runner()
    runner.collective_publish_enabled = True
    runner.collective_receive_mode = "batch"
    runner.reset()
    assert runner.collective_publish_enabled and runner.collective_receive_mode == "batch"
