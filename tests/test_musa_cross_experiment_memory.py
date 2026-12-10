"""Módulo 36 (N3): mistura de dados entre experimentos via CollectiveMemory.

A sonda (probes-m30-38/m36_probe.py) mostrou que, COM experiment_id
declarado, não há mistura por nenhuma entrada: reabrir o banco de A com
exp-B é recusado, leitor sem escopo é recusado, marcação retroativa de
histórico é recusada e import_json cruzado é recusado — o isolamento é por
ficheiro + carimbo de namespace na abertura (as consultas SQL não têm
filtro por experiment_id porque as tabelas nem têm essa coluna).

Mas a sonda também confirmou o buraco adjacente: DOIS leitores SEM escopo
no mesmo ficheiro misturam livremente — a descoberta validada e o claim +2
de um "experimento" aparecem no query_for_agent / pending_rewards do
outro. Sem identidade não há o que filtrar. A correção: o construtor exige
experiment_id ou a declaração explícita allow_unscoped=True (ferramenta de
operador que assume o ficheiro). Estes testes travam as duas metades.
"""

import json

import pytest

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.memory.collective_memory import CollectiveMemory

AUTH = issue_evaluator_authorization()


def _validated(memory, marker, *, prefix, context_id):
    # Fase B (2026-12-09): a descoberta usa o tipo "item-collected" (+2
    # na tabela oficial). O id sintético anterior ("note-...") não tem
    # valor oficial e, pela regra 10, não gera claim — estes testes
    # verificam o isolamento entre experimentos, não o valor.
    discovery_id = f"item-collected:phase-a:1:note-{marker}"
    meta = {
        "state": {"sensor": [0.1]},
        "action": {"move": [1.0, 0.0]},
        "consequence": {"event": "note", "marker": marker},
    }
    for who in ("a", "b"):
        memory.classify_and_record(
            discovery_id,
            phase_id="phase-a",
            phase_revision=1,
            individual_id=f"{prefix}-{who}",
            generation=0,
            episode_id=f"life-{prefix}-{who}",
            tick=10,
            context_id=context_id,
            metadata=meta,
            validated=True,
        )
    assert memory.is_validated(
        discovery_id, phase_id="phase-a", phase_revision=1, context_id=context_id
    )


def test_scoped_views_do_not_cross(tmp_path):
    mem_a = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="exp-A")
    mem_b = CollectiveMemory(tmp_path / "b.sqlite3", experiment_id="exp-B")
    _validated(mem_a, "MARKER-EXP-A-7711", prefix="a", context_id="ctx-a")
    _validated(mem_b, "MARKER-EXP-B-8822", prefix="b", context_id="ctx-b")
    assert mem_b.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="ctx-a"
    ) == ()
    assert mem_a.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="ctx-b"
    ) == ()
    rewards_b = mem_b.pending_rewards()
    assert [r["individual_id"] for r in rewards_b] == ["b-a"]
    assert "MARKER-EXP-A-7711" not in json.dumps(rewards_b)


def test_cross_experiment_reopen_refused(tmp_path):
    path = tmp_path / "a.sqlite3"
    CollectiveMemory(path, experiment_id="exp-A")
    with pytest.raises(ValueError, match="outro experimento"):
        CollectiveMemory(path, experiment_id="exp-B")
    with pytest.raises(ValueError, match="outro experimento"):
        CollectiveMemory(path, experiment_id=None, allow_unscoped=True)


def test_legacy_history_cannot_gain_namespace_retroactively(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    legacy = CollectiveMemory(path, allow_unscoped=True)
    _validated(legacy, "MARKER-LEGACY-9933", prefix="c", context_id="ctx-c")
    with pytest.raises(ValueError, match="retroativamente"):
        CollectiveMemory(path, experiment_id="exp-C")


def test_cross_experiment_import_refused(tmp_path):
    mem_a = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="exp-A")
    mem_b = CollectiveMemory(tmp_path / "b.sqlite3", experiment_id="exp-B")
    _validated(mem_a, "MARKER-EXP-A-7711", prefix="a", context_id="ctx-a")
    with pytest.raises(ValueError, match="namespace compatível"):
        mem_b.import_json(mem_a.export_json(authorization=AUTH))


def test_constructor_requires_scope_unless_explicit(tmp_path):
    path = tmp_path / "c.sqlite3"
    with pytest.raises(ValueError, match="experiment_id"):
        CollectiveMemory(path)
    with pytest.raises(TypeError):
        CollectiveMemory(path, allow_unscoped="yes")
    # Com o flag explícito, o modo sem escopo continua disponível.
    unscoped = CollectiveMemory(path, allow_unscoped=True)
    assert unscoped.experiment_id is None
    assert unscoped.allow_unscoped is True


def test_unscoped_shared_file_mixes_by_explicit_assumption(tmp_path):
    """Residual documentado: o flag é a assunção explícita do ficheiro.

    Dois leitores sem escopo no MESMO ficheiro continuam a misturar —
    sem identidade não há o que filtrar. O que o módulo 36 fecha é a
    mistura POR OMISSÃO: sem experiment_id e sem o flag, o construtor
    recusa. Quem passa allow_unscoped=True declara que assume o ficheiro
    como seu (ferramenta de operador / teste).
    """
    path = tmp_path / "shared.sqlite3"
    m1 = CollectiveMemory(path, allow_unscoped=True)
    _validated(m1, "MARKER-FIRST", prefix="first", context_id="ctx")
    m2 = CollectiveMemory(path, allow_unscoped=True)
    _validated(m2, "MARKER-SECOND", prefix="second", context_id="ctx")
    visible = m2.query_for_agent(phase_id="phase-a", phase_revision=1, context_id="ctx")
    markers = {
        r["payload"].get("metadata", {}).get("consequence", {}).get("marker")
        for r in visible
    }
    assert markers == {"MARKER-FIRST", "MARKER-SECOND"}
