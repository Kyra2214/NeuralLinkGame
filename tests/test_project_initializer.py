import json

from neural_link_game.distribution import ProjectInitializer


def test_project_initializer_creates_standard_structure(tmp_path):
    root = tmp_path / "new-project"
    result = ProjectInitializer().initialize(root)

    assert result["created_metadata"] is True
    assert (root / "phases").is_dir()
    assert (root / "experiments").is_dir()
    assert (root / "checkpoints").is_dir()
    metadata = json.loads((root / ".neural_link_game" / "project.json").read_text())
    assert metadata["kind"] == "neural-link-game-project"
    assert metadata["schema_version"] == 1


def test_project_initializer_preserves_existing_metadata(tmp_path):
    root = tmp_path / "project"
    first = ProjectInitializer().initialize(root)
    metadata_path = root / ".neural_link_game" / "project.json"
    original = metadata_path.read_text()

    second = ProjectInitializer().initialize(root, include_examples=True)

    assert first["created_metadata"] is True
    assert second["created_metadata"] is False
    assert metadata_path.read_text() == original
    assert len(second["example_files"]) == 4


def test_project_initializer_rejects_unsupported_metadata(tmp_path):
    root = tmp_path / "project"
    metadata_dir = root / ".neural_link_game"
    metadata_dir.mkdir(parents=True)
    (metadata_dir / "project.json").write_text(
        json.dumps({"kind": "neural-link-game-project", "schema_version": 999})
    )

    try:
        ProjectInitializer().initialize(root)
    except ValueError as exc:
        assert "não suportados" in str(exc)
    else:
        raise AssertionError("Versão futura deveria ser recusada.")



def test_update_planner_is_read_only_and_lists_checkpoint_migrations(tmp_path):
    from neural_link_game.distribution.update import ProjectUpdatePlanner

    root = tmp_path / "project"
    ProjectInitializer().initialize(root)
    checkpoint = root / "checkpoints" / "checkpoint.json"
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    checkpoint.write_text(json.dumps({
        "kind": "generation_checkpoint",
        "schema_version": 1,
        "checkpoint_id": "checkpoint-1",
        "population_id": "population-1",
        "generation": 1,
        "phase_id": "phase-1",
        "phase_revision": 1,
        "simulation_config": {},
        "metadata": {},
        "members": [],
    }), encoding="utf-8")
    original = checkpoint.read_bytes()

    plan = ProjectUpdatePlanner().plan(root)

    assert plan.can_migrate
    assert len(plan.migration_candidates) == 1
    assert plan.migration_candidates[0].relative_path == "checkpoints/checkpoint.json"
    assert checkpoint.read_bytes() == original


def test_update_manager_keeps_original_and_creates_backup(tmp_path):
    from neural_link_game.distribution.update import ProjectUpdateManager, ProjectUpdatePlanner

    root = tmp_path / "project"
    ProjectInitializer().initialize(root)
    checkpoint = root / "checkpoints" / "checkpoint.json"
    checkpoint.write_text(json.dumps({
        "kind": "generation_checkpoint",
        "schema_version": 1,
        "checkpoint_id": "checkpoint-1",
        "population_id": "population-1",
        "generation": 1,
        "phase_id": "phase-1",
        "phase_revision": 1,
        "simulation_config": {},
        "metadata": {},
        "members": [],
    }), encoding="utf-8")

    migrated = ProjectUpdateManager().apply_migrations(
        root, ("checkpoints/checkpoint.json",)
    )

    assert json.loads(checkpoint.read_text())["schema_version"] == 1
    assert len(migrated) == 1
    assert json.loads(migrated[0].read_text())["schema_version"] == 2
    assert list(tmp_path.glob("project-pre-update-*.nlgbak"))
    second_plan = ProjectUpdatePlanner().plan(root)
    assert second_plan.migration_candidates == ()
    assert any(issue.code == "migration.already_created" for issue in second_plan.issues)
