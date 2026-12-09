"""Módulo 35 (N2): replay do episódio vencido ensina B ao herdeiro?

A sonda (probes-m30-38/m35_probe.py) mediu, na fase 400x400 real:
herdeiro do MESMO indivíduo, cérebro fresco aleatório, replay episódico
ligado — 3/3 vitórias com 2981/2981 decisões replayadas; controlo sem
replay — 0/3; herdeiro de OUTRO indivíduo — 0 decisões replayadas (a
consulta episódica é só do próprio individual_id). O mecanismo: o mundo é
determinístico, por isso a sequência observação → ação do episódio vencido
É a rota até B, e o EpisodicReplayPolicy (distância exata 0,0) re-executa
a ação gravada sempre que a observação casa.

A correção: a leitura do repositório episódico redige as observações da
experiência de episódios vencidos (módulo 25, estendido) — sem a
observação, o replay por igualdade exata não casa nenhum passo. Os bytes
armazenados não mudam; o replay do operador (lab/replay.py, pelas ações
do record_json) continua intacto. Estes testes travam a correção.
"""

import json
import math
import sqlite3

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.lab.replay import EpisodeReplay
from neural_link_game.memory.decision import EpisodicReplayPolicy
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository

GOAL = (300.0, 200.0)


def _fresh_brain(runner, seed):
    brain = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=len(runner.observe()), hidden_layers=(16, 12), output_size=2
        ),
        seed=seed,
    )
    runner.attach_brain(brain, allow_legacy_interface=True)
    return brain


def _walk_to_goal(runner, limit=1000):
    goal = Vector2(*GOAL)
    ticks = 0
    while runner.status == "running" and ticks < limit:
        pos = runner.agent.transform.position
        delta = goal - pos
        dist = math.hypot(delta.x, delta.y)
        if dist < 0.05:
            break
        runner.step((delta.x / dist, delta.y / dist))
        ticks += 1
        if runner.objectives.phase_state == "won":
            break
    return ticks


def _won_episode(tmp_path, *, teleport_to=(290.0, 200.0)):
    """Vencedor real (caminhada roteada pelo avaliador) gravado no repositório."""
    phase = create_single_goal_400_phase()
    repo = EpisodeMemoryRepository(
        tmp_path / "episodes.sqlite3", experiment_id="exp-m35"
    )
    winner = EpisodeRunner(
        phase,
        SimulationConfig(fixed_delta_seconds=1.0, max_steps_per_episode=1000),
        individual_id="winner-1",
        experiment_id="exp-m35",
    )
    _fresh_brain(winner, 7)
    winner.agent.transform = Transform2D(position=Vector2(*teleport_to))
    ticks = _walk_to_goal(winner)
    result = winner.result()
    assert result.status == "success", f"vencedor devia vencer, status={result.status}"
    repo.save_episode(
        episode_id=winner.episode_id,
        individual_id="winner-1",
        generation=0,
        phase_id=phase.phase_id,
        phase_revision=phase.revision,
        result=result,
    )
    return phase, repo, result, ticks


def _run_heir(phase, repo, *, individual_id, replay, brain_seed, limit=1000):
    """Nova vida com cérebro fresco aleatório, a começar onde o vencedor começou."""
    runner = EpisodeRunner(
        phase,
        SimulationConfig(fixed_delta_seconds=1.0, max_steps_per_episode=limit),
        individual_id=individual_id,
        experiment_id="exp-m35",
    )
    _fresh_brain(runner, brain_seed)
    runner.agent.transform = Transform2D(position=Vector2(290.0, 200.0))
    runner.episode_memory_repository = repo
    runner.episodic_replay_policy = EpisodicReplayPolicy() if replay else None
    replayed = 0
    ticks = 0
    while runner.status == "running" and ticks < limit:
        runner.step(runner.decide(runner.observe()))
        if runner.last_memory_decision is not None:
            replayed += 1
        ticks += 1
    return runner.status, replayed, ticks


def test_heir_with_replay_no_longer_wins(tmp_path):
    phase, repo, _, _ = _won_episode(tmp_path)
    status, replayed, ticks = _run_heir(
        phase, repo, individual_id="winner-1", replay=True, brain_seed=101
    )
    assert replayed == 0, f"nenhuma decisão devia ser replayada, foram {replayed}"
    assert status != "success", f"o herdeiro não devia vencer, status={status}"


def test_heir_control_without_replay_does_not_win(tmp_path):
    phase, repo, _, _ = _won_episode(tmp_path)
    status, replayed, _ = _run_heir(
        phase, repo, individual_id="winner-1", replay=False, brain_seed=101
    )
    assert replayed == 0
    assert status != "success"


def test_other_individual_never_replays(tmp_path):
    phase, repo, _, _ = _won_episode(tmp_path)
    status, replayed, _ = _run_heir(
        phase, repo, individual_id="heir-2", replay=True, brain_seed=101
    )
    assert replayed == 0
    assert status != "success"


def test_search_redacts_won_episode_experience(tmp_path):
    _, repo, result, _ = _won_episode(tmp_path)
    (item,) = repo.search(individual_id="winner-1")
    assert item["outcome"] == "success"
    experience = item["experience"]
    assert experience["observations_redacted"] is True
    assert len(experience["steps"]) == len(result.experience["steps"])
    for step in experience["steps"]:
        assert step["observation"] == {"redacted": True}
        assert step["next_observation"] == {"redacted": True}
        # O resto do passo continua legível para auditoria.
        assert step["action"] == [1.0, 0.0]
        assert step["reward"] >= 0
    # Os bytes armazenados não foram reescritos.
    with sqlite3.connect(tmp_path / "episodes.sqlite3") as conn:
        stored = conn.execute(
            "SELECT experience_json FROM individual_episodes"
        ).fetchone()[0]
    assert '"observation":[' in stored
    assert "redacted" not in stored


def test_search_keeps_non_won_episode_experience(tmp_path):
    phase = create_single_goal_400_phase()
    repo = EpisodeMemoryRepository(
        tmp_path / "episodes.sqlite3", experiment_id="exp-m35"
    )
    runner = EpisodeRunner(
        phase,
        SimulationConfig(fixed_delta_seconds=1.0, max_steps_per_episode=5),
        individual_id="loser-1",
        experiment_id="exp-m35",
    )
    _fresh_brain(runner, 7)
    for _ in range(5):
        if runner.status != "running":
            break
        runner.step((1.0, 0.0))
    result = runner.result()
    assert result.status != "success"
    repo.save_episode(
        episode_id=runner.episode_id,
        individual_id="loser-1",
        generation=0,
        phase_id=phase.phase_id,
        phase_revision=phase.revision,
        result=result,
    )
    (item,) = repo.search(individual_id="loser-1")
    assert "observations_redacted" not in item["experience"]
    first = item["experience"]["steps"][0]["observation"]
    assert isinstance(first, list) and len(first) > 0
    assert all(isinstance(v, float) for v in first)


def test_export_redacts_won_experience_and_import_keeps_it_redacted(tmp_path):
    _, repo, _, _ = _won_episode(tmp_path)
    exported = json.loads(repo.export_json())
    (item,) = exported["episodes"]
    assert item["experience"]["observations_redacted"] is True
    assert item["experience"]["steps"][0]["observation"] == {"redacted": True}
    target = EpisodeMemoryRepository(
        tmp_path / "target.sqlite3", experiment_id="exp-m35"
    )
    assert target.import_json(json.dumps(exported)) == 1
    (back,) = target.search()
    assert back["experience"]["steps"][0]["observation"] == {"redacted": True}


def test_operator_lab_replay_still_reproduces_the_win(tmp_path):
    # O replay do operador re-executa as ações a partir do início da fase:
    # o vencedor tem de caminhar desde A, não desde um teleporte — por
    # isso este teste usa B perto de A (20, 200) em vez do (300, 200).
    from dataclasses import replace

    from neural_link_game.core.coordinates import Transform2D as _T2D
    from neural_link_game.core.coordinates import Vector2 as _V2

    base = create_single_goal_400_phase()
    phase = replace(
        base,
        entities=[
            base.entities[0],
            replace(base.entities[1], transform=_T2D(position=_V2(20.0, 200.0))),
        ],
    )
    repo = EpisodeMemoryRepository(
        tmp_path / "episodes.sqlite3", experiment_id="exp-m35"
    )
    winner = EpisodeRunner(
        phase,
        SimulationConfig(fixed_delta_seconds=1.0, max_steps_per_episode=1000),
        individual_id="winner-1",
        experiment_id="exp-m35",
    )
    _fresh_brain(winner, 7)
    goal = Vector2(20.0, 200.0)
    ticks = 0
    while winner.status == "running" and ticks < 1000:
        pos = winner.agent.transform.position
        delta = goal - pos
        dist = math.hypot(delta.x, delta.y)
        if dist < 0.05:
            break
        winner.step((delta.x / dist, delta.y / dist))
        ticks += 1
        if winner.objectives.phase_state == "won":
            break
    result = winner.result()
    assert result.status == "success"
    replayed = EpisodeReplay().replay(result.record_json, phase)
    assert replayed.replay.status == "success"
    assert math.hypot(
        replayed.replay.trajectory[-1].x - 20.0,
        replayed.replay.trajectory[-1].y - 200.0,
    ) < 2.0
