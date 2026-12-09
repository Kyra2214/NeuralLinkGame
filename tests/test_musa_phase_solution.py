"""Módulo 03 (C) — ``next_observation`` e ``phase-solution``.

A observação posterior à vitória é a impressão digital sensorial do
local de B. Ela não pode entrar na evidência coletiva (memória coletiva,
evento ``discovery.new``, herança) por nenhum campo. A correção é na
origem (a ``phase-solution`` não guarda mais ``next_observation``) e na
fronteira de ``report_discovery`` (o campo é descartado na entrada, para
qualquer produtor). O aprendizado real é preservado: a transição
vencedora continua registrada como experiência do próprio indivíduo
(``ExperienceStep`` / ``learning_memory``), onde a observação seguinte
pertence à experiência dele — não à evidência coletiva.
"""
from __future__ import annotations

import json

from dataclasses import replace

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.memory.collective_memory import CollectiveMemory


# Capability do avaliador (módulo 33): search() bruta só com ela (auditor).
AUTH = issue_evaluator_authorization()
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

PHASE = create_single_goal_400_phase()

# Mesmo mapa e objetivo, com B a 30 unidades de A em vez de 300: o agente
# anda ~0,1 unidade por tick e o episódio tem 400 passos, então B a 300
# seria inalcançável no teste. A distância não muda o que está sendo
# provado (a evidência da vitória não carrega next_observation).
CLOSE_PHASE = replace(
    PHASE,
    entities=[
        PHASE.entities[0],
        replace(PHASE.entities[1], transform=Transform2D(position=Vector2(30.0, 200.0))),
    ],
)


class _Env:
    """Mesmo ambiente dos testes de integração do pacote 8."""

    def __init__(self, root, *, phase=PHASE):
        self.phase = phase
        self.population_memory = PopulationMemoryManager(root / "memory")
        self.collective_memory = CollectiveMemory(self.population_memory.heritage_path, allow_unscoped=True)
        self.world_knowledge = WorldKnowledgeMemory(
            self.population_memory.heritage_path,
            chat_database_path=self.population_memory.chat_path,
        )
        self.deposit = CollectiveExperienceDeposit(
            self.population_memory.root / "experience-deposit.sqlite3"
        )
        self.config = SimulationConfig(seed=7, max_steps_per_episode=400)

    def life(self, serial, **overrides):
        options = dict(
            phase=self.phase, config=self.config, serial=serial, seed=7,
            collective_memory=self.collective_memory, world_knowledge=self.world_knowledge,
            semantic_memory=None, learning_memory=None, semantic_knowledge=None,
            population_memory=self.population_memory, experience_deposit=self.deposit,
            experiment_id="musa-module-03",
            penalty_regime="legacy",
        )
        options.update(overrides)
        return _make_life(**options)


def _victory_metadata():
    return {
        "state": [0.0, 0.0],
        "action": [1.0, 0.0],
        "consequence": {
            "phase_state": "won",
            "next_observation": [0.1, 0.2, 0.3],
            "tick": 3,
        },
    }


def test_report_discovery_drops_next_observation_at_the_boundary(tmp_path):
    """Um produtor que ainda passe next_observation tem o campo descartado
    na entrada de report_discovery — antes da memória coletiva, da memória
    individual e do evento discovery.new."""
    env = _Env(tmp_path)
    life = env.life(0)
    life.report_discovery(
        f"phase-solution:{PHASE.phase_id}:{PHASE.revision}",
        context_id="integration-context",
        metadata=_victory_metadata(),
    )
    records = env.collective_memory.search(phase_id=PHASE.phase_id, phase_revision=PHASE.revision, authorization=AUTH)
    assert len(records) == 1
    assert "next_observation" not in json.dumps(records[0])
    visible = env.collective_memory.query_for_agent(
        phase_id=PHASE.phase_id, phase_revision=PHASE.revision,
        context_id="integration-context",
    )
    assert "next_observation" not in json.dumps(visible)
    assert env.collective_memory.pending_rewards() == () or all(
        "next_observation" not in json.dumps(reward["payload"])
        for reward in env.collective_memory.pending_rewards()
    )


def test_winning_run_stores_no_next_observation_as_collective_evidence(tmp_path):
    """Vitória real: o agente caminha de A até B e vence. A evidência
    coletiva da phase-solution não contém next_observation em nenhum
    caminho de entrega — mas a transição vencedora continua registrada
    como experiência do próprio indivíduo."""
    env = _Env(tmp_path, phase=CLOSE_PHASE)
    life = env.life(0)
    steps = 0
    while life.status == "running" and steps < 400:
        life.step((1.0, 0.0))
        steps += 1
    assert life.status == "success", life.status
    records = env.collective_memory.search(phase_id=PHASE.phase_id, phase_revision=PHASE.revision, authorization=AUTH)
    solution = [r for r in records if r["discovery_id"].startswith("phase-solution:")]
    assert solution, "a vitória deveria registrar a phase-solution"
    assert "next_observation" not in json.dumps(solution)
    visible = env.collective_memory.query_for_agent(
        phase_id=PHASE.phase_id, phase_revision=PHASE.revision,
        context_id="integration-context",
    )
    assert "next_observation" not in json.dumps(visible)
    # Aprendizado real preservado: a experiência do indivíduo mantém a
    # transição completa (observação → ação → recompensa → observação
    # seguinte), que é dado da experiência dele, não evidência coletiva.
    assert life.experience.steps, "a experiência do episódio não pode sumir"
    last = life.experience.steps[-1]
    assert len(last.next_observation) == len(last.observation)
    assert last.reward >= 0
