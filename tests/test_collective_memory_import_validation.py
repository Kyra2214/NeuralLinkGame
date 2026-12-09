"""Importação da memória coletiva não pode fabricar validação independente."""

import json

import pytest

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.memory.collective_memory import CollectiveMemory


# Capability do avaliador (módulo 33): export_json() bruta só com ela.
AUTH = issue_evaluator_authorization()


def _report(memory, individual_id, episode_id, tick):
    return memory.classify_and_record(
        "safe-route",
        phase_id="phase-a",
        phase_revision=1,
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=tick,
        context_id="sector-a",
        metadata={
            "state": {"sensor": [0.1, 0.2]},
            "action": {"move": [0.0, 1.0]},
            "consequence": {"event": "safe-passage"},
        },
        validated=True,
    )


def test_import_rejects_forged_validated_record_with_one_individual(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3", allow_unscoped=True)
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-a", "life-a", 11)
    exported = json.loads(source.export_json(authorization=AUTH))
    exported["discoveries"][0]["status"] = "validated"
    exported["discoveries"][0]["confidence"] = 1.0

    target = CollectiveMemory(tmp_path / "target.sqlite3", allow_unscoped=True)
    with pytest.raises(ValueError, match="duas fontes individuais distintas"):
        target.import_json(json.dumps(exported))

    assert target.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) == ()


def test_import_accepts_validated_record_with_two_independent_sources(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3", allow_unscoped=True)
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = source.export_json(authorization=AUTH)

    target = CollectiveMemory(tmp_path / "target.sqlite3", allow_unscoped=True)
    assert target.import_json(exported) == 1
    assert len(target.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )) == 1
    assert target.import_json(exported) == 0

def test_import_rejects_independent_confirmation_without_own_consequence(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3", allow_unscoped=True)
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = json.loads(source.export_json(authorization=AUTH))
    exported["discoveries"][0]["evidence"][1]["consequence_json"] = None

    target = CollectiveMemory(tmp_path / "target.sqlite3", allow_unscoped=True)
    with pytest.raises(ValueError, match="Cada confirmação independente"):
        target.import_json(json.dumps(exported))

def test_import_merges_two_candidates_and_promotes_once(tmp_path):
    target = CollectiveMemory(tmp_path / "target.sqlite3", allow_unscoped=True)
    source_a = CollectiveMemory(tmp_path / "source-a.sqlite3", allow_unscoped=True)
    source_b = CollectiveMemory(tmp_path / "source-b.sqlite3", allow_unscoped=True)

    _report(source_a, "agent-a", "life-a", 10)
    _report(source_b, "agent-b", "life-b", 12)

    assert target.import_json(source_a.export_json(authorization=AUTH)) == 1
    assert target.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) == ()

    assert target.import_json(source_b.export_json(authorization=AUTH)) == 0
    visible = target.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )
    assert len(visible) == 1
    rewards = target.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-a"
    assert rewards[0]["episode_id"] == "life-a"

    assert target.import_json(source_b.export_json(authorization=AUTH)) == 0
    assert len(target.pending_rewards()) == 1


def test_import_rejects_validated_record_without_context(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3", allow_unscoped=True)
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = json.loads(source.export_json(authorization=AUTH))
    exported["discoveries"][0]["context_id"] = None

    target = CollectiveMemory(tmp_path / "target.sqlite3", allow_unscoped=True)
    with pytest.raises(ValueError, match="contexto"):
        target.import_json(json.dumps(exported))


def test_export_import_preserves_and_enforces_experiment_namespace(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3", experiment_id="experiment-a")
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = json.loads(source.export_json(authorization=AUTH))
    assert exported["experiment_id"] == "experiment-a"

    matching = CollectiveMemory(
        tmp_path / "matching.sqlite3", experiment_id="experiment-a"
    )
    assert matching.import_json(json.dumps(exported)) == 1

    different = CollectiveMemory(
        tmp_path / "different.sqlite3", experiment_id="experiment-b"
    )
    with pytest.raises(ValueError, match="namespace compatível"):
        different.import_json(json.dumps(exported))


def test_legacy_export_without_namespace_is_not_imported_into_marked_experiment(tmp_path):
    source = CollectiveMemory(tmp_path / "legacy.sqlite3", allow_unscoped=True)
    exported = json.loads(source.export_json(authorization=AUTH))
    exported.pop("experiment_id")
    target = CollectiveMemory(
        tmp_path / "target.sqlite3", experiment_id="experiment-a"
    )

    with pytest.raises(ValueError, match="namespace compatível"):
        target.import_json(json.dumps(exported))
