"""ExperimentDashboard: visão geral, detalhes de geração/indivíduo, comparação e delegações."""

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_lab_observability import EXPERIMENT, _ObservabilityFixture  # noqa: E402

from neural_link_game.lab.dashboard import ExperimentDashboard  # noqa: E402


class DashboardTests(_ObservabilityFixture):
    def setUp(self) -> None:
        super().setUp()
        self.dashboard = ExperimentDashboard(self.repository)

    def test_overview_summarizes_latest_generation(self) -> None:
        rows = self.dashboard.overview()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["experiment_id"], EXPERIMENT)
        self.assertEqual(row["generation_count"], 1)
        self.assertEqual(row["population_size"], 2)
        self.assertEqual((row["best_score"], row["mean_score"]), (1.0, 0.5))
        self.assertEqual(row["diversity"], 0.1)

    def test_generation_detail_adds_counts(self) -> None:
        detail = self.dashboard.generation_detail(EXPERIMENT, 0)
        self.assertEqual(detail["generation"], 0)
        self.assertEqual(detail["event_counts"], {})
        self.assertEqual(detail["trajectory_count"], 0)
        self.assertEqual(detail["network_trace_count"], 6)

    def test_individual_detail_loads_episode_and_brain(self) -> None:
        detail = self.dashboard.individual_detail(EXPERIMENT, 0, "m2")
        self.assertEqual(detail["individual"]["member_id"], "m2")
        self.assertEqual(detail["episode"]["outcome"], "success")
        self.assertEqual(detail["brain"]["kind"], "neural_network")
        with self.assertRaises(KeyError):
            self.dashboard.individual_detail(EXPERIMENT, 0, "ghost")

    def test_history_and_compare_delegate_to_repository(self) -> None:
        history = self.dashboard.historical_series(EXPERIMENT)
        self.assertEqual(history, self.repository.history(EXPERIMENT))
        self.assertTrue(history)
        self.assertEqual(
            self.dashboard.compare([EXPERIMENT]), self.repository.compare([EXPERIMENT])
        )

    def test_weight_changes_and_brain_diff_delegate(self) -> None:
        changes = self.dashboard.weight_changes(EXPERIMENT, 0)
        self.assertIsInstance(changes, dict)
        diff = self.dashboard.brain_diff(
            EXPERIMENT, generation_a=0, member_a="m1", generation_b=0, member_b="m2")
        self.assertIsInstance(diff, dict)
        self.assertNotEqual(diff, {})

    def test_report_matches_observability_report(self) -> None:
        self.assertEqual(self.dashboard.report(EXPERIMENT)["provenance"]["name"], "Observabilidade")

    # ------------------------------------------------------------ helpers
    @property
    def _base(self) -> Path:
        return self.repository.root / EXPERIMENT

    def _write_generation(self, number: int, document: dict) -> None:
        (self._base / "generations" / f"{number:06d}.json").write_text(
            json.dumps(document), encoding="utf-8")

    def _add_generation_one(self) -> dict:
        document = json.loads((self._base / "generations" / "000000.json").read_text(encoding="utf-8"))
        document = copy.deepcopy(document)
        document.update({
            "generation": 1, "population_size": 5,
            "aggregate": {"best_score": 2.0, "mean_score": 1.5, "completion_rate": 0.25,
                          "survival_rate": 0.75, "new_discoveries": 3, "known_discoveries": 4},
            "diversity": {"mean_distance": 0.7},
        })
        self._write_generation(1, document)
        manifest_path = self._base / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["generations"] = [0, 1]
        manifest["latest_generation"] = 1
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return document

    # ------------------------------------------------------------ overview
    def test_overview_uses_last_generation_and_each_aggregate_field(self) -> None:
        self._add_generation_one()
        row = self.dashboard.overview()[0]
        self.assertEqual(row["generation_count"], 2)
        self.assertEqual(row["population_size"], 5)
        self.assertEqual((row["best_score"], row["mean_score"]), (2.0, 1.5))
        self.assertEqual((row["completion_rate"], row["survival_rate"]), (0.25, 0.75))
        self.assertEqual((row["new_discoveries"], row["known_discoveries"]), (3, 4))
        self.assertEqual(row["diversity"], 0.7)

    def test_overview_of_experiment_without_generations_uses_neutral_values(self) -> None:
        self.repository.create_experiment("empty-exp", name="Vazio", metadata={})
        row = next(item for item in self.dashboard.overview() if item["experiment_id"] == "empty-exp")
        self.assertEqual((row["generation_count"], row["population_size"]), (0, 0))
        self.assertEqual((row["new_discoveries"], row["known_discoveries"]), (0, 0))
        for key in ("best_score", "mean_score", "completion_rate", "survival_rate", "diversity"):
            self.assertIsNone(row[key], key)

    # ---------------------------------------------------- generation detail
    def test_generation_detail_counts_events_by_name_and_trajectories(self) -> None:
        document = json.loads((self._base / "generations" / "000000.json").read_text(encoding="utf-8"))
        document["individuals"][0]["discoveries"] = [
            {"name": "found_key"}, {"name": "found_key"}, {"payload": {}}]
        document["individuals"][0]["trajectory"] = [{"tick": 1, "x": 0.0, "y": 0.0}]
        self._write_generation(0, document)
        detail = self.dashboard.generation_detail(EXPERIMENT, 0)
        self.assertEqual(detail["event_counts"], {"found_key": 2, "unknown": 1})
        self.assertEqual(detail["trajectory_count"], 1)
        self.assertEqual(detail["network_trace_count"], 6)

    # ------------------------------------------------- discovery origins
    def test_discovery_origins_merge_occurrences_and_collective_records(self) -> None:
        def event(discovery_id, tick):
            payload = {"context_id": "c", "metadata": {"k": 1}}
            if discovery_id is not None:
                payload["discovery_id"] = discovery_id
            return {"name": "found", "tick": tick, "payload": payload}

        document0 = json.loads((self._base / "generations" / "000000.json").read_text(encoding="utf-8"))
        document0["individuals"][0]["discoveries"] = [event("d-a", 4)]
        self._write_generation(0, document0)
        document1 = self._add_generation_one()
        document1["individuals"][0]["discoveries"] = []  # cópia da geração 0: limpa antes
        document1["individuals"][1]["discoveries"] = [event("d-a", 9), event("d-b", 2), event(None, 1)]
        document1["knowledge_snapshot"] = "knowledge/k1.json"
        self._write_generation(1, document1)
        (self._base / "knowledge").mkdir(exist_ok=True)
        (self._base / "knowledge" / "k1.json").write_text(json.dumps({"discoveries": [
            {"discovery_id": "d-a", "record_id": "r1", "status": "validated", "confidence": 0.9},
            {"discovery_id": "d-c", "record_id": "r3", "status": "pending"},
        ]}), encoding="utf-8")

        origins = {item["discovery_id"]: item for item in self.dashboard.discovery_origins(EXPERIMENT)}
        self.assertEqual(list(origins), ["d-a", "d-b", "d-c", "unknown"])  # ordem alfabética
        a = origins["d-a"]
        self.assertEqual(a["occurrence_count"], 2)
        self.assertEqual(a["first_generation"], 0)
        self.assertEqual([(o["generation"], o["member_id"], o["tick"]) for o in a["occurrences"]],
                         [(0, "m1", 4), (1, "m2", 9)])
        self.assertEqual(a["occurrences"][0]["context_id"], "c")
        self.assertEqual(a["occurrences"][0]["metadata"], {"k": 1})
        self.assertEqual((a["collective_memory"]["record_id"], a["collective_memory"]["status"]), ("r1", "validated"))
        self.assertEqual(a["collective_memory"]["confidence"], 0.9)
        self.assertIsNone(origins["d-b"]["collective_memory"])
        self.assertEqual(origins["d-b"]["first_generation"], 1)
        only_collective = origins["d-c"]
        self.assertEqual((only_collective["occurrence_count"], only_collective["occurrences"]), (0, ()))
        self.assertIsNone(only_collective["first_generation"])
        self.assertEqual(only_collective["collective_memory"]["record_id"], "r3")
        self.assertEqual(origins["unknown"]["occurrence_count"], 1)

    # ------------------------------------------------ delegations (args)
    def test_delegations_forward_their_arguments(self) -> None:
        window = self.dashboard.observations(EXPERIMENT, 0, "m1", start_tick=2, limit=1)
        self.assertEqual((window["window"]["start_tick"], window["returned"], window["total_in_window"]), (2, 1, 2))
        activity = self.dashboard.neural_activity(EXPERIMENT, 0, "m1", start_tick=2, limit=1)
        self.assertEqual((activity["window"]["start_tick"], activity["returned"]), (2, 1))
        self.assertEqual(self.dashboard.replay_spec(EXPERIMENT, 0, "m2")["episode_id"], "ep-m2")
        self.assertEqual(self.dashboard.provenance(EXPERIMENT)["name"], "Observabilidade")
        self._add_generation_one()
        self.assertEqual(len(self.dashboard.weight_changes(EXPERIMENT, 0)["generations"]), 1)
        self.assertEqual(len(self.dashboard.weight_changes(EXPERIMENT)["generations"]), 2)
        same = self.dashboard.brain_diff(EXPERIMENT, generation_a=0, member_a="m1", generation_b=0, member_b="m1")
        other = self.dashboard.brain_diff(EXPERIMENT, generation_a=0, member_a="m1", generation_b=0, member_b="m2")
        self.assertEqual(same["changed_parameters"], 0)
        self.assertGreater(other["changed_parameters"], 0)
        self.assertEqual(other["b"]["member_id"], "m2")


if __name__ == "__main__":
    unittest.main()
