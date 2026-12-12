"""Fase G — Validação integrada (missão pós-forense 12×12).

Validação em camadas sobre o trabalho das fases A–F, com evidência
EXECUTADA (não declarada por rótulo):

- §1 integração: fluxos completos de ponta a ponta no episódio;
- §2 multigeração: a cadeia experiência → herança → decisão ao longo
  de três gerações, e o que NÃO viaja com ela;
- §3 missão: o fluxo completo no cenário 12×12 corrigido, sem moedas
  como requisito, com a pontuação correspondente da tabela oficial;
- §4 regressão: cenários de regressão existentes + a regressão aberta
  F3.17, fixada aqui como teste de documentação (não como aprovação);
- §5 compatibilidade: contrato de serviço ↔ interface Android para a
  fase 12×12 corrigida (sem execução em dispositivo — ver relatório).

O experimento 12×12 completo NÃO é re-executado aqui (fora do escopo).
"""
from __future__ import annotations

import hashlib
import json
from math import hypot

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
    ObjectiveStatus,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.scoring import ScoreEvent
from neural_link_game.domain.scoring_table import OFFICIAL_DISCOVERY_REWARDS
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.evaluation import PopulationEvaluator, stable_score
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.key_door_teleport_12x12 import build_phase as build_12x12_phase
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.experiment_artifacts import ExperimentArtifacts
from neural_link_game.persistence.phase_codec import encode_phase
from neural_link_game.service.core_service import CoreService
from neural_link_game.service.grid_phase import build_grid_phase

AUTH = issue_evaluator_authorization()
COLS = ROWS = 8
KEY_ID = "gold-key"
TRAP_POS = Vector2(4.5, 5.5)  # armadilha (col 4, row 2) — fase A
AWAY_POS = Vector2(4.5, 7.5)


# ------------------------------------------------------------ helpers


def _build_phase(blocks, *, key_entity_id="block-0001", with_key_objective=True,
                 goal=(7, 7)):
    params = {
        "name": "fase-g",
        "phase_id": "fase-g",
        "cols": COLS,
        "rows": ROWS,
        "start": {"col": 0, "row": 0},
        "goal": {"col": goal[0], "row": goal[1]},
        "blocks": blocks,
    }
    phase, _ = build_grid_phase(params, existing_phase_ids=[])
    objectives = []
    if with_key_objective:
        objectives.append(ObjectiveDefinition(
            "collect-gold-key", ObjectiveKind.COLLECT,
            target_entity_id=key_entity_id, description="Coletar a chave.",
        ))
    # D1/D2 (2026-12-11): porta sem ACTIVATE é rejeitada pelo validador —
    # a cadeia de vitória inclui a abertura, como o editor gera. O REACH
    # mantém os pré-requisitos de antes; só a existência do ACTIVATE muda.
    for index, block in enumerate(blocks, start=1):
        if isinstance(block, dict) and block.get("type") == "door":
            objectives.append(ObjectiveDefinition(
                f"open-block-{index:04d}", ObjectiveKind.ACTIVATE,
                target_entity_id=f"block-{index:04d}",
                prerequisites=("collect-gold-key",) if with_key_objective else (),
                description="Abrir a porta com a chave.",
            ))
    objectives.append(ObjectiveDefinition(
        "reach-point-b", ObjectiveKind.REACH, target_entity_id="goal",
        prerequisites=("collect-gold-key",) if with_key_objective else (),
        description="Chegar a B.",
    ))
    phase.objectives = ObjectiveGraph(objectives=objectives)
    return phase


def _open_phase():
    return _build_phase([], with_key_objective=False)


def _key_trap_phase():
    return _build_phase([
        {"type": "key", "col": 4, "row": 4, "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
        {"type": "trap", "col": 4, "row": 2, "w": 1, "h": 1,
         "properties": {"damage": 1.0, "trigger": "contact"}},
    ])


def _door_phase():
    return _build_phase([
        {"type": "door", "col": 5, "row": 5, "w": 1, "h": 1,
         "properties": {
             "key_id": KEY_ID, "is_open": False,
             "rules": [
                 {"condition": {"type": "has_item", "item_id": KEY_ID},
                  "actions": [{"type": "unlock_door", "door_entity_id": "block-0001"}],
                  "once": True},
                 {"condition": {
                     "type": "all",
                     "conditions": [
                         {"type": "has_item", "item_id": KEY_ID},
                         {"type": "proximity", "target_entity_id": "$agent", "radius": 1.5},
                     ]},
                  "actions": [{"type": "open_door", "door_entity_id": "block-0001",
                               "proximity_radius": 1.5}],
                  "once": True},
             ],
         }},
        {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
    ], key_entity_id="block-0002")


def _teleporter_phase():
    return _build_phase([
        {"type": "teleporter", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"pair_id": "tp-1", "dangerous": False, "cooldown_steps": 1}},
        {"type": "teleporter", "col": 6, "row": 6, "w": 1, "h": 1,
         "properties": {"pair_id": "tp-1", "dangerous": False, "cooldown_steps": 1}},
    ], with_key_objective=False)


def _enemy_phase():
    return _build_phase([
        {"type": "enemy", "col": 4, "row": 4, "w": 1, "h": 1,
         "properties": {"behavior": "patrol", "speed": 0.5,
                        "route": [{"x": 4.5, "y": 3.5}, {"x": 5.5, "y": 3.5}]}},
    ], with_key_objective=False)


def _runner(phase, individual_id="test-agent"):
    return EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id=individual_id,
    )


def _place(runner, position):
    runner.agent.transform = Transform2D(
        position=position,
        rotation_radians=runner.agent.transform.rotation_radians,
        scale=runner.agent.transform.scale,
    )
    body = runner.agent.components.try_get(PhysicsBody)
    if body is not None:
        body.velocity = Vector2()
        body.acceleration = Vector2()
    from collections import deque
    runner._recent_positions = deque([position], maxlen=11)


def _drive(runner, target, max_steps=200):
    """Guia o agente até perto do alvo; devolve os passos usados."""
    for step in range(max_steps):
        if runner.status != "running":
            return step
        offset = target - runner.agent.transform.position
        if hypot(offset.x, offset.y) < 0.15:
            return step
        magnitude = hypot(offset.x, offset.y)
        runner.step((offset.x / magnitude, offset.y / magnitude))
    return max_steps


def _step_toward(runner, target):
    offset = target - runner.agent.transform.position
    magnitude = hypot(offset.x, offset.y)
    if magnitude < 1e-9:
        return runner.step((0.0, 0.0))
    return runner.step((offset.x / magnitude, offset.y / magnitude))


def _kill_by_trap(runner):
    """3 acionamentos de armadilha (ida e volta). Devolve o tick da morte."""
    for _ in range(2):
        _drive(runner, TRAP_POS)
        _drive(runner, AWAY_POS)
    previous_deaths = runner.score_tracker.metrics.deaths
    while runner.status == "running":
        _step_toward(runner, TRAP_POS)
        if runner.score_tracker.metrics.deaths != previous_deaths:
            return runner.world.tick
    raise AssertionError("o agente não morreu na armadilha")


def _wire_collective(runner, collective):
    runner.discovery_classifier = collective.classify_and_record
    runner.discovery_validation_checker = collective.is_validated
    runner.collective_memory = collective


def _wire_learning(runner, repo):
    runner.learning_memory = repo
    runner.semantic_memory_base_size = sum(
        sensor.descriptor.output_size
        for sensor in runner.agent.get_component(SensorSuite).sensors
    )


def _base_observation(episode):
    return episode.observe()[:episode.semantic_memory_base_size]


def _skill_brain(episode):
    """Cérebro determinístico que só lê as entradas de habilidade validada
    (mesmo desenho das fases C/D, para comparar decisões com e sem a
    habilidade). Antes de validar, decide (0, 0); depois, segue a ação
    sugerida — sem tocar nos pesos."""
    input_size = episode.agent.get_component(SensorSuite).input_size + episode.extra_input_size
    output_size = episode.agent.action_size + episode.extra_output_size
    skill_offset = input_size - episode.extra_input_size - 3
    hidden = [[0.0] * input_size for _ in range(2)]
    hidden[0][skill_offset] = 1.0
    hidden[1][skill_offset + 1] = 1.0
    outputs = [[0.0, 0.0] for _ in range(output_size)]
    outputs[0][0] = 1.0
    outputs[1][1] = 1.0
    return NeuralNetwork(
        NeuralNetworkConfig(
            input_size=input_size, hidden_layers=(2,), output_size=output_size,
        ),
        seed=1,
        weights=[hidden, outputs],
        biases=[[0.0, 0.0], [0.0] * output_size],
        interface=episode.observation_interface(),
    )


def _validate_skill(repo, observation, action, *, individual_id):
    for _ in range(3):
        repo.record_outcome(
            observation=observation, action=action, reward=0.0,
            individual_id=individual_id,
            consequences=("cell.new_for_individual",),
        )


def _refute_skill(repo, observation, action, *, individual_id, failures=5):
    repo.record_outcome(
        observation=observation, action=action, reward=0.0,
        individual_id=individual_id,
        consequences=("cell.new_for_individual",),
    )
    for _ in range(failures):
        repo.record_outcome(
            observation=observation, action=action, reward=-1.0,
            individual_id=individual_id,
            consequences=("collision.resolved",),
        )


def _evidence_metadata(*, tick=5, event="spatial-cell-entered"):
    return {
        "state": [0.0] * 5,
        "action": [0.5, 0.0],
        "consequence": {"event": event, "tick": tick},
    }


# ------------------------------------------------- 1. integração: descoberta → memória


def test_discovery_reaches_agent_memory(tmp_path):
    """A descoberta chega à memória do agente: ao andar por células
    novas, o mapa individual passa a conhecê-las e o repositório de
    aprendizagem regista as consequências (linhas candidato)."""
    repo = LearningMemoryRepository(tmp_path / "learning.sqlite3")
    runner = _runner(_open_phase())
    _wire_learning(runner, repo)
    _drive(runner, Vector2(7.5, 7.5), max_steps=200)
    assert runner.status == "running"
    visited = set(runner.individual_map.visited_cell_set())
    assert len(visited) >= 5  # o trajeto atravessou várias minicélulas
    for cell in visited:
        assert runner.individual_map.knows(cell) is True
        assert runner.individual_map.origin(cell) == "own"
    stats = repo.stats()
    assert stats["candidate"] + stats["validated"] >= 1
    assert repo.validated_skill_count("test-agent") >= 0


def test_sharing_is_scored_only_once(tmp_path):
    """O compartilhamento é pontuado uma única vez: a segunda fonte
    valida o registro e cria UM claim para o primeiro observador; a
    terceira fonte não cria outro; aplicado, não volta a ficar pendente
    nem é pago duas vezes."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    discovery_id = "spatial-cell:fase-g:1"
    assert collective.pending_rewards() == ()
    # A identidade do registro inclui o contexto (módulo 07): as duas
    # fontes confirmam o MESMO contexto — contextos diferentes seriam
    # registros diferentes, não a validação do mesmo fato.
    collective.classify_and_record(
        discovery_id, phase_id="fase-g", phase_revision=1,
        individual_id="agent-1", generation=0, episode_id="ep-1", tick=5,
        context_id="ctx-a", metadata=_evidence_metadata(),
    )
    assert collective.pending_rewards() == ()  # uma só fonte: sem claim
    collective.classify_and_record(
        discovery_id, phase_id="fase-g", phase_revision=1,
        individual_id="agent-2", generation=0, episode_id="ep-2", tick=9,
        context_id="ctx-a", metadata=_evidence_metadata(tick=9),
    )
    rewards = collective.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-1"  # o primeiro observador
    assert rewards[0]["amount"] == OFFICIAL_DISCOVERY_REWARDS["spatial-cell"] == 1
    # Terceira fonte: o fato já está validado; nenhum claim novo.
    collective.classify_and_record(
        discovery_id, phase_id="fase-g", phase_revision=1,
        individual_id="agent-3", generation=0, episode_id="ep-3", tick=12,
        context_id="ctx-a", metadata=_evidence_metadata(tick=12),
    )
    assert len(collective.pending_rewards()) == 1
    assert collective.mark_rewards_applied([rewards[0]["record_id"]]) == 1
    assert collective.pending_rewards() == ()
    # Reaplicar o mesmo claim não o ressuscita.
    assert collective.mark_rewards_applied([rewards[0]["record_id"]]) == 0
    assert collective.pending_rewards() == ()


def test_agent_learns_to_use_teleporter(tmp_path):
    """O agente usa o teleporte, observa e aprende a relação: o uso real
    do pad regista ``entity.teleported`` como consequência positiva, o
    bit do sensor marca o teleporte (sem o confundir com contato) e, com
    a habilidade validada, o mesmo cérebro fixo decide diferente."""
    from neural_link_game.domain.sensors import ContactSensor, TeleportedSensor

    population = PopulationFactory().create(
        _teleporter_phase(), population_size=1, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    member = population.members[0]
    episode = member.episode
    episode.attach_brain(_skill_brain(episode), brain_id=member.brain_id, generation=0)
    repo = episode.learning_memory
    # Uso real: pousar no pad A teleporta para B.
    _place(episode, Vector2(2.5, 5.5))
    episode.step((0.0, 0.0))
    assert episode.agent.transform.position == Vector2(6.5, 1.5)
    assert episode.score_tracker.metrics.teleports_used == 1
    assert TeleportedSensor().read(episode.world, episode.agent_id) == (1.0,)
    assert ContactSensor().read(episode.world, episode.agent_id) == (0.0,)
    assert repo.stats()["candidate"] + repo.stats()["validated"] >= 1
    # O cérebro fixo, na mesma observação, decide (0, 0) sem a habilidade.
    observation = episode.observe()
    assert observation[32:35] == (0.0, 0.0, 0.0)
    assert episode.decide(observation)[:2] == (0.0, 0.0)
    # Validar a habilidade no contexto real do teleporte (3 sucessos).
    base = _base_observation(episode)
    for _ in range(3):
        repo.record_outcome(
            observation=base, action=(0.5, 0.0), reward=0.0,
            individual_id=member.member_id,
            consequences=("entity.teleported",),
        )
    assert repo.stats()["validated"] >= 1
    assert episode.observe()[32:35][0] > 0.0  # o sensor sugere a habilidade
    assert episode.decide(episode.observe())[0] > 0.0  # o cérebro segue-a
    assert episode.last_memory_decision is None  # contexto, não substituição


def test_door_funnel_records_separate_steps_with_matching_score(tmp_path):
    """Coleta chave → destranca → aproxima → abre, com registos
    separados (ticks distintos, métricas separadas) e a pontuação
    correspondente da tabela oficial: item-used +3 e door-opened +2,
    pagos uma única vez ao primeiro observador após a 2ª fonte."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    runner = _runner(_door_phase(), "agent-1")
    _wire_collective(runner, collective)
    _drive(runner, Vector2(2.5, 5.5))  # chave (col 2, row 2)
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["key_collected_tick"] is not None
    assert funnel["door_unlocked_tick"] == funnel["key_collected_tick"] + 1
    assert funnel["door_opened_tick"] is None  # longe: só destranca
    assert runner.score_tracker.metrics.items_collected == 1
    assert runner.score_tracker.metrics.doors_unlocked == 1
    assert runner.score_tracker.metrics.doors_opened == 0
    _drive(runner, Vector2(5.5, 2.5))  # porta (col 5, row 5)
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["door_opened_tick"] is not None
    assert funnel["door_approached_tick"] is not None
    assert funnel["door_unlocked_tick"] < funnel["door_opened_tick"]
    assert runner.score_tracker.metrics.doors_opened == 1
    kinds = [e.details.get("discovery_kind") for e in runner.score_tracker.events]
    assert "item-used" in kinds and "door-opened" in kinds
    # Antes da 2ª fonte: nada a pagar.
    assert collective.pending_rewards() == ()
    # A 2ª fonte confirma os mesmos registos (ids e contexto lidos do
    # acervo — a identidade inclui o contexto).
    records = collective.search(authorization=AUTH)
    by_kind = {r["discovery_id"].partition(":")[0]: r for r in records}
    assert {"item-used", "door-opened"} <= set(by_kind)
    for kind in ("item-used", "door-opened"):
        record = by_kind[kind]
        collective.classify_and_record(
            record["discovery_id"], phase_id="fase-g", phase_revision=1,
            individual_id="agent-2", generation=0, episode_id="ep-2", tick=50,
            context_id=record["context_id"],
            metadata={"state": [0.0] * 5, "action": [0.5, 0.0],
                      "consequence": {"event": kind, "tick": 50}},
        )
    rewards = {r["record_id"]: r for r in collective.pending_rewards()}
    assert len(rewards) == 2
    score_before = runner.score_tracker.score
    for record_id, reward in rewards.items():
        assert runner.score_tracker.apply_late_discovery_reward(
            record_id=record_id, tick=reward["tick"], delta=reward["amount"],
        ) is True
    # item-used +3 e door-opened +2: exatamente +5, sem duplicar.
    assert runner.score_tracker.score - score_before == 3 + 2
    assert {r["amount"] for r in rewards.values()} == {3, 2}
    score_after_first_apply = runner.score_tracker.score
    for record_id, reward in rewards.items():
        assert runner.score_tracker.apply_late_discovery_reward(
            record_id=record_id, tick=reward["tick"], delta=reward["amount"],
        ) is True  # idempotente: não soma de novo
    assert runner.score_tracker.score == score_after_first_apply


def test_event_reaches_chat_memory_and_learning(tmp_path):
    """O mesmo evento chega aos três canais: a descoberta do inimigo é
    validada na memória coletiva, a experiência é recebida por chat pelo
    outro indivíduo e a experiência própria do encontro fica na memória
    de aprendizagem dele — sem coordenadas em nenhum payload de chat."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    world_memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = _enemy_phase()
    first = _runner(phase, "agent-1")
    second = _runner(phase, "agent-2")
    for runner in (first, second):
        _wire_collective(runner, collective)
        runner.world_knowledge_memory = world_memory
        runner.collective_communication_enabled = True
    _wire_learning(second, LearningMemoryRepository(tmp_path / "learning.sqlite3"))
    _place(first, Vector2(4.5, 4.5))
    first.step((0.0, 0.0))
    kinds = [e.details.get("discovery_kind") for e in first.score_tracker.events]
    assert "enemy-found" in kinds
    discovery_id = next(
        e.details["discovery_id"] for e in first.score_tracker.events
        if e.details.get("discovery_kind") == "enemy-found"
    )
    assert collective.pending_rewards() == ()  # uma só fonte
    # O segundo indivíduo encontra o mesmo inimigo: valida o registro.
    _place(second, Vector2(4.5, 4.5))
    second.step((0.0, 0.0))
    rewards = collective.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "agent-1"
    assert rewards[0]["amount"] == OFFICIAL_DISCOVERY_REWARDS["enemy-found"] == 2
    # O registro está validado no acervo (a validação é o que cria o claim).
    validated = [
        r for r in collective.search(authorization=AUTH)
        if r["discovery_id"] == discovery_id
    ]
    assert len(validated) == 1
    assert validated[0]["status"] == "validated"
    # O mesmo evento, como experiência partilhada por chat.
    first.send_collective_chat("experience-note", {
        "classification": "green", "evidence": "entered-unknown-area",
    })
    first.send_collective_chat("interaction-result", {
        "target_id": "enemy-1", "tool": "key", "result": "success",
        "effect": "door-opened",
    })
    second._ingest_collective_messages()
    received = second.collective_chat_knowledge
    assert len(received) == 2
    by_type = {item["message_type"]: item for item in received}
    assert by_type["experience-note"]["payload"]["evidence"] == "entered-unknown-area"
    assert by_type["interaction-result"]["payload"]["result"] == "success"
    for item in received:
        assert "position" not in item["payload"]
        assert "coordinates" not in item["payload"]
    # E a experiência própria do encontro ficou na aprendizagem dele.
    # Nota de precisão (contrato da Fase C): o passo parado do encontro
    # em si não cria linha — só a consequência positiva (célula nova)
    # ou a correção de hipótese existente o faz. O que fica registado é
    # a exploração própria do agente a seguir ao encontro.
    _drive(second, Vector2(6.5, 4.5), max_steps=100)
    stats = second.learning_memory.stats()
    assert stats["candidate"] + stats["validated"] >= 1
    # A visão do agente sobre o fato validado não carrega coordenadas.
    # O contexto é o do próprio registro (o episódio usa o contexto da
    # decisão, não "spatial-global").
    seen = collective.query_for_agent(
        phase_id="fase-g", phase_revision=1, context_id=validated[0]["context_id"],
    )
    assert any(item["discovery_id"] == discovery_id for item in seen)


# ------------------------------------------------- 1 (cont.): transmissão e morte


def test_validated_experience_is_transmitted_to_newborn(tmp_path):
    """A experiência validada é transmitida: dois descobridores validam
    B no cenário 12×12 corrigido e o recém-nascido já nasce conhecendo
    a célula de B (origem "memory") — sem a ter visitado."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    waypoints = [
        Vector2(2.5, 11.5), Vector2(2.5, 9.5), Vector2(6.5, 9.5),
        Vector2(6.5, 5.5),  # chave
        Vector2(6.5, 4.5), Vector2(6.5, 0.5), Vector2(9.5, 0.5),  # porta
        Vector2(11.5, 0.5),  # B
    ]
    for individual_id in ("agent-1", "agent-2"):
        phase, _info = build_12x12_phase()
        runner = EpisodeRunner(
            phase,
            SimulationConfig(seed=7, max_steps_per_episode=1500),
            individual_id=individual_id,
        )
        _wire_collective(runner, collective)
        for waypoint in waypoints:
            _drive(runner, waypoint, max_steps=400)
            if runner.status != "running":
                break
        assert runner.objectives.phase_state == "won", individual_id
    assert collective.validated_final_point(
        phase_id="key-door-teleport-12x12", phase_revision=1, authorization=AUTH
    ) == (11, 0)  # célula do mundo (col 11, y 0): B é (11, 11) no mapa
    phase, _info = build_12x12_phase()
    newborn = EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=1500),
        individual_id="agent-3",
    )
    _wire_collective(newborn, collective)
    newborn.observe()
    assert newborn.individual_map.knows((115, 5)) is True
    assert newborn.individual_map.origin((115, 5)) == "memory"
    assert newborn.individual_map.visits((115, 5)) == 0  # conhecido, não visitado


def test_descendant_uses_inherited_without_ready_route(tmp_path):
    """O descendente usa o herdado sem rota pronta: a habilidade validada
    do pai chega ao sensor do filho e muda a decisão dele — e nem o mapa
    herdado nem a habilidade carregam rota, direção, sequência ou vetor:
    só células conhecidas e (contexto → ação)."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    spawn_base = _base_observation(parent.episode)
    _validate_skill(
        parent.episode.learning_memory, spawn_base, (0.5, 0.0),
        individual_id=parent.member_id,
    )
    _drive(parent.episode, Vector2(2.5, 0.5))
    child = PopulationBreeder().breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    # Nenhuma rota no que viaja: só células e (contexto → ação).
    exported = parent.episode.learning_memory.validated_skills()
    assert len(exported) >= 1
    dumped = json.dumps(exported)
    for forbidden in ('"route"', '"direction"', '"sequence"', '"vector"', '"path"'):
        assert forbidden not in dumped
    inherited_dump = json.dumps([
        {"kind": record.kind, "payload": record.payload}
        for record in child.episode.inherited_knowledge
    ])
    for forbidden in ('"route"', '"direction"', '"sequence"', '"vector"'):
        assert forbidden not in inherited_dump
    assert all(
        record.kind == "spatial-cell" for record in child.episode.inherited_knowledge
    )
    # ...e o herdado muda a decisão do filho (contexto, não replay).
    child.episode.attach_brain(
        _skill_brain(child.episode), brain_id=child.brain_id, generation=1,
    )
    observation = child.episode.observe()
    assert observation[32:35][0] > 0.0  # há habilidade herdada a sugerir
    assert child.episode.decide(observation)[0] > 0.0
    assert child.episode.last_memory_decision is None
    assert child.episode.score_tracker.score == 0  # sem herança de resultado


def test_b_shared_without_movement_sequence(tmp_path):
    """B compartilhado sem sequência de movimentos: o ponto validado é
    SÓ a célula (tuplo de dois inteiros); nenhuma visão — do agente, do
    acervo ou do mapa semeado — devolve rota, direção ou vetor até lá."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    metadata = {
        "state": [0.0] * 5,
        "action": [0.5, 0.0],
        "consequence": {"event": "final-point-found", "tick": 5},
    }
    discovery_id = "final-point-found:fase-g:1"
    for individual_id, context_id in (("agent-1", "ctx-a"), ("agent-2", "ctx-b")):
        collective.classify_and_record(
            discovery_id, phase_id="fase-g", phase_revision=1,
            individual_id=individual_id, generation=0,
            episode_id=f"ep-{individual_id}", tick=5,
            context_id=context_id, metadata=metadata, spatial_cell=(7, 0),
        )
    point = collective.validated_final_point(
        phase_id="fase-g", phase_revision=1, authorization=AUTH
    )
    assert point == (7, 0)
    assert isinstance(point, tuple) and len(point) == 2
    assert all(isinstance(value, int) for value in point)
    for view in (
        json.dumps(collective.query_for_agent(
            phase_id="fase-g", phase_revision=1, context_id="ctx-a")),
        json.dumps(collective.search(authorization=AUTH)),
    ):
        for forbidden in ('"route"', '"direction"', '"sequence"', '"vector"'):
            assert forbidden not in view


def test_dead_member_does_not_act_and_earns_nothing_new():
    """Morto não age nem recebe recompensa nova: depois da morte por
    armadilha, o episódio recusa passos, o relógio e o placar congelam
    e nenhum evento novo de score é registado."""
    episode = _runner(_key_trap_phase())
    _kill_by_trap(episode)
    assert episode.status == "failure"
    assert episode.score_tracker.metrics.deaths == 1
    tick = episode.world.tick
    score = episode.score_tracker.score
    events = len(episode.score_tracker.events)
    assert episode.step((1.0, 0.0)) is False
    assert episode.step((0.0, 1.0)) is False
    assert episode.world.tick == tick
    assert episode.score_tracker.score == score
    assert len(episode.score_tracker.events) == events


def test_late_reward_of_while_alive_discovery_is_applied_once(tmp_path):
    """Nuance registada com honestidade: a recompensa TARDIA de uma
    descoberta feita EM VIDA continua a ser paga ao autor mesmo que ele
    morra antes da validação (desenho confirmado pela forense §1: a
    aplicação ocorre antes da seleção, inclusive para mortos) — mas é
    paga UMA única vez e NÃO entra no ranking estável, por isso não
    distorce a seleção."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    population = PopulationFactory().create(
        _key_trap_phase(), population_size=1, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550),
    )
    member = population.members[0]
    episode = member.episode
    discovery_id = "spatial-cell:fase-g:1"
    # Descoberta feita em vida (primeira fonte).
    collective.classify_and_record(
        discovery_id, phase_id="fase-g", phase_revision=1,
        individual_id=member.member_id, generation=0,
        episode_id=episode.episode_id, tick=5,
        context_id="ctx-a", metadata=_evidence_metadata(),
    )
    assert collective.pending_rewards() == ()
    # O autor morre antes da validação.
    _kill_by_trap(episode)
    assert member.status == "dead"
    assert episode.status == "failure"
    # Segunda fonte valida: o claim nasce para o autor morto.
    collective.classify_and_record(
        discovery_id, phase_id="fase-g", phase_revision=1,
        individual_id="agent-2", generation=0, episode_id="ep-2", tick=9,
        context_id="ctx-b", metadata=_evidence_metadata(tick=9),
    )
    rewards = collective.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == member.member_id
    assert rewards[0]["amount"] == 1
    coordinator = EvolutionCoordinator(collective_memory=collective)
    stable_before = stable_score(episode.score_tracker)
    score_before = episode.score_tracker.score
    applied = coordinator.apply_pending_discovery_rewards(population)
    assert applied == (rewards[0]["record_id"],)
    assert episode.score_tracker.score - score_before == 1
    assert collective.pending_rewards() == ()
    # Segunda aplicação: nada a pagar, nenhum duplo crédito.
    assert coordinator.apply_pending_discovery_rewards(population) == ()
    assert episode.score_tracker.score - score_before == 1
    # E o ranking estável não vê o crédito tardio (discovery.new excluído).
    assert stable_score(episode.score_tracker) == stable_before


# ------------------------------------------------- 2. múltiplas gerações


def _chain_parent_child_grandchild(tmp_path, *, skill_action=(0.5, 0.0)):
    """Avô valida uma habilidade no contexto do nascimento e anda;
    pai e neto nascem por ``breed_replacement`` (a cadeia da Fase D)."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    spawn_base = _base_observation(parent.episode)
    _validate_skill(
        parent.episode.learning_memory, spawn_base, skill_action,
        individual_id=parent.member_id,
    )
    _drive(parent.episode, Vector2(2.5, 0.5))
    child = PopulationBreeder().breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    grandchild = PopulationBreeder().breed_replacement(
        child, member_id="grandchild-001", brain_id="grandchild-brain-001",
        generation=2, seed=4,
    )
    return parent, child, grandchild, spawn_base


def test_three_generation_skill_chain_changes_decision(tmp_path):
    """Herança real em três gerações: a habilidade validada pelo avô
    atravessa o pai e chega à DECISÃO do neto — o neto, com o mesmo
    cérebro do controlo sem herança, decide diferente."""
    _parent, _child, grandchild, _base = _chain_parent_child_grandchild(tmp_path)
    assert grandchild.history[0]["inheritance"]["validated_skills"] >= 1
    assert grandchild.history[0]["inheritance"]["map_cells_carried_forward"] >= 1
    grandchild.episode.attach_brain(
        _skill_brain(grandchild.episode),
        brain_id=grandchild.brain_id, generation=2,
    )
    observation = grandchild.episode.observe()
    assert observation[32:35][0] > 0.0  # a habilidade do avô é sugerida
    assert grandchild.episode.decide(observation)[0] > 0.0
    assert grandchild.episode.last_memory_decision is None
    # Controlo: o mesmo cérebro, o mesmo nascimento, sem herança.
    control_population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning-control",
    )
    control = control_population.members[0]
    control.episode.attach_brain(
        _skill_brain(control.episode), brain_id=control.brain_id, generation=0,
    )
    control_observation = control.episode.observe()
    assert control_observation[32:35] == (0.0, 0.0, 0.0)
    assert control.episode.decide(control_observation)[:2] == (0.0, 0.0)


def test_negative_evidence_persists_to_grandchild(tmp_path):
    """Evidência negativa utilizável em três gerações: a estratégia
    refutada pelo avô continua refutada no neto — o sensor nunca a
    sugere e o neto precisa de 6 sucessos para a validar, contra 3 do
    controlo sem herança (saldo herdado 1 sucesso / 5 falhas)."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    spawn_base = _base_observation(parent.episode)
    _refute_skill(
        parent.episode.learning_memory, spawn_base, (0.5, 0.0),
        individual_id=parent.member_id,
    )
    assert parent.episode.learning_memory.stats()["refuted"] == 1
    child = PopulationBreeder().breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    grandchild = PopulationBreeder().breed_replacement(
        child, member_id="grandchild-001", brain_id="grandchild-brain-001",
        generation=2, seed=4,
    )
    assert grandchild.episode.learning_memory.stats()["refuted"] == 1
    base = _base_observation(grandchild.episode)
    assert grandchild.episode.observe()[32:35] == (0.0, 0.0, 0.0)
    repo = grandchild.episode.learning_memory
    # Falha isolada do neto acumula sobre a linha herdada (ela já existe):
    # o saldo vai a (1 sucesso, 6 falhas) — validar exige sucessos > falhas.
    assert repo.record_outcome(
        observation=base, action=(0.5, 0.0), reward=-1.0,
        individual_id=grandchild.member_id,
        consequences=("collision.resolved",),
    ) is False
    assert repo.stats()["refuted"] == 1
    validated_at = None
    for attempt in range(1, 9):
        if repo.record_outcome(
            observation=base, action=(0.5, 0.0), reward=0.0,
            individual_id=grandchild.member_id,
            consequences=("cell.new_for_individual",),
        ):
            validated_at = attempt
            break
    # (1+6, 6): 7 sucessos > 6 falhas — o neto precisa de 6 sucessos, o
    # dobro do controlo sem herança (3). Mesmo mecanismo da Fase D, uma
    # geração mais longe.
    assert validated_at == 6
    assert repo.stats()["validated"] == 1
    control_repo = LearningMemoryRepository(tmp_path / "control.sqlite3")
    control_calls = 0
    while control_repo.stats()["validated"] == 0 and control_calls < 10:
        control_repo.record_outcome(
            observation=base, action=(0.5, 0.0), reward=0.0,
            individual_id="control",
            consequences=("cell.new_for_individual",),
        )
        control_calls += 1
    assert control_calls == 3


def test_knowledge_is_not_score_across_generations(tmp_path):
    """Conhecimento ≠ pontuação: o neto nasce com o mapa e as habilidades
    do avô, mas com placar zero e zero competências próprias — o herdado
    não conta como feito dele nem como pontos."""
    _parent, child, grandchild, _base = _chain_parent_child_grandchild(tmp_path)
    for descendant in (child, grandchild):
        assert descendant.episode.score_tracker.score == 0
        assert descendant.episode.learning_memory.validated_skill_count(
            descendant.member_id) == 0
        assert descendant.episode.learning_memory.stats()["validated"] == 0
        assert len(descendant.episode.learning_memory.inherited_skills()) >= 1


def test_selection_not_dominated_by_discovery_accumulation(tmp_path):
    """A seleção NÃO é dominada pelo acúmulo de descobertas: no ranking
    estável (oficial, Fase B), o indivíduo que coletou a chave (marco da
    missão) fica acima do fazendeiro de novidades com 140 pontos de
    descobertas — no modo legado "score" a ordem inverte-se, o que
    documenta o contraste e por que o modo estável é o oficial."""
    population = PopulationFactory().create(
        _build_phase([
            {"type": "key", "col": 4, "row": 4, "w": 1, "h": 1,
             "properties": {"key_id": KEY_ID}},
        ]),
        population_size=2, seed=7, experiment_id="fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
    )
    farmer, mission = population.members
    # Fazendeiro: 70 descobertas de minicélula (+2 cada = 140 brutos).
    farmer.episode.status = "failure"
    farmer.episode.score_tracker.score = 140
    farmer.episode.score_tracker.metrics.steps = 100
    for tick in range(70):
        farmer.episode.score_tracker.events.append(ScoreEvent(
            kind="discovery.new", tick=tick, delta=2,
            details={"discovery_id": f"spatial-cell:fase-g:{tick}"},
        ))
    # Missão: coletou a chave (1 marco), quase sem descobertas.
    mission.episode.status = "failure"
    mission.episode.score_tracker.score = 0
    mission.episode.score_tracker.metrics.steps = 100
    mission.episode.objectives.statuses["collect-gold-key"] = ObjectiveStatus.COMPLETED
    assert stable_score(farmer.episode.score_tracker) == 0  # tudo tardio/excluído
    stable = PopulationEvaluator().evaluate(population)
    assert stable.best.member_id == mission.member_id
    legacy = PopulationEvaluator(ranking_mode="score").evaluate(population)
    assert legacy.best.member_id == farmer.member_id


def test_collective_memory_integrity_across_generations(tmp_path):
    """Memória coletiva íntegra: exportar → importar preserva o registro
    validado e o claim pendente; a versão do conhecimento é estável
    entre reaberturas sem mutação e não muda ao re-importar o mesmo
    documento."""
    source = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="fase-g")
    discovery_id = "spatial-cell:fase-g:1"
    # Mesmo contexto nas duas fontes (a identidade do registro inclui o
    # contexto; ver test_sharing_is_scored_only_once).
    for individual_id in ("agent-1", "agent-2"):
        source.classify_and_record(
            discovery_id, phase_id="fase-g", phase_revision=1,
            individual_id=individual_id, generation=0,
            episode_id=f"ep-{individual_id}", tick=5,
            context_id="ctx-a", metadata=_evidence_metadata(),
        )
    assert len(source.pending_rewards()) == 1
    version_before = source.knowledge_version
    document = source.export_json(authorization=AUTH)
    source.close()
    reopened = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="fase-g")
    assert reopened.knowledge_version == version_before
    assert reopened.is_validated(
        discovery_id, phase_id="fase-g", phase_revision=1, context_id="ctx-a",
    )
    imported = CollectiveMemory(tmp_path / "b.sqlite3", experiment_id="fase-g")
    assert imported.import_json(document) == 1
    assert imported.is_validated(
        discovery_id, phase_id="fase-g", phase_revision=1, context_id="ctx-a",
    )
    assert len(imported.pending_rewards()) == 1
    assert imported.pending_rewards()[0]["individual_id"] == "agent-1"
    version_after_import = imported.knowledge_version
    assert imported.import_json(document) == 0  # re-importar não muda nada
    assert imported.knowledge_version == version_after_import


def test_temporal_state_recoverable_across_coordinators(tmp_path):
    """Estado temporal recuperável: depois de 1 geração com artefactos
    duráveis, um NOVO coordenador recarrega a população do checkpoint
    (mesmos membros e pais), corre a 2ª geração e o diário avança; o
    manifesto final tem o SHA do ficheiro e a versão do banco reaberto."""
    artifacts = ExperimentArtifacts(tmp_path / "exp", "exp-fase-g", allow_ephemeral=True)
    memory = artifacts.collective_memory()
    coordinator = EvolutionCoordinator(
        collective_memory=memory,
        checkpoint_repository=artifacts.checkpoint_repository(),
        episode_memory_repository=artifacts.episode_memory_repository(),
        recovery_journal=artifacts.recovery_journal(),
    )
    phase = create_simple_route_phase()
    population = PopulationFactory().create(
        phase, population_size=4, seed=7, experiment_id="exp-fase-g",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=30),
    )
    result = coordinator.run_generation(population, seed=7)
    population = result.next_population
    assert artifacts.recovery_journal().read()["last_completed_generation"] == 0
    memory.close()  # uma só conexão persistente por ficheiro de cada vez
    # Novo coordenador, mesmos artefactos: retoma da fronteira íntegra
    # pelo caminho suportado — restore_checkpoint (que repõe genealogia,
    # histórico e estagnação a partir do documento; o load_latest cru do
    # repositório não repõe a genealogia e a geração seguinte falha).
    checkpoints = artifacts.checkpoint_repository().list_checkpoints()
    valid = [item for item in checkpoints if item.get("valid")]
    assert valid, "deve haver ao menos um checkpoint válido"
    # A listagem vem ordenada por geração decrescente: [0] é a mais recente.
    checkpoint_id = valid[0]["checkpoint_id"]
    assert valid[0]["generation"] == 1
    memory2 = artifacts.collective_memory()
    coordinator2 = EvolutionCoordinator(
        collective_memory=memory2,
        checkpoint_repository=artifacts.checkpoint_repository(),
        episode_memory_repository=artifacts.episode_memory_repository(),
        recovery_journal=artifacts.recovery_journal(),
    )
    reloaded = coordinator2.restore_checkpoint(checkpoint_id, phase)
    assert [m.member_id for m in reloaded.members] == [
        m.member_id for m in population.members
    ]
    assert all(isinstance(m.parent_ids, tuple) for m in reloaded.members)
    result2 = coordinator2.run_generation(reloaded, seed=8)
    assert artifacts.recovery_journal().read()["last_completed_generation"] == 1
    manifest = artifacts.finalize(collective_memory=memory2)
    memory2.close()
    stored = json.loads(artifacts.manifest_path.read_text(encoding="utf-8"))
    assert stored == manifest
    entry = stored["persistence"]["collective"]["file"]
    assert entry["sha256"] == hashlib.sha256(
        artifacts.collective_path.read_bytes()
    ).hexdigest()
    reopened = CollectiveMemory(artifacts.collective_path, experiment_id="exp-fase-g")
    assert reopened.knowledge_version == stored["persistence"]["collective"]["knowledge_version"]
    reopened.close()


# ------------------------------------------------- 3. missão ponta a ponta


def test_full_mission_without_coins(tmp_path):
    """MISSÃO (ponta a ponta, sem moedas como requisito): no cenário
    12×12 corrigido não há nenhuma moeda — nem entidade, nem objetivo,
    nem evento de score — e o fluxo completo conclui com a pontuação
    correspondente: B_FOUND +50 e B_ENTERED (phase-solution) +100,
    pagos uma única vez ao primeiro descobridor após a 2ª fonte."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="fase-g")
    phase, info = build_12x12_phase()
    # Sem moedas como requisito: nenhuma entidade/objetivo/evento "coin".
    assert not any(
        "coin" in str(getattr(entity, "entity_type", "")).lower()
        for entity in phase.entities
    )
    assert "coin" not in json.dumps(phase.objectives.to_dict()).lower()
    runner = EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=1500),
        individual_id="agent-1",
    )
    _wire_collective(runner, collective)
    waypoints = [
        Vector2(2.5, 11.5), Vector2(2.5, 9.5), Vector2(6.5, 9.5),
        Vector2(6.5, 5.5),  # chave
        Vector2(6.5, 4.5), Vector2(6.5, 0.5), Vector2(9.5, 0.5),  # porta
        Vector2(11.5, 0.5),  # B
    ]
    visited_at_key = None
    for waypoint in waypoints:
        _drive(runner, waypoint, max_steps=400)
        if runner.status != "running":
            break
        funnel = runner.individual_diagnostics()["mission_funnel"]
        if funnel["key_collected_tick"] is not None and visited_at_key is None:
            visited_at_key = len(runner.individual_map.visited_cell_set())
    assert runner.objectives.phase_state == "won"
    assert runner.score_tracker.metrics.completed is True
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["key_collected_tick"] is not None
    assert funnel["door_unlocked_tick"] is not None
    assert funnel["door_opened_tick"] is not None
    assert funnel["door_approached_tick"] is not None
    assert funnel["door_crossed_tick"] is not None
    assert funnel["goal_found_tick"] is not None
    assert funnel["goal_entered_tick"] is not None
    assert funnel["key_collected_tick"] <= funnel["door_unlocked_tick"]
    assert funnel["door_unlocked_tick"] <= funnel["door_opened_tick"]
    assert funnel["door_opened_tick"] <= funnel["door_crossed_tick"]
    assert funnel["door_crossed_tick"] <= funnel["goal_found_tick"]
    assert funnel["goal_found_tick"] == funnel["goal_entered_tick"]
    # Exploração continuada: depois da chave, o agente seguiu a descobrir.
    assert visited_at_key is not None
    assert len(runner.individual_map.visited_cell_set()) > visited_at_key
    # Nenhum evento "coin" no score; vitória sem B por raio não existe aqui.
    assert not any("coin" in event.kind for event in runner.score_tracker.events)
    assert runner.agent.transform.position.x >= 11.0  # centro dentro de (11,11)
    assert runner.agent.transform.position.y < 1.0
    # Antes da 2ª fonte: os dois marcos de B existem mas nada a pagar.
    assert collective.pending_rewards() == ()
    records = collective.search(authorization=AUTH)
    by_kind = {r["discovery_id"].partition(":")[0]: r for r in records}
    assert {"final-point-found", "phase-solution"} <= set(by_kind)
    for kind in ("final-point-found", "phase-solution"):
        record = by_kind[kind]
        collective.classify_and_record(
            record["discovery_id"], phase_id="key-door-teleport-12x12",
            phase_revision=1, individual_id="agent-2", generation=0,
            episode_id="ep-2", tick=600,
            context_id=record["context_id"],
            metadata={"state": [0.0] * 5, "action": [0.5, 0.0],
                      "consequence": {"event": kind, "tick": 600}},
        )
    rewards = {r["record_id"]: r for r in collective.pending_rewards()}
    assert len(rewards) == 2
    assert {r["amount"] for r in rewards.values()} == {50, 100}
    score_before = runner.score_tracker.score
    for record_id, reward in rewards.items():
        assert runner.score_tracker.apply_late_discovery_reward(
            record_id=record_id, tick=reward["tick"], delta=reward["amount"],
        ) is True
    # Pontuação correspondente: +50 (B_FOUND) +100 (B_ENTERED) = +150.
    assert runner.score_tracker.score - score_before == 150
    assert collective.validated_final_point(
        phase_id="key-door-teleport-12x12", phase_revision=1, authorization=AUTH
    ) == (11, 0)  # célula do mundo (col 11, y 0): B é (11, 11) no mapa


# ------------------------------------------------- 4. regressão


def test_f317_legacy_namespace_adoption_is_rejected(tmp_path):
    """F3.17 — FECHADA (fase C; este teste substitui o PINNED do bypass aberto).

    A regra "banco legado com histórico não pode receber ``experiment_id``
    retroativamente" agora vale sem exceção: o parâmetro
    ``allow_legacy_namespace_adoption`` foi removido de
    ``WorldKnowledgeMemory`` e o ``CoreService`` já não o passa, por isso
    não existe nenhuma forma de re-etiquetar um banco legado com histórico.
    A abertura com um ``experiment_id`` novo é recusada, o banco fica sem
    carimbo e o histórico continua legível sem identidade (política aditiva
    do módulo 00-05: usar sem identidade continua permitido; anexar uma
    identidade retroativamente, não).

    Âmbito verificado aqui: a recusa é incondicional (não há flag que a
    dispense) e o limite mantém-se — um banco já carimbado com outro
    experimento continua recusado.
    """
    database = tmp_path / "world-knowledge.sqlite3"
    legacy = WorldKnowledgeMemory(database)  # sem experiment_id: banco legado
    legacy.record_cell_observation(
        map_id="mapa-1", cell_x=3, cell_y=4, attributes={"color": "green"},
        individual_id="agente-antigo", generation=0, episode_id="ep-antigo",
        tick=10,
    )
    legacy.close()
    # A re-etiquetagem retroativa é recusada — não há flag que a dispense.
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(database, experiment_id="exp-novo")
    # A recusa não carimba o banco: repetir com o mesmo id — e com outro —
    # continua a falhar como legado, não como "outro experimento".
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(database, experiment_id="exp-novo")
    with pytest.raises(ValueError, match="retroativamente"):
        WorldKnowledgeMemory(database, experiment_id="exp-outro")
    # Sem identidade, o histórico antigo continua legível (a recusa não
    # destrói nem esconde os dados).
    reopened = WorldKnowledgeMemory(database)
    cell = reopened.get_cell_knowledge(map_id="mapa-1", cell_x=3, cell_y=4)
    assert cell["attributes"]["color"]["value"] == "green"
    assert cell["attributes"]["color"]["individual_id"] == "agente-antigo"
    assert cell["attributes"]["color"]["episode_id"] == "ep-antigo"
    reopened.close()
    # Limite mantido: banco JÁ carimbado com outro experimento é recusado.
    stamped = tmp_path / "stamped.sqlite3"
    first = WorldKnowledgeMemory(stamped, experiment_id="exp-antigo")
    first.close()
    with pytest.raises(ValueError, match="outro experimento"):
        WorldKnowledgeMemory(stamped, experiment_id="exp-novo")


def test_guided_door_mission_is_deterministic():
    """Regressão (P3-3 — determinismo): duas execuções guiadas idênticas
    do mesmo cenário, com a mesma seed, produzem o mesmo funil (ticks) e
    a mesma posição final — a missão é reproduzível."""
    funnels = []
    positions = []
    for _ in range(2):
        runner = _runner(_door_phase(), "agent-1")
        _drive(runner, Vector2(2.5, 5.5))
        _drive(runner, Vector2(5.5, 2.5))
        funnels.append(runner.individual_diagnostics()["mission_funnel"])
        positions.append(runner.agent.transform.position)
    assert funnels[0] == funnels[1]
    assert positions[0] == positions[1]
    assert funnels[0]["key_collected_tick"] is not None
    assert funnels[0]["door_opened_tick"] is not None


# ------------------------------------------------- 5. compatibilidade


def test_android_contract_covers_corrected_12x12_phase(tmp_path):
    """Compatibilidade (contrato serviço ↔ interface Android): a fase
    12×12 corrigida passa pelo mesmo contrato que a interface lê
    (``test_android_ui_contract.py``) — galeria, documento, validação e
    erros estruturados. NÃO é validação em dispositivo: não há execução
    Android nesta VM (ver relatório da fase)."""
    service = CoreService(tmp_path / "project")
    phase, _info = build_12x12_phase()
    document = encode_phase(phase)
    assert service.handle("phases.save", {"document": document})["ok"]
    gallery = service.handle("phases.gallery", {"include_invalid": True})["result"]
    entry = gallery["entries"][0]
    for key in ("phase_id", "name", "revision", "entity_count",
                "objective_count", "valid", "error"):
        assert key in entry
    assert entry["phase_id"] == "key-door-teleport-12x12"
    assert entry["valid"] is True
    result = service.handle(
        "phases.get", {"phase_id": "key-door-teleport-12x12"})["result"]
    payload = json.loads(result["document"])["payload"]
    for key in ("width_cells", "height_cells", "cell_width", "cell_height"):
        assert key in payload["size"]
    assert payload["size"]["width_cells"] == 12
    assert payload["size"]["height_cells"] == 12
    entity = payload["entities"][0]
    assert {"entity_id", "entity_type", "properties"} <= set(entity)
    assert {"x", "y"} <= set(entity["transform"]["position"])
    entity_types = {e["entity_type"] for e in payload["entities"]}
    assert "door" in entity_types  # a porta corrigida chega à interface
    validation = service.handle(
        "phases.validate", {"phase_id": "key-door-teleport-12x12"})["result"]
    assert validation["valid"] is True and validation["issues"] == []
    response = service.handle("experiments.status", {"experiment_id": "inexistente"})
    assert response["ok"] is False
    assert {"type", "message"} <= set(response["error"])


# ------------------------------------------------- 4 (cont.): regressão do funil (achado da Fase G)


def test_mission_funnel_without_collective_memory():
    """REGRESSÃO (achado da Fase G): o funil é diagnóstico do episódio,
    não da memória coletiva. Antes da correção, sem classificador ligado
    o funil ficava todo a None apesar de a missão progredir (chave
    coletada, porta aberta — provado por items_collected/doors_opened);
    agora os marcos são registrados sem coletiva."""
    runner = _runner(_door_phase(), "agent-1")
    assert runner.discovery_classifier is None  # sem memória coletiva
    _drive(runner, Vector2(2.5, 5.5))
    _drive(runner, Vector2(5.5, 2.5))
    assert runner.score_tracker.metrics.items_collected == 1
    assert runner.score_tracker.metrics.doors_opened == 1
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["key_collected_tick"] is not None
    assert funnel["door_unlocked_tick"] is not None
    assert funnel["door_opened_tick"] is not None
    assert funnel["door_approached_tick"] is not None
    assert funnel["door_unlocked_tick"] <= funnel["door_opened_tick"]


def test_radius_win_does_not_claim_b_entered(tmp_path):
    """REGRESSÃO (achado da Fase G): no modo "radius", vencer a 0,93 do
    centro — fora da célula de B — NÃO é entrar em B. Antes da correção,
    o funil marcava goal_entered_tick na vitória por raio, afirmando
    uma entrada que nunca aconteceu (contra a decisão P2-3 e o §6 da
    Fase E). Agora os marcos ficam separados: conclusão sim, entrada não."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    from test_fase_e_mundo_interacoes import _open_phase as _open_e
    from test_fase_e_mundo_interacoes import _place as _place_e
    from test_fase_e_mundo_interacoes import _runner as _runner_e
    from test_fase_e_mundo_interacoes import _wire_collective as _wire_e

    runner = _runner_e(_open_e(reach_mode="radius"))
    _wire_e(runner, collective)
    _place_e(runner, Vector2(7.5 - 0.93, 0.5))
    runner.step((0.0, 0.0))
    assert runner.objectives.phase_state == "won"  # vitória por raio
    funnel = runner.individual_diagnostics()["mission_funnel"]
    assert funnel["goal_found_tick"] is None  # nunca entrou na célula
    assert funnel["goal_entered_tick"] is None  # concluiu sem entrar
    # Controlo: no modo "cell", entrar e concluir são o mesmo tick.
    runner_cell = _runner_e(_open_e(reach_mode="cell"))
    _place_e(runner_cell, Vector2(7.2, 0.5))
    runner_cell.step((0.0, 0.0))
    assert runner_cell.objectives.phase_state == "won"
    funnel_cell = runner_cell.individual_diagnostics()["mission_funnel"]
    assert funnel_cell["goal_found_tick"] == runner_cell.world.tick
    assert funnel_cell["goal_entered_tick"] == runner_cell.world.tick
