"""Regressão: `record_failure` em diário sem `begin_generation` não pode inutilizá-lo.

Antes da correção, o arquivo era gravado sem `kind` e `schema_version`; `read()`,
`interrupted_checkpoint()` e o `begin_generation` seguinte levantavam `ValueError`.
Isso ocorre na prática quando o coordenador tem diário mas não tem repositório de
checkpoints (a gravação de `begin_generation` exige os dois).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.persistence.run_recovery import RunRecoveryJournal


def test_failure_on_fresh_journal_leaves_it_readable(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "fresh")
    journal.record_failure(3, RuntimeError("boom"))

    state = journal.read()
    assert state["kind"] == "neural_link_game_run"
    assert state["schema_version"] == RunRecoveryJournal.SCHEMA_VERSION
    assert state["status"] == "interrupted"
    assert state["active_generation"] == 3
    event = state["events"][-1]
    assert (event["event"], event["generation"]) == ("generation_failed", 3)
    assert (event["error_type"], event["error"]) == ("RuntimeError", "boom")


def test_fresh_journal_failure_has_no_resume_checkpoint(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "fresh")
    journal.record_failure(0, ValueError("x"))
    assert journal.interrupted_checkpoint() is None


def test_begin_generation_still_works_after_a_failure_on_a_fresh_journal(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "fresh")
    journal.record_failure(1, RuntimeError("primeira"))
    journal.begin_generation(2, "generation-0002")

    state = journal.read()
    assert state["status"] == "running"
    assert journal.interrupted_checkpoint() == "generation-0002"
    assert [e["event"] for e in state["events"]] == ["generation_failed", "generation_started"]


def test_repeated_failures_on_a_fresh_journal_accumulate(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "fresh")
    journal.record_failure(1, RuntimeError("a"))
    journal.record_failure(1, KeyError("b"))
    events = journal.read()["events"]
    assert [e["error_type"] for e in events] == ["RuntimeError", "KeyError"]


def test_failure_on_started_journal_keeps_existing_fields(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "started")
    journal.begin_generation(5, "generation-0005", "generation-0006")
    before = journal.read()
    journal.record_failure(5, RuntimeError("x"))
    after = journal.read()
    for key in ("kind", "schema_version", "started_at", "resume_checkpoint_id",
                "pending_next_checkpoint_id"):
        assert after[key] == before[key]
    assert after["status"] == "interrupted"


def test_coordinator_with_journal_but_no_checkpoints_keeps_journal_usable(tmp_path):
    journal = RunRecoveryJournal(tmp_path, "coordinator")
    coordinator = EvolutionCoordinator(recovery_journal=journal)
    coordinator.fail_generation(SimpleNamespace(generation=2), RuntimeError("caiu"))

    assert journal.read()["status"] == "interrupted"
    with pytest.raises(RuntimeError, match="não contém uma geração interrompida"):
        coordinator.restore_interrupted_run(create_single_goal_400_phase())
