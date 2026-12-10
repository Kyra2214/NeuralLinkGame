from __future__ import annotations

import pytest

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.memory.collective_memory import CollectiveMemory


# Capability do avaliador (módulo 33): search() bruta só com ela.
AUTH = issue_evaluator_authorization()

# Fase B (2026-12-09): as descobertas destes testes usam o tipo
# "item-collected" (+2 na tabela oficial). O tipo sintético anterior
# ("safe-route") não tem valor oficial e, pela regra 10, não gera claim
# — os testes aqui verificam o mecanismo de claim, não o valor.


def _report(memory, individual_id, episode_id, tick):
    return memory.classify_and_record(
        "item-collected:phase-a:1:safe-route-item",
        phase_id="phase-a",
        phase_revision=1,
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=tick,
        context_id="sector-a",
        metadata={
            "state": {"sensor": [0.1, 0.2], "sample": tick},
            "action": {"move": [0.0, 1.0]},
            "consequence": {"event": "safe-passage"},
        },
        validated=True,
    )


def test_two_distinct_individuals_are_required_for_validation_and_reward(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)

    assert _report(memory, "agent-a", "life-a", 10) is True
    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) is False
    assert memory.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) == ()

    # Uma segunda observação da mesma vida não é uma fonte independente.
    assert _report(memory, "agent-a", "life-a", 11) is False
    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) is False

    # Um segundo indivíduo confirma e promove a descoberta.
    assert _report(memory, "agent-b", "life-b", 12) is False
    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) is True
    visible = memory.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )
    assert len(visible) == 1
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-a"
    assert rewards[0]["episode_id"] == "life-a"
    assert rewards[0]["amount"] == 2

def test_promotion_uses_first_complete_independent_evidence_payload(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    memory.classify_and_record(
        "item-collected:phase-a:1:safe-route-item",
        phase_id="phase-a",
        phase_revision=1,
        individual_id="agent-unverified",
        generation=0,
        episode_id="life-unverified",
        tick=1,
        context_id="sector-a",
        metadata={"note": "relato inicial sem evidência completa"},
        validated=False,
    )
    for individual_id, episode_id, tick in (
        ("agent-b", "life-b", 2),
        ("agent-c", "life-c", 3),
    ):
        memory.classify_and_record(
            "item-collected:phase-a:1:safe-route-item",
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
                "lesson": "verified safe passage",
            },
            validated=True,
        )

    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )
    visible = memory.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )
    assert visible[0]["payload"]["metadata"]["lesson"] == "verified safe passage"
    rewards = memory.pending_rewards()
    assert rewards[0]["individual_id"] == "agent-b"
    assert rewards[0]["episode_id"] == "life-b"


def test_spatial_cell_is_global_across_decision_contexts(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    metadata = {
        "state": {"sensor": [0.1]},
        "action": {"move": [1.0, 0.0]},
        "consequence": {"cell": {"x": 3, "y": 4}},
    }
    assert memory.classify_and_record(
        "spatial-cell:3:4", phase_id="phase-a", phase_revision=1,
        individual_id="agent-a", generation=0, episode_id="life-a", tick=1,
        context_id="context-a", metadata=metadata, validated=True,
    ) is True
    assert memory.classify_and_record(
        "spatial-cell:3:4", phase_id="phase-a", phase_revision=1,
        individual_id="agent-b", generation=0, episode_id="life-b", tick=2,
        context_id="context-b", metadata=metadata, validated=True,
    ) is False
    assert len(memory.search(phase_id="phase-a", phase_revision=1, authorization=AUTH)) == 1
    assert memory.is_validated(
        "spatial-cell:3:4", phase_id="phase-a", phase_revision=1,
        context_id="context-b",
    ) is True
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-a"


def test_manual_validation_cannot_bypass_two_independent_sources(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _report(memory, "agent-a", "life-a", 10)
    record = memory.search(
        phase_id="phase-a", phase_revision=1, context_id="sector-a",
        authorization=AUTH,
    )[0]

    with pytest.raises(ValueError, match="duas confirmações"):
        memory.set_validation(
            record["record_id"],
            status="validated",
            confidence=1.0,
            reviewer="manual-review",
            reason="Uma única observação não basta.",
        )


def test_non_eligible_candidate_does_not_count_as_confirmation(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    memory.classify_and_record(
        "item-collected:phase-a:1:safe-route-item",
        phase_id="phase-a",
        phase_revision=1,
        individual_id="agent-a",
        generation=0,
        episode_id="life-a",
        tick=10,
        context_id="sector-a",
        metadata={"note": "relato sem evidência observacional completa"},
        validated=False,
    )
    _report(memory, "agent-b", "life-b", 12)

    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) is False


def test_duplicate_evidence_can_be_promoted_to_independent_confirmation(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    evidence = {
        "state": {"sensor": [0.1, 0.2], "sample": 10},
        "action": {"move": [0.0, 1.0]},
        "consequence": {"event": "safe-passage"},
    }
    params = {
        "phase_id": "phase-a",
        "phase_revision": 1,
        "individual_id": "agent-a",
        "generation": 0,
        "episode_id": "life-a",
        "tick": 10,
        "context_id": "sector-a",
        "metadata": evidence,
    }

    memory.classify_and_record("item-collected:phase-a:1:safe-route-item", **params, validated=False)
    memory.classify_and_record("item-collected:phase-a:1:safe-route-item", **params, validated=True)

    # A promoção da mesma evidência não substitui a segunda fonte independente.
    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) is False

    memory.classify_and_record(
        "item-collected:phase-a:1:safe-route-item",
        **{**params, "individual_id": "agent-b", "episode_id": "life-b", "tick": 11},
        validated=True,
    )
    assert memory.is_validated(
        "item-collected:phase-a:1:safe-route-item", phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) is True
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-a"
