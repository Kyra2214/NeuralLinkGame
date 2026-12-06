"""Testes de ProjectConfig, configure_logging, RandomStreamFactory e _current_virtual_bytes."""
import hashlib
import logging
import os
import random
from pathlib import Path
from unittest.mock import patch

import pytest

from neural_link_game.core.config import ProjectConfig, SimulationConfig
from neural_link_game.core.errors import ConfigurationError
from neural_link_game.core.hard_memory_limit import _current_virtual_bytes
from neural_link_game.core.logging import configure_logging
from neural_link_game.core.randomness import RandomStreamFactory


# --------------------------------------------------------------- ProjectConfig
def test_project_config_defaults_are_valid():
    config = ProjectConfig()
    assert config.schema_version == 1
    assert config.log_level == "INFO"
    assert config.simulation == SimulationConfig()


@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
def test_project_config_accepts_every_standard_log_level(level):
    assert ProjectConfig(log_level=level).log_level == level


@pytest.mark.parametrize("level", ["info", "TRACE", "", "WARN", "Info", None])
def test_project_config_rejects_other_log_levels(level):
    with pytest.raises(ConfigurationError, match="log_level"):
        ProjectConfig(log_level=level)


@pytest.mark.parametrize("version", [0, 2, -1, 1.5, "1", None])
def test_project_config_rejects_unsupported_schema_version(version):
    with pytest.raises(ConfigurationError, match="Versão"):
        ProjectConfig(schema_version=version)


def test_project_config_version_error_comes_before_level_error():
    with pytest.raises(ConfigurationError, match="Versão"):
        ProjectConfig(schema_version=2, log_level="nope")


def test_project_config_errors_are_value_errors_too():
    with pytest.raises(ValueError):
        ProjectConfig(log_level="nope")


def test_project_config_is_frozen_and_keeps_custom_simulation():
    simulation = SimulationConfig(seed=7)
    config = ProjectConfig(simulation=simulation)
    assert config.simulation is simulation
    with pytest.raises(AttributeError):
        config.log_level = "DEBUG"


# ----------------------------------------------------------- configure_logging
@pytest.fixture
def logger_name(request):
    # Nome único por teste: configure_logging altera nível e propagação do logger
    # nomeado, e esse estado vazava entre testes sob o pytest real.
    name = f"nlg_test_logger.{request.node.name}"
    logging.getLogger(name).handlers.clear()
    yield name
    logger = logging.getLogger(name)
    logger.handlers.clear()
    logger.setLevel(logging.NOTSET)
    logger.propagate = True
    logging.Logger.manager.loggerDict.pop(name, None)


def test_configure_logging_returns_named_logger_with_level_and_no_propagation(logger_name):
    logger = configure_logging(logging.DEBUG, logger_name=logger_name)
    assert logger is logging.getLogger(logger_name)
    assert logger.level == logging.DEBUG
    assert logger.propagate is False


def test_configure_logging_default_name_and_level():
    logger = logging.getLogger("neural_link_game")
    saved = (list(logger.handlers), logger.level, logger.propagate)
    try:
        logger.handlers.clear()
        result = configure_logging()
        assert result is logger
        assert logger.level == logging.INFO
        assert len(logger.handlers) == 1
    finally:
        logger.handlers[:] = saved[0]
        logger.setLevel(saved[1])
        logger.propagate = saved[2]


def test_configure_logging_installs_one_stream_handler_with_expected_format(logger_name):
    logger = configure_logging(logger_name=logger_name)
    assert len(logger.handlers) == 1
    handler = logger.handlers[0]
    assert type(handler) is logging.StreamHandler
    assert handler.formatter._fmt == "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def test_configure_logging_does_not_duplicate_handlers_but_updates_level(logger_name):
    first = configure_logging(logging.INFO, logger_name=logger_name)
    handler = first.handlers[0]
    second = configure_logging(logging.ERROR, logger_name=logger_name)
    assert second is first
    assert second.handlers == [handler]
    assert second.level == logging.ERROR


def test_configure_logging_respects_existing_handler(logger_name):
    existing = logging.NullHandler()
    logging.getLogger(logger_name).addHandler(existing)
    logger = configure_logging(logger_name=logger_name)
    assert logger.handlers == [existing]


def test_configure_logging_formats_and_filters_messages(logger_name, capsys):
    logger = configure_logging(logging.WARNING, logger_name=logger_name)
    logger.info("oculta")
    logger.warning("visivel")
    err = capsys.readouterr().err
    assert "oculta" not in err
    assert f"WARNING | {logger_name} | visivel" in err


def test_configure_logging_loggers_with_different_names_are_independent(logger_name):
    other_name = logger_name + ".b"
    other = logging.getLogger(other_name)
    other.handlers.clear()
    try:
        a = configure_logging(logging.DEBUG, logger_name=logger_name)
        b = configure_logging(logging.ERROR, logger_name=other_name)
        assert a is not b and a.level == logging.DEBUG and b.level == logging.ERROR
    finally:
        other.handlers.clear()


# ------------------------------------------------------------ RandomStreamFactory
@pytest.mark.parametrize("seed", [True, False, 1.0, "1", None])
def test_factory_rejects_non_integer_seed(seed):
    with pytest.raises(TypeError, match="seed"):
        RandomStreamFactory(seed)


@pytest.mark.parametrize("seed", [0, 1, -5, 2**70])
def test_factory_keeps_integer_seed(seed):
    assert RandomStreamFactory(seed).seed == seed


@pytest.mark.parametrize("name", ["", " ", "\t\n"])
def test_create_stream_rejects_empty_names(name):
    with pytest.raises(ValueError, match="nome"):
        RandomStreamFactory(1).create_stream(name)


def test_create_stream_returns_random_seeded_from_blake2_of_seed_and_name():
    digest = hashlib.blake2b(b"42:mutacao", digest_size=16).digest()
    expected = random.Random(int.from_bytes(digest, "big", signed=False))
    stream = RandomStreamFactory(42).create_stream("mutacao")
    assert isinstance(stream, random.Random)
    assert [stream.random() for _ in range(5)] == [expected.random() for _ in range(5)]


def test_create_stream_is_reproducible_across_factories_and_calls():
    a = RandomStreamFactory(9)
    b = RandomStreamFactory(9)
    assert a.create_stream("x").random() == b.create_stream("x").random()
    assert a.create_stream("x").random() == a.create_stream("x").random()


def test_create_stream_differs_by_name_and_by_seed():
    base = RandomStreamFactory(1).create_stream("a").random()
    assert RandomStreamFactory(1).create_stream("b").random() != base
    assert RandomStreamFactory(2).create_stream("a").random() != base


def test_create_stream_uses_the_name_as_given_without_stripping():
    factory = RandomStreamFactory(1)
    assert factory.create_stream("a").random() != factory.create_stream(" a").random()


def test_create_stream_streams_are_independent_of_each_other():
    factory = RandomStreamFactory(5)
    first = factory.create_stream("a")
    expected = [RandomStreamFactory(5).create_stream("a").random() for _ in range(1)]
    other = factory.create_stream("b")
    for _ in range(10):
        other.random()
    assert first.random() == expected[0]


def test_create_stream_seed_separator_prevents_seed_name_collisions():
    # "1:2x" vs "12:x" levariam ao mesmo texto sem o separador ":".
    assert RandomStreamFactory(1).create_stream("2x").random() != RandomStreamFactory(12).create_stream("x").random()


# -------------------------------------------------------- _current_virtual_bytes
def test_current_virtual_bytes_real_value_is_positive_multiple_of_page_size():
    value = _current_virtual_bytes()
    if value is None:  # plataforma sem /proc
        pytest.skip("sem /proc/self/statm")
    assert value > 0 and value % os.sysconf("SC_PAGE_SIZE") == 0


def test_current_virtual_bytes_uses_first_field_times_page_size():
    with patch.object(Path, "read_text", return_value="7 3 1 0 0 0 0\n"), \
         patch("neural_link_game.core.hard_memory_limit.os.sysconf", return_value=4096):
        assert _current_virtual_bytes() == 7 * 4096


def test_current_virtual_bytes_reads_ascii_statm():
    calls = []

    def fake(self, *args, **kwargs):
        calls.append((str(self), kwargs.get("encoding")))
        return "2 1\n"

    with patch.object(Path, "read_text", fake), \
         patch("neural_link_game.core.hard_memory_limit.os.sysconf", return_value=10):
        assert _current_virtual_bytes() == 20
    assert calls == [("/proc/self/statm", "ascii")]


@pytest.mark.parametrize("failure", [OSError("sem arquivo"), ValueError("x"), IndexError()])
def test_current_virtual_bytes_returns_none_when_reading_fails(failure):
    with patch.object(Path, "read_text", side_effect=failure):
        assert _current_virtual_bytes() is None


@pytest.mark.parametrize("content", ["", "   \n", "abc 1 2\n", "1.5 2\n"])
def test_current_virtual_bytes_returns_none_for_malformed_content(content):
    with patch.object(Path, "read_text", return_value=content):
        assert _current_virtual_bytes() is None
