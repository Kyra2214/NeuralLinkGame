"""Testes da fachada de serviço (Fase 24). Reservados à validação final."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository
from neural_link_game.service import API_VERSION, CoreService


class CoreServiceTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        self.phase = create_simple_route_phase()
        FilePhaseRepository(self.root).save(self.phase)
        self.service = CoreService(self.root)

    def test_api_info_and_phase_listing(self):
        info = self.service.handle("api.info")
        self.assertTrue(info["ok"])
        self.assertEqual(info["result"]["api_version"], API_VERSION)
        self.assertIn("experiments.run_generation", info["result"]["methods"])
        listing = self.service.handle("phases.list")
        self.assertIn(self.phase.phase_id, listing["result"]["phase_ids"])

    def test_errors_never_escape_as_exceptions(self):
        self.assertFalse(self.service.handle("nao.existe")["ok"])
        self.assertFalse(self.service.handle("experiments.create", {})["ok"])
        self.assertFalse(self.service.handle("experiments.create", [])["ok"])
        bad = self.service.handle("experiments.status", {"experiment_id": "../fora"})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["error"]["type"], "ValueError")

    def test_json_bridge_round_trip(self):
        reply = json.loads(self.service.handle_json(json.dumps({"method": "api.info"})))
        self.assertTrue(reply["ok"])
        invalid = json.loads(self.service.handle_json("{ não é json"))
        self.assertFalse(invalid["ok"])
        wrong_shape = json.loads(self.service.handle_json("[1, 2]"))
        self.assertFalse(wrong_shape["ok"])

    def test_unknown_budget_field_is_rejected(self):
        reply = self.service.handle("experiments.create", {
            "experiment_id": "exp-budget",
            "phase_id": self.phase.phase_id,
            "budget": {"campo_inexistente": 1},
        })
        self.assertFalse(reply["ok"])
        self.assertIn("campo_inexistente", reply["error"]["message"])

    def test_create_run_one_generation_and_finish(self):
        created = self.service.handle("experiments.create", {
            "experiment_id": "execucao-a",
            "phase_id": self.phase.phase_id,
            "population_size": 4,
            "seed": 3,
            "max_steps_per_episode": 30,
        })
        self.assertTrue(created["ok"], created)
        self.assertEqual(created["result"]["generation"], 0)
        for database in (
            self.root / "runs" / "execucao-a" / "collective.sqlite3",
            self.root / "runs" / "execucao-a" / "experience-deposit.sqlite3",
        ):
            with sqlite3.connect(database) as db:
                self.assertEqual(
                    db.execute(
                        "SELECT value FROM experiment_metadata WHERE key='experiment_id'"
                    ).fetchone(),
                    ("execucao-a",),
                )
        duplicate = self.service.handle("experiments.create", {
            "experiment_id": "execucao-a", "phase_id": self.phase.phase_id,
        })
        self.assertFalse(duplicate["ok"])

        ran = self.service.handle("experiments.run_generation", {"experiment_id": "execucao-a"})
        self.assertTrue(ran["ok"], ran)
        self.assertEqual(ran["result"]["generation"], 1)
        self.assertEqual(ran["result"]["generations_run"], 1)
        cycle = ran["result"]["cycle"]
        self.assertEqual(cycle["population_size"], 4)
        json.dumps(ran)  # tudo precisa ser serializável

        history = self.service.handle("experiments.history", {"experiment_id": "execucao-a"})
        self.assertTrue(history["ok"], history)
        self.assertEqual(len(history["result"]["generations"]), 1)

        finished = self.service.handle("experiments.finish", {"experiment_id": "execucao-a"})
        self.assertTrue(finished["ok"], finished)
        status = self.service.handle("experiments.status", {"experiment_id": "execucao-a"})
        self.assertFalse(status["result"]["active"])
        self.assertEqual(status["result"]["status"], "completed")


    def test_delete_experiment_removes_only_its_own_documents(self):
        for experiment_id in ("exp-apagar", "exp-preservar"):
            created = self.service.handle("experiments.create", {
                "experiment_id": experiment_id,
                "phase_id": self.phase.phase_id,
                "population_size": 2,
                "seed": 7,
                "max_steps_per_episode": 10,
            })
            self.assertTrue(created["ok"], created)
            finished = self.service.handle("experiments.finish", {
                "experiment_id": experiment_id,
            })
            self.assertTrue(finished["ok"], finished)

        deleted = self.service.handle("experiments.delete", {
            "experiment_id": "exp-apagar",
        })
        self.assertTrue(deleted["ok"], deleted)
        self.assertFalse((self.root / "experiments" / "exp-apagar").exists())
        self.assertFalse((self.root / "runs" / "exp-apagar").exists())
        self.assertTrue((self.root / "experiments" / "exp-preservar" / "manifest.json").is_file())
        self.assertTrue((self.root / "runs" / "exp-preservar").is_dir())
        listed = self.service.handle("experiments.list")
        self.assertEqual(
            [item["experiment_id"] for item in listed["result"]["experiments"]],
            ["exp-preservar"],
        )

    def test_active_experiment_cannot_be_deleted(self):
        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-ativo",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 9,
            "max_steps_per_episode": 10,
        })
        self.assertTrue(created["ok"], created)
        deleted = self.service.handle("experiments.delete", {
            "experiment_id": "exp-ativo",
        })
        self.assertFalse(deleted["ok"])
        self.assertTrue((self.root / "experiments" / "exp-ativo" / "manifest.json").is_file())


    def test_resume_from_new_service_instance(self):
        self.service.handle("experiments.create", {
            "experiment_id": "exp-resume", "phase_id": self.phase.phase_id,
            "population_size": 4, "seed": 5, "max_steps_per_episode": 30,
        })
        self.service.handle("experiments.run_generation", {"experiment_id": "exp-resume"})

        restarted = CoreService(self.root)  # simula o app encerrado pelo sistema
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": "exp-resume", "phase_id": self.phase.phase_id, "seed": 5,
        })
        self.assertTrue(resumed["ok"], resumed)
        self.assertEqual(resumed["result"]["generation"], 1)
        again = restarted.handle("experiments.run_generation", {"experiment_id": "exp-resume"})
        self.assertTrue(again["ok"], again)
        self.assertEqual(again["result"]["generation"], 2)

    def test_managed_episode_memory_preserves_experiment_through_run_and_resume(self):
        experiment_id = "episodic-exp-a"
        created = self.service.handle("experiments.create", {
            "experiment_id": experiment_id,
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 17,
            "max_steps_per_episode": 10,
        })
        self.assertTrue(created["ok"], created)
        coordinator = self.service._sessions[experiment_id].coordinator
        repository = coordinator.episode_memory
        self.assertIsNotNone(repository)
        self.assertEqual(repository.experiment_id, experiment_id)
        self.assertIs(repository, self.service._sessions[experiment_id].coordinator.episode_memory)

        first = self.service.handle("experiments.run_generation", {"experiment_id": experiment_id})
        self.assertTrue(first["ok"], first)
        path = self.root / "runs" / experiment_id / "episode-memory.sqlite3"
        reopened = EpisodeMemoryRepository(path, experiment_id=experiment_id)
        initial_records = reopened.search()
        self.assertEqual(len(initial_records), 2)
        self.assertEqual({item["experiment_id"] for item in initial_records}, {experiment_id})
        with self.assertRaisesRegex(ValueError, "outro experiment_id"):
            EpisodeMemoryRepository(path, experiment_id="episodic-exp-b").search()

        restarted = CoreService(self.root)
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": experiment_id,
            "phase_id": self.phase.phase_id,
            "seed": 17,
        })
        self.assertTrue(resumed["ok"], resumed)
        restored_coordinator = restarted._sessions[experiment_id].coordinator
        self.assertEqual(restored_coordinator.episode_memory.experiment_id, experiment_id)
        restored_population = restarted._sessions[experiment_id].population
        self.assertEqual(restored_population.metadata["experiment_id"], experiment_id)
        self.assertTrue(all(member.episode.experiment_id == experiment_id for member in restored_population.members))

        second = restarted.handle("experiments.run_generation", {"experiment_id": experiment_id})
        self.assertTrue(second["ok"], second)
        reopened_after_reproduction = EpisodeMemoryRepository(path, experiment_id=experiment_id)
        all_records = reopened_after_reproduction.search()
        self.assertEqual(len(all_records), 4)
        self.assertEqual({item["experiment_id"] for item in all_records}, {experiment_id})

    def test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace(self):
        experiment_id = "world-knowledge-exp-a"
        database_path = self.root / "runs" / experiment_id / "world-knowledge.sqlite3"
        database_path.parent.mkdir(parents=True)
        legacy = WorldKnowledgeMemory(database_path)
        message_id = legacy.publish_message(
            map_id="legacy-map", sender_id="legacy-agent", generation=0,
            episode_id="legacy-episode", tick=3, message_type="observation",
            payload={"finding": "must survive"},
        )
        legacy.close()

        created = self.service.handle("experiments.create", {
            "experiment_id": experiment_id,
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 19,
            "max_steps_per_episode": 10,
        })
        self.assertTrue(created["ok"], created)
        memory = self.service._sessions[experiment_id].world_knowledge
        self.assertIsNotNone(memory)
        self.assertEqual(memory.experiment_id, experiment_id)
        self.assertEqual(
            [message["message_id"] for message in memory.read_messages(
                map_id="legacy-map", reader_id="reader"
            )],
            [message_id],
        )
        with sqlite3.connect(database_path) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
                ).fetchone(),
                (experiment_id,),
            )

        ran = self.service.handle("experiments.run_generation", {
            "experiment_id": experiment_id,
        })
        self.assertTrue(ran["ok"], ran)
        memory.close()

        restarted = CoreService(self.root)
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": experiment_id,
            "phase_id": self.phase.phase_id,
            "seed": 19,
        })
        self.assertTrue(resumed["ok"], resumed)
        restored = restarted._sessions[experiment_id].world_knowledge
        self.assertEqual(restored.experiment_id, experiment_id)
        self.assertEqual(
            [message["message_id"] for message in restored.read_messages(
                map_id="legacy-map", reader_id="reader"
            )],
            [message_id],
        )

    def test_managed_coordinator_rejects_missing_or_mismatched_episode_repository(self):
        with self.assertRaisesRegex(ValueError, "EpisodeMemoryRepository"):
            EvolutionCoordinator(
                experiment_repository=self.service._experiments,
                experiment_id="exp-a",
            )
        wrong_repository = EpisodeMemoryRepository(
            self.root / "wrong.sqlite3", experiment_id="exp-b"
        )
        with self.assertRaisesRegex(ValueError, "EpisodeMemoryRepository"):
            EvolutionCoordinator(
                experiment_repository=self.service._experiments,
                experiment_id="exp-a",
                episode_memory_repository=wrong_repository,
            )

        standalone = EvolutionCoordinator()
        with self.assertRaisesRegex(ValueError, "EpisodeMemoryRepository"):
            standalone.start_experiment(
                self.service._experiments, "exp-a", "Teste",  # type: ignore[arg-type]
                self.service._sessions.get("exp-a"),  # type: ignore[arg-type]
            )

    def test_run_generation_requires_active_session(self):
        reply = self.service.handle("experiments.run_generation", {"experiment_id": "nenhum"})
        self.assertFalse(reply["ok"])

    def test_resume_recovers_manifest_seed_budget_and_retention_policy(self):
        budget = {
            "max_population_steps": 1000,
            "max_workers": 2,
            "max_population_size": 8,
        }
        retention = {
            "max_age_generations": 12,
            "max_records_per_context": 25,
            "minimum_confidence": 0.4,
            "validated_only": True,
            "successful_episodes_only": False,
            "consolidate_exact_duplicates": True,
        }
        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-settings",
            "phase_id": self.phase.phase_id,
            "population_size": 4,
            "seed": 37,
            "max_steps_per_episode": 30,
            "budget": budget,
            "memory_retention_policy": retention,
        })
        self.assertTrue(created["ok"], created)
        ran = self.service.handle("experiments.run_generation", {
            "experiment_id": "exp-settings",
        })
        self.assertTrue(ran["ok"], ran)

        restarted = CoreService(self.root)
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": "exp-settings",
        })
        self.assertTrue(resumed["ok"], resumed)
        session = restarted._sessions["exp-settings"]
        self.assertEqual(session.base_seed, 37)
        self.assertEqual(session.coordinator.execution_budget.max_population_steps, 1000)
        self.assertEqual(session.coordinator.memory_retention_policy.max_age_generations, 12)
        self.assertTrue(session.coordinator.memory_retention_policy.consolidate_exact_duplicates)

    def test_resume_explicit_budget_overrides_manifest_budget(self):
        original_budget = {"max_workers": 2, "max_population_size": 8}
        override_budget = {"max_workers": 1, "max_population_size": 4}
        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-budget-override",
            "phase_id": self.phase.phase_id,
            "population_size": 4,
            "seed": 9,
            "max_steps_per_episode": 20,
            "budget": original_budget,
        })
        self.assertTrue(created["ok"], created)
        ran = self.service.handle("experiments.run_generation", {
            "experiment_id": "exp-budget-override",
        })
        self.assertTrue(ran["ok"], ran)
        restarted = CoreService(self.root)
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": "exp-budget-override",
            "budget": override_budget,
        })
        self.assertTrue(resumed["ok"], resumed)
        self.assertEqual(
            restarted._sessions["exp-budget-override"].coordinator.execution_budget.max_workers,
            1,
        )


if __name__ == "__main__":
    unittest.main()


class CoreServicePhasesAndBundlesTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        self.phase = create_simple_route_phase()
        FilePhaseRepository(self.root).save(self.phase)
        self.service = CoreService(self.root)

    def test_gallery_get_and_validate(self):
        gallery = self.service.handle("phases.gallery")
        self.assertTrue(gallery["ok"])
        self.assertEqual([e["phase_id"] for e in gallery["result"]["entries"]], [self.phase.phase_id])
        document = self.service.handle("phases.get", {"phase_id": self.phase.phase_id})["result"]["document"]
        self.assertIsInstance(json.loads(document), dict)
        validation = self.service.handle("phases.validate", {"document": document})
        self.assertTrue(validation["ok"])
        self.assertTrue(validation["result"]["valid"])

    def test_save_refuses_overwrite_unless_requested(self):
        document = self.service.handle("phases.get", {"phase_id": self.phase.phase_id})["result"]["document"]
        refused = self.service.handle("phases.save", {"document": document})
        self.assertFalse(refused["ok"])
        accepted = self.service.handle("phases.save", {"document": document, "overwrite": True})
        self.assertTrue(accepted["ok"])
        self.assertTrue(accepted["result"]["saved"])

    def test_save_rejects_malformed_document(self):
        self.assertFalse(self.service.handle("phases.save", {"document": "{}"})["ok"])

    def test_bundle_export_verify_import_round_trip(self):
        exported = self.service.handle("bundles.export", {"file_name": "pacote.nlgbundle"})
        self.assertTrue(exported["ok"], exported)
        self.assertEqual(exported["result"]["relative_path"], "exports/pacote.nlgbundle")
        other_directory = tempfile.TemporaryDirectory()
        self.addCleanup(other_directory.cleanup)
        other_root = Path(other_directory.name)
        inbox = other_root / "inbox"
        inbox.mkdir()
        (inbox / "pacote.nlgbundle").write_bytes(Path(exported["result"]["path"]).read_bytes())
        other = CoreService(other_root)
        verified = other.handle("bundles.verify", {"file_name": "pacote.nlgbundle"})
        self.assertTrue(verified["ok"])
        self.assertTrue(verified["result"]["valid"])
        imported = other.handle("bundles.import", {"file_name": "pacote.nlgbundle"})
        self.assertTrue(imported["ok"], imported)
        self.assertIn(self.phase.phase_id, other.handle("phases.list")["result"]["phase_ids"])

    def test_bundle_paths_cannot_escape_managed_folders(self):
        for name in ("../x.nlgbundle", "a/b.nlgbundle", ".oculto", ".."):
            self.assertFalse(self.service.handle("bundles.export", {"file_name": name})["ok"], name)
            self.assertFalse(self.service.handle("bundles.import", {"file_name": name})["ok"], name)

    def test_export_does_not_overwrite_existing_bundle(self):
        self.assertTrue(self.service.handle("bundles.export", {"file_name": "a.nlgbundle"})["ok"])
        self.assertFalse(self.service.handle("bundles.export", {"file_name": "a.nlgbundle"})["ok"])


class AndroidEntryTests(unittest.TestCase):
    def test_entry_reuses_one_service_per_root_and_returns_json(self):
        from neural_link_game.service import android_entry

        with tempfile.TemporaryDirectory() as directory:
            request = json.dumps({"method": "api.info", "params": {}})
            first = json.loads(android_entry.handle_json(directory, request))
            self.assertTrue(first["ok"])
            self.assertEqual(first["result"]["api_version"], API_VERSION)
            self.assertIs(android_entry._service(directory), android_entry._service(directory))
