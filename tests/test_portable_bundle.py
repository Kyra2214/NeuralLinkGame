import hashlib
import json
import sqlite3
import zipfile

import pytest

from neural_link_game.distribution import (
    BUNDLE_KIND,
    BUNDLE_MANIFEST,
    PortableBundleError,
    PortableBundleManager,
)
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.persistence.phase_gallery import PhaseGallery


def test_portable_bundle_round_trip_preserves_phase(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    FilePhaseRepository(source).save(create_simple_route_phase())
    bundle = tmp_path / "project.nlgbundle"

    manager = PortableBundleManager()
    manager.export_project(source, bundle)
    written = manager.import_bundle(bundle, target)

    assert len(written) == 1
    restored = FilePhaseRepository(target).load("reference-simple-route")
    assert restored.name == "Percurso de referência"


def test_portable_bundle_can_include_experiment_manifest(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    ExperimentRepository(source).create_experiment(
        "experiment-01", name="Baseline", metadata={"seed": 7}
    )
    bundle = tmp_path / "experiment.nlgbundle"

    manager = PortableBundleManager()
    manager.export_project(source, bundle, experiment_ids=("experiment-01",))
    written = manager.import_bundle(bundle, target)

    assert any(path.name == "manifest.json" for path in written)
    manifest = json.loads(
        (target / "experiments" / "experiment-01" / "manifest.json").read_text()
    )
    assert manifest["experiment_id"] == "experiment-01"


def test_portable_bundle_rejects_existing_files_without_overwrite(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    FilePhaseRepository(source).save(create_simple_route_phase())
    FilePhaseRepository(target).save(create_simple_route_phase())
    bundle = tmp_path / "project.nlgbundle"

    manager = PortableBundleManager()
    manager.export_project(source, bundle)
    with pytest.raises(FileExistsError):
        manager.import_bundle(bundle, target)


def test_portable_bundle_rejects_path_traversal(tmp_path):
    manifest = {
        "kind": BUNDLE_KIND,
        "schema_version": 1,
        "entries": [{
            "path": "../escape.json",
            "size": 1,
            "sha256": hashlib.sha256(b"x").hexdigest(),
        }],
    }
    bundle = tmp_path / "unsafe.nlgbundle"
    with zipfile.ZipFile(bundle, "w") as archive:
        archive.writestr(BUNDLE_MANIFEST, json.dumps(manifest))
        archive.writestr("../escape.json", b"x")

    with pytest.raises(PortableBundleError):
        PortableBundleManager().import_bundle(bundle, tmp_path / "target")


def test_portable_bundle_rejects_checksum_mismatch(tmp_path):
    source = tmp_path / "source"
    FilePhaseRepository(source).save(create_simple_route_phase())
    bundle = tmp_path / "project.nlgbundle"
    PortableBundleManager().export_project(source, bundle)

    tampered = tmp_path / "tampered.nlgbundle"
    with zipfile.ZipFile(bundle, "r") as original:
        manifest = original.read(BUNDLE_MANIFEST)
        with zipfile.ZipFile(tampered, "w") as changed:
            changed.writestr(BUNDLE_MANIFEST, manifest)
            changed.writestr("phases/reference-simple-route.json", b"{}")

    with pytest.raises(PortableBundleError, match="Checksum"):
        PortableBundleManager().import_bundle(tampered, tmp_path / "target")


def test_portable_bundle_verify_is_read_only_and_reports_contents(tmp_path):
    source = tmp_path / "source"
    FilePhaseRepository(source).save(create_simple_route_phase())
    bundle = tmp_path / "project.nlgbundle"
    manager = PortableBundleManager()
    manager.export_project(source, bundle)

    report = manager.verify(bundle)

    assert report["valid"] is True
    assert report["phase_ids"] == ["reference-simple-route"]
    assert not (tmp_path / "source" / "phases" / "neural_link_game_bundle.json").exists()


def test_portable_bundle_verify_reports_checksum_failure(tmp_path):
    source = tmp_path / "source"
    FilePhaseRepository(source).save(create_simple_route_phase())
    original = tmp_path / "original.nlgbundle"
    PortableBundleManager().export_project(source, original)

    tampered = tmp_path / "tampered.nlgbundle"
    with zipfile.ZipFile(original, "r") as source_zip:
        manifest = source_zip.read(BUNDLE_MANIFEST)
        with zipfile.ZipFile(tampered, "w") as target_zip:
            target_zip.writestr(BUNDLE_MANIFEST, manifest)
            target_zip.writestr("phases/reference-simple-route.json", b"corrupted")

    report = PortableBundleManager().verify(tampered)
    assert report["valid"] is False
    assert "Checksum" in report["error"]



def test_portable_bundle_verify_is_read_only_and_reports_integrity(tmp_path):
    source = tmp_path / "source"
    FilePhaseRepository(source).save(create_simple_route_phase())
    bundle = tmp_path / "project.nlgbundle"
    manager = PortableBundleManager()
    manager.export_project(source, bundle)

    report = manager.verify(bundle)

    assert report["valid"] is True
    assert report["file_count"] == 1
    assert not (tmp_path / "phases").exists()


def test_portable_bundle_verify_reports_tampering(tmp_path):
    source = tmp_path / "source"
    FilePhaseRepository(source).save(create_simple_route_phase())
    bundle = tmp_path / "project.nlgbundle"
    manager = PortableBundleManager()
    manager.export_project(source, bundle)
    tampered = tmp_path / "tampered.nlgbundle"
    with zipfile.ZipFile(bundle, "r") as original:
        with zipfile.ZipFile(tampered, "w") as changed:
            changed.writestr(BUNDLE_MANIFEST, original.read(BUNDLE_MANIFEST))
            changed.writestr("phases/reference-simple-route.json", b"{}")

    report = manager.verify(tampered)

    assert report["valid"] is False
    assert report["issues"]



def test_phase_gallery_lists_valid_phase_without_mutating_files(tmp_path):
    repository = FilePhaseRepository(tmp_path)
    phase_path = repository.save(create_simple_route_phase())
    before = phase_path.read_bytes()

    entries = PhaseGallery(tmp_path).list_entries()

    assert len(entries) == 1
    assert entries[0].valid
    assert entries[0].phase_id == "reference-simple-route"
    assert phase_path.read_bytes() == before


def test_phase_gallery_can_include_invalid_documents(tmp_path):
    phases = tmp_path / "phases"
    phases.mkdir()
    (phases / "broken.json").write_text("{not-json", encoding="utf-8")

    entries = PhaseGallery(tmp_path).list_entries(include_invalid=True)

    assert len(entries) == 1
    assert not entries[0].valid
    assert entries[0].error


def test_portable_bundle_snapshots_knowledge_sqlite_database(tmp_path):
    source = tmp_path / "source"
    database = source / "knowledge" / "collective_memory.sqlite"
    database.parent.mkdir(parents=True)
    connection = sqlite3.connect(database)
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("CREATE TABLE discoveries (id TEXT PRIMARY KEY)")
    connection.execute("INSERT INTO discoveries(id) VALUES ('discovery-1')")
    connection.commit()
    connection.close()

    bundle = tmp_path / "project.nlgbundle"
    target = tmp_path / "target"
    manager = PortableBundleManager()
    manager.export_project(source, bundle)

    report = manager.verify(bundle)
    assert report["valid"] is True
    assert report["data_directories"] == ["knowledge"]

    manager.import_bundle(bundle, target)
    restored = sqlite3.connect(target / "knowledge" / "collective_memory.sqlite")
    try:
        row = restored.execute("SELECT id FROM discoveries").fetchone()
    finally:
        restored.close()
    assert row == ("discovery-1",)


def test_portable_bundle_can_omit_global_project_data(tmp_path):
    source = tmp_path / "source"
    FilePhaseRepository(source).save(create_simple_route_phase())
    database = source / "knowledge" / "private.sqlite"
    database.parent.mkdir()
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE private_data (value TEXT)")
    connection.commit()
    connection.close()

    bundle = tmp_path / "phase-only.nlgbundle"
    PortableBundleManager().export_project(
        source, bundle, phase_ids=("reference-simple-route",),
        include_project_data=False,
    )
    report = PortableBundleManager().verify(bundle)
    assert report["valid"] is True
    assert report["data_directories"] == []


def test_portable_bundle_can_explicitly_include_external_file(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    external = tmp_path / "external" / "custom_memory.json"
    external.parent.mkdir()
    external.write_text('{"schema_version": 1, "records": []}', encoding="utf-8")
    FilePhaseRepository(source).save(create_simple_route_phase())

    bundle = tmp_path / "with-external.nlgbundle"
    manager = PortableBundleManager()
    manager.export_project(
        source,
        bundle,
        extra_files=(("knowledge/external/custom_memory.json", external),),
    )

    report = manager.verify(bundle)
    assert report["valid"] is True
    written = manager.import_bundle(bundle, target)
    restored = target / "knowledge" / "external" / "custom_memory.json"
    assert restored in written
    assert restored.read_text(encoding="utf-8") == external.read_text(encoding="utf-8")


def test_portable_bundle_rejects_external_file_outside_explicit_area(tmp_path):
    external = tmp_path / "custom_memory.json"
    external.write_text('{"schema_version": 1}', encoding="utf-8")

    with pytest.raises(PortableBundleError, match="knowledge/external"):
        PortableBundleManager().export_project(
            tmp_path / "source",
            tmp_path / "bundle.nlgbundle",
            extra_files=(("phases/custom_memory.json", external),),
        )


def test_portable_bundle_rejects_duplicate_external_archive_names(tmp_path):
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.write_text('{"value": 1}', encoding="utf-8")
    second.write_text('{"value": 2}', encoding="utf-8")

    with pytest.raises(PortableBundleError, match="mesmo caminho"):
        PortableBundleManager().export_project(
            tmp_path / "source",
            tmp_path / "bundle.nlgbundle",
            extra_files=(
                ("knowledge/external/shared.json", first),
                ("knowledge/external/shared.json", second),
            ),
        )
