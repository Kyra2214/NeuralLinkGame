"""Módulo 25 — trajetória, estado final e repositórios legados (E1, F1, F2).

O registro canónico de episódio vencido expunha B exato — trajectory[-1]
e individual_state.final.position = objetivo — e a leitura canónica
(load_episode_record) não tocava neles; search()/export_json() devolviam
o record_json v1 cru (bypass do módulo 16); read_episode devolvia
documentos pré-envelope como estão. A correção redige a posição final na
escrita (v2) e na leitura (legados), com a mesma função — sem reescrever
arquivos históricos.
"""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import AccessClass
from neural_link_game.engine.recording import (
    load_episode_record,
    redacted_episode_document,
)
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.lab.replay import EpisodeReplay
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository
from neural_link_game.persistence.json_document import encode_document

SECRET_X = 137
SECRET_Y = 211
SECRET_DISTANCE = 307
GOAL_X = 300.0
GOAL_Y = 200.0


def _tmp_path():
    return Path(tempfile.mkdtemp())


def _assert_no_secret(text_or_obj):
    text = text_or_obj if isinstance(text_or_obj, str) else json.dumps(text_or_obj)
    assert "goal_distance" not in text
    assert str(SECRET_DISTANCE) not in text
    assert str(SECRET_X) not in text
    assert str(SECRET_Y) not in text


def _won_legacy_record_json():
    return encode_document("episode_record", 1, {
        "metadata": {"episode_id": "ep-1", "individual_id": "ind-1",
                     "phase_id": "p1", "phase_version": "1"},
        "events": [{
            "sequence": 1, "tick": 2, "name": "probe.secret",
            "payload": {"goal_distance": SECRET_DISTANCE,
                        "cell": {"x": SECRET_X, "y": SECRET_Y}},
            "access_class": "public",
        }],
        "observations": [], "actions": [], "network_traces": [],
        "trajectory": [
            {"tick": 0, "individual_id": "ind-1", "x": 10.0, "y": 20.0},
            {"tick": 1, "individual_id": "ind-1", "x": float(SECRET_X),
             "y": float(SECRET_Y)},
        ],
        "outcome": "success", "final_tick": 2,
        "individual_state": {
            "initial": None,
            "final": {"transform": {"position": {"x": float(SECRET_X),
                                                 "y": float(SECRET_Y)},
                                    "rotation_radians": 0.0,
                                    "scale": {"x": 1.0, "y": 1.0}}},
        },
    })


def _won_episode():
    phase = create_single_goal_400_phase()
    runner = EpisodeRunner(
        phase, SimulationConfig(seed=1), individual_id="manual-agent",
    )
    runner.world.set_transform_for(
        "manual-agent", Transform2D(position=Vector2(GOAL_X, GOAL_Y)),
        frozenset(AccessClass),
    )
    runner.step((0.0, 0.0))
    assert runner.status == "success"
    return runner.result()


class WonEpisodeRecordTests(unittest.TestCase):
    def test_write_redacts_final_point_and_position(self) -> None:
        result = _won_episode()
        # O resultado AO VIVO mantém a trajetória integral — é o dado do
        # runner, lado do avaliador. O que é redigido é o ARQUIVO.
        self.assertEqual(result.trajectory[-1], Vector2(GOAL_X, GOAL_Y))
        stored = json.loads(result.record_json)["payload"]
        self.assertEqual(stored["outcome"], "success")
        # O último ponto (B) sumiu; o caminho até lá fica.
        self.assertEqual(
            stored["trajectory"],
            [{"tick": 0, "individual_id": "manual-agent",
              "x": 0.5, "y": 200.0}],
        )
        self.assertNotIn("300.0", json.dumps(stored["trajectory"]))
        self.assertEqual(
            stored["individual_state"]["final"]["transform"]["position"],
            {"redacted": True},
        )
        # O resto do estado final fica (rotação, escala, cérebro, score).
        final = stored["individual_state"]["final"]
        self.assertIn("rotation_radians", final["transform"])
        self.assertIn("brain_id", final)
        self.assertEqual(
            stored["redaction"],
            {"trajectory_final_redacted": True,
             "final_position_redacted": True},
        )

    def test_read_of_won_legacy_record_redacts_and_marks(self) -> None:
        view = load_episode_record(_won_legacy_record_json())
        self.assertEqual(view["events"][0]["payload"], {"redacted": True})
        self.assertEqual(
            view["trajectory"],
            [{"tick": 0, "individual_id": "ind-1", "x": 10.0, "y": 20.0}],
        )
        self.assertEqual(
            view["individual_state"]["final"]["transform"]["position"],
            {"redacted": True},
        )
        self.assertTrue(view["redaction"]["legacy_unredacted"])
        self.assertTrue(view["redaction"]["events_redacted_on_read"])
        self.assertTrue(view["redaction"]["trajectory_final_redacted"])
        self.assertTrue(view["redaction"]["final_position_redacted"])
        _assert_no_secret(view)

    def test_read_is_idempotent_for_won_records(self) -> None:
        first = load_episode_record(_won_legacy_record_json())
        second = load_episode_record(json.dumps({
            "kind": "episode_record", "schema_version": 2, "payload": first,
        }))
        self.assertEqual(second, first)
        self.assertEqual(len(second["trajectory"]), 1)

    def test_non_won_episode_keeps_trajectory_and_final_position(self) -> None:
        record = json.loads(_won_legacy_record_json())
        record["payload"]["outcome"] = "timeout"
        record["payload"]["events"] = []
        view = load_episode_record(json.dumps(record))
        self.assertEqual(len(view["trajectory"]), 2)
        self.assertEqual(
            view["trajectory"][-1],
            {"tick": 1, "individual_id": "ind-1", "x": 137.0, "y": 211.0},
        )
        self.assertEqual(
            view["individual_state"]["final"]["transform"]["position"],
            {"x": 137.0, "y": 211.0},
        )
        # A marca de legado existe (o registro é v1), mas sem redação
        # de posição: nada de trajectory_final/final_position.
        self.assertTrue(view["redaction"]["legacy_unredacted"])
        self.assertNotIn("trajectory_final_redacted", view["redaction"])
        self.assertNotIn("final_position_redacted", view["redaction"])

    def test_unknown_outcome_fails_closed(self) -> None:
        record = json.loads(_won_legacy_record_json())
        del record["payload"]["outcome"]
        view = load_episode_record(json.dumps(record))
        self.assertEqual(len(view["trajectory"]), 1)
        self.assertEqual(
            view["individual_state"]["final"]["transform"]["position"],
            {"redacted": True},
        )

    def test_won_record_keeps_actions_for_replay(self) -> None:
        # A redação na escrita só toca trajetória/estado final: as ações
        # (o que o replay usa) viajam intactas.
        result = _won_episode()
        stored = json.loads(result.record_json)["payload"]
        self.assertEqual(len(stored["actions"]), 1)
        self.assertEqual(stored["actions"][0]["values"], [0.0, 0.0])
        self.assertEqual(stored["actions"][0]["tick"], 1)

    def test_replay_still_works_after_redaction(self) -> None:
        # Episódio comum (timeout): o replay reproduz a partir do registro
        # e a trajetória ao vivo continua a casar.
        phase = create_single_goal_400_phase()
        runner = EpisodeRunner(
            phase, SimulationConfig(seed=5, max_steps_per_episode=6),
            individual_id="agent-a",
        )
        while runner.status == "running":
            runner.step((0.5, 0.25))
        episode = runner.result()
        replayed = EpisodeReplay().replay(
            episode.record_json, phase,
            original_trajectory=[
                {"x": point.x, "y": point.y} for point in episode.trajectory
            ],
        )
        self.assertEqual(replayed.replay.status, "timeout")
        self.assertIs(replayed.trajectory_matches, True)


class RepositoryReadTests(unittest.TestCase):
    def _saved_repo(self):
        tmp = _tmp_path()
        repo = EpisodeMemoryRepository(tmp / "episodes.sqlite3")

        class _Result:
            status = "success"
            score = 0
            final_tick = 2
            metrics = {}
            experience = {}
            record_json = _won_legacy_record_json()
            initial_state = {}
            final_state = {"transform": {"position": {"x": 137.0, "y": 211.0}}}

        repo.save_episode(
            episode_id="ep-1", individual_id="ind-1", generation=0,
            phase_id="p1", phase_revision="1", result=_Result(),
        )
        return tmp, repo

    def test_search_returns_redacted_view_and_keeps_stored_bytes(self) -> None:
        tmp, repo = self._saved_repo()
        (item,) = repo.search(individual_id="ind-1")
        _assert_no_secret(item["record_json"])
        view = json.loads(item["record_json"])["payload"]
        self.assertEqual(len(view["trajectory"]), 1)
        self.assertEqual(
            view["individual_state"]["final"]["transform"]["position"],
            {"redacted": True},
        )
        self.assertEqual(
            item["final_state"]["transform"]["position"], {"redacted": True},
        )
        # Os bytes armazenados NÃO foram reescritos (append-only).
        conn = sqlite3.connect(tmp / "episodes.sqlite3")
        stored = conn.execute(
            "SELECT record_json, final_state_json FROM individual_episodes"
        ).fetchone()
        conn.close()
        self.assertIn("goal_distance", stored[0])
        self.assertIn("137.0", stored[1])

    def test_export_json_returns_redacted_view(self) -> None:
        _, repo = self._saved_repo()
        exported = json.loads(repo.export_json(individual_id="ind-1"))
        (item,) = exported["episodes"]
        _assert_no_secret(item["record_json"])
        _assert_no_secret(item["final_state"])
        view = json.loads(item["record_json"])["payload"]
        self.assertEqual(len(view["trajectory"]), 1)

    def test_search_leaves_non_envelope_record_json_untouched(self) -> None:
        tmp = _tmp_path()
        repo = EpisodeMemoryRepository(tmp / "ep.sqlite3")

        class _Result:
            status = "completed"
            score = 0
            final_tick = 1
            metrics = {}
            experience = {}
            record_json = '{"a":1}'
            initial_state = {"x": 0.0}
            final_state = {"x": 1.0}

        repo.save_episode(
            episode_id="ep-1", individual_id="ind-1", generation=0,
            phase_id="p1", phase_revision="1", result=_Result(),
        )
        (item,) = repo.search()
        self.assertEqual(item["record_json"], '{"a":1}')
        self.assertEqual(item["final_state"], {"x": 1.0})


class PreEnvelopeDocumentTests(unittest.TestCase):
    def _pre_doc(self):
        return {
            "events": [{
                "sequence": 1, "tick": 2, "name": "probe.secret",
                "payload": {"goal_distance": SECRET_DISTANCE,
                            "cell": {"x": SECRET_X, "y": SECRET_Y}},
                "access_class": "public",
            }],
            "trajectory": [
                {"tick": 0, "individual_id": "ind-1", "x": 10.0, "y": 20.0},
                {"tick": 1, "individual_id": "ind-1", "x": 137.0, "y": 211.0},
            ],
            "outcome": "success",
            "individual_state": {
                "initial": None,
                "final": {"transform": {"position": {"x": 137.0, "y": 211.0}}},
            },
        }

    def test_read_episode_redacts_pre_envelope_document(self) -> None:
        tmp = _tmp_path()
        repo = ExperimentRepository(tmp)
        repo.create_experiment("exp-pre", name="N", metadata={})
        path = repo.root / "exp-pre" / "episodes" / "ep-pre.json"
        path.write_text(json.dumps(self._pre_doc()), encoding="utf-8")
        got = repo.read_episode("exp-pre", "ep-pre")
        self.assertEqual(got["events"][0]["payload"], {"redacted": True})
        self.assertEqual(len(got["trajectory"]), 1)
        self.assertEqual(
            got["individual_state"]["final"]["transform"]["position"],
            {"redacted": True},
        )
        self.assertTrue(got["redaction"]["legacy_unredacted"])
        _assert_no_secret(got)
        # O arquivo em disco não foi reescrito pela leitura.
        self.assertIn("goal_distance", path.read_text(encoding="utf-8"))

    def test_export_episode_json_exports_redacted_view(self) -> None:
        tmp = _tmp_path()
        repo = ExperimentRepository(tmp)
        repo.create_experiment("exp-pre", name="N", metadata={})
        path = repo.root / "exp-pre" / "episodes" / "ep-pre.json"
        path.write_text(json.dumps(self._pre_doc()), encoding="utf-8")
        dest = tmp / "exported.json"
        repo.export_episode_json("exp-pre", "ep-pre", dest)
        exported = json.loads(dest.read_text(encoding="utf-8"))
        _assert_no_secret(exported)

    def test_opaque_non_episode_document_still_returned_as_is(self) -> None:
        opaque = {"payload": {"events": [{"payload": {
            "goal_distance": SECRET_DISTANCE,
            "cell": {"x": SECRET_X, "y": SECRET_Y},
        }}]}, "x": 1}
        self.assertEqual(redacted_episode_document(opaque), opaque)


if __name__ == "__main__":
    unittest.main()
