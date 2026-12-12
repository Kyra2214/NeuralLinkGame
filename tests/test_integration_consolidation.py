"""Testes de integração do pacote 8: vidas reais criadas por ``_make_life`` em modo 2+X.

Cada teste cita o número da linha correspondente na matriz da seção 4 do plano de consolidação.
Os itens 4, 7 e 8 foram adicionados no CP-031.
"""
from math import floor
import json
from pathlib import Path
from dataclasses import replace
from unittest.mock import MagicMock

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.sensors import GoalVectorSensor, RaySensor, SensorSuite
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import (
    _archive_collective_chat,
    _make_life,
    main,
)
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

PHASE = create_single_goal_400_phase()
MAP_ID = f"{PHASE.phase_id}:revision:{PHASE.revision}:grid:10"


class _Env:
    """Bancos compartilhados do 2+X em um diretório temporário."""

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
            experiment_id="integration-check",
            penalty_regime="legacy",
        )
        options.update(overrides)
        return _make_life(**options)

    def messages(self):
        # Módulo 24: o teste lê o chat como operador (só o transmitido PUBLIC).
        return self.world_knowledge.read_all_messages(
            map_id=MAP_ID, reader_id="operator"
        )


def _discovery(life, x, y):
    life.report_discovery(
        f"spatial-cell:{MAP_ID}:{x}:{y}",
        context_id="integration-context",
        metadata={
            "state": [0.0],
            "action": [1.0],
            "consequence": {"cell": {"x": x, "y": y}, "previous_cell": {"x": x - 1, "y": y}},
        },
    )


def _walk(life, steps):
    for _ in range(steps):
        if life.status != "running":
            break
        life.step((1.0, 0.0))


# 1 ----------------------------------------------------------------------------------------------
def test_life_in_2plusx_publishes_evidence_and_receives_each_round(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    assert life.collective_publish_enabled and life.collective_receive_mode == "continuous"
    assert life.collective_evidence_overlay
    _walk(life, 40)
    types = {message["message_type"] for message in env.messages()}
    assert "transition-evidence" in types
    assert all(message["sender_id"] == life.agent_id for message in env.messages())


# 2 ----------------------------------------------------------------------------------------------
def test_newborn_without_parent_sees_experience_of_a_dead_life(tmp_path):
    env = _Env(tmp_path)
    dead = env.life(0)
    _walk(dead, 40)
    _archive_collective_chat(env.deposit, env.world_knowledge, MAP_ID)
    env.world_knowledge.clear_messages(map_id=MAP_ID)  # ciclo fechado: o chat é apagado
    assert env.messages() == ()
    newborn = env.life(1)
    baseline = newborn.collective_baseline
    assert baseline["lazy_contexts"] and baseline["contexts"] == ()
    full = env.deposit.baseline(MAP_ID)["contexts"]
    assert full, "o depósito deveria conter a experiência da vida morta"
    # Consulta sob demanda, congelada no cursor do nascimento, equivale ao catálogo completo.
    on_demand = {}
    for row in full:
        for item in env.deposit.baseline_context(
            MAP_ID, row["context_signature"], as_of=baseline["as_of"]
        ):
            on_demand[(item["context_signature"], item["outcome"])] = (
                item["count"], item["reward_sum"]
            )
    assert on_demand == {
        (row["context_signature"], row["outcome"]): (row["count"], row["reward_sum"])
        for row in full
    }
    assert newborn.collective_excluded_senders == ()


# 3 ----------------------------------------------------------------------------------------------
def test_spatial_offers_do_not_enter_the_deposit_or_the_newborn_map(tmp_path):
    env = _Env(tmp_path)
    explorer = env.life(0)
    _discovery(explorer, 5, 200)
    published = [m for m in env.messages() if m["message_type"] == "area-discovery"]
    assert published == []
    _archive_collective_chat(env.deposit, env.world_knowledge, MAP_ID)
    baseline = env.deposit.baseline(MAP_ID)
    assert all(event["message_type"] != "area-discovery" for event in baseline["events"])
    newborn = env.life(1)
    assert not newborn.individual_map.knows((5, 200))


def test_late_independent_validation_resets_pressure_without_duplicate_bonus(tmp_path):
    env = _Env(tmp_path)
    first = env.life(0)
    second = env.life(1)

    _discovery(first, 7, 200)
    assert first.exploration_pressure.last_green_tick is None
    assert first.score_tracker.score == 0

    _discovery(second, 7, 200)
    assert second.exploration_pressure.last_green_tick == 1
    assert [event.kind for event in second.score_tracker.events].count("discovery.new") == 0
    assert [event.kind for event in second.score_tracker.events].count("discovery.known") == 1
    assert second.score_tracker.events[-1].details["globally_validated"] is True

    rewards = env.collective_memory.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == first.agent_id
    # Módulo 02 (musa): a recompensa é contabilidade do avaliador; o payload
    # entregue é a visão sanitizada — a célula da descoberta (coordenada
    # privilegiada) NÃO pode atravessar pending_rewards(), nem state/action.
    # Antes deste módulo o teste afirmava o contrário
    # (payload["consequence"]["cell"] == {"x": 7, "y": 200}); essa exposição
    # era o achado F6 da auditoria comparativa e foi corrigida aqui.
    payload = rewards[0]["payload"]
    assert "state" not in payload and "action" not in payload
    assert "cell" not in json.dumps(payload)
    assert rewards[0]["amount"] == 1  # área na tabela oficial (Fase B)


# 4 ----------------------------------------------------------------------------------------------
def test_child_knows_cells_of_the_whole_lineage(tmp_path):
    env = _Env(tmp_path)
    grandparent = env.life(0)
    for x in (3, 4):
        grandparent._record_spatial_visit((x - 1, 200), (x, 200))
    env.population_memory.consolidate_and_release(
        individual_id=grandparent.agent_id, generation=grandparent.generation,
        episode_id=grandparent.episode_id,
    )
    parent = env.life(
        1, parent_memory_id=grandparent.agent_id, parent_memory_generation=grandparent.generation,
        parent_memory_episode_id=grandparent.episode_id, alpha_parent_id=grandparent.agent_id,
        generation=1,
    )
    parent._record_spatial_visit((4, 200), (5, 200))
    env.population_memory.consolidate_and_release(
        individual_id=parent.agent_id, generation=parent.generation, episode_id=parent.episode_id,
    )
    child = env.life(
        2, parent_memory_id=parent.agent_id, parent_memory_generation=parent.generation,
        parent_memory_episode_id=parent.episode_id, alpha_parent_id=parent.agent_id,
        generation=2,
    )
    for cell in ((3, 200), (4, 200), (5, 200)):
        assert child.individual_map.knows(cell), cell
    assert not child.individual_map.knows((50, 50))


# 5 ----------------------------------------------------------------------------------------------
def test_accept_enters_the_map_and_ignore_leaves_it_intact(tmp_path):
    env = _Env(tmp_path)
    receiver = env.life(1)
    offer = {
        "message_id": 11, "sender_id": "outro", "generation": 0, "episode_id": "e", "tick": 3,
        "message_type": "area-discovery", "payload": {"area": {"x": 9, "y": 9}},
    }
    other = dict(offer, message_id=12, payload={"area": {"x": 8, "y": 8}})
    receiver._pending_collective_map_messages[11] = offer
    receiver._pending_collective_map_messages[12] = other
    before = receiver.individual_map.origin_counts()
    assert receiver.ignore_collective_map_message(12) is True
    assert receiver.individual_map.origin_counts() == before
    # A oferta ignorada (8, 8) não entra no mapa: nenhuma das suas
    # 100 minicélulas é conhecida.
    assert not any(
        receiver.individual_map.knows((mx, my))
        for mx in range(80, 90) for my in range(80, 90)
    )
    assert receiver.accept_collective_map_message(11) is True
    # A oferta aceita (9, 9) entra no mapa NA POSIÇÃO REAL (H-G1):
    # as 100 minicélulas da célula semântica, origem "chat" — e não
    # a minicélula (9, 9), que era o registro deslocado.
    assert all(
        receiver.individual_map.knows((mx, my))
        for mx in range(90, 100) for my in range(90, 100)
    )
    assert all(
        receiver.individual_map.origin((mx, my)) == "chat"
        for mx in range(90, 100) for my in range(90, 100)
    )
    assert not receiver.individual_map.knows((9, 9))
    assert any(
        record["payload"]["cell"] == {"x": 9, "y": 9} for record in receiver.spatial_map_knowledge
    )


# 6 ----------------------------------------------------------------------------------------------
def test_brain_inputs_and_output_follow_the_individual_map_not_the_global_one(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0, individual_map_sensor=True)
    life.world_knowledge_memory = MagicMock()
    first = life.observe()
    out_first = life.agent.brain.forward(first)
    life.individual_map.add_known_many([(x, 200) for x in range(1, 9)])
    second = life.observe()
    out_second = life.agent.brain.forward(second)
    assert first[:-20] == second[:-20]
    assert first[-20:] != second[-20:]
    assert out_first != out_second
    # CP046 consulta o histórico de chat para comunicação contínua; o sensor
    # individual, porém, não pode consultar o mapa espacial global.
    assert not any(
        call[0] in {"get_cell_knowledge", "query_cell_knowledge", "query_world_cell"}
        for call in life.world_knowledge_memory.mock_calls
    )


# 9 ----------------------------------------------------------------------------------------------
def test_hidden_goal_position_never_reaches_the_neural_inputs(tmp_path):
    moved_entities = [
        replace(entity, transform=replace(entity.transform, position=Vector2(120.0, 60.0)))
        if entity.entity_id == "goal" else entity
        for entity in PHASE.entities
    ]
    moved_phase = replace(PHASE, entities=moved_entities)
    base = _Env(tmp_path / "a").life(0)
    moved = _Env(tmp_path / "b", phase=moved_phase).life(0)
    assert base.observe() == moved.observe()
    suite = base.agent.get_component(SensorSuite)
    assert not any(isinstance(sensor, GoalVectorSensor) for sensor in suite.sensors)
    for sensor in suite.sensors:
        if isinstance(sensor, RaySensor):
            assert "goal" in sensor.ignored_entity_types


# 10 ---------------------------------------------------------------------------------------------
def test_new_discovery_reward_is_deferred_to_first_individual_until_independent_confirmation(tmp_path):
    env = _Env(tmp_path)
    first, second = env.life(0), env.life(1)
    before_first, before_second = first.score_tracker.score, second.score_tracker.score

    _discovery(first, 20, 200)
    assert first.score_tracker.score == before_first
    assert env.collective_memory.pending_rewards() == ()

    _discovery(second, 20, 200)
    pending = env.collective_memory.pending_rewards()
    assert len(pending) == 1
    assert pending[0]["individual_id"] == first.agent_id
    assert first.score_tracker.score == before_first
    assert second.score_tracker.score == before_second


class _ScriptedBrain:
    def __init__(self, input_size, output_size, script):
        self.input_size = input_size
        self.output_size = output_size
        self._script = script
        self._tick = 0

    def decide(self, observation):
        self._tick += 1
        return self._script(self._tick)


def _scripted_life(env, serial, script):
    life = env.life(serial, contextual_planning=True, penalty_regime="contextual")
    life.attach_brain(
        _ScriptedBrain(len(life.observe()), life.agent.action_size + life.extra_output_size, script),
        brain_id=life.brain_id, generation=life.generation,
        allow_legacy_interface=True,
    )
    return life


def _advance(life, steps):
    cells = []
    for _ in range(steps):
        if life.status != "running":
            break
        life.step(life.decide(life.observe()))
        position = life.agent.transform.position
        cells.append((floor(position.x), floor(position.y)))
    return cells


def _aimless(life):
    return [event for event in life.score_tracker.events if event.kind == "aimless_repetition"]


# 7 ----------------------------------------------------------------------------------------------
def test_real_life_declares_plans_every_ten_steps_and_replanning_is_free(tmp_path):
    env = _Env(tmp_path)
    life = _scripted_life(env, 0, lambda t: (1.0, 0.0, 0.0, -1.0, -1.0))
    _advance(life, 30)
    summary = life.planning_summary
    assert summary["plans_declared"] >= 3
    assert summary["penalties"] == 0
    switching = _scripted_life(env, 1, lambda t: (1.0, 0.0, 0.0, -1.0, -1.0 if t < 5 else 0.9))
    _advance(switching, 12)
    assert switching.planning_summary["replans"] >= 1
    assert switching.planning_summary["penalties"] == 0


# 8 ----------------------------------------------------------------------------------------------
def test_contextual_penalty_only_after_ten_repetitive_steps(tmp_path):
    env = _Env(tmp_path)
    life = _scripted_life(env, 0, lambda t: (0.0, 0.0, 0.0, -1.0, 0.0))
    _advance(life, 9)
    assert _aimless(life) == []
    _advance(life, 1)
    events = _aimless(life)
    assert len(events) == 1 and events[0].delta == -1
    assert life.individual_diagnostics()["penalties_by_kind"]["aimless_repetition"] == {
        "count": 1, "total": -1,
    }


def test_contextual_penalty_spares_exploration_return_and_cells_known_only_to_others(tmp_path):
    env = _Env(tmp_path)
    pioneer = _scripted_life(env, 0, lambda t: (1.0, 0.0, 0.0, -1.0, -1.0))
    _advance(pioneer, 30)
    assert _aimless(pioneer) == []
    # Região já descoberta por outro: continua nova para o indivíduo, logo sem penalidade.
    follower = _scripted_life(env, 1, lambda t: (1.0, 0.0, 0.0, -1.0, -1.0))
    _advance(follower, 30)
    assert _aimless(follower) == []
    # Ida e volta pelo próprio caminho conhecido, para verificar: retorno não é repetição inútil.
    returner = _scripted_life(
        env, 2, lambda t: (1.0, 0.0, 0.0, -1.0, -1.0) if t <= 12 else (-1.0, 0.0, 0.0, -1.0, 0.9),
    )
    _advance(returner, 24)
    assert _aimless(returner) == []


# smoke ------------------------------------------------------------------------------------------
def test_runner_smoke_with_three_individuals_and_hundred_rounds(tmp_path):
    output = tmp_path / "out" / "result.json"
    code = main([
        "--population-size", "3",
        "--max-population-steps", "100", "--seed", "7",
        "--experiment-id", "integration-check",
        "--penalty-regime", "contextual",
        "--output", str(output), "--memory-dir", str(tmp_path / "mem"),
        # Fase F: o diretório de teste vive em tmpfs (pytest tmp_path) —
        # o smoke aceita explicitamente a perda; a produção recusa-a.
        "--allow-ephemeral-memory-dir",
    ])
    assert code in (0, 1)  # 0: alguém venceu; 1: sem vencedor nas rodadas do smoke
    assert output.exists()
    assert (output.parent / "individual-logs.jsonl").exists()
    summary = json.loads(output.read_text(encoding="utf-8"))
    active_databases = summary["memory"]["active_individual_databases"]
    assert 1 <= len(active_databases) <= 3
    assert all(Path(path).is_file() for path in active_databases.values())
    assert summary["memory"]["individual_database_count"] >= len(active_databases)
