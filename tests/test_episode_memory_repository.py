"""Repositório de memória episódica: validações, ajuste tardio idempotente, busca e exportação."""

import json
import sqlite3
from types import SimpleNamespace

import pytest

from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository


def _result(status="completed", score=5, tick=10, record_json="{}", **extra):
    return SimpleNamespace(
        status=status,
        score=score,
        final_tick=tick,
        metrics={"steps": tick},
        experience={"total_reward": score, "steps": []},
        record_json=record_json,
        initial_state={"x": 0.0},
        final_state={"x": 1.0},
        **extra,
    )


def _save(repo, episode_id="ep-1", individual="ind-1", generation=0, phase="p1", result=None, revision=1):
    repo.save_episode(
        episode_id=episode_id,
        individual_id=individual,
        generation=generation,
        phase_id=phase,
        phase_revision=revision,
        result=result or _result(),
    )


def test_creates_parent_directory_and_schema(tmp_path):
    path = tmp_path / "deep" / "dir" / "ep.sqlite3"
    repo = EpisodeMemoryRepository(path)
    assert repo.database_path == path.resolve()
    with sqlite3.connect(path) as connection:
        version = connection.execute(
            "SELECT value FROM experience_metadata WHERE key = 'schema_version'"
        ).fetchone()
    # Módulo 28 (G-1): o banco passou a v3 (coluna interface_signature).
    assert version == ("3",)
    EpisodeMemoryRepository(path)  # reabrir mantém a mesma versão


def test_rejects_unsupported_schema_version(tmp_path):
    path = tmp_path / "ep.sqlite3"
    EpisodeMemoryRepository(path)
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE experience_metadata SET value = '99' WHERE key = 'schema_version'")
    with pytest.raises(ValueError, match="Versão"):
        EpisodeMemoryRepository(path)


@pytest.mark.parametrize("field", ["episode_id", "individual_id", "phase_id"])
@pytest.mark.parametrize("bad", ["", "   ", None, 3])
def test_save_requires_non_blank_string_ids(tmp_path, field, bad):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    kwargs = dict(
        episode_id="e", individual_id="i", generation=0, phase_id="p", phase_revision=1, result=_result()
    )
    kwargs[field] = bad
    with pytest.raises(ValueError, match="obrigatórios"):
        repo.save_episode(**kwargs)
    assert repo.search() == ()


@pytest.mark.parametrize("generation", [-1, True, 1.5, "1"])
def test_save_rejects_invalid_generation(tmp_path, generation):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    with pytest.raises(ValueError, match="generation"):
        _save(repo, generation=generation)


def test_save_rejects_running_episode_and_duplicate_id(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    with pytest.raises(ValueError, match="execução"):
        _save(repo, result=_result(status="running"))
    _save(repo)
    with pytest.raises(sqlite3.IntegrityError):
        _save(repo)  # episode_id é chave primária; append-only
    assert len(repo.search()) == 1


def test_save_and_search_round_trip_decodes_json_columns(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    _save(repo, revision=7, result=_result(score=-3, tick=4, record_json='{"a":1}'))
    (item,) = repo.search()
    assert item["episode_id"] == "ep-1"
    assert item["phase_revision"] == "7"  # sempre texto
    assert item["outcome"] == "completed"
    assert item["score"] == -3 and item["final_tick"] == 4
    assert item["metrics"] == {"steps": 4}
    assert item["experience"] == {"total_reward": -3, "steps": []}
    assert item["initial_state"] == {"x": 0.0} and item["final_state"] == {"x": 1.0}
    assert item["record_json"] == '{"a":1}'
    assert not any(key.endswith("_json") and key != "record_json" for key in item)


def test_repository_binds_episode_records_to_experiment(tmp_path):
    bound = EpisodeMemoryRepository(tmp_path / "ep.sqlite3", experiment_id="exp-a")
    _save(bound)
    assert bound.search()[0]["experiment_id"] == "exp-a"
    with pytest.raises(ValueError, match="outro experiment_id"):
        EpisodeMemoryRepository(tmp_path / "ep.sqlite3", experiment_id="exp-b").search()
    with pytest.raises(ValueError, match="outro experiment_id"):
        EpisodeMemoryRepository(tmp_path / "ep.sqlite3", experiment_id="exp-b").apply_discovery_reward(
            episode_id="ep-1", record_id="late-r", delta=1, tick=3
        )

    legacy = EpisodeMemoryRepository(tmp_path / "legacy.sqlite3")
    _save(legacy)
    with pytest.raises(ValueError, match="legado"):
        EpisodeMemoryRepository(tmp_path / "legacy.sqlite3", experiment_id="exp-a").search()
    compatible = EpisodeMemoryRepository(
        tmp_path / "legacy.sqlite3", experiment_id="exp-a", allow_legacy=True
    )
    assert compatible.search()[0]["experiment_id"] is None


def test_save_rejects_non_finite_values(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    bad = _result()
    bad.metrics = {"x": float("nan")}
    with pytest.raises(ValueError):
        _save(repo, result=bad)
    assert repo.search() == ()


def test_search_filters_order_and_limit(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    _save(repo, "e1", "a", 0, "p1")
    _save(repo, "e2", "a", 1, "p2")
    _save(repo, "e3", "b", 1, "p1")
    assert {r["episode_id"] for r in repo.search(individual_id="a")} == {"e1", "e2"}
    assert {r["episode_id"] for r in repo.search(generation=1)} == {"e2", "e3"}
    assert {r["episode_id"] for r in repo.search(phase_id="p1")} == {"e1", "e3"}
    assert [r["episode_id"] for r in repo.search(individual_id="a", generation=1, phase_id="p2")] == ["e2"]
    assert repo.search(individual_id="zzz") == ()
    assert len(repo.search(limit=2)) == 2
    # mais recentes primeiro
    times = [r["recorded_at"] for r in repo.search()]
    assert times == sorted(times, reverse=True)
    # generation=0 é filtro válido (não confundir com "sem filtro")
    assert [r["episode_id"] for r in repo.search(generation=0)] == ["e1"]


@pytest.mark.parametrize("limit", [0, -1, 10001, True, 2.0, "5"])
def test_search_rejects_invalid_limit(tmp_path, limit):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    with pytest.raises(ValueError, match="limit"):
        repo.search(limit=limit)


def test_discovery_reward_updates_score_and_is_idempotent(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    _save(repo, result=_result(score=10))
    assert repo.apply_discovery_reward(episode_id="ep-1", record_id="r1", delta=4, tick=3) is True
    assert repo.apply_discovery_reward(episode_id="ep-1", record_id="r1", delta=4, tick=3) is True  # idempotente
    (item,) = repo.search()
    assert item["score"] == 14
    document = json.loads(item["record_json"])
    assert document["score_adjustments"] == [
        {"record_id": "r1", "delta": 4, "tick": 3, "reason": "late_discovery_validation"}
    ]
    assert repo.apply_discovery_reward(episode_id="ep-1", record_id="r2", delta=1, tick=5) is True
    (item,) = repo.search()
    assert item["score"] == 15
    assert [a["record_id"] for a in json.loads(item["record_json"])["score_adjustments"]] == ["r1", "r2"]


def test_discovery_reward_preserves_existing_record_fields(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    _save(repo, result=_result(record_json='{"keep":true}'))
    repo.apply_discovery_reward(episode_id="ep-1", record_id="r", delta=1, tick=0)
    document = json.loads(repo.search()[0]["record_json"])
    assert document["keep"] is True


def test_discovery_reward_unknown_episode_returns_false(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    assert repo.apply_discovery_reward(episode_id="nope", record_id="r", delta=1, tick=0) is False


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(episode_id="", record_id="r", delta=1, tick=0),
        dict(episode_id="e", record_id="", delta=1, tick=0),
        dict(episode_id="e", record_id="r", delta=0, tick=0),
        dict(episode_id="e", record_id="r", delta=-2, tick=0),
        dict(episode_id="e", record_id="r", delta=True, tick=0),
        dict(episode_id="e", record_id="r", delta=1.5, tick=0),
        dict(episode_id="e", record_id="r", delta=1, tick=-1),
        dict(episode_id="e", record_id="r", delta=1, tick=True),
    ],
)
def test_discovery_reward_validates_arguments(tmp_path, kwargs):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    with pytest.raises(ValueError):
        repo.apply_discovery_reward(**kwargs)


@pytest.mark.parametrize("record_json", ["[]", '{"score_adjustments": 3}'])
def test_discovery_reward_rejects_malformed_record_and_rolls_back(tmp_path, record_json):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    _save(repo, result=_result(score=10, record_json=record_json))
    with pytest.raises(ValueError):
        repo.apply_discovery_reward(episode_id="ep-1", record_id="r", delta=2, tick=1)
    (item,) = repo.search()
    assert item["score"] == 10
    assert item["record_json"] == record_json


def test_export_import_round_trip_and_filter(tmp_path):
    source = EpisodeMemoryRepository(tmp_path / "a.sqlite3")
    _save(source, "e1", "a")
    _save(source, "e2", "b")
    full = json.loads(source.export_json())
    # Módulo 28 (G-1): o export passou a v3 (episódios com interface_signature).
    assert full["kind"] == "individual_episodic_memory" and full["schema_version"] == 3
    assert [e["episode_id"] for e in full["episodes"]] == ["e1", "e2"]
    only_a = json.loads(source.export_json(individual_id="a"))
    assert [e["episode_id"] for e in only_a["episodes"]] == ["e1"]
    assert json.loads(source.export_json(individual_id="x"))["episodes"] == []

    target = EpisodeMemoryRepository(tmp_path / "b.sqlite3")
    assert target.import_json(source.export_json()) == 2
    assert target.import_json(source.export_json()) == 0  # INSERT OR IGNORE: sem duplicar
    assert {r["episode_id"] for r in target.search()} == {"e1", "e2"}
    originals = {r["episode_id"]: r for r in source.search()}
    for row in target.search():
        assert row == originals[row["episode_id"]]  # preserva recorded_at e conteúdo


def test_bound_import_preserves_identity_and_rejects_other_experiment(tmp_path):
    source = EpisodeMemoryRepository(tmp_path / "source.sqlite3", experiment_id="exp-a")
    _save(source, "e-a")
    document = source.export_json()

    matching = EpisodeMemoryRepository(tmp_path / "matching.sqlite3", experiment_id="exp-a")
    assert matching.import_json(document) == 1
    assert matching.search()[0]["experiment_id"] == "exp-a"

    other = EpisodeMemoryRepository(tmp_path / "other.sqlite3", experiment_id="exp-b")
    with pytest.raises(ValueError, match="outro experiment_id"):
        other.import_json(document)
    assert other.search() == ()


def test_bound_export_rejects_records_without_matching_experiment_identity(tmp_path):
    path = tmp_path / "bound.sqlite3"
    repository = EpisodeMemoryRepository(path, experiment_id="exp-a")
    _save(repository, "ep-a")
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE individual_episodes SET experiment_id='exp-b' WHERE episode_id='ep-a'"
        )
    with pytest.raises(ValueError, match="outro experiment_id"):
        repository.export_json()

    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE individual_episodes SET experiment_id=NULL WHERE episode_id='ep-a'"
        )
    with pytest.raises(ValueError, match="Registro episódico legado"):
        repository.export_json()

    compatible = EpisodeMemoryRepository(
        path, experiment_id="exp-a", allow_legacy=True
    )
    exported = json.loads(compatible.export_json())
    assert exported["episodes"][0]["experiment_id"] is None


def test_bound_export_rejects_mismatched_record_even_with_legacy_permission(tmp_path):
    path = tmp_path / "mixed.sqlite3"
    repository = EpisodeMemoryRepository(path, experiment_id="exp-a", allow_legacy=True)
    _save(repository, "exp-a-record")
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE individual_episodes SET experiment_id='exp-b' "
            "WHERE episode_id='exp-a-record'"
        )
    with pytest.raises(ValueError, match="outro experiment_id"):
        repository.export_json()


def test_export_is_deterministic(tmp_path):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    _save(repo, "e1")
    assert repo.export_json() == repo.export_json()


def test_import_keeps_existing_episode_instead_of_overwriting(tmp_path):
    source = EpisodeMemoryRepository(tmp_path / "a.sqlite3")
    target = EpisodeMemoryRepository(tmp_path / "b.sqlite3")
    _save(source, "e1", result=_result(score=1))
    _save(target, "e1", result=_result(score=99))
    assert target.import_json(source.export_json()) == 0
    assert target.search()[0]["score"] == 99


@pytest.mark.parametrize(
    "document",
    [
        "não é json",
        "[]",
        json.dumps({"kind": "outro", "schema_version": 1, "episodes": []}),
        # Módulo 28 (G-1): 3 passou a ser aceite (com interface_signature).
        json.dumps({"kind": "individual_episodic_memory", "schema_version": 4, "episodes": []}),
        json.dumps({"kind": "individual_episodic_memory", "schema_version": 1, "episodes": {}}),
    ],
)
def test_import_rejects_incompatible_documents(tmp_path, document):
    repo = EpisodeMemoryRepository(tmp_path / "ep.sqlite3")
    with pytest.raises(ValueError):
        repo.import_json(document)
    assert repo.search() == ()


def test_import_is_atomic_when_a_record_is_incomplete(tmp_path):
    source = EpisodeMemoryRepository(tmp_path / "a.sqlite3")
    _save(source, "e1")
    _save(source, "e2")
    document = json.loads(source.export_json())
    del document["episodes"][1]["metrics"]
    target = EpisodeMemoryRepository(tmp_path / "b.sqlite3")
    with pytest.raises(ValueError, match="incompleto"):
        target.import_json(json.dumps(document))
    assert target.search() == ()  # o primeiro registro válido também foi revertido


def _export_with_record_json(record_json):
    return json.dumps({
        "kind": "individual_episodic_memory",
        "schema_version": 2,
        "episodes": [{
            "episode_id": "ep-1",
            "individual_id": "ind-1",
            "generation": 0,
            "phase_id": "p1",
            "phase_revision": "1",
            "outcome": "completed",
            "score": 5,
            "final_tick": 10,
            "metrics": {},
            "experience": {},
            "record_json": record_json,
            "initial_state": {},
            "final_state": {},
            "recorded_at": 1.0,
        }],
    })


@pytest.mark.parametrize(
    "record_json",
    [
        "não é JSON",
        "[]",
        '{"value": NaN}',
        json.dumps({"kind": "other_record", "schema_version": 1, "payload": {}}),
        json.dumps({"kind": "episode_record", "schema_version": True, "payload": {}}),
        # Versão 2 é suportada desde o módulo 16 (eventos redigidos na
        # escrita); a versão rejeitada aqui passa a ser a 3.
        json.dumps({"kind": "episode_record", "schema_version": 3, "payload": {}}),
        json.dumps({"kind": "episode_record", "schema_version": 1, "payload": []}),
        json.dumps({
            "kind": "episode_record", "schema_version": 1,
            "payload": {"actions": {}},
        }),
    ],
)
def test_import_rejects_invalid_internal_episode_envelopes_atomically(tmp_path, record_json):
    source = EpisodeMemoryRepository(tmp_path / "source.sqlite3")
    _save(source, "prior")
    document = json.loads(source.export_json())
    incoming = json.loads(_export_with_record_json(record_json))["episodes"][0]
    document["episodes"].append(incoming)
    target = EpisodeMemoryRepository(tmp_path / "target.sqlite3")
    with pytest.raises(ValueError):
        target.import_json(json.dumps(document))
    assert target.search() == ()


@pytest.mark.parametrize(
    ("identity_key", "identity_value"),
    [
        ("episode_id", "different-episode"),
        ("individual_id", "different-individual"),
        ("phase_id", "different-phase"),
        ("phase_version", "different-revision"),
    ],
)
def test_import_rejects_conflicting_identity_in_internal_episode_envelope(
    tmp_path, identity_key, identity_value
):
    payload = {"metadata": {identity_key: identity_value}}
    record_json = json.dumps({
        "kind": "episode_record", "schema_version": 1, "payload": payload,
    })
    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite3")
    with pytest.raises(ValueError, match="diverge"):
        repository.import_json(_export_with_record_json(record_json))
    assert repository.search() == ()


def test_import_preserves_legacy_episode_envelope_without_identity_metadata(tmp_path):
    record_json = json.dumps({
        "kind": "episode_record", "schema_version": 1,
        "payload": {"events": [{"name": "legacy.event"}]},
    })
    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite3")
    assert repository.import_json(_export_with_record_json(record_json)) == 1
    # Os bytes armazenados são preservados (append-only); a visão de
    # leitura (módulo 25) marca o envelope legado como restrito.
    import sqlite3
    connection = sqlite3.connect(tmp_path / "episodes.sqlite3")
    stored_bytes = connection.execute(
        "SELECT record_json FROM individual_episodes"
    ).fetchone()[0]
    connection.close()
    assert stored_bytes == record_json
    view = json.loads(repository.search()[0]["record_json"])
    assert view["payload"]["redaction"]["legacy_unredacted"] is True
    assert view["payload"]["events"] == [{"name": "legacy.event"}]


def test_export_rejects_internal_episode_identity_conflict(tmp_path):
    path = tmp_path / "episodes.sqlite3"
    repository = EpisodeMemoryRepository(path)
    record_json = json.dumps({
        "kind": "episode_record", "schema_version": 1,
        "payload": {"metadata": {"individual_id": "wrong-individual"}},
    })
    _save(repository, result=_result(record_json=record_json))
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE individual_episodes SET record_json=? WHERE episode_id='ep-1'",
            (record_json,),
        )
    with pytest.raises(ValueError, match="diverge"):
        repository.export_json()


@pytest.mark.parametrize(
    "record_json",
    [
        "não é JSON",
        json.dumps({"kind": "episode_record", "schema_version": 9, "payload": {}}),
        json.dumps({"kind": "episode_record", "schema_version": 1, "payload": []}),
    ],
)
def test_export_rejects_malformed_internal_episode_envelope(tmp_path, record_json):
    repository = EpisodeMemoryRepository(tmp_path / "episodes.sqlite3")
    _save(repository, result=_result(record_json=record_json))
    with pytest.raises(ValueError):
        repository.export_json()
