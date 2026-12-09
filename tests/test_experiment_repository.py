"""ExperimentRepository: ciclo de vida, gravação de gerações (colaboradores simulados), leitura e exportações."""

import csv
import json
import threading
from types import SimpleNamespace

import pytest

from neural_link_game.lab.repository import ExperimentRepository

EXP = "alpha"


@pytest.fixture
def repo(tmp_path):
    return ExperimentRepository(tmp_path)


def _fake_member(member_id, genome, *, parents=(), generation=0, discoveries=(), metrics=None, seed=5):
    record = {"payload": {
        "actions": [1, 2, 3], "observations": [1, 2], "network_traces": [1],
        "metadata": {"seed": 7, "experiment_seed": seed, "code_version": "0.1.0",
                     "knowledge_version": "kv-1", "individual_diagnostics": {"d": 1}},
    }}
    result = SimpleNamespace(
        record_json=json.dumps(record), events=list(discoveries),
        metrics=metrics or {"steps": 10, "elapsed_seconds": 1.0, "collisions": 1, "deaths": 0},
        status="completed", reason="goal", score=5,
        trajectory=(SimpleNamespace(x=0.0, y=1.0), SimpleNamespace(x=2.0, y=3.0)),
    )
    episode = SimpleNamespace(
        episode_id=f"ep-{member_id}", result=lambda: result,
        collective_communication_stats={"sent": 1},
        collective_publication_report=lambda: {"published": 2},
        collective_query_interval_ticks=5, collective_query_stats={"queries": 3},
        phase=SimpleNamespace(phase_id="fase", revision=2), config=SimpleNamespace(seed=11),
    )
    config = SimpleNamespace(input_size=2, hidden_layers=(3,), output_size=2,
                             hidden_activation="tanh", output_activation="tanh")
    brain = SimpleNamespace(
        config=config, parameter_count=len(genome), to_dict=lambda: {"w": list(genome)},
        flatten_parameters=lambda: list(genome),
    )
    return SimpleNamespace(member_id=member_id, brain_id=f"b-{member_id}", generation=generation,
                           parent_ids=tuple(parents), episode=episode, brain=brain)


def _population(members, generation=0):
    return SimpleNamespace(generation=generation, members=tuple(members), population_id="pop", size=len(members))


def _doc(**kw):
    return SimpleNamespace(to_dict=lambda: kw, **kw)


def _record(repo, generation=0, *, knowledge=None, experiment=EXP, parents=None):
    discoveries = [{"name": "discovery.new"}, {"name": "discovery.known"}, {"name": "outro"}]
    members = [_fake_member("m1", [0.0, 1.0], generation=generation, discoveries=discoveries),
               _fake_member("m2", [1.0, 1.0], generation=generation)]
    children = [_fake_member("c1", [0.5, 1.0], parents=parents or ("m1", "m2", "fantasma"))]
    report = SimpleNamespace(to_dict=lambda: {"r": 1}, completion_rate=0.5, survival_rate=1.0,
                             best_score=9, mean_score=4.5)
    return repo.record_generation(
        experiment, population=_population(members, generation),
        evaluation=_doc(e=1), report=report, selection=_doc(s=1),
        diversity=SimpleNamespace(to_dict=lambda: {"mean_distance": 0.25}),
        next_population=_population(children, generation + 1), collective_memory=knowledge,
    )


# ------------------------------------------------------------------- ciclo
def test_create_experiment_layout_and_manifest(repo):
    directory = repo.create_experiment(EXP, name="N", metadata={"k": 1})
    assert directory == repo.root / EXP
    for sub in ("generations", "episodes", "brains"):
        assert (directory / sub).is_dir()
    manifest = repo.read_manifest(EXP)
    assert manifest["status"] == "running" and manifest["generations"] == [] and manifest["metadata"] == {"k": 1}
    assert manifest["schema_version"] == 1 and manifest["created_at"].endswith("+00:00")


@pytest.mark.parametrize("bad", ["", "a b", "a/b", "../x", "ç", None, 3])
def test_ids_are_validated(repo, bad):
    with pytest.raises(ValueError, match="ID"):
        repo.create_experiment(bad, name="N", metadata={})
    with pytest.raises(ValueError, match="ID"):
        repo.read_manifest(bad)
    with pytest.raises(ValueError, match="ID"):
        repo.read_episode(EXP, bad)


def test_create_experiment_rejects_bad_arguments_and_duplicates(repo):
    with pytest.raises(ValueError, match="name"):
        repo.create_experiment(EXP, name="  ", metadata={})
    with pytest.raises(ValueError, match="name"):
        repo.create_experiment(EXP, name=3, metadata={})
    with pytest.raises(TypeError):
        repo.create_experiment(EXP, name="N", metadata=[])
    assert not (repo.root / EXP).exists()
    repo.create_experiment(EXP, name="N", metadata={})
    with pytest.raises(FileExistsError):
        repo.create_experiment(EXP, name="N", metadata={})


def test_create_experiment_cleans_up_on_failure(repo):
    with pytest.raises(ValueError):
        repo.create_experiment(EXP, name="N", metadata={"x": float("nan")})  # allow_nan=False
    assert not (repo.root / EXP).exists()


def test_unsupported_schema_version_is_rejected(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    path = repo.root / EXP / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["schema_version"] = 99
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Versão"):
        repo.read_manifest(EXP)


def test_list_experiments_sorted_skips_corrupted_and_fills_defaults(repo):
    repo.create_experiment("b-exp", name="B", metadata={"m": 1})
    repo.create_experiment("a-exp", name="A", metadata={})
    (repo.root / "quebrado").mkdir()
    (repo.root / "quebrado" / "manifest.json").write_text("{não", encoding="utf-8")
    (repo.root / "vazio").mkdir()
    listed = repo.list_experiments()
    assert [item["experiment_id"] for item in listed] == ["a-exp", "b-exp"]
    assert listed[1]["metadata"] == {"m": 1} and listed[0]["status"] == "running"
    assert listed[0]["latest_generation"] == 0
    # manifesto antigo sem status/metadata
    (repo.root / "a-exp" / "manifest.json").write_text(
        json.dumps({"experiment_id": "a-exp", "name": "A"}), encoding="utf-8")
    old = repo.list_experiments()[0]
    assert old["status"] == "unknown" and old["metadata"] == {} and old["created_at"] is None


def test_finish_experiment_validates_status(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    with pytest.raises(ValueError, match="status"):
        repo.finish_experiment(EXP, status="running")
    assert repo.read_manifest(EXP)["status"] == "running"
    repo.finish_experiment(EXP)
    manifest = repo.read_manifest(EXP)
    assert manifest["status"] == "completed" and "finished_at" in manifest
    repo.finish_experiment(EXP, status="cancelled")
    assert repo.read_manifest(EXP)["status"] == "cancelled"


def test_delete_experiment_guards(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    repo.create_experiment("outro", name="O", metadata={})
    with pytest.raises(FileNotFoundError):
        repo.delete_experiment("ausente")
    with pytest.raises(ValueError, match="ID"):
        repo.delete_experiment("../x")
    # manifesto com ID divergente do diretório não pode ser apagado
    path = repo.root / EXP / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["experiment_id"] = "outro"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="não corresponde"):
        repo.delete_experiment(EXP)
    assert (repo.root / EXP).exists()
    data["experiment_id"] = EXP
    path.write_text(json.dumps(data), encoding="utf-8")
    repo.delete_experiment(EXP)
    assert not (repo.root / EXP).exists() and (repo.root / "outro").exists()


# ------------------------------------------------------------- record_generation
def test_record_generation_document_contents(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    path = _record(repo)
    assert path == repo.root / EXP / "generations" / "000000.json"
    doc = repo.read_generation(EXP, 0)
    assert doc["population_id"] == "pop" and doc["population_size"] == 2 and doc["seed"] == 11
    assert doc["phase_ids"] == ["fase"] and doc["phase_revisions"] == [2]
    assert doc["code_version"] == "0.1.0" and doc["knowledge_versions"] == ["kv-1"]
    assert doc["knowledge_snapshot"] is None
    assert (doc["report"], doc["evaluation"], doc["selection"]) == ({"r": 1}, {"e": 1}, {"s": 1})
    first = doc["individuals"][0]
    assert first["member_id"] == "m1" and first["status"] == "completed" and first["reason"] == "goal"
    assert (first["actions"], first["observations"], first["network_trace_count"]) == (3, 2, 1)
    assert (first["episode_seed"], first["experiment_seed"]) == (7, 5)
    assert first["diagnostics"] == {"d": 1}
    assert first["collective_communication"] == {"sent": 1} and first["collective_publication"] == {"published": 2}
    assert first["collective_query"] == {"interval_ticks": 5, "queries": 3}
    assert (first["new_discoveries"], first["known_discoveries"]) == (1, 1)
    assert [d["name"] for d in first["discoveries"]] == ["discovery.new", "discovery.known"]
    assert first["trajectory"] == [{"x": 0.0, "y": 1.0}, {"x": 2.0, "y": 3.0}]
    assert first["episode_record"] == "episodes/ep-m1.json" and first["brain_snapshot"] == "brains/b-m1-g000000.json"
    assert first["network_config"]["hidden_layers"] == [3] and first["parameter_count"] == 2
    assert len(first["genome_sha256"]) == 64
    assert doc["individuals"][0]["genome_sha256"] != doc["individuals"][1]["genome_sha256"]
    agg = doc["aggregate"]
    assert agg["mean_steps"] == 10.0 and agg["mean_elapsed_seconds"] == 1.0
    assert (agg["collisions"], agg["deaths"], agg["new_discoveries"], agg["known_discoveries"]) == (2, 0, 1, 1)
    assert (agg["best_score"], agg["mean_score"], agg["completion_rate"], agg["survival_rate"]) == (9, 4.5, 0.5, 1.0)
    # artefatos brutos
    assert json.loads((repo.root / EXP / "brains" / "b-m1-g000000.json").read_text(encoding="utf-8")) == {"w": [0.0, 1.0]}
    assert repo.read_episode(EXP, "ep-m1")["payload"]["actions"] == [1, 2, 3]


def test_record_generation_offspring_deltas_skip_unknown_parents_and_length_mismatch(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    _record(repo)
    deltas = repo.read_generation(EXP, 0)["offspring_weight_deltas"]
    assert [(d["child_member_id"], d["parent_member_id"]) for d in deltas] == [("c1", "m1"), ("c1", "m2")]
    assert deltas[0]["changed_parameters"] == 1 and deltas[0]["mean_absolute_delta"] == 0.25
    assert deltas[0]["maximum_absolute_delta"] == 0.5
    assert deltas[1]["changed_parameters"] == 1 and deltas[1]["maximum_absolute_delta"] == 0.5


def test_record_generation_manifest_duplicates_and_knowledge_snapshot(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    memory = SimpleNamespace(export_json=lambda *, authorization: '{"k":1}')
    _record(repo, 1, knowledge=memory)
    _record(repo, 0)
    manifest = repo.read_manifest(EXP)
    assert manifest["generations"] == [0, 1] and manifest["latest_generation"] == 0  # último gravado
    assert repo.read_generation(EXP, 1)["knowledge_snapshot"] == "knowledge/generation-000001.json"
    assert (repo.root / EXP / "knowledge" / "generation-000001.json").read_text(encoding="utf-8") == '{"k":1}'
    with pytest.raises(FileExistsError, match="já foi registrada"):
        _record(repo, 1)
    with pytest.raises(FileNotFoundError):
        _record(repo, 2, experiment="inexistente")
    assert list((repo.root / EXP).rglob("*.tmp")) == []


# ---------------------------------------------------------- leitura e exportação
def test_history_and_compare(repo):
    repo.create_experiment(EXP, name="N", metadata={"m": 1})
    repo.create_experiment("vazio", name="V", metadata={})
    _record(repo, 0)
    _record(repo, 1)
    history = repo.history(EXP)
    assert history == {
        "generations": [0, 1], "best_score": [9, 9], "mean_score": [4.5, 4.5], "completion_rate": [0.5, 0.5],
        "survival_rate": [1.0, 1.0], "diversity": [0.25, 0.25], "new_discoveries": [1, 1], "known_discoveries": [1, 1],
    }
    result = repo.compare([EXP, "vazio"])["experiments"]
    assert result[0]["latest_generation"] == 1 and result[0]["best_score"] == 9 and result[0]["metadata"] == {"m": 1}
    assert result[1]["latest_generation"] is None and result[1]["best_score"] is None
    assert result[1]["history"]["generations"] == []
    assert repo.compare([]) == {"experiments": []}


def test_export_raw_csv(repo, tmp_path):
    repo.create_experiment(EXP, name="N", metadata={})
    _record(repo, 0)
    out = repo.export_raw_csv(EXP, tmp_path / "x" / "raw.csv")
    with out.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2 and rows[0]["member_id"] == "m1" and rows[0]["generation"] == "0"
    assert rows[0]["steps"] == "10" and rows[0]["collisions"] == "1" and rows[0]["wrong_paths"] == "0"
    assert rows[0]["new_discoveries"] == "1"
    assert not list(out.parent.glob(".*.tmp"))
    repo.create_experiment("vazio", name="V", metadata={})
    only_header = repo.export_raw_csv("vazio", tmp_path / "e.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(only_header) == 1 and only_header[0].startswith("generation,member_id")


def test_export_json_and_episode(repo, tmp_path):
    repo.create_experiment(EXP, name="N", metadata={})
    _record(repo, 0)
    full = json.loads(repo.export_json(EXP, tmp_path / "d" / "f.json").read_text(encoding="utf-8"))
    assert set(full) == {"manifest", "generations", "episodes"} and set(full["episodes"]) == {"ep-m1", "ep-m2"}
    light = json.loads(repo.export_json(EXP, tmp_path / "l.json", include_raw_episodes=False).read_text(encoding="utf-8"))
    assert "episodes" not in light and light["generations"][0]["generation"] == 0
    episode = repo.export_episode_json(EXP, "ep-m2", tmp_path / "ep.json")
    assert json.loads(episode.read_text(encoding="utf-8")) == repo.read_episode(EXP, "ep-m2")
    with pytest.raises(FileNotFoundError):
        repo.export_episode_json(EXP, "nao-existe", tmp_path / "z.json")


def test_mean_helper_and_atomic_write(repo, tmp_path):
    assert ExperimentRepository._mean([]) == 0.0
    assert ExperimentRepository._mean(iter([1, 2, 6])) == 3.0
    target = tmp_path / "n" / "f.txt"
    ExperimentRepository._write_text(target, "a\nb")
    assert target.read_bytes() == b"a\nb" and not list(target.parent.glob(".*.tmp"))
    with pytest.raises(ValueError):
        ExperimentRepository._write_json(target, {"x": float("inf")})
    assert target.read_bytes() == b"a\nb"  # falha não corrompe o arquivo anterior

def test_record_generation_replay_is_idempotent_and_repairs_manifest(repo):
    repo.create_experiment(EXP, name="N", metadata={})
    path = _record(repo, 0)
    manifest_path = repo.root / EXP / "manifest.json"
    manifest = repo.read_manifest(EXP)
    manifest["generations"] = []
    manifest["latest_generation"] = None
    repo._write_json(manifest_path, manifest)

    replayed = _record(repo, 0)

    assert replayed == path
    repaired = repo.read_manifest(EXP)
    assert repaired["generations"] == [0]
    assert repaired["latest_generation"] == 0
    assert repo.read_generation(EXP, 0)["population_id"] == "pop"


def test_concurrent_generation_records_preserve_manifest_index(repo, monkeypatch):
    repo.create_experiment(EXP, name="N", metadata={})
    original_read_manifest = repo._read_manifest
    first_reads = threading.Barrier(2)
    local = threading.local()

    def synchronized_read_manifest(experiment_id):
        read_count = getattr(local, "read_count", 0)
        local.read_count = read_count + 1
        manifest = original_read_manifest(experiment_id)
        if read_count == 0:
            first_reads.wait(timeout=5)
        return manifest

    monkeypatch.setattr(repo, "_read_manifest", synchronized_read_manifest)
    errors = []

    def record(generation):
        try:
            _record(repo, generation)
        except Exception as exc:  # pragma: no cover - falha é reerguida abaixo
            errors.append(exc)

    threads = [threading.Thread(target=record, args=(generation,)) for generation in (0, 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert not any(thread.is_alive() for thread in threads)
    assert errors == []
    monkeypatch.undo()
    manifest = repo.read_manifest(EXP)
    assert manifest["generations"] == [0, 1]
    assert {repo.read_generation(EXP, generation)["generation"] for generation in (0, 1)} == {0, 1}
