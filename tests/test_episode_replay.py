"""Cobertura de `lab/replay.py`: `EpisodeReplay.replay` e `ReplayResult`.

Um episódio real curto (6 passos, fim por limite de passos) é gravado uma vez e
reproduzido; os casos de erro adulteram cópias do registro JSON.
"""
from __future__ import annotations

import dataclasses
import json

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.errors import PersistenceError, UnsupportedSchemaVersion
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.lab import replay as replay_module
from neural_link_game.lab.replay import EpisodeReplay, ReplayResult

STEPS = 6
ACTION = (0.5, 0.25)


@pytest.fixture(scope="module")
def phase():
    return create_single_goal_400_phase()


@pytest.fixture(scope="module")
def episode(phase):
    runner = EpisodeRunner(
        phase, SimulationConfig(seed=5, max_steps_per_episode=STEPS), individual_id="agent-a"
    )
    while runner.status == "running":
        runner.step(ACTION)
    return runner.result()


def _trajectory(result):
    return [{"x": point.x, "y": point.y} for point in result.trajectory]


def _edited(record_json, mutate):
    document = json.loads(record_json)
    mutate(document["payload"])
    return json.dumps(document, ensure_ascii=False)


def _replay(record_json, phase, **kwargs):
    return EpisodeReplay().replay(record_json, phase, **kwargs)


# ------------------------------------------------------------------------------- caminho feliz


def test_replay_reproduces_the_recorded_episode(episode, phase):
    result = _replay(episode.record_json, phase)

    assert isinstance(result, ReplayResult)
    assert result.replay.status == episode.status == "timeout"
    assert result.replay.final_tick == episode.final_tick == STEPS
    assert result.replay.score == episode.score
    assert result.action_count == STEPS
    assert result.phase_id == phase.phase_id
    assert result.phase_revision == str(phase.revision)
    assert result.seed == 5
    assert result.original_episode_id == json.loads(episode.record_json)["payload"]["metadata"]["episode_id"]
    assert result.trajectory_matches is None


def test_replay_trajectory_equals_the_original(episode, phase):
    result = _replay(episode.record_json, phase)
    replayed = [(p.x, p.y) for p in result.replay.trajectory]
    assert replayed == [(p.x, p.y) for p in episode.trajectory]
    assert len(replayed) == STEPS + 1


def test_to_dict_has_exactly_the_documented_keys(episode, phase):
    data = _replay(episode.record_json, phase).to_dict()
    assert set(data) == {
        "original_episode_id", "replay_status", "replay_score", "replay_final_tick",
        "action_count", "phase_id", "phase_revision", "seed", "trajectory_matches",
    }
    assert data["replay_status"] == "timeout"
    assert data["replay_final_tick"] == STEPS
    assert data["action_count"] == STEPS
    json.dumps(data)  # serializável


def test_replay_result_is_immutable(episode, phase):
    result = _replay(episode.record_json, phase)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.seed = 99


def test_replay_accepts_actions_stored_out_of_tick_order(episode, phase):
    record = _edited(episode.record_json, lambda p: p["actions"].reverse())
    assert _replay(record, phase).replay.final_tick == STEPS


def test_replay_uses_the_individual_of_the_first_action(episode, phase):
    def rename(payload):
        for action in payload["actions"]:
            action["individual_id"] = "agent-z"

    assert _replay(_edited(episode.record_json, rename), phase).replay.status == "timeout"


# --------------------------------------------------------------- comparação com a trajetória original


def test_trajectory_matches_true_for_the_real_trajectory(episode, phase):
    result = _replay(episode.record_json, phase, original_trajectory=_trajectory(episode))
    assert result.trajectory_matches is True
    assert result.to_dict()["trajectory_matches"] is True


def test_trajectory_matches_accepts_tuple_input(episode, phase):
    result = _replay(
        episode.record_json, phase, original_trajectory=tuple(_trajectory(episode))
    )
    assert result.trajectory_matches is True


def test_trajectory_matches_tolerates_differences_below_1e_9(episode, phase):
    original = _trajectory(episode)
    original[3]["x"] += 5e-10
    original[4]["y"] -= 5e-10
    assert _replay(episode.record_json, phase, original_trajectory=original).trajectory_matches is True


@pytest.mark.parametrize("axis", ["x", "y"])
def test_trajectory_matches_false_when_a_coordinate_differs(episode, phase, axis):
    original = _trajectory(episode)
    original[2][axis] += 1e-3
    assert _replay(episode.record_json, phase, original_trajectory=original).trajectory_matches is False


def test_trajectory_matches_false_when_lengths_differ(episode, phase):
    original = _trajectory(episode)
    assert _replay(episode.record_json, phase, original_trajectory=original[:-1]).trajectory_matches is False
    assert _replay(
        episode.record_json, phase, original_trajectory=original + original[-1:]
    ).trajectory_matches is False


def test_empty_original_trajectory_is_a_comparison_not_a_skip(episode, phase):
    # `None` ignora a comparação; lista vazia compara e difere do replay.
    assert _replay(episode.record_json, phase, original_trajectory=[]).trajectory_matches is False


# ------------------------------------------------------------------------- documento inválido


def test_invalid_json_raises_persistence_error(phase):
    with pytest.raises(PersistenceError, match="JSON inválido"):
        _replay("{não é json", phase)


def test_wrong_document_kind_raises_persistence_error(episode, phase):
    document = json.loads(episode.record_json)
    document["kind"] = "outro_tipo"
    with pytest.raises(PersistenceError, match="Tipo incompatível"):
        _replay(json.dumps(document), phase)


def test_unsupported_schema_version_is_rejected(episode, phase):
    document = json.loads(episode.record_json)
    # Versão 2 é suportada desde o módulo 16 (eventos redigidos na
    # escrita); a versão rejeitada aqui passa a ser a 3.
    document["schema_version"] = 3
    with pytest.raises(UnsupportedSchemaVersion):
        _replay(json.dumps(document), phase)


# ------------------------------------------------------------- compatibilidade com a fase


def test_phase_id_mismatch_is_rejected(episode, phase):
    record = _edited(episode.record_json, lambda p: p["metadata"].update(phase_id="outra-fase"))
    with pytest.raises(ValueError, match="Fase incompatível"):
        _replay(record, phase)


def test_phase_revision_mismatch_is_rejected(episode, phase):
    record = _edited(episode.record_json, lambda p: p["metadata"].update(phase_version="999"))
    with pytest.raises(ValueError, match="Revisão incompatível"):
        _replay(record, phase)


def test_phase_fingerprint_mismatch_is_rejected(episode, phase):
    record = _edited(episode.record_json, lambda p: p["metadata"].update(phase_sha256="0" * 64))
    with pytest.raises(ValueError, match="fingerprint"):
        _replay(record, phase)


@pytest.mark.parametrize("missing", ["absent", "none", "empty"])
def test_absent_fingerprint_skips_the_content_check(episode, phase, missing):
    def mutate(payload):
        if missing == "absent":
            del payload["metadata"]["phase_sha256"]
        else:
            payload["metadata"]["phase_sha256"] = None if missing == "none" else ""

    assert _replay(_edited(episode.record_json, mutate), phase).replay.final_tick == STEPS


# ------------------------------------------------------------------------------- ações inválidas


@pytest.mark.parametrize("mode", ["empty", "missing_key"])
def test_record_without_actions_is_rejected(episode, phase, mode):
    def mutate(payload):
        if mode == "empty":
            payload["actions"] = []
        else:
            del payload["actions"]

    with pytest.raises(ValueError, match="não contém ações"):
        _replay(_edited(episode.record_json, mutate), phase)


def test_missing_tick_is_rejected(episode, phase):
    record = _edited(
        episode.record_json,
        lambda p: p.update(actions=[a for a in p["actions"] if a["tick"] != 3]),
    )
    with pytest.raises(ValueError, match="ticks ausentes ou duplicados"):
        _replay(record, phase)


def test_duplicate_tick_is_rejected(episode, phase):
    def mutate(payload):
        payload["actions"][2]["tick"] = 2

    with pytest.raises(ValueError, match="ticks ausentes ou duplicados"):
        _replay(_edited(episode.record_json, mutate), phase)


def test_sequence_not_starting_at_tick_one_is_rejected(episode, phase):
    record = _edited(
        episode.record_json,
        lambda p: p.update(actions=[a for a in p["actions"] if a["tick"] != 1]),
    )
    with pytest.raises(ValueError, match="ticks ausentes ou duplicados"):
        _replay(record, phase)


def test_actions_from_more_than_one_individual_are_rejected(episode, phase):
    def mutate(payload):
        payload["actions"][3]["individual_id"] = "agent-b"

    with pytest.raises(ValueError, match="mistura ações"):
        _replay(_edited(episode.record_json, mutate), phase)


@pytest.mark.parametrize("values", [[0.1], [0.1, 0.2, 0.3], []])
def test_non_2d_action_is_rejected(episode, phase, values):
    def mutate(payload):
        payload["actions"][1]["values"] = values

    with pytest.raises(ValueError, match="ações 2D"):
        _replay(_edited(episode.record_json, mutate), phase)


def test_action_values_are_converted_to_float(episode, phase):
    def mutate(payload):
        for action in payload["actions"]:
            action["values"] = ["0.5", "0.25"]

    result = _replay(_edited(episode.record_json, mutate), phase)
    assert [(p.x, p.y) for p in result.replay.trajectory] == [
        (p.x, p.y) for p in episode.trajectory
    ]


# --------------------------------------------------------------------- término do episódio


def test_episode_ending_before_the_last_recorded_command_is_rejected(episode, phase):
    def mutate(payload):
        extra = dict(payload["actions"][-1])
        extra["tick"] = STEPS + 1
        payload["actions"].append(extra)

    with pytest.raises(ValueError, match="terminou antes do último comando"):
        _replay(_edited(episode.record_json, mutate), phase)


def test_actions_that_stop_before_a_terminal_state_are_rejected(episode, phase):
    record = _edited(
        episode.record_json,
        lambda p: p.update(actions=[a for a in p["actions"] if a["tick"] <= 3]),
    )
    with pytest.raises(RuntimeError, match="terminaram antes"):
        _replay(record, phase)


# ---------------------------------------------------------------- metadados opcionais e padrões


def test_missing_episode_id_becomes_empty_string(episode, phase):
    record = _edited(episode.record_json, lambda p: p["metadata"].pop("episode_id"))
    assert _replay(record, phase).original_episode_id == ""


def test_missing_fixed_delta_defaults_to_sixty_hertz(episode, phase):
    record = _edited(episode.record_json, lambda p: p["metadata"].pop("fixed_delta_seconds"))
    result = _replay(record, phase, original_trajectory=_trajectory(episode))
    assert result.trajectory_matches is True


def test_missing_step_limit_defaults_to_ten_thousand_so_six_actions_do_not_finish(episode, phase):
    record = _edited(episode.record_json, lambda p: p["metadata"].pop("max_steps_per_episode"))
    with pytest.raises(RuntimeError, match="terminaram antes"):
        _replay(record, phase)


@pytest.mark.parametrize("key", ["phase_id", "phase_version", "seed"])
def test_missing_required_metadata_raises_key_error(episode, phase, key):
    record = _edited(episode.record_json, lambda p: p["metadata"].pop(key))
    with pytest.raises(KeyError):
        _replay(record, phase)


# ------------------------------------------- configuração entregue ao EpisodeRunner (espião)
# Seed e passo de tempo não alteram a trajetória deste episódio curto; só se observam
# na configuração com que o runner é criado.


def _capture_config(monkeypatch):
    captured = {}
    real_runner = replay_module.EpisodeRunner

    def spy(phase, config, individual_id):
        captured["config"] = config
        captured["individual_id"] = individual_id
        return real_runner(phase, config, individual_id=individual_id)

    monkeypatch.setattr(replay_module, "EpisodeRunner", spy)
    return captured


def test_runner_is_configured_from_the_recorded_metadata(episode, phase, monkeypatch):
    captured = _capture_config(monkeypatch)
    _replay(episode.record_json, phase)

    config = captured["config"]
    assert config.seed == 5
    assert config.fixed_delta_seconds == pytest.approx(1.0 / 60.0)
    assert config.max_steps_per_episode == STEPS
    assert captured["individual_id"] == "agent-a"


def test_recorded_seed_and_time_step_override_defaults(episode, phase, monkeypatch):
    captured = _capture_config(monkeypatch)

    def mutate(payload):
        payload["metadata"].update(seed=12345, fixed_delta_seconds=0.02)

    _replay(_edited(episode.record_json, mutate), phase)

    assert captured["config"].seed == 12345
    assert captured["config"].fixed_delta_seconds == 0.02


def test_defaults_when_time_step_and_step_limit_are_missing(episode, phase, monkeypatch):
    captured = _capture_config(monkeypatch)

    def mutate(payload):
        payload["metadata"].pop("fixed_delta_seconds")
        payload["metadata"].pop("max_steps_per_episode")

    with pytest.raises(RuntimeError, match="terminaram antes"):
        _replay(_edited(episode.record_json, mutate), phase)

    assert captured["config"].fixed_delta_seconds == 1.0 / 60.0
    assert captured["config"].max_steps_per_episode == 10_000
