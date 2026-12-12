"""Módulo 04 (D) — a célula-objetivo não é herdada.

A célula onde B está é secreta por definição genérica: é a célula
ocupada pela entidade-alvo de um objetivo da fase. Ela não pode entrar
no conhecimento espacial compartilhável/herdável — nem por visita, nem
por descoberta coletiva, nem por oferta de chat, nem por herança de
registros antigos. O mapa espacial legítimo (todas as outras células
atravessadas) e a experiência de exploração são preservados.
"""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.spatial_grid import minicell_to_grid_cell, world_to_cell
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

# Mesmo mapa e objetivo, com B a 30 unidades de A (o agente anda ~0,1
# unidade por tick e o episódio tem 400 passos).
CLOSE_PHASE = replace(
    PHASE,
    entities=[
        PHASE.entities[0],
        replace(PHASE.entities[1], transform=Transform2D(position=Vector2(30.0, 200.0))),
    ],
)
GOAL_CELL = world_to_cell(30.0, 200.0)  # (300, 2000)


class _Env:
    def __init__(self, root, *, phase=CLOSE_PHASE):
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
            experiment_id="musa-module-04",
            penalty_regime="legacy",
        )
        options.update(overrides)
        return _make_life(**options)


def _win(env, tmp_path):
    life = env.life(0)
    steps = 0
    while life.status == "running" and steps < 400:
        life.step((1.0, 0.0))
        steps += 1
    assert life.status == "success", life.status
    return life


def test_secret_cells_come_from_objective_targets(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    assert life._secret_cells() == frozenset({GOAL_CELL})
    # A definição é genérica: mover B move a célula secreta junto.
    moved = replace(
        CLOSE_PHASE,
        entities=[
            CLOSE_PHASE.entities[0],
            replace(CLOSE_PHASE.entities[1], transform=Transform2D(position=Vector2(10.0, 50.0))),
        ],
    )
    other = _Env(tmp_path / "other", phase=moved).life(0)
    assert other._secret_cells() == frozenset({world_to_cell(10.0, 50.0)})


def test_winning_run_never_records_the_goal_cell(tmp_path):
    env = _Env(tmp_path)
    life = _win(env, tmp_path)
    # O mapa individual não conhece a célula de B...
    assert not life.individual_map.knows(GOAL_CELL)
    # ...nem a visão espacial da vida a contém...
    assert not any(
        (record.get("payload", {}).get("cell") or {}).get("x") == GOAL_CELL[0]
        and (record.get("payload", {}).get("cell") or {}).get("y") == GOAL_CELL[1]
        for record in life.spatial_map_knowledge
    )
    # ...nem a consulta por célula a devolve...
    assert life.query_world_cell_knowledge(cell_x=GOAL_CELL[0], cell_y=GOAL_CELL[1]) is None
    # ...nem a descoberta coletiva da célula existe.
    records = env.collective_memory.search(phase_id=CLOSE_PHASE.phase_id, phase_revision=CLOSE_PHASE.revision, authorization=AUTH)
    assert not any(
        record["discovery_id"] == f"spatial-cell:{GOAL_CELL[0]}:{GOAL_CELL[1]}"
        for record in records
    )
    # ...mas o mapa legítimo e a experiência de exploração sobrevivem:
    # uma célula atravessada no caminho (x=10) é conhecida.
    assert life.individual_map.knows((100, 2000))
    assert life.experience.steps, "a experiência do episódio não pode sumir"


def test_legacy_inherited_goal_cell_is_filtered_at_seeding(tmp_path):
    """Registros herdados de antes da correção (ou importados) que
    contenham a célula-objetivo são filtrados na visão espacial: o filho
    não semeia o mapa com B."""
    env = _Env(tmp_path)
    life = env.life(0)
    legit = SimpleNamespace(
        kind="spatial-cell",
        knowledge_key="spatial-cell:map:default:100:2000",
        payload={"map_id": None, "cell": {"x": 100, "y": 2000}},
        original_source_id="ancestor",
        evidence=(),
    )
    legacy_goal = SimpleNamespace(
        kind="spatial-cell",
        knowledge_key=f"spatial-cell:map:default:{GOAL_CELL[0]}:{GOAL_CELL[1]}",
        payload={"map_id": None, "cell": {"x": GOAL_CELL[0], "y": GOAL_CELL[1]}},
        original_source_id="ancestor",
        evidence=(),
    )
    life.inherited_knowledge = (legit, legacy_goal)
    assert not any(
        (record.get("payload", {}).get("cell") or {}) == {"x": GOAL_CELL[0], "y": GOAL_CELL[1]}
        for record in life.spatial_map_knowledge
    )
    assert life.individual_map.knows((100, 2000))
    assert not life.individual_map.knows(GOAL_CELL)


def test_record_world_observation_refuses_the_goal_cell(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    with pytest.raises(ValueError, match="secreta"):
        life.record_world_observation(
            cell_x=GOAL_CELL[0], cell_y=GOAL_CELL[1], attributes={"observed": True},
        )
    # Uma célula legítima continua compartilhável.
    life.record_world_observation(
        cell_x=100, cell_y=2000, attributes={"observed": True},
    )


def test_chat_offer_of_the_goal_cell_cannot_be_accepted(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    # A oferta carrega a célula SEMÂNTICA de B (H-G8): é ela que a
    # guarda compara — a minicélula (300, 2000) nunca casava.
    goal_semantic = minicell_to_grid_cell(GOAL_CELL)
    life._pending_collective_map_messages[11] = {
        "message_id": 11, "sender_id": "outro", "generation": 0,
        "episode_id": "e", "tick": 3,
        "message_type": "area-discovery",
        "payload": {"area": {"x": goal_semantic[0], "y": goal_semantic[1]}},
    }
    assert life.accept_collective_map_message(11) is False
    assert 11 in life._pending_collective_map_messages
    assert not any(
        life.individual_map.knows((mx, my))
        for mx in range(goal_semantic[0] * 10, (goal_semantic[0] + 1) * 10)
        for my in range(goal_semantic[1] * 10, (goal_semantic[1] + 1) * 10)
    )
    assert not life.individual_map.knows(GOAL_CELL)
    # Uma oferta legítima continua aceitável — com a célula SEMÂNTICA
    # (10, 200), cuja minicélula de canto (100, 2000) passa a ser
    # conhecida (H-G1: o aceite semeia as 100 minicélulas da célula).
    life._pending_collective_map_messages[12] = {
        "message_id": 12, "sender_id": "outro", "generation": 0,
        "episode_id": "e", "tick": 3,
        "message_type": "area-discovery",
        "payload": {"area": {"x": 10, "y": 200}},
    }
    assert life.accept_collective_map_message(12) is True
    assert life.individual_map.knows((100, 2000))
    assert life.individual_map.origin((100, 2000)) == "chat"
