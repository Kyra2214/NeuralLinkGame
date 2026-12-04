"""Importação da memória coletiva não pode fabricar validação independente."""

import json

import pytest

from neural_link_game.memory.collective_memory import CollectiveMemory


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
    source = CollectiveMemory(tmp_path / "source.sqlite3")
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-a", "life-a", 11)
    exported = json.loads(source.export_json())
    exported["discoveries"][0]["status"] = "validated"
    exported["discoveries"][0]["confidence"] = 1.0

    target = CollectiveMemory(tmp_path / "target.sqlite3")
    with pytest.raises(ValueError, match="duas fontes individuais distintas"):
        target.import_json(json.dumps(exported))

    assert target.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) == ()


def test_import_accepts_validated_record_with_two_independent_sources(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3")
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = source.export_json()

    target = CollectiveMemory(tmp_path / "target.sqlite3")
    assert target.import_json(exported) == 1
    assert len(target.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )) == 1
    assert target.import_json(exported) == 0

def test_import_rejects_independent_confirmation_without_own_consequence(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3")
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = json.loads(source.export_json())
    exported["discoveries"][0]["evidence"][1]["consequence_json"] = None

    target = CollectiveMemory(tmp_path / "target.sqlite3")
    with pytest.raises(ValueError, match="Cada confirmação independente"):
        target.import_json(json.dumps(exported))


def test_import_rejects_validated_record_without_context(tmp_path):
    source = CollectiveMemory(tmp_path / "source.sqlite3")
    _report(source, "agent-a", "life-a", 10)
    _report(source, "agent-b", "life-b", 12)
    exported = json.loads(source.export_json())
    exported["discoveries"][0]["context_id"] = None

    target = CollectiveMemory(tmp_path / "target.sqlite3")
    with pytest.raises(ValueError, match="contexto"):
        target.import_json(json.dumps(exported))
