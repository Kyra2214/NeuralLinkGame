"""Módulo 28 — portão de interface no replay episódico (G-1).

O módulo 07 afirma que o episódio "nunca reproduz registro sem carimbo",
mas decide() não passava interface_signature= na chamada episódica e
episódios nunca carregavam interface_signature no nível superior — o
parâmetro caía no default None e None == None passava sempre.
"""
import json
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.recording import EpisodeRecorder
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.decision import EpisodicReplayPolicy
from neural_link_game.persistence.experience_repository import (
    EpisodeMemoryRepository,
)

MINE = "a" * 64
OTHER = "b" * 64


def _step(state=(0.0, 0.0), action=(1.0, 0.0), context="ctx", tick=7):
    return {
        "context_id": context, "observation": list(state),
        "action": list(action), "reward": 1.0, "tick": tick,
    }


def _episode(episode_id, steps, outcome="success", signature="missing"):
    episode = {
        "episode_id": episode_id, "outcome": outcome,
        "experience": {"steps": steps},
    }
    if signature != "missing":
        episode["interface_signature"] = signature
    return episode


def _select(episodes, *, signature="missing", distance=0.0, context="ctx"):
    policy = EpisodicReplayPolicy(distance)
    kwargs = {} if signature == "missing" else {"interface_signature": signature}
    return policy.select_action(
        (0.0, 0.0), (0.0, 0.0), tuple(episodes),
        context_id=context, **kwargs,
    )


# ------------------------------------------------------- política (portão)


class TestEpisodicPolicyInterfaceGate:
    def test_matching_signature_replays(self):
        episode = _episode("e1", [_step()], signature=MINE)
        result = _select([episode], signature=MINE)
        assert result is not None and result.action == (1.0, 0.0)

    def test_foreign_signature_is_refused(self):
        episode = _episode("e1", [_step()], signature=OTHER)
        assert _select([episode], signature=MINE) is None

    def test_legacy_episode_without_stamp_is_refused_for_signed_caller(self):
        episode = _episode("e1", [_step()])
        assert _select([episode], signature=MINE) is None

    def test_legacy_episode_still_replays_for_legacy_caller(self):
        # Comportamento antigo preservado (módulo 07): chamador legado sem
        # assinatura reutiliza registro legado sem carimbo (None == None).
        # O episódio sempre fornece a sua assinatura (decide), por isso
        # este caminho nunca é o do episódio.
        episode = _episode("e1", [_step()])
        result = _select([episode])
        assert result is not None and result.action == (1.0, 0.0)

    def test_signed_episode_is_refused_for_legacy_caller(self):
        episode = _episode("e1", [_step()], signature=MINE)
        assert _select([episode]) is None


# ------------------------------------------------------- gravação (carimbo)


class TestEpisodeRecordCarriesSignature:
    def test_real_episode_result_and_record_carry_the_signature(self):
        phase = create_single_goal_400_phase()
        runner = EpisodeRunner(
            phase, SimulationConfig(seed=5, max_steps_per_episode=6),
            individual_id="agent-a",
        )
        while runner.status == "running":
            runner.step((0.5, 0.25))
        result = runner.result()
        expected = runner.observation_interface_signature()
        assert result.interface_signature == expected
        document = json.loads(result.record_json)
        assert document["payload"]["interface_signature"] == expected

    def test_recorder_finish_validates_the_signature(self):
        recorder = EpisodeRecorder(
            phase_id="p1", phase_version="1", seed=5, code_version="test",
        )
        with pytest.raises(ValueError):
            recorder.finish(outcome="success", final_tick=1, interface_signature="  ")
        recorder.finish(outcome="success", final_tick=1, interface_signature=MINE)
        assert recorder.to_dict()["interface_signature"] == MINE

    def test_recorder_without_signature_stamps_none(self):
        recorder = EpisodeRecorder(
            phase_id="p1", phase_version="1", seed=5, code_version="test",
        )
        recorder.finish(outcome="timeout", final_tick=1)
        assert recorder.to_dict()["interface_signature"] is None


# ------------------------------------------------------- repositório (coluna)


def _fake_result(*, interface_signature="missing", steps=None, status="success"):
    result = SimpleNamespace(
        status=status, score=10, final_tick=7, metrics={},
        experience={"steps": steps or []},
        record_json=json.dumps({
            "kind": "episode_record", "schema_version": 2,
            "events": [], "trajectory": [], "outcome": status,
            "final_tick": 7,
            "individual_state": {"initial": None, "final": None},
            "metadata": {}, "observations": [], "actions": [],
            "network_traces": [],
        }),
        initial_state={}, final_state={},
    )
    if interface_signature != "missing":
        result.interface_signature = interface_signature
    return result


class TestRepositoryInterfaceSignatureColumn:
    def test_search_returns_top_level_signature(self, tmp_path):
        repo = EpisodeMemoryRepository(tmp_path / "exp.sqlite3")
        phase = create_single_goal_400_phase()
        repo.save_episode(
            episode_id="ep-1", individual_id="agent-a", generation=0,
            phase_id=phase.phase_id, phase_revision=phase.revision,
            result=_fake_result(interface_signature=MINE),
        )
        items = repo.search(individual_id="agent-a")
        assert items[0]["interface_signature"] == MINE

    def test_legacy_save_without_the_field_stores_null(self, tmp_path):
        repo = EpisodeMemoryRepository(tmp_path / "exp.sqlite3")
        phase = create_single_goal_400_phase()
        repo.save_episode(
            episode_id="ep-1", individual_id="agent-a", generation=0,
            phase_id=phase.phase_id, phase_revision=phase.revision,
            result=_fake_result(),
        )
        assert repo.search(individual_id="agent-a")[0]["interface_signature"] is None

    def test_save_rejects_blank_signature(self, tmp_path):
        repo = EpisodeMemoryRepository(tmp_path / "exp.sqlite3")
        phase = create_single_goal_400_phase()
        with pytest.raises(ValueError):
            repo.save_episode(
                episode_id="ep-1", individual_id="agent-a", generation=0,
                phase_id=phase.phase_id, phase_revision=phase.revision,
                result=_fake_result(interface_signature="  "),
            )

    def test_v2_database_migrates_to_v3(self, tmp_path):
        # Banco v2 artesanal (sem a coluna, metadata em 2): a abertura
        # migra para v3 e as linhas antigas ficam com NULL.
        path = tmp_path / "exp.sqlite3"
        connection = sqlite3.connect(path)
        connection.executescript(
            """
            CREATE TABLE experience_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO experience_metadata(key, value) VALUES('schema_version', '2');
            CREATE TABLE individual_episodes (
                episode_id TEXT PRIMARY KEY, experiment_id TEXT,
                individual_id TEXT NOT NULL, generation INTEGER NOT NULL,
                phase_id TEXT NOT NULL, phase_revision TEXT NOT NULL,
                outcome TEXT NOT NULL, score INTEGER NOT NULL,
                final_tick INTEGER NOT NULL, metrics_json TEXT NOT NULL,
                experience_json TEXT NOT NULL, record_json TEXT NOT NULL,
                initial_state_json TEXT NOT NULL, final_state_json TEXT NOT NULL,
                recorded_at REAL NOT NULL
            );
            """
        )
        connection.execute(
            "INSERT INTO individual_episodes VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("ep-old", None, "agent-a", 0, "p1", "1", "success", 5, 7,
             "{}", "{}", "{}", "{}", "{}", 1.0),
        )
        connection.commit()
        connection.close()
        repo = EpisodeMemoryRepository(path)
        assert repo.search(individual_id="agent-a")[0]["interface_signature"] is None
        with sqlite3.connect(path) as check:
            version = check.execute(
                "SELECT value FROM experience_metadata WHERE key = 'schema_version'"
            ).fetchone()[0]
        assert version == "3"


# ------------------------------------------------------- fim a fim (decide)


class StubBrain:
    def decide(self, observation):
        return (0.0, 0.0)


def _seeded_runner(tmp_path, *, signature="missing"):
    phase = create_single_goal_400_phase()
    runner = EpisodeRunner(
        phase, SimulationConfig(seed=5, max_steps_per_episode=6),
        individual_id="agent-a",
    )
    obs = runner._compute_observation()
    step = {
        "context_id": runner.memory_context_id(),
        "observation": [float(v) for v in obs],
        "action": [1.0, 0.0], "reward": 1.0, "tick": 7,
    }
    repo = EpisodeMemoryRepository(tmp_path / "exp.sqlite3")
    # Módulo 35 (N2), mudança intencional: o episódio semeado era "success"
    # e o teste consagrava o replay da trajetória vencedora — que é o
    # vazamento N2 (a experiência do episódio vencido é a rota até B). A
    # leitura do repositório agora redige as observações dos episódios
    # vencidos, por isso o episódio semeado é "failure" (passo com
    # recompensa não negativa, replayável) e a política passa a aceitar
    # episódios não vencidos; o que o teste prova — o portão de interface —
    # não muda.
    repo.save_episode(
        episode_id="ep-seed", individual_id="agent-a", generation=0,
        phase_id=phase.phase_id, phase_revision=phase.revision,
        result=_fake_result(
            interface_signature=signature, steps=[step], status="failure"
        ),
    )
    runner2 = EpisodeRunner(
        phase, SimulationConfig(seed=5, max_steps_per_episode=6),
        individual_id="agent-a",
    )
    runner2.agent.brain = StubBrain()
    runner2.episode_memory_repository = repo
    runner2.episodic_replay_policy = EpisodicReplayPolicy(
        0.0, successful_episodes_only=False
    )
    return runner2, obs


class TestDecideInterfaceGate:
    def test_decide_replays_only_the_matching_signature(self, tmp_path):
        phase = create_single_goal_400_phase()
        runner = EpisodeRunner(
            phase, SimulationConfig(seed=5, max_steps_per_episode=6),
            individual_id="agent-a",
        )
        mine = runner.observation_interface_signature()
        seeded, obs = _seeded_runner(tmp_path, signature=mine)
        assert tuple(seeded.decide(obs)) == (1.0, 0.0)

    def test_decide_refuses_foreign_signature_episode(self, tmp_path):
        seeded, obs = _seeded_runner(tmp_path, signature=OTHER)
        assert tuple(seeded.decide(obs)) == (0.0, 0.0)
        assert seeded.last_memory_decision is None

    def test_decide_refuses_legacy_episode_without_stamp(self, tmp_path):
        seeded, obs = _seeded_runner(tmp_path)
        assert tuple(seeded.decide(obs)) == (0.0, 0.0)
        assert seeded.last_memory_decision is None

    def test_query_returns_the_stamp_to_decide(self, tmp_path):
        phase = create_single_goal_400_phase()
        runner = EpisodeRunner(
            phase, SimulationConfig(seed=5, max_steps_per_episode=6),
            individual_id="agent-a",
        )
        mine = runner.observation_interface_signature()
        seeded, _ = _seeded_runner(tmp_path, signature=mine)
        episodes = seeded.query_episodic_memory()
        assert episodes[0]["interface_signature"] == mine
