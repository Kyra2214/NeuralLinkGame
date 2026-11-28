from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.phase_gallery import PhaseGallery
from neural_link_game.persistence.phase_repository import FilePhaseRepository


def test_phase_gallery_lists_valid_phases_without_modifying_them(tmp_path):
    repository = FilePhaseRepository(tmp_path)
    path = repository.save(create_simple_route_phase())
    original = path.read_bytes()

    entries = PhaseGallery(tmp_path).list_entries()

    assert len(entries) == 1
    assert entries[0].valid is True
    assert entries[0].phase_id == "reference-simple-route"
    assert path.read_bytes() == original


def test_phase_gallery_can_include_invalid_documents(tmp_path):
    phases = tmp_path / "phases"
    phases.mkdir()
    (phases / "broken.json").write_text("{not-json", encoding="utf-8")

    assert PhaseGallery(tmp_path).list_entries() == ()
    entries = PhaseGallery(tmp_path).list_entries(include_invalid=True)
    assert len(entries) == 1
    assert entries[0].valid is False
    assert entries[0].error
