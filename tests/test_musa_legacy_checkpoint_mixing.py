"""Módulo 34 (N1): checkpoint legado sem experiment_id não pode misturar experimentos.

A sonda (probes-m30-38/m34_probe.py) mostrou que um repositório com
experiment_id="exp-B" e allow_legacy=True (o padrão de produção em
CoreService) ACEITAVA um checkpoint legado (schema v1, sem experiment_id,
população de exp-A) — e que load_latest() o escolhia como "mais recente"
quando a sua geração era maior. A correção: a produção usa allow_legacy=False
e a recuperação de um legado exige adopt_legacy_checkpoint() explícito, que
carimba a adoção. A sonda achou ainda um segundo defeito: list_checkpoints()
não capturava PersistenceError, por isso um único arquivo legado quebrava
a listagem (e, por ela, latest_checkpoint_id() e restore_interrupted_run())
no modo estrito — também corrigido aqui.
"""

import json
from pathlib import Path

import pytest

from neural_link_game.core.errors import PersistenceError
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)
from neural_link_game.service.core_service import CoreService

PHASE = create_simple_route_phase()


def _save_exp_a(root: Path):
    """Checkpoint genuíno de exp-A; devolve (repo_a, população, cérebros)."""
    pop_a = PopulationFactory().create(
        PHASE, population_size=2, seed=7, experiment_id="exp-A", generation=0
    )
    repo_a = FileGenerationCheckpointRepository(
        root / "exp-A", experiment_id="exp-A"
    )
    saved = repo_a.save("generation-0001", pop_a)
    return repo_a, pop_a, [m.brain.flatten_parameters() for m in pop_a.members], saved


def _plant_legacy(root: Path, saved: Path, *, generation: int = 5) -> Path:
    """Degrada o checkpoint de exp-A para o formato legado (v1, sem digest,
    sem experiment_id) dentro do diretório de exp-B."""
    legacy = json.loads(saved.read_text(encoding="utf-8"))
    legacy["schema_version"] = 1
    legacy.pop("payload_sha256", None)
    legacy.pop("experiment_id", None)
    legacy["provenance"] = {"source": "FileGenerationCheckpointRepository"}
    legacy["generation"] = generation
    legacy_dir = root / "exp-B" / "generations"
    legacy_dir.mkdir(parents=True, exist_ok=True)
    path = legacy_dir / "generation-0001.json"
    path.write_text(json.dumps(legacy, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _save_exp_b_genuine(root: Path):
    pop_b = PopulationFactory().create(
        PHASE, population_size=2, seed=99, experiment_id="exp-B", generation=0
    )
    repo_b = FileGenerationCheckpointRepository(
        root / "exp-B", experiment_id="exp-B", allow_legacy=True
    )
    repo_b.save("generation-0000", pop_b)
    return repo_b, pop_b


def _brains(population):
    return [m.brain.flatten_parameters() for m in population.members]


def test_legacy_checkpoint_still_loads_only_with_explicit_allow_legacy(tmp_path):
    """O escape hatch continua a existir para recuperação explícita — mas
    documentado como tal: os cérebros carregados são os de exp-A."""
    _, _, brains_a, saved = _save_exp_a(tmp_path)
    _plant_legacy(tmp_path, saved)
    repo_b = FileGenerationCheckpointRepository(
        tmp_path / "exp-B", experiment_id="exp-B", allow_legacy=True
    )
    loaded, doc = repo_b.load("generation-0001", PHASE)
    assert _brains(loaded) == brains_a
    assert doc.get("experiment_id") is None


def test_legacy_checkpoint_refused_by_default(tmp_path):
    _, _, _, saved = _save_exp_a(tmp_path)
    _plant_legacy(tmp_path, saved)
    strict = FileGenerationCheckpointRepository(
        tmp_path / "exp-B", experiment_id="exp-B"
    )
    assert strict.allow_legacy is False
    with pytest.raises(PersistenceError, match="legado sem experiment_id"):
        strict.load("generation-0001", PHASE)


def test_load_latest_skips_legacy_and_returns_genuine_checkpoint(tmp_path):
    _, _, brains_a, saved = _save_exp_a(tmp_path)
    _plant_legacy(tmp_path, saved, generation=5)
    repo_b, pop_b = _save_exp_b_genuine(tmp_path)
    strict = FileGenerationCheckpointRepository(
        tmp_path / "exp-B", experiment_id="exp-B"
    )
    # Antes do módulo 34, load_latest() com allow_legacy=True escolhia o
    # legado (geração 5 > 0) e devolvia os cérebros de exp-A.
    assert strict.latest_checkpoint_id(
        phase_id=PHASE.phase_id, phase_revision=PHASE.revision
    ) == "generation-0000"
    loaded, _ = strict.load_latest(PHASE)
    assert _brains(loaded) == _brains(pop_b)
    assert _brains(loaded) != brains_a


def test_list_checkpoints_lists_legacy_as_invalid_without_crashing(tmp_path):
    """Segundo defeito da sonda: com allow_legacy=False, um arquivo legado
    quebrava list_checkpoints() (PersistenceError fora do except). Agora o
    arquivo aparece como inválido, com o erro — e o genuíno continua válido."""
    _, _, _, saved = _save_exp_a(tmp_path)
    _plant_legacy(tmp_path, saved)
    _save_exp_b_genuine(tmp_path)
    strict = FileGenerationCheckpointRepository(
        tmp_path / "exp-B", experiment_id="exp-B"
    )
    listed = {item["checkpoint_id"]: item for item in strict.list_checkpoints()}
    assert listed["generation-0001"]["valid"] is False
    assert "legado" in listed["generation-0001"]["error"]
    assert listed["generation-0000"]["valid"] is True


def test_adopt_legacy_checkpoint_stamps_adoption_and_binds_forward(tmp_path):
    _, _, brains_a, saved = _save_exp_a(tmp_path)
    _plant_legacy(tmp_path, saved)
    strict = FileGenerationCheckpointRepository(
        tmp_path / "exp-B", experiment_id="exp-B"
    )
    adopted_pop, doc = strict.adopt_legacy_checkpoint("generation-0001", PHASE)
    assert _brains(adopted_pop) == brains_a
    assert doc["experiment_id"] == "exp-B"
    assert doc["adopted_from_legacy"] is True
    assert doc["adopted_experiment_id"] == "exp-B"
    assert doc["provenance"]["adopted_into_experiment"] == "exp-B"
    assert all(
        member.episode.experiment_id == "exp-B" for member in adopted_pop.members
    )
    # O arquivo em disco NÃO foi reescrito: continua legado.
    on_disk = json.loads(
        (tmp_path / "exp-B" / "generations" / "generation-0001.json").read_text(
            encoding="utf-8"
        )
    )
    assert "experiment_id" not in on_disk
    assert "adopted_from_legacy" not in on_disk
    # O próximo save da população adotada já nasce vinculado a exp-B.
    strict.save("generation-0002", adopted_pop)
    reloaded, redoc = strict.load("generation-0002", PHASE)
    assert redoc["experiment_id"] == "exp-B"
    assert _brains(reloaded) == brains_a


def test_adopt_refuses_bound_checkpoint_and_scopeless_repository(tmp_path):
    _, _, _, saved = _save_exp_a(tmp_path)
    _plant_legacy(tmp_path, saved)
    _save_exp_b_genuine(tmp_path)
    strict = FileGenerationCheckpointRepository(
        tmp_path / "exp-B", experiment_id="exp-B"
    )
    with pytest.raises(PersistenceError, match="já tem experiment_id"):
        strict.adopt_legacy_checkpoint("generation-0000", PHASE)
    scopeless = FileGenerationCheckpointRepository(tmp_path / "exp-B")
    with pytest.raises(PersistenceError, match="sem experiment_id"):
        scopeless.adopt_legacy_checkpoint("generation-0001", PHASE)


def test_core_service_builds_checkpoint_repository_without_legacy(tmp_path):
    service = CoreService(tmp_path)
    coordinator = service._build_coordinator("exp-test", None)
    assert coordinator.checkpoints.allow_legacy is False
    assert coordinator.checkpoints.experiment_id == "exp-test"
