"""Repositório de indivíduos, checkpoints (último íntegro), arquivo de comportamento, genealogia e mutação."""

import json
import math
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.individual_snapshot import IndividualSnapshot
from neural_link_game.evolution.behavior_archive import BehaviorArchive
from neural_link_game.evolution.genealogy import GenealogyGraph, GenealogyNode
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)
from neural_link_game.persistence.individual_repository import FileIndividualRepository


def _brain(seed=1, inputs=3, outputs=2):
    return NeuralNetwork(NeuralNetworkConfig(input_size=inputs, hidden_layers=(4,), output_size=outputs), seed=seed)


# ------------------------------------------------- repositório de indivíduos
def _snapshot(entity_id="ind-1"):
    return IndividualSnapshot.capture(ModularIndividual.create_circle(entity_id), brain_id="b", generation=3, score=7)


def test_individual_repository_round_trip(tmp_path):
    repository = FileIndividualRepository(tmp_path)
    path = repository.save(_snapshot())
    assert path == tmp_path.resolve() / "individuals" / "ind-1.json"
    loaded = repository.load("ind-1")
    assert loaded.to_dict() == _snapshot().to_dict()
    assert list(path.parent.glob("*.tmp")) == []  # temporário não sobra
    repository.save(_snapshot())  # sobrescreve sem erro
    assert [p.name for p in path.parent.iterdir()] == ["ind-1.json"]


def test_individual_repository_binds_experiment_namespace_and_allows_legacy_explicitly(tmp_path):
    from dataclasses import replace

    contextual = replace(
        _snapshot("contextual"),
        experiment_id="exp-a",
        namespace="exp-a:individuals",
        provenance={"source": "episode", "experiment_id": "exp-a"},
    )
    repository = FileIndividualRepository(
        tmp_path, experiment_id="exp-a", namespace="exp-a:individuals"
    )
    repository.save(contextual)
    loaded = repository.load("contextual")
    assert loaded.experiment_id == "exp-a"
    assert loaded.provenance["source"] == "episode"

    mismatched = FileIndividualRepository(
        tmp_path, experiment_id="exp-b", namespace="exp-b:individuals"
    )
    with pytest.raises(PersistenceError, match="outro experiment_id"):
        mismatched.load("contextual")

    FileIndividualRepository(tmp_path).save(_snapshot("legacy"))
    with pytest.raises(PersistenceError, match="legado"):
        repository.load("legacy")
    compatible = FileIndividualRepository(
        tmp_path, experiment_id="exp-a", namespace="exp-a:individuals", allow_legacy=True
    )
    assert compatible.load("legacy").entity_id == "legacy"


@pytest.mark.parametrize("entity_id", ["a/b", "../x", "", "a b", "x" * 81, "ação"])
def test_individual_repository_rejects_unsafe_ids(tmp_path, entity_id):
    repository = FileIndividualRepository(tmp_path)
    with pytest.raises(PersistenceError):
        repository.load(entity_id)
    with pytest.raises(PersistenceError):
        repository.save(_with_id(_snapshot(), entity_id))
    assert not (tmp_path / "individuals").exists() or list((tmp_path / "individuals").iterdir()) == []


def test_individual_repository_load_does_not_escape_its_directory(tmp_path):
    repository = FileIndividualRepository(tmp_path)
    repository.save(_snapshot("dentro"))
    (tmp_path / "fora.json").write_text(
        (repository.directory / "dentro.json").read_text(encoding="utf-8").replace('"dentro"', '"../fora"'),
        encoding="utf-8")
    with pytest.raises(PersistenceError, match="não permitidos"):
        repository.load("../fora")


def _with_id(snapshot, entity_id):
    from dataclasses import replace
    return replace(snapshot, entity_id=entity_id)


def test_individual_repository_load_errors(tmp_path):
    repository = FileIndividualRepository(tmp_path)
    with pytest.raises(PersistenceError):
        repository.load("inexistente")
    repository.directory.mkdir(parents=True)
    (repository.directory / "quebrado.json").write_text("{nao-json", encoding="utf-8")
    with pytest.raises(PersistenceError):
        repository.load("quebrado")
    (repository.directory / "vazio.json").write_text("{}", encoding="utf-8")
    with pytest.raises(PersistenceError):
        repository.load("vazio")
    repository.save(_snapshot("real"))
    (repository.directory / "outro.json").write_text(
        (repository.directory / "real.json").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(PersistenceError, match="não corresponde"):
        repository.load("outro")


def test_individual_repository_rejects_non_finite_values(tmp_path):
    repository = FileIndividualRepository(tmp_path)
    snapshot = _with_id(_snapshot(), "nan-ind")
    snapshot = __import__("dataclasses").replace(snapshot, position_x=math.nan)
    with pytest.raises((PersistenceError, ValueError)):
        repository.save(snapshot)
    assert not (repository.directory / "nan-ind.json").exists()


# ------------------------------------------------------------- checkpoints
def _population(seed=5, generation_phase=None):
    phase = generation_phase or create_simple_route_phase()
    population = PopulationFactory().create(
        phase, population_size=2, seed=seed, simulation_config=SimulationConfig(seed=seed))
    return phase, population


def test_checkpoint_exists_and_validates_id(tmp_path):
    phase, population = _population()
    repository = FileGenerationCheckpointRepository(tmp_path)
    assert repository.exists("generation-0000") is False
    repository.save("generation-0000", population)
    assert repository.exists("generation-0000") is True
    for bad in ("../x", "", "a b", 5, None):
        with pytest.raises(PersistenceError):
            repository.exists(bad)


def test_latest_checkpoint_skips_corrupt_and_filters_by_phase(tmp_path):
    phase, population = _population()
    repository = FileGenerationCheckpointRepository(tmp_path)
    with pytest.raises(PersistenceError):
        repository.latest_checkpoint_id()  # nada salvo
    repository.save("generation-0001", population)
    population.generation = 5
    repository.save("generation-0005", population)
    assert repository.latest_checkpoint_id() == "generation-0005"
    assert repository.latest_checkpoint_id(phase_id=phase.phase_id, phase_revision=phase.revision) == "generation-0005"

    # O mais novo corrompe: cai para o íntegro anterior.
    corrupt = repository.directory / "generation-0005.json"
    document = json.loads(corrupt.read_text(encoding="utf-8"))
    document["generation"] = 99
    corrupt.write_text(json.dumps(document), encoding="utf-8")  # SHA-256 passa a divergir
    assert repository.latest_checkpoint_id() == "generation-0001"
    listed = {item["checkpoint_id"]: item["valid"] for item in repository.list_checkpoints()}
    assert listed == {"generation-0001": True, "generation-0005": False}

    with pytest.raises(PersistenceError):
        repository.latest_checkpoint_id(phase_id="outra-fase")
    with pytest.raises(PersistenceError):
        repository.latest_checkpoint_id(phase_revision=phase.revision + 1)


def test_load_latest_restores_newest_valid_population(tmp_path):
    phase, population = _population()
    repository = FileGenerationCheckpointRepository(tmp_path)
    repository.save("generation-0001", population)
    population.generation = 2
    repository.save("generation-0002", population)
    restored, document = repository.load_latest(phase)
    assert document["checkpoint_id"] == "generation-0002"
    assert restored.generation == 2
    assert [m.member_id for m in restored.members] == [m.member_id for m in population.members]
    empty = FileGenerationCheckpointRepository(tmp_path / "vazio")
    with pytest.raises(PersistenceError):
        empty.load_latest(phase)


def test_checkpoint_binds_experiment_and_exposes_provenance(tmp_path):
    phase, population = _population()
    writer = FileGenerationCheckpointRepository(tmp_path, experiment_id="exp-a")
    writer.save("generation-0000", population)
    document = json.loads(
        (tmp_path / "generations" / "generation-0000.json").read_text(encoding="utf-8")
    )
    assert document["experiment_id"] == "exp-a"
    assert document["provenance"]["source"] == "FileGenerationCheckpointRepository"
    assert writer.load("generation-0000", phase)[1]["experiment_id"] == "exp-a"

    other = FileGenerationCheckpointRepository(tmp_path, experiment_id="exp-b")
    with pytest.raises(PersistenceError, match="outro experiment_id"):
        other.load("generation-0000", phase)

    legacy_root = tmp_path / "legacy"
    legacy = FileGenerationCheckpointRepository(legacy_root)
    legacy.save("generation-0000", population)
    legacy_document = json.loads(
        (legacy_root / "generations" / "generation-0000.json").read_text(encoding="utf-8")
    )
    legacy_document.pop("experiment_id")
    legacy_document.pop("provenance")
    legacy_document["payload_sha256"] = legacy._document_digest(
        {key: value for key, value in legacy_document.items() if key != "payload_sha256"}
    )
    (legacy_root / "generations" / "generation-0000.json").write_text(
        json.dumps(legacy_document), encoding="utf-8"
    )
    with pytest.raises(PersistenceError, match="legado"):
        FileGenerationCheckpointRepository(legacy_root, experiment_id="exp-a").load(
            "generation-0000", phase
        )
    restored, _ = FileGenerationCheckpointRepository(
        legacy_root, experiment_id="exp-a", allow_legacy=True
    ).load("generation-0000", phase)
    assert restored.generation == population.generation


# --------------------------------------------------------- arquivo de comportamento
def _record(archive, **override):
    args = dict(brain=_brain(), individual_id="i", position_x=100.0, position_y=200.0,
                score=1, discoveries=0, generation=0)
    args.update(override)
    return archive.record(**args)


def test_behavior_archive_rejects_invalid_descriptors(tmp_path):
    for kwargs in ({"direction_sectors": 1}, {"distance_bands": 0}):
        with pytest.raises(ValueError):
            BehaviorArchive(tmp_path / "a.json", **kwargs)


def test_behavior_archive_keeps_the_best_per_cell_and_persists(tmp_path):
    path = tmp_path / "sub" / "arquivo.json"
    archive = BehaviorArchive(path)
    assert len(archive) == 0 and archive.sample_parent(seed=1) is None
    assert _record(archive, score=5, individual_id="primeiro") is True
    assert len(archive) == 1
    assert _record(archive, score=5, individual_id="empate") is False  # igual não substitui
    assert _record(archive, score=4, individual_id="pior") is False
    assert _record(archive, score=6, individual_id="melhor", generation=2) is True
    assert len(archive) == 1
    (entry,) = archive.entries.values()
    assert (entry["individual_id"], entry["generation"], entry["quality"]) == ("melhor", 2, 6.0)

    reopened = BehaviorArchive(path)
    assert reopened.entries == archive.entries
    assert not list(path.parent.glob("*.tmp"))


def test_behavior_archive_cells_quality_formula_and_curiosity_bonus(tmp_path):
    archive = BehaviorArchive(tmp_path / "a.json", direction_sectors=4, distance_bands=2)
    _record(archive, position_x=300.0, position_y=200.0, score=2, discoveries=3, curiosity_score=50.0)
    _record(archive, position_x=-300.0, position_y=200.0)
    _record(archive, position_x=0.0, position_y=500.0)
    assert len(archive) == 3
    east = next(e for e in archive.entries.values() if e["individual_id"] == "i" and e["discoveries"] == 3)
    assert east["quality"] == pytest.approx(3 * 10 + 2 + 0.5)
    assert east["behavior_descriptor"]["distance_band"] == 1  # 300/100 = 3, limitado a bands-1
    assert all(0 <= e["behavior_descriptor"]["direction_sector"] < 4 for e in archive.entries.values())
    # Curiosidade negativa é limitada a zero; bônus nunca passa de 0,99.
    _record(archive, position_x=300.0, position_y=200.0, score=2, discoveries=3, curiosity_score=1e9)
    assert max(e["quality"] for e in archive.entries.values()) == pytest.approx(32.99)  # bônus limitado a 0,99
    assert len(archive) == 3
    only = BehaviorArchive(tmp_path / "b.json")
    _record(only, curiosity_score=-5.0)
    assert next(iter(only.entries.values()))["curiosity_score"] == 0.0


def test_behavior_archive_sample_parent_is_seeded_and_independent(tmp_path):
    archive = BehaviorArchive(tmp_path / "a.json")
    for index, x in enumerate((300.0, -300.0, 0.0)):
        _record(archive, position_x=x, position_y=200.0 + (index * 150), individual_id=f"i{index}", brain=_brain(index))
    first = archive.sample_parent(seed=7)
    second = archive.sample_parent(seed=7)
    brain, info = first
    assert info["individual_id"] == second[1]["individual_id"]
    assert set(info) == {"individual_id", "generation", "quality", "score", "curiosity_score", "behavior_descriptor"}
    assert brain.flatten_parameters() == second[0].flatten_parameters()
    assert brain is not second[0]  # cópia independente
    seen = {archive.sample_parent(seed=s)[1]["individual_id"] for s in range(40)}
    assert seen == {"i0", "i1", "i2"}


def test_behavior_archive_ignores_bad_files(tmp_path):
    path = tmp_path / "a.json"
    path.write_text("{quebrado", encoding="utf-8")
    assert len(BehaviorArchive(path)) == 0
    path.write_text(json.dumps({"schema_version": 2, "entries": {"0:0": {}}}), encoding="utf-8")
    assert len(BehaviorArchive(path)) == 0
    path.write_text(json.dumps({"schema_version": 1, "entries": []}), encoding="utf-8")
    assert len(BehaviorArchive(path)) == 0
    path.write_text(json.dumps({"schema_version": 1, "entries": {"0:0": {"quality": 1}}}), encoding="utf-8")
    assert len(BehaviorArchive(path)) == 1


# ------------------------------------------------------ genealogia e população
def _graph():
    nodes = [
        GenealogyNode("a", "ba", 0, ()), GenealogyNode("b", "bb", 0, ()),
        GenealogyNode("c", "bc", 1, ("a", "b")), GenealogyNode("d", "bd", 2, ("c", "a")),
    ]
    return GenealogyGraph({n.member_id: n for n in nodes})


def test_ancestors_are_transitive_unique_and_ordered():
    graph = _graph()
    assert [n.member_id for n in graph.ancestors("d")] == ["a", "b", "c"]  # a aparece por 2 caminhos
    assert [n.member_id for n in graph.ancestors("c")] == ["a", "b"]
    assert graph.ancestors("a") == ()
    with pytest.raises(KeyError):
        graph.ancestors("zzz")


def test_population_dead_members_follow_episode_status():
    _, population = _population()
    assert population.dead_members == ()
    population.members[0].episode.status = "dead"
    assert [m.member_id for m in population.dead_members] == [population.members[0].member_id]
    assert population.members[0] not in population.active_members
    assert population.members[0] not in population.failed_members


# ----------------------------------------------------------- mutação do cérebro
def test_brain_mutation_is_deterministic_independent_and_validated():
    parent = _brain(3)
    before = parent.flatten_parameters()
    child = parent.mutate(seed=9, mutation_rate=0.5, mutation_strength=0.2)
    again = parent.mutate(seed=9, mutation_rate=0.5, mutation_strength=0.2)
    assert child.flatten_parameters() == again.flatten_parameters()
    assert child.flatten_parameters() != before
    assert parent.flatten_parameters() == before  # progenitor intacto
    assert child.seed == 9
    for kwargs in ({"mutation_rate": -0.1}, {"mutation_rate": 1.1},
                   {"mutation_strength": -1.0}, {"mutation_strength": math.inf},
                   {"mutation_strength": math.nan}):
        with pytest.raises(ValueError):
            parent.mutate(seed=1, **kwargs)


def test_brain_mutation_with_zero_rate_still_changes_one_parameter():
    parent = _brain(4)
    child = parent.mutate(seed=2, mutation_rate=0.0, mutation_strength=0.3)
    diffs = [a != b for a, b in zip(parent.flatten_parameters(), child.flatten_parameters())]
    assert sum(diffs) == 1
    same = parent.mutate(seed=2, mutation_rate=1.0, mutation_strength=0.0)
    assert len(same.flatten_parameters()) == len(parent.flatten_parameters())

def test_checkpoint_publication_never_overwrites_under_concurrent_same_id(tmp_path, monkeypatch):
    phase, population = _population()
    repository = FileGenerationCheckpointRepository(tmp_path)
    destination = repository.directory / "generation-race.json"
    barrier = threading.Barrier(2)
    original_exists = Path.exists

    def synchronized_exists(path):
        if path == destination:
            barrier.wait(timeout=10)
            return False
        return original_exists(path)

    monkeypatch.setattr(Path, "exists", synchronized_exists)

    def save_once():
        try:
            repository.save("generation-race", population)
            return "saved"
        except PersistenceError:
            return "exists"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: save_once(), range(2)))

    assert sorted(outcomes) == ["exists", "saved"]
    restored, document = repository.load("generation-race", phase)
    assert document["checkpoint_id"] == "generation-race"
    assert restored.generation == population.generation
