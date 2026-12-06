"""Testes de `PhaseGallery.find` (persistence/phase_gallery.py)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from neural_link_game.examples.reference_maps import (
    create_alternative_route_phase, create_simple_route_phase,
)
from neural_link_game.persistence.phase_gallery import PhaseGallery
from neural_link_game.persistence.phase_repository import FilePhaseRepository


def saved(tmp_path, *phases):
    repository = FilePhaseRepository(tmp_path)
    return [repository.save(phase) for phase in phases]


def test_find_returns_the_entry_of_the_requested_phase(tmp_path):
    phase = create_simple_route_phase()
    (path,) = saved(tmp_path, phase)
    entry = PhaseGallery(tmp_path).find(phase.phase_id)
    assert entry.phase_id == phase.phase_id and entry.name == phase.name
    assert entry.path == path.resolve() and entry.revision == phase.revision
    assert entry.entity_count == len(phase.entities)
    assert entry.objective_count == len(phase.objectives.objectives)
    assert entry.valid is True and entry.error is None


def test_find_picks_the_right_phase_among_several(tmp_path):
    first, second = create_simple_route_phase(), create_alternative_route_phase()
    saved(tmp_path, first, second)
    assert PhaseGallery(tmp_path).find(second.phase_id).phase_id == second.phase_id
    assert PhaseGallery(tmp_path).find(first.phase_id).phase_id == first.phase_id


@pytest.mark.parametrize("phase_id", ["", "   ", "\t\n"])
def test_find_requires_a_non_blank_phase_id(tmp_path, phase_id):
    with pytest.raises(ValueError, match="phase_id obrigatório"):
        PhaseGallery(tmp_path).find(phase_id)


def test_find_reports_a_missing_phase(tmp_path):
    saved(tmp_path, create_simple_route_phase())
    with pytest.raises(FileNotFoundError, match="Fase não encontrada: nao-existe"):
        PhaseGallery(tmp_path).find("nao-existe")


def test_find_reports_a_missing_phases_directory(tmp_path):
    with pytest.raises(FileNotFoundError, match="Fase não encontrada: qualquer"):
        PhaseGallery(tmp_path).find("qualquer")


def test_find_matches_the_exact_id_only(tmp_path):
    phase = create_simple_route_phase()
    saved(tmp_path, phase)
    gallery = PhaseGallery(tmp_path)
    for variant in (f" {phase.phase_id}", phase.phase_id.upper(), phase.phase_id[:-1]):
        with pytest.raises(FileNotFoundError):
            gallery.find(variant)


def test_find_rejects_a_duplicated_phase_id(tmp_path):
    phase = create_simple_route_phase()
    (path,) = saved(tmp_path, phase)
    copy = tmp_path / "phases" / "copia" / "outra.json"
    copy.parent.mkdir()
    copy.write_bytes(path.read_bytes())
    with pytest.raises(ValueError, match=f"phase_id duplicado na galeria: {phase.phase_id}"):
        PhaseGallery(tmp_path).find(phase.phase_id)


def test_find_ignores_broken_files_and_does_not_match_them_by_name(tmp_path):
    phase = create_simple_route_phase()
    saved(tmp_path, phase)
    (tmp_path / "phases" / "quebrada.json").write_text("{not-json", encoding="utf-8")
    gallery = PhaseGallery(tmp_path)
    assert gallery.find(phase.phase_id).valid is True
    with pytest.raises(FileNotFoundError):
        gallery.find("quebrada")


def test_find_returns_invalid_phases_with_their_validation_errors(tmp_path):
    phase = create_simple_route_phase()
    saved(tmp_path, phase)
    gallery = PhaseGallery(tmp_path)
    gallery.validator = SimpleNamespace(validate=lambda _phase: SimpleNamespace(
        errors=[SimpleNamespace(message="primeiro"), SimpleNamespace(message="segundo")],
        is_valid=False,
    ))
    entry = gallery.find(phase.phase_id)
    assert entry.valid is False and entry.error == "primeiro; segundo"
    assert entry.phase_id == phase.phase_id


def test_find_does_not_modify_any_file(tmp_path):
    phase = create_simple_route_phase()
    (path,) = saved(tmp_path, phase)
    broken = tmp_path / "phases" / "quebrada.json"
    broken.write_text("{not-json", encoding="utf-8")
    before = (path.read_bytes(), broken.read_bytes())
    gallery = PhaseGallery(tmp_path)
    gallery.find(phase.phase_id)
    assert (path.read_bytes(), broken.read_bytes()) == before
    assert sorted(item.name for item in (tmp_path / "phases").iterdir()) == sorted(
        [path.name, "quebrada.json"])
