"""Observabilidade do laboratório (Fase 19): consultas somente leitura sobre experimentos gravados."""

import json
import tempfile
import unittest
from pathlib import Path

from neural_link_game.lab import observability
from neural_link_game.lab.dashboard import ExperimentDashboard
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.service.core_service import CoreService

EXPERIMENT = "obs-exp"
NETWORK_CONFIG = {
    "input_size": 2,
    "hidden_layers": [2],
    "output_size": 2,
    "hidden_activation": "tanh",
    "output_activation": "tanh",
}


def _brain(offset: float) -> dict:
    return {
        "kind": "neural_network",
        "schema_version": 1,
        "config": dict(NETWORK_CONFIG),
        "seed": 1,
        "weights": [
            [[0.1 + offset, 0.2], [0.3, 0.4]],
            [[0.5, 0.6], [0.7, 0.8 + offset]],
        ],
        "biases": [[0.0, 0.0], [0.0, 0.0]],
    }


def _episode(episode_id: str, *, actions: int = 3, sha: str | None = "abc123") -> dict:
    metadata = {
        "episode_id": episode_id,
        "phase_id": "fase-a",
        "phase_version": "1",
        "seed": 7,
        "experiment_seed": 11,
        "code_version": "0.1.0",
        "knowledge_version": "kv-1",
    }
    if sha is not None:
        metadata["phase_sha256"] = sha
    return {
        "metadata": metadata,
        "observations": [
            {"tick": tick, "individual_id": "ind", "values": [0.1 * tick, 0.5]}
            for tick in range(1, 4)
        ],
        "trajectory": [
            {"tick": tick, "individual_id": "ind", "x": float(tick), "y": 10.0 - tick}
            for tick in (3, 0, 1, 2)
        ],
        "outcome": "success",
        "actions": [
            {"tick": tick, "individual_id": "ind", "values": [1.0, 0.0]}
            for tick in range(1, actions + 1)
        ],
        "network_traces": [
            {
                "tick": tick,
                "individual_id": "ind",
                "trace": {
                    "inputs": [0.1 * tick, 0.5],
                    "pre_activations": [[0.2, -0.2], [0.4, -0.4]],
                    "activations": [[0.5 * tick, -0.5], [0.25, -0.25]],
                    "outputs": [0.25, -0.25],
                },
            }
            for tick in range(1, 4)
        ],
    }


class _ObservabilityFixture(unittest.TestCase):
    """Grava à mão um experimento mínimo (sem executar o coordenador)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.repository = ExperimentRepository(self.root)
        self.repository.create_experiment(
            EXPERIMENT,
            name="Observabilidade",
            metadata={
                "code_version": "0.1.0",
                "knowledge_version": "kv-1",
                "phase": {"phase_id": "fase-a", "revision": 1, "sha256": "abc123"},
                "simulation": {"seed": 11},
            },
        )
        base = self.root / "experiments" / EXPERIMENT
        for member, offset in (("m1", 0.0), ("m2", 0.05)):
            (base / "brains" / f"{member}.json").write_text(
                json.dumps(_brain(offset)), encoding="utf-8"
            )
            (base / "episodes" / f"ep-{member}.json").write_text(
                json.dumps({"payload": _episode(f"ep-{member}")}), encoding="utf-8"
            )
        individuals = [
            {
                "member_id": member,
                "brain_id": member,
                "network_config": dict(NETWORK_CONFIG),
                "episode_record": f"episodes/ep-{member}.json",
                "brain_snapshot": f"brains/{member}.json",
                "discoveries": [],
                "trajectory": [],
                "network_trace_count": 3,
                "new_discoveries": 0,
                "known_discoveries": 0,
            }
            for member in ("m1", "m2")
        ]
        generation = {
            "generation": 0,
            "code_version": "0.1.0",
            "knowledge_versions": ["kv-1"],
            "phase_ids": ["fase-a"],
            "phase_revisions": [1],
            "seed": 11,
            "population_size": 2,
            "individuals": individuals,
            "offspring_weight_deltas": [
                {
                    "child_member_id": "c1",
                    "parent_member_id": "m1",
                    "changed_parameters": 4,
                    "mean_absolute_delta": 0.02,
                    "maximum_absolute_delta": 0.05,
                },
                {
                    "child_member_id": "c2",
                    "parent_member_id": "m2",
                    "changed_parameters": 2,
                    "mean_absolute_delta": 0.04,
                    "maximum_absolute_delta": 0.09,
                },
            ],
            "aggregate": {
                "best_score": 1.0,
                "mean_score": 0.5,
                "completion_rate": 0.0,
                "survival_rate": 1.0,
                "new_discoveries": 0,
                "known_discoveries": 0,
            },
            "diversity": {"mean_distance": 0.1},
        }
        (base / "generations" / "000000.json").write_text(
            json.dumps(generation), encoding="utf-8"
        )
        manifest_path = base / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["generations"] = [0]
        manifest["latest_generation"] = 0
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")



class LabObservabilityTests(_ObservabilityFixture):
    def test_observations_window_and_truncation(self) -> None:
        full = observability.episode_observations(self.repository, EXPERIMENT, 0, "m1")
        self.assertEqual(full["total_in_window"], 3)
        self.assertEqual(full["observation_size"], 2)
        self.assertFalse(full["truncated"])
        window = observability.episode_observations(
            self.repository, EXPERIMENT, 0, "m1", start_tick=2, end_tick=3, limit=1
        )
        self.assertEqual([item["tick"] for item in window["observations"]], [2])
        self.assertEqual(window["total_in_window"], 2)
        self.assertTrue(window["truncated"])

    def test_trajectory_is_sorted_with_bounds_and_outcome(self) -> None:
        result = observability.trajectory(self.repository, EXPERIMENT, 0, "m1")
        self.assertEqual([p["tick"] for p in result["points"]], [0, 1, 2, 3])
        self.assertEqual(result["bounds"], {"min_x": 0.0, "max_x": 3.0, "min_y": 7.0, "max_y": 10.0})
        self.assertEqual(result["outcome"], "success")
        self.assertFalse(result["truncated"])

    def test_trajectory_downsamples_keeping_first_and_last_point(self) -> None:
        result = observability.trajectory(self.repository, EXPERIMENT, 0, "m1", limit=2)
        self.assertEqual([p["tick"] for p in result["points"]], [0, 3])
        self.assertEqual(result["total_in_window"], 4)
        self.assertTrue(result["truncated"])
        # Os limites cobrem a janela inteira, não só os pontos devolvidos.
        self.assertEqual(result["bounds"]["min_y"], 7.0)

    def test_trajectory_respects_start_tick(self) -> None:
        window = observability.trajectory(self.repository, EXPERIMENT, 0, "m1", start_tick=2)
        self.assertEqual([p["tick"] for p in window["points"]], [2, 3])

    def test_sensor_layout_absent_in_old_records_is_none(self) -> None:
        full = observability.episode_observations(self.repository, EXPERIMENT, 0, "m1")
        self.assertIsNone(full["sensor_layout"])

    def test_sensor_layout_labels_blocks_with_start_and_checks_total(self) -> None:
        record = {"metadata": {"sensor_layout": [
            {"name": "goal_vector", "output_size": 1},
            {"name": "contact", "output_size": 1},
        ]}}
        self.assertEqual(
            observability._sensor_layout(record, 2),
            [{"name": "goal_vector", "start": 0, "output_size": 1},
             {"name": "contact", "start": 1, "output_size": 1}],
        )
        # Soma diferente do vetor gravado (máscara, codec): sem rótulo em vez de rótulo errado.
        self.assertIsNone(observability._sensor_layout(record, 3))
        self.assertIsNone(observability._sensor_layout({"metadata": {"sensor_layout": [{"name": 1}]}}, 0))
        self.assertIsNone(observability._sensor_layout({"metadata": {"sensor_layout": "x"}}, 2))

    def test_invalid_window_and_unknown_member_are_rejected(self) -> None:
        with self.assertRaises(KeyError):
            observability.episode_observations(self.repository, EXPERIMENT, 0, "inexistente")
        with self.assertRaises(ValueError):
            observability.neural_activity(
                self.repository, EXPERIMENT, 0, "m1", start_tick=5, end_tick=2
            )
        with self.assertRaises(ValueError):
            observability.neural_activity(self.repository, EXPERIMENT, 0, "m1", limit=0)

    def test_neural_activity_returns_layers_and_summary(self) -> None:
        result = observability.neural_activity(self.repository, EXPERIMENT, 0, "m1")
        self.assertEqual(result["returned"], 3)
        self.assertEqual(result["network_config"]["hidden_layers"], [2])
        self.assertEqual(result["traces"][0]["outputs"], [0.25, -0.25])
        self.assertEqual(len(result["layer_summary"]), 2)
        self.assertEqual(result["layer_summary"][0]["samples"], 6)
        self.assertAlmostEqual(result["layer_summary"][1]["mean_absolute_activation"], 0.25)

    def test_weight_changes_summary_and_detail(self) -> None:
        summary = observability.weight_changes(self.repository, EXPERIMENT)
        row = summary["generations"][0]
        self.assertEqual(row["offspring_pairs"], 2)
        self.assertAlmostEqual(row["mean_absolute_delta"], 0.03)
        self.assertEqual(row["maximum_absolute_delta"], 0.09)
        self.assertEqual(row["deltas"], [])
        detail = observability.weight_changes(self.repository, EXPERIMENT, 0)
        self.assertEqual(len(detail["generations"][0]["deltas"]), 2)
        with self.assertRaises(KeyError):
            observability.weight_changes(self.repository, EXPERIMENT, 9)

    def test_brain_diff_is_zero_for_same_and_positive_for_different(self) -> None:
        same = observability.brain_diff(
            self.repository, EXPERIMENT,
            generation_a=0, member_a="m1", generation_b=0, member_b="m1",
        )
        self.assertEqual(same["changed_parameters"], 0)
        different = observability.brain_diff(
            self.repository, EXPERIMENT,
            generation_a=0, member_a="m1", generation_b=0, member_b="m2",
        )
        self.assertEqual(different["changed_parameters"], 2)
        self.assertEqual(len(different["layers"]), 2)
        self.assertGreater(different["layers"][0]["maximum_absolute_delta"], 0.0)

    def test_provenance_lists_versions_and_parameters(self) -> None:
        result = observability.provenance(self.repository, EXPERIMENT)
        self.assertEqual(result["code_version"], "0.1.0")
        self.assertEqual(result["knowledge_version"], "kv-1")
        self.assertEqual(result["phase"]["sha256"], "abc123")
        self.assertEqual(result["generations"][0]["knowledge_versions"], ["kv-1"])

    def test_replay_spec_reports_replayable_episode(self) -> None:
        spec = observability.replay_spec(self.repository, EXPERIMENT, 0, "m1")
        self.assertTrue(spec["replayable"])
        self.assertEqual(spec["seed"], 7)
        self.assertEqual(spec["phase_id"], "fase-a")
        self.assertEqual(spec["phase_revision"], "1")
        self.assertEqual(spec["phase_sha256"], "abc123")
        self.assertEqual(spec["action_count"], 3)

    def test_replay_spec_flags_missing_ticks(self) -> None:
        path = self.root / "experiments" / EXPERIMENT / "episodes" / "ep-m1.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["payload"]["actions"] = [
            item for item in document["payload"]["actions"] if item["tick"] != 2
        ]
        path.write_text(json.dumps(document), encoding="utf-8")
        spec = observability.replay_spec(self.repository, EXPERIMENT, 0, "m1")
        self.assertFalse(spec["replayable"])
        self.assertTrue(spec["reasons"])

    def test_report_and_export_are_serializable(self) -> None:
        report = observability.build_report(self.repository, EXPERIMENT)
        json.dumps(report)
        self.assertEqual(report["kind"], "experiment_report")
        self.assertEqual(report["history"]["generations"], [0])
        destination = self.root / "saida" / "relatorio.json"
        path = observability.export_report(self.repository, EXPERIMENT, destination)
        self.assertEqual(path, destination.resolve())
        stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(stored["provenance"]["name"], "Observabilidade")

    def test_dashboard_delegates_to_observability(self) -> None:
        dashboard = ExperimentDashboard(self.repository)
        self.assertEqual(dashboard.observations(EXPERIMENT, 0, "m1")["returned"], 3)
        self.assertEqual(dashboard.neural_activity(EXPERIMENT, 0, "m1")["returned"], 3)
        self.assertEqual(dashboard.provenance(EXPERIMENT)["code_version"], "0.1.0")
        self.assertTrue(dashboard.replay_spec(EXPERIMENT, 0, "m1")["replayable"])

    def test_snapshot_path_outside_experiment_is_rejected(self) -> None:
        path = self.root / "experiments" / EXPERIMENT / "generations" / "000000.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["individuals"][0]["brain_snapshot"] = "../../../fora.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(ValueError):
            observability.brain_diff(
                self.repository, EXPERIMENT,
                generation_a=0, member_a="m1", generation_b=0, member_b="m2",
            )


class LabObservabilityServiceTests(_ObservabilityFixture):
    """Reaproveita o mesmo experimento gravado e consulta pela fronteira JSON do serviço."""

    def setUp(self) -> None:
        super().setUp()
        self.service = CoreService(self.root)

    def test_service_methods_are_registered(self) -> None:
        methods = self.service.handle("api.info")["result"]["methods"]
        for name in (
            "experiments.observations", "experiments.neural_activity",
            "experiments.weight_changes", "experiments.brain_diff",
            "experiments.provenance", "experiments.replay_spec",
            "experiments.report", "experiments.export_report",
        ):
            self.assertIn(name, methods)

    def test_service_queries_return_ok_replies(self) -> None:
        params = {"experiment_id": EXPERIMENT, "generation": 0, "member_id": "m1"}
        observations = self.service.handle("experiments.observations", {**params, "limit": 2})
        self.assertTrue(observations["ok"])
        self.assertEqual(observations["result"]["returned"], 2)
        activity = self.service.handle("experiments.neural_activity", params)
        self.assertEqual(activity["result"]["returned"], 3)
        weights = self.service.handle("experiments.weight_changes", {"experiment_id": EXPERIMENT})
        self.assertEqual(weights["result"]["generations"][0]["offspring_pairs"], 2)
        diff = self.service.handle("experiments.brain_diff", {
            "experiment_id": EXPERIMENT, "generation_a": 0, "member_a": "m1",
            "generation_b": 0, "member_b": "m2",
        })
        self.assertEqual(diff["result"]["changed_parameters"], 2)
        spec = self.service.handle("experiments.replay_spec", params)
        self.assertTrue(spec["result"]["replayable"])

    def test_service_rejects_bad_parameters_without_raising(self) -> None:
        reply = self.service.handle(
            "experiments.observations",
            {"experiment_id": EXPERIMENT, "generation": 0, "member_id": "m1", "limit": 0},
        )
        self.assertFalse(reply["ok"])
        reply = self.service.handle("experiments.observations", {"experiment_id": "../x"})
        self.assertFalse(reply["ok"])

    def test_service_trajectory_returns_points_and_rejects_bad_limit(self) -> None:
        reply = self.service.handle(
            "experiments.trajectory", {"experiment_id": EXPERIMENT, "generation": 0, "member_id": "m1"}
        )
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["result"]["returned"], 4)
        bad = self.service.handle("experiments.trajectory", {"experiment_id": EXPERIMENT, "member_id": "m1", "limit": 0})
        self.assertFalse(bad["ok"])

    def test_service_compare_returns_history_per_experiment(self) -> None:
        reply = self.service.handle("experiments.compare", {"experiment_ids": [EXPERIMENT]})
        self.assertTrue(reply["ok"])
        item = reply["result"]["experiments"][0]
        self.assertEqual(item["experiment_id"], EXPERIMENT)
        self.assertEqual(item["history"]["generations"], [0])
        self.assertFalse(self.service.handle("experiments.compare", {"experiment_ids": []})["ok"])
        self.assertFalse(self.service.handle("experiments.compare", {"experiment_ids": ["../x"]})["ok"])

    def test_service_replay_fails_cleanly_when_phase_is_missing(self) -> None:
        reply = self.service.handle(
            "experiments.replay",
            {"experiment_id": EXPERIMENT, "generation": 0, "member_id": "m1"},
        )
        self.assertFalse(reply["ok"])

    def test_run_replay_rejects_non_replayable_record(self) -> None:
        path = self.root / "experiments" / EXPERIMENT / "episodes" / "ep-m1.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["payload"]["actions"] = []
        path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(ValueError):
            observability.run_replay(self.repository, EXPERIMENT, 0, "m1", phase=None)

    def test_service_members_lists_latest_generation_by_default(self) -> None:
        reply = self.service.handle("experiments.members", {"experiment_id": EXPERIMENT})
        self.assertTrue(reply["ok"])
        result = reply["result"]
        self.assertEqual(result["generation"], 0)
        self.assertEqual([item["member_id"] for item in result["members"]], ["m1", "m2"])
        self.assertEqual(result["members"][0]["network_trace_count"], 3)
        missing = self.service.handle("experiments.members", {"experiment_id": EXPERIMENT, "generation": 5})
        self.assertFalse(missing["ok"])

    def test_service_export_writes_inside_project(self) -> None:
        reply = self.service.handle("experiments.export_report", {"experiment_id": EXPERIMENT})
        self.assertTrue(reply["ok"])
        path = Path(reply["result"]["path"])
        self.assertEqual(path.parent, (self.root / "exports").resolve())
        self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
