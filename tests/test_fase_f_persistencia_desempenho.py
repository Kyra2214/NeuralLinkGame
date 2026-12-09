"""Fase F — Persistência e desempenho (missão pós-forense 12x12).

Causas raiz investigadas nesta fase (ver
``docs/forense-12x12/fase-F-persistencia-desempenho.md``):

- ~265.000 commits SQLite no experimento 12x12 (3 conexões por relato de
  descoberta, sem loteamento) e ``knowledge_version`` O(N)/geração.
- Memória coletiva SQLite e run.log perdidos em tmpfs (``/tmp``): sem
  genealogia, genomas, trajetórias, eventos, claims nem estado temporal
  persistidos fora do armazenamento temporário, a reprodução ficou NÃO
  VERIFICÁVEL — e os dados perdidos não têm fonte de recuperação.
- Amplificação ~3x do payload da observação no SQLite.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.persistence.experiment_artifacts import (
    ExperimentArtifacts,
    filesystem_type,
    is_ephemeral_filesystem,
    resolve_durable_directory,
)

STATE = [round(0.01 * i, 3) for i in range(60)]
ACTION = [0.5, -0.5, 0.25, 0.0]


def _metadata(tick: int = 1) -> dict:
    return {
        "state": list(STATE),
        "action": list(ACTION),
        "consequence": {
            "event": "spatial-cell-entered",
            "cell": {"x": 1, "y": 2},
            "tick": tick,
        },
    }


def _record(
    memory: CollectiveMemory,
    discovery_id: str = "spatial-cell:1:2",
    individual_id: str = "agent-a",
    tick: int = 1,
    generation: int = 0,
) -> bool:
    return memory.classify_and_record(
        discovery_id,
        phase_id="phase-f",
        phase_revision=1,
        individual_id=individual_id,
        generation=generation,
        episode_id=f"ep-{individual_id}",
        tick=tick,
        context_id="sector-a",
        metadata=_metadata(tick),
    )


def _validated_record(memory: CollectiveMemory, discovery_id: str = "spatial-cell:1:2") -> None:
    """Um registro validado (duas fontes individuais distintas)."""
    _record(memory, discovery_id, "agent-a", tick=1)
    _record(memory, discovery_id, "agent-b", tick=2)
    assert memory.is_validated(
        discovery_id, phase_id="phase-f", phase_revision=1, context_id="sector-a"
    )


# ------------------------------------------------------------ loteamento
def test_round_batches_many_reports_into_one_transaction(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    baseline = memory.stats()["totals"]
    for base in range(0, 200, 19):
        with memory.round():
            for i in range(base, min(base + 19, 200)):
                _record(memory, f"spatial-cell:{i % 12}:{i // 12}", "agent-a", tick=i)
    totals = memory.stats()["totals"]
    assert memory.stats()["rounds"]["rounds"] == 11
    assert totals["transactions"] - baseline["transactions"] == 11
    assert totals["connections_opened"] - baseline["connections_opened"] == 0
    assert totals["classifications"] - baseline["classifications"] == 200
    assert memory.table_counts()["discovery_evidence"] == 200


def test_two_sources_validate_inside_a_round(tmp_path):
    """A promoção por duas fontes funciona dentro da rodada (mesma conexão)."""
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    with memory.round():
        _record(memory, "spatial-cell:3:4", "agent-a", tick=1)
        assert not memory.is_validated(
            "spatial-cell:3:4", phase_id="phase-f", phase_revision=1, context_id="sector-a"
        )
        _record(memory, "spatial-cell:3:4", "agent-b", tick=2)
        assert memory.is_validated(
            "spatial-cell:3:4", phase_id="phase-f", phase_revision=1, context_id="sector-a"
        )
    assert memory.pending_rewards()[0]["individual_id"] == "agent-a"
    # Tabela oficial (Fase B): spatial-cell vale +1.
    assert memory.pending_rewards()[0]["amount"] == 1


def test_round_rollback_on_exception_discards_the_whole_round(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    with pytest.raises(RuntimeError, match="falha simulada"):
        with memory.round():
            _record(memory, "spatial-cell:5:5", "agent-a", tick=1)
            raise RuntimeError("falha simulada")
    assert memory.table_counts()["discoveries"] == 0
    assert memory.table_counts()["discovery_evidence"] == 0
    assert memory.stats()["totals"]["rollbacks"] >= 1
    # A memória continua utilizável depois da rodada desfeita.
    _record(memory, "spatial-cell:5:5", "agent-a", tick=1)
    assert memory.table_counts()["discoveries"] == 1


def test_round_is_reentrant_and_commits_once(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    baseline = memory.stats()["totals"]["transactions"]
    with memory.round():
        _record(memory, "spatial-cell:1:1", "agent-a", tick=1)
        with memory.round():
            _record(memory, "spatial-cell:1:2", "agent-a", tick=2)
    assert memory.stats()["totals"]["transactions"] - baseline == 1
    assert memory.table_counts()["discoveries"] == 2


def test_non_persistent_round_is_a_counted_noop(tmp_path):
    """Sem conexão persistente, a rodada só conta: cada operação confirma na hora."""
    memory = CollectiveMemory(
        tmp_path / "c.sqlite3", allow_unscoped=True, persistent_connection=False
    )
    baseline = memory.stats()["totals"]
    with memory.round():
        for i in range(10):
            _record(memory, f"spatial-cell:{i}:0", "agent-a", tick=i)
    totals = memory.stats()["totals"]
    assert totals["transactions"] - baseline["transactions"] == 10
    assert totals["connections_opened"] - baseline["connections_opened"] == 10
    assert memory.stats()["rounds"]["rounds"] == 1
    assert memory.table_counts()["discovery_evidence"] == 10


def test_checkpoint_requires_no_open_round(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    with memory.round():
        with pytest.raises(RuntimeError, match="dentro de uma rodada"):
            memory.checkpoint()
    info = memory.checkpoint()
    assert info["busy"] == 0


# ------------------------------------------------------------ knowledge_version
def test_knowledge_version_first_read_matches_export_hash(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _record(memory, "spatial-cell:1:2", "agent-a", tick=1)
    version = memory.knowledge_version
    assert version == hashlib.sha256(
        memory.export_json(authorization=issue_evaluator_authorization()).encode("utf-8")
    ).hexdigest()[:20]


def test_knowledge_version_changes_on_mutation_and_is_stable_without_it(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _record(memory, "spatial-cell:1:2", "agent-a", tick=1)
    before = memory.knowledge_version
    assert memory.knowledge_version == before
    _record(memory, "spatial-cell:1:3", "agent-a", tick=2)
    after = memory.knowledge_version
    assert after != before
    assert memory.knowledge_version == after


def test_knowledge_version_survives_reopen_and_needs_no_export(tmp_path):
    """O(1): depois da primeira leitura, a versão não exporta o acervo."""
    path = tmp_path / "c.sqlite3"
    memory = CollectiveMemory(path, allow_unscoped=True)
    _validated_record(memory)
    before = memory.knowledge_version
    memory.close()
    reopened = CollectiveMemory(path, allow_unscoped=True)
    assert reopened.knowledge_version == before
    # Prova de O(1): mesmo com a exportação quebrada, a versão responde.
    reopened._export_json_raw = lambda: (_ for _ in ()).throw(RuntimeError("sem exportação"))
    assert reopened.knowledge_version == before
    _record(reopened, "spatial-cell:9:9", "agent-a", tick=9)
    assert reopened.knowledge_version != before
    reopened.close()


def test_knowledge_version_tracks_claims_and_imports(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _validated_record(memory)
    version = memory.knowledge_version
    record_id = memory.pending_rewards()[0]["record_id"]
    assert memory.mark_reward_applied(record_id)
    assert memory.knowledge_version != version
    version = memory.knowledge_version
    exported = memory.export_json(authorization=issue_evaluator_authorization())
    # Re-importar o mesmo documento não muda o conteúdo — nem a versão.
    assert memory.import_json(exported) == 0
    assert memory.knowledge_version == version
    other = CollectiveMemory(tmp_path / "d.sqlite3", allow_unscoped=True)
    assert other.import_json(exported) == 1
    version_other = other.knowledge_version
    assert other.import_json(exported) == 0
    assert other.knowledge_version == version_other
    other.close()


def test_validation_history_has_record_index(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    with sqlite3.connect(memory.database_path) as db:
        indexes = {
            row[1]
            for row in db.execute("SELECT * FROM sqlite_master WHERE type='index'")
        }
    assert "idx_validation_history_record" in indexes


# ------------------------------------------------------------ dedup do payload
def test_evidence_metadata_no_longer_duplicates_state_action_consequence(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _validated_record(memory)
    with sqlite3.connect(memory.database_path) as db:
        row = db.execute(
            "SELECT state_json, metadata_json FROM discovery_evidence LIMIT 1"
        ).fetchone()
    assert json.loads(row[0]) == STATE
    stored_metadata = json.loads(row[1])
    assert "state" not in stored_metadata
    assert "action" not in stored_metadata
    assert "consequence" not in stored_metadata


def test_search_still_exposes_state_action_consequence_per_evidence(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _validated_record(memory)
    found = memory.search(authorization=issue_evaluator_authorization())
    assert len(found) == 1
    evidence = found[0]["evidence"]
    assert len(evidence) == 2
    assert evidence[0]["state"] == STATE
    assert evidence[0]["action"] == ACTION
    assert evidence[0]["consequence"]["event"] == "spatial-cell-entered"


def test_export_import_round_trip_preserves_records_after_dedup(tmp_path):
    source = CollectiveMemory(tmp_path / "a.sqlite3", allow_unscoped=True)
    _validated_record(source)
    _record(source, "spatial-cell:7:7", "agent-a", tick=5)
    exported = source.export_json(authorization=issue_evaluator_authorization())
    target = CollectiveMemory(tmp_path / "b.sqlite3", allow_unscoped=True)
    assert target.import_json(exported) == 2
    assert target.table_counts()["discovery_evidence"] == 3
    assert target.is_validated(
        "spatial-cell:1:2", phase_id="phase-f", phase_revision=1, context_id="sector-a"
    )
    source_ids = {
        item["record_id"]
        for item in source.search(authorization=issue_evaluator_authorization())
    }
    target_ids = {
        item["record_id"]
        for item in target.search(authorization=issue_evaluator_authorization())
    }
    assert source_ids == target_ids


def test_import_accepts_legacy_full_metadata_rows(tmp_path):
    """Linhas legadas (metadata_json com state/action/consequence) importam.

    O digest da evidência é calculado sobre a forma armazenada — por isso
    o documento antigo, com o digest antigo, continua válido.
    """
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    details = _metadata(tick=1)
    evidence = {
        "record_id": "legacy-record",
        "individual_id": "agent-a",
        "generation": 0,
        "episode_id": "ep-agent-a",
        "tick": 1,
        "state": details["state"],
        "action": details["action"],
        "consequence": details["consequence"],
        "metadata": details,
    }
    evidence_id = hashlib.sha256(
        json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    document = {
        "kind": "collective_memory",
        "schema_version": 3,
        "experiment_id": None,
        "discoveries": [{
            "record_id": "legacy-record",
            "discovery_id": "spatial-cell:1:2",
            "context_key": "legacy-context",
            "phase_id": "phase-f",
            "phase_revision": "1",
            "context_id": "sector-a",
            "status": "candidate",
            "confidence": 0.0,
            "payload": {
                "state": details["state"],
                "action": details["action"],
                "consequence": details["consequence"],
                "metadata": details,
            },
            "first_seen_at": 1.0,
            "last_seen_at": 1.0,
            "observation_count": 1,
            "evidence": [{
                "evidence_id": evidence_id,
                "record_id": "legacy-record",
                "individual_id": "agent-a",
                "generation": 0,
                "episode_id": "ep-agent-a",
                "tick": 1,
                "state_json": json.dumps(details["state"]),
                "action_json": json.dumps(details["action"]),
                "consequence_json": json.dumps(details["consequence"]),
                "metadata_json": json.dumps(details),
                "independent_confirmation": 1,
                "recorded_at": 1.0,
            }],
            "validation_history": [],
            "reward_claim": None,
        }],
    }
    # A identidade contextual tem de ser a canónica para o documento passar.
    from neural_link_game.memory.collective_memory import _record_identity

    context_key, record_id = _record_identity(
        "spatial-cell:1:2", phase_id="phase-f", phase_revision="1", context_id="sector-a"
    )
    document["discoveries"][0]["context_key"] = context_key
    document["discoveries"][0]["record_id"] = record_id
    document["discoveries"][0]["evidence"][0]["record_id"] = record_id
    evidence["record_id"] = record_id
    evidence_id = hashlib.sha256(
        json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    document["discoveries"][0]["evidence"][0]["evidence_id"] = evidence_id
    assert memory.import_json(json.dumps(document)) == 1
    assert memory.table_counts()["discovery_evidence"] == 1


# ------------------------------------------------------------ loteamento de claims
def test_mark_rewards_applied_batches_many_claims_into_one_transaction(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    for i in range(5):
        _validated_record(memory, f"spatial-cell:{i}:0")
    record_ids = [item["record_id"] for item in memory.pending_rewards()]
    assert len(record_ids) == 5
    baseline = memory.stats()["totals"]["transactions"]
    assert memory.mark_rewards_applied(record_ids) == 5
    assert memory.stats()["totals"]["transactions"] - baseline == 1
    assert memory.pending_rewards() == ()
    assert memory.mark_reward_applied(record_ids[0]) is False
    assert memory.mark_rewards_applied([]) == 0
    assert memory.mark_rewards_applied(["inexistente"]) == 0


# ------------------------------------------------------------ diretório durável
def test_tmpfs_is_detected_and_refused_by_default(tmp_path):
    assert filesystem_type("/tmp/fase-f-probe") == "tmpfs"
    assert is_ephemeral_filesystem("/tmp/fase-f-probe")
    with pytest.raises(Exception, match="efémero"):
        resolve_durable_directory("/tmp/fase-f-recusado", allow_ephemeral=False)
    allowed = resolve_durable_directory("/tmp/fase-f-aceite", allow_ephemeral=True)
    assert allowed.is_dir()
    allowed.rmdir()


def test_resolve_durable_directory_accepts_durable_filesystem(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "neural_link_game.persistence.experiment_artifacts.filesystem_type",
        lambda path: "overlay",
    )
    resolved = resolve_durable_directory(tmp_path / "artefatos")
    assert resolved.is_dir()


def test_experiment_artifacts_finalize_writes_verifiable_manifest(tmp_path):
    artifacts = ExperimentArtifacts(tmp_path / "exp", "exp-fase-f", allow_ephemeral=True)
    memory = artifacts.collective_memory()
    _validated_record(memory)
    journal = artifacts.recovery_journal()
    journal.begin_generation(0, "generation-0000", "generation-0001")
    journal.complete_generation(0, "generation-0001")
    manifest = artifacts.finalize(collective_memory=memory)
    memory.close()
    assert artifacts.manifest_path.is_file()
    stored = json.loads(artifacts.manifest_path.read_text(encoding="utf-8"))
    assert stored == manifest
    assert stored["experiment_id"] == "exp-fase-f"
    assert stored["wal_checkpoint"]["status"] == "ok"
    counts = stored["persistence"]["collective"]["table_counts"]
    assert counts["discoveries"] == 1
    assert counts["discovery_evidence"] == 2
    assert stored["persistence"]["collective"]["knowledge_version"] == memory.knowledge_version
    assert stored["persistence"]["journal"]["last_completed_generation"] == 0
    entry = stored["persistence"]["collective"]["file"]
    assert entry["sha256"] == hashlib.sha256(
        artifacts.collective_path.read_bytes()
    ).hexdigest()
    # Reabrir o banco depois do finalize: o conteúdo está lá.
    reopened = CollectiveMemory(artifacts.collective_path, experiment_id="exp-fase-f")
    assert reopened.is_validated(
        "spatial-cell:1:2", phase_id="phase-f", phase_revision=1, context_id="sector-a"
    )
    reopened.close()


# ------------------------------------------------------------ integração
def test_coordinator_run_persists_everything_in_durable_artifacts(tmp_path):
    """2 gerações: checkpoints (genomas+genealogia), memória episódica
    (trajetórias/eventos), memória coletiva, claims e diário — tudo no
    mesmo diretório durável, com loteamento ativo no passo."""
    artifacts = ExperimentArtifacts(tmp_path / "exp", "exp-integracao", allow_ephemeral=True)
    memory = artifacts.collective_memory()
    # Sem repositório de experimento gerido: o coordenador recebe os
    # repositórios de persistência sem experiment_id próprio.
    coordinator = EvolutionCoordinator(
        collective_memory=memory,
        checkpoint_repository=artifacts.checkpoint_repository(),
        episode_memory_repository=artifacts.episode_memory_repository(),
        recovery_journal=artifacts.recovery_journal(),
    )
    phase = create_simple_route_phase()
    population = PopulationFactory().create(
        phase,
        population_size=4,
        seed=7,
        experiment_id="exp-integracao",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=30),
    )
    for generation in range(2):
        result = coordinator.run_generation(population, seed=7 + generation)
        population = result.next_population
    stats = memory.stats()
    assert stats["rounds"]["rounds"] > 0
    assert stats["totals"]["transactions"] < stats["totals"]["classifications"]
    assert memory.table_counts()["discoveries"] > 0
    # Claims aplicados pelo lote do coordenador (nada pendente).
    assert memory.pending_rewards() == ()
    # Checkpoints com genomas, parent_ids e genealogia.
    checkpoints = artifacts.checkpoint_repository().list_checkpoints()
    assert any(item["valid"] for item in checkpoints)
    latest = artifacts.checkpoint_repository().load_latest(phase)
    assert [m.member_id for m in latest[0].members] == [
        m.member_id for m in population.members
    ]
    assert all(isinstance(m.parent_ids, tuple) for m in latest[0].members)
    # Memória episódica: trajetórias e eventos persistidos.
    with sqlite3.connect(artifacts.episodes_path) as db:
        episode_rows = db.execute("SELECT COUNT(*) FROM individual_episodes").fetchone()[0]
    assert episode_rows >= 4
    # Diário: estado temporal da rodada.
    assert artifacts.recovery_journal().read()["last_completed_generation"] == 1
    manifest = artifacts.finalize(collective_memory=memory)
    memory.close()
    assert manifest["persistence"]["collective"]["table_counts"]["discoveries"] > 0
    assert manifest["persistence"]["checkpoints"]
