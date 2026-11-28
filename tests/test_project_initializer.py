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
