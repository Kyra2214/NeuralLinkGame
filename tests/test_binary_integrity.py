"""Testes do verificador de artefatos binários; execução reservada à validação final."""

import json

import pytest

from neural_link_game.persistence.binary_integrity import BinaryArtifactVerifier


def test_binary_manifest_round_trip_is_read_only(tmp_path):
    root = tmp_path / "project"
    artifact = root / "assets" / "sample.bin"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"neural-link-game-binary")

    verifier = BinaryArtifactVerifier(root)
    manifest_path = verifier.write_manifest(
        ("assets/sample.bin",), ".neural_link_game/binary-manifest.json"
    )

    report = verifier.verify(manifest_path)

    assert report.is_valid
    assert report.checked_files == 1
    assert artifact.read_bytes() == b"neural-link-game-binary"


def test_binary_verifier_reports_tampering_and_missing_files(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    manifest = {
        "kind": "neural-link-game-binary-manifest",
        "schema_version": 1,
        "files": {
            "assets/changed.bin": {"size": 3, "sha256": "0" * 64},
            "assets/missing.bin": {"size": 0, "sha256": "0" * 64},
        },
    }
    (root / ".neural_link_game").mkdir()
    (root / ".neural_link_game" / "manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    (root / "assets").mkdir()
    (root / "assets" / "changed.bin").write_bytes(b"new")

    report = BinaryArtifactVerifier(root).verify(".neural_link_game/manifest.json")

    assert not report.is_valid
    assert report.checked_files == 2
    assert {issue.path for issue in report.issues} == {
        "assets/changed.bin", "assets/missing.bin"
    }


def test_binary_manifest_rejects_traversal_and_duplicate_paths(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    verifier = BinaryArtifactVerifier(root)

    with pytest.raises(ValueError, match="inseguro"):
        verifier.build_manifest(("../outside.bin",))

    (root / "item.bin").write_bytes(b"x")
    with pytest.raises(ValueError, match="duplicado"):
        verifier.build_manifest(("item.bin", "item.bin"))


def test_binary_verifier_rejects_symlinked_artifact(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"private")
    (root / "linked.bin").symlink_to(outside)

    with pytest.raises(ValueError, match="Links simbólicos"):
        BinaryArtifactVerifier(root).build_manifest(("linked.bin",))


def test_binary_manifest_normalizes_windows_relative_separators(tmp_path):
    root = tmp_path / "project"
    (root / "assets").mkdir(parents=True)
    (root / "assets" / "sample.bin").write_bytes(b"windows-path")

    manifest = BinaryArtifactVerifier(root).build_manifest((r"assets\\sample.bin",))

    assert "assets/sample.bin" in manifest["files"]
