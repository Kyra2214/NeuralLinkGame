"""Módulo 33 (C-NV1): search()/export_json() brutos exigem a capability do avaliador.

A sonda do módulo 33 (probes-m30-38/m33_probe.py) leu 86 registros brutos
— payload com state/action/consequence (células do caminho e ticks),
registros ``candidate`` não validados — enquanto query_for_agent() devolvia
0 no mesmo contexto. A superfície era "só de operador/laboratório" por
convenção (módulo 20), não por imposição. Estes testes travam a correção:
sem a capability selada do avaliador (módulo 23) a leitura bruta é recusada;
a visão do indivíduo (query_for_agent/pending_rewards) continua sanitizada;
o snapshot do laboratório continua funcionando.
"""

import hashlib
import json

import pytest

from neural_link_game.engine.events import (
    EvaluatorAuthorization,
    issue_evaluator_authorization,
)
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.memory.collective_memory import CollectiveMemory


AUTH = issue_evaluator_authorization()


def _path_record(memory, individual_id, episode_id, tick, *, validated=False):
    """Uma descoberta de célula do caminho, como a sonda do módulo 33."""
    return memory.classify_and_record(
        f"spatial-cell:{2900 + tick}:2000",
        phase_id="phase-a",
        phase_revision=1,
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=tick,
        context_id="sector-a",
        metadata={
            "state": {"sensor": [0.1 * tick, 0.2]},
            "action": {"move": [1.0, 0.0]},
            "consequence": {
                "cell": {"x": 2900 + tick, "y": 2000},
                "event": "spatial-cell-entered",
                "previous_cell": {"x": 2900 + tick - 1, "y": 2000},
                "tick": tick,
            },
        },
        validated=validated,
    )


def test_search_requires_evaluator_authorization(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _path_record(memory, "agent-a", "life-a", 1)

    for bad in (None, frozenset(), object(), "evaluator"):
        with pytest.raises(ValueError, match="capability do avaliador"):
            memory.search(authorization=bad)
    # O construtor selado recusa qualquer token que não seja o privado.
    with pytest.raises(ValueError):
        EvaluatorAuthorization(object())

    found = memory.search(authorization=AUTH)
    assert len(found) == 1
    assert found[0]["payload"]["consequence"]["cell"] == {"x": 2901, "y": 2000}


def test_export_json_requires_evaluator_authorization(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _path_record(memory, "agent-a", "life-a", 1)

    for bad in (None, frozenset(), object()):
        with pytest.raises(ValueError, match="capability do avaliador"):
            memory.export_json(authorization=bad)

    exported = json.loads(memory.export_json(authorization=AUTH))
    assert exported["kind"] == "collective_memory"
    assert exported["discoveries"][0]["payload"]["consequence"]["tick"] == 1


def test_knowledge_version_stays_open_and_is_only_a_fingerprint(tmp_path):
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _path_record(memory, "agent-a", "life-a", 1)

    # Só o hash viaja — nenhum conteúdo — por isso a propriedade continua
    # aberta (o coordenador a grava como metadado do episódio).
    version = memory.knowledge_version
    assert version == hashlib.sha256(
        memory.export_json(authorization=AUTH).encode("utf-8")
    ).hexdigest()[:20]
    assert "2901" not in version and "tick" not in version


def test_raw_surface_exposed_what_the_authorised_view_hides(tmp_path):
    """Reprodução rápida da sonda do módulo 33 (sem episódio completo)."""
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    # Candidatos não validados (uma só fonte confirmadora): a visão
    # autorizada não vê nada...
    for tick in (1, 2, 3):
        _path_record(memory, "agent-a", "life-a", tick, validated=True)

    # Candidatos não validados: a visão autorizada não vê nada...
    assert memory.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    ) == ()
    assert memory.pending_rewards() == ()
    # ...mas a superfície bruta (antes do módulo 33) entregava tudo.
    with pytest.raises(ValueError, match="capability do avaliador"):
        memory.search()
    raw = memory.search(authorization=AUTH)
    assert len(raw) == 3
    assert {item["payload"]["consequence"]["tick"] for item in raw} == {1, 2, 3}
    assert {item["payload"]["consequence"]["cell"]["x"] for item in raw} == {
        2901, 2902, 2903,
    }

    # Após validação por segunda fonte, a visão autorizada continua
    # sanitizada: sem state/action, sem célula, sem tick.
    _path_record(memory, "agent-b", "life-b", 1, validated=True)
    authorised = memory.query_for_agent(
        phase_id="phase-a", phase_revision=1, context_id="sector-a"
    )
    assert len(authorised) == 1
    serialised = json.dumps(authorised[0]["payload"])
    assert "2901" not in serialised and "tick" not in serialised
    assert "state" not in authorised[0]["payload"]
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    assert "2901" not in json.dumps(rewards[0]["payload"])


def test_lab_snapshot_keeps_working_with_its_own_authorization(tmp_path):
    """O laboratório apresenta a capability dele em export_json()."""
    repo = ExperimentRepository(tmp_path)
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    _path_record(memory, "agent-a", "life-a", 1, validated=True)
    _path_record(memory, "agent-b", "life-b", 1, validated=True)

    # O repositório detém a capability do avaliador (serviço do operador).
    assert memory.export_json(authorization=repo._authorization) == (
        memory.export_json(authorization=AUTH)
    )
