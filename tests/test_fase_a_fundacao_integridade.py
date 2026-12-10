"""Fase A — Fundação e Integridade (missão pós-forense 12×12, 2026-12-09).

Cobre os quatro itens da fase, cada um contra a causa raiz confirmada na
investigação forense (``~/workspace/investigacao-forense-12x12/``):

1. Ciclo de vida após a morte (forense §7 item 3, módulo 06): o episódio
   terminava 1 tick depois da morte — ou nunca, pelo fluxo oficial.
2. Precisão numérica na coleta (forense §7 item 1, módulo 04): ``_entities_touch``
   sem tolerância falhava a coleta ortogonal a 0.7000000000000002.
3. Identidade canônica das descobertas (forense §1, módulos 01/07): a
   recompensa era por minicélula 120×120, não por célula semântica do mundo.
4. Estagnação (forense §1 item 6, módulos 03/06): diagnóstico + sinal
   observável — sem punição, sem exigir deslocamento.

O teste do experimento que fixava o bug da coleta ortogonal como
comportamento esperado
(``test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary``,
branch ``experiment/key-door-teleport-12x12-2026-12-09``) é superseded por
``test_key_collection_cardinal_approach_collects_at_touch_boundary`` aqui:
a coleta ortogonal passa a funcionar. O arquivo do experimento não é
alterado nesta fase; ele precisa ser atualizado naquela branch antes de
re-rodar o experimento contra o motor corrigido.
"""
from __future__ import annotations

from dataclasses import replace
from math import hypot
from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import Inventory
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
    ObjectiveStatus,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.objectives import (
    ManualPhaseSession,
    ObjectiveSystem,
)
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.engine.spatial_grid import (
    minicell_to_grid_cell,
    world_to_cell,
    world_to_grid_cell,
)
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.evaluation import PopulationEvaluator
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.service.grid_phase import build_grid_phase

AUTH = issue_evaluator_authorization()
COLS = ROWS = 8
KEY_ID = "gold-key"
KEY_POS = Vector2(4.5, 3.5)   # chave (col 4, row 4)
TRAP_POS = Vector2(4.5, 5.5)  # armadilha (col 4, row 2)
AWAY_POS = Vector2(4.5, 7.5)  # fora do raio do gatilho (1,5 de distância)


def _build_phase(blocks, *, key_entity_id="block-0001", with_key_objective=True):
    params = {
        "name": "fase-a",
        "phase_id": "fase-a",
        "cols": COLS,
        "rows": ROWS,
        "start": {"col": 0, "row": 0},
        "goal": {"col": 7, "row": 7},
        "blocks": blocks,
    }
    phase, _ = build_grid_phase(params, existing_phase_ids=[])
    objectives = []
    if with_key_objective:
        # Ids de bloco são 1-based, na ordem da lista de blocos.
        objectives.append(ObjectiveDefinition(
            "collect-gold-key", ObjectiveKind.COLLECT,
            target_entity_id=key_entity_id, description="Coletar a chave.",
        ))
    objectives.append(ObjectiveDefinition(
        "reach-point-b", ObjectiveKind.REACH, target_entity_id="goal",
        prerequisites=("collect-gold-key",) if with_key_objective else (),
        description="Chegar a B.",
    ))
    phase.objectives = ObjectiveGraph(objectives=objectives)
    return phase


def _key_trap_phase():
    return _build_phase([
        {"type": "key", "col": 4, "row": 4, "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
        {"type": "trap", "col": 4, "row": 2, "w": 1, "h": 1,
         "properties": {"damage": 1.0, "trigger": "contact"}},
    ])


def _open_phase():
    return _build_phase([], with_key_objective=False)


def _wall_phase():
    return _build_phase([
        {"type": "wall", "col": 3, "row": 4, "w": 1, "h": 1},
        {"type": "key", "col": 4, "row": 4, "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
    ], key_entity_id="block-0002")


def _long_wall_phase():
    return _build_phase([
        {"type": "wall", "col": 3, "row": 1, "w": 1, "h": 6},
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
    # Fase C: o teleporte não é movimento — a janela de progresso (10 ticks)
    # recomeça na posição nova, senão o salto do nascimento conta como
    # progresso e atrasa a contagem de parada em 10 ticks.
    runner._recent_positions.clear()
    runner._recent_positions.append(position)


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
    """3 acionamentos de armadilha (ida e volta), passo a passo.

    Devolve o tick da morte. Não dá nenhum passo extra depois dela.
    """
    for _ in range(2):
        _drive(runner, TRAP_POS)
        _drive(runner, AWAY_POS)
    previous_deaths = runner.score_tracker.metrics.deaths
    while runner.status == "running":
        _step_toward(runner, TRAP_POS)
        if runner.score_tracker.metrics.deaths != previous_deaths:
            return runner.world.tick
    raise AssertionError("o agente não morreu na armadilha")


# ---------------------------------------------------------- 1. ciclo de vida

def test_death_by_trap_ends_episode_in_the_same_tick():
    """A morte encerra o episódio no tick em que acontece, sem passo extra.

    Antes da correção, o tick da morte deixava ``episode.status == "running"``
    (o ``ObjectiveSystem`` só veria o ``entity.died`` no tick N+1) e o membro
    saía de ``active_members`` no mesmo tick — episódio "running" para sempre.
    """
    episode = _runner(_key_trap_phase())
    death_tick = _kill_by_trap(episode)
    assert episode.score_tracker.metrics.deaths == 1
    assert episode.objectives.phase_state == "failed"
    assert episode.status == "failure"
    assert episode.reason == "objective_or_agent_failure"
    assert episode.world.tick == death_tick
    # A morte custa -1 exatamente uma vez.
    assert episode.score_tracker.score == -1


def test_no_action_reward_or_decision_after_death():
    episode = _runner(_key_trap_phase())
    _kill_by_trap(episode)
    tick = episode.world.tick
    score = episode.score_tracker.score
    assert episode.step((1.0, 0.0)) is False
    assert episode.world.tick == tick
    assert episode.status == "failure"
    assert episode.score_tracker.score == score
    assert episode.score_tracker.metrics.deaths == 1


def test_death_is_finalized_once_and_recorded_once():
    episode = _runner(_key_trap_phase())
    _kill_by_trap(episode)
    # Segunda finalização é não-op: a morte é processada uma única vez.
    assert episode.objectives.finalize_pending_death(episode.world) is False
    assert episode.objectives.phase_state == "failed"
    result = episode.result()
    failed_events = [
        event for event in result.events if event.get("name") == "phase.failed"
    ]
    assert len(failed_events) == 1
    # O histórico do membro também registra uma única vez.
    member = SimpleNamespace(
        episode=episode, episode_recorded=False, history=[],
        brain_id="b1", generation=0,
    )
    PopulationRunner._record_finished(member)
    PopulationRunner._record_finished(member)
    assert len(member.history) == 1
    assert member.history[0]["status"] == "failure"


def test_dead_member_is_consistent_and_generation_completes():
    """Fluxo oficial: morte por armadilha + piso de score, sem RuntimeError.

    Antes da correção, ``complete_generation`` levantava
    ``RuntimeError("Todos os episódios precisam terminar antes do ranking.")``
    porque o episódio do morto ficava "running".
    """
    phase = _key_trap_phase()
    population = PopulationFactory().create(
        phase, population_size=2, seed=7, experiment_id="fase-a",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550),
    )
    for member in population.members:
        member.episode.life_policy = IndividualLifePolicy()
    dead, floored = population.members
    _kill_by_trap(dead.episode)
    assert dead.status == "dead"          # morto: deaths > 0
    assert dead.episode.status == "failure"  # ...com episódio encerrado
    assert dead not in population.active_members
    for _ in range(30):
        if floored.episode.status != "running":
            break
        floored.episode.step((0.0, 0.0))
    assert floored.episode.status == "failure"
    assert floored.episode.reason == "score_floor"
    runner = PopulationRunner(population)
    summary = runner.run_batch()
    assert summary["all_finished"] is True
    assert summary["stop_reason"] == "all_finished"
    PopulationEvaluator().evaluate(population)  # não levanta RuntimeError
    coordinator = EvolutionCoordinator()
    cycle = coordinator.complete_generation(population, summary, seed=1)
    assert cycle is not None


def test_manual_session_finalizes_death_in_the_same_tick():
    """A mesma corrida existia na sessão manual (cenário → física →
    objetivos → finish_step); a finalização centralizada cobre os dois fluxos."""
    phase = _key_trap_phase()
    loaded = PhaseLoader().load(phase, spawn_individual=True, individual_id="manual-agent")
    objectives = ObjectiveSystem(
        loaded.objective_graph, loaded.agent_entity_id, authorization=AUTH,
    )
    session = ManualPhaseSession(
        loaded.world, loaded.agent_entity_id, objectives,
        scenario_system=ScenarioSystem(),
        physics_system=PhysicsSystem(authorization=AUTH),
        authorization=AUTH,
    )
    agent_id = loaded.agent_entity_id
    for _ in range(2):
        session.move_agent(TRAP_POS)
        session.step(1)
        session.move_agent(AWAY_POS)
        session.step(1)
    session.move_agent(TRAP_POS)
    session.step(1)
    assert objectives.phase_state == "failed"
    # Sem passo extra: a fase já está falida logo após o tick da morte.
    assert objectives.phase_state == "failed"


# ------------------------------------------------------- 2. precisão numérica

def test_key_collection_cardinal_approach_collects_at_touch_boundary():
    """Supersede do teste do experimento que fixava o bug como esperado.

    Aproximação ortogonal: a física separa o agente a 0.7000000000000002 da
    chave (0,5 + 0,2) e a coleta falhava por falta de tolerância. Com a
    tolerância de 1e-9, a coleta acontece.
    """
    episode = _runner(_key_trap_phase())
    _place(episode, Vector2(3.5, 3.5))
    for _ in range(30):
        episode.step((1.0, 0.0))
    assert episode.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED
    key = episode.world.get_entity("block-0001")
    assert key.enabled is False
    inventory = episode.agent.components.try_get(Inventory)
    assert inventory is not None and inventory.contains(KEY_ID)


def test_key_collection_diagonal_still_collects():
    episode = _runner(_key_trap_phase())
    _place(episode, Vector2(5.5, 4.5))
    _drive(episode, KEY_POS, max_steps=100)
    for _ in range(5):
        episode.step((0.0, 0.0))
        if episode.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED:
            break
    assert episode.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED


class _FakeCollider:
    def __init__(self, radius):
        self._radius = radius

    def world_radius(self, transform):
        return self._radius


class _FakeComponents:
    def __init__(self, collider):
        self._collider = collider

    def try_get(self, cls):
        return self._collider if cls is CircleCollider else None


class _FakeEntity:
    def __init__(self, x, y, radius=None):
        self.transform = Transform2D(
            position=Vector2(x, y), rotation_radians=0.0, scale=Vector2(1.0, 1.0),
        )
        self.components = _FakeComponents(
            _FakeCollider(radius) if radius is not None else None,
        )


def test_entities_touch_tolerance_boundaries():
    """A tolerância absorve só o ruído float64 do limite exato."""
    agent = _FakeEntity(0.0, 0.0, 0.5)
    # Erro real observado no motor: 0.7000000000000002 (2 ULP acima de 0,7).
    assert ObjectiveSystem._entities_touch(agent, _FakeEntity(0.7000000000000002, 0.0, 0.2))
    # 1e-10 além do limite: dentro da tolerância de 1e-9.
    assert ObjectiveSystem._entities_touch(agent, _FakeEntity(0.7000000001, 0.0, 0.2))
    # 1e-6 além do limite: fora da tolerância — não toca.
    assert not ObjectiveSystem._entities_touch(agent, _FakeEntity(0.700001, 0.0, 0.2))
    # Claramente fora do alcance: não toca.
    assert not ObjectiveSystem._entities_touch(agent, _FakeEntity(0.71, 0.0, 0.2))
    # Sobreposição: toca.
    assert ObjectiveSystem._entities_touch(agent, _FakeEntity(0.5, 0.0, 0.2))
    # Sem colisor: fallback 0,35 + 0,35, com a mesma tolerância.
    assert ObjectiveSystem._entities_touch(_FakeEntity(0.0, 0.0), _FakeEntity(0.7000000000000002, 0.0))
    assert not ObjectiveSystem._entities_touch(_FakeEntity(0.0, 0.0), _FakeEntity(0.71, 0.0))


def test_collection_does_not_reach_beyond_tolerance():
    """A 0,71 da chave (além de 0,7 + 1e-9), não há coleta."""
    episode = _runner(_key_trap_phase())
    _place(episode, Vector2(3.79, 3.5))
    for _ in range(5):
        episode.step((0.0, 0.0))
    assert episode.objectives.statuses["collect-gold-key"] != ObjectiveStatus.COMPLETED
    assert episode.world.get_entity("block-0001").enabled is True


def test_collection_through_wall_does_not_collect():
    """A tolerância não atravessa parede: com a parede entre agente e chave,
    empurrar por 60 ticks não coleta e o agente não atravessa a parede."""
    episode = _runner(_wall_phase())
    _place(episode, Vector2(2.5, 3.5))
    for _ in range(60):
        episode.step((1.0, 0.0))
    assert episode.objectives.statuses["collect-gold-key"] != ObjectiveStatus.COMPLETED
    assert episode.world.get_entity("block-0002").enabled is True
    assert episode.agent.transform.position.x <= 2.5 + 1e-9
    assert hypot(
        episode.agent.transform.position.x - KEY_POS.x,
        episode.agent.transform.position.y - KEY_POS.y,
    ) >= 1.9


# ------------------------------------------- 3. identidade canônica das descobertas

def test_minicell_to_grid_cell_mapping():
    assert minicell_to_grid_cell((0, 0)) == (0, 0)
    assert minicell_to_grid_cell((9, 9)) == (0, 0)
    assert minicell_to_grid_cell((10, 10)) == (1, 1)
    assert minicell_to_grid_cell((115, 5)) == (11, 0)
    assert minicell_to_grid_cell((59, 55)) == (5, 5)
    assert world_to_grid_cell(5.95, 5.05) == (5, 5)
    assert world_to_grid_cell(6.0, 5.0) == (6, 5)


def _wire_collective(episode, memory):
    episode.discovery_classifier = memory.classify_and_record
    episode.discovery_validation_checker = memory.is_validated


def _spatial_records(memory, phase):
    records = memory.search(
        phase_id=phase.phase_id, phase_revision=phase.revision, authorization=AUTH,
    )
    return [r for r in records if str(r.get("discovery_id", "")).startswith("spatial-cell:")]


def test_same_semantic_cell_pays_only_once(tmp_path):
    """Dois agentes varrem 9 minicélulas diferentes da MESMA célula 12×12:
    antes, 9 registros + 9 claims de +2; agora, 1 registro + 1 claim
    (Fase B: área vale +1 na tabela oficial, não mais +2)."""
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    phase = _open_phase()
    for who in ("a", "b"):
        episode = _runner(phase, individual_id=f"ind-{who}")
        _wire_collective(episode, memory)
        _place(episode, Vector2(5.0, 5.5))
        _drive(episode, Vector2(6.0, 5.5), max_steps=60)
    spatial = _spatial_records(memory, phase)
    assert [r["discovery_id"] for r in spatial] == ["spatial-cell:5:5"]
    pending = memory.pending_rewards()
    assert len(pending) == 1
    assert pending[0]["amount"] == 1  # área na tabela oficial (Fase B)
    assert pending[0]["individual_id"] == "ind-a"


def test_different_semantic_cells_pay_separately(tmp_path):
    """Duas células semânticas distintas continuam pagando uma vez cada."""
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    phase = _open_phase()
    for who in ("a", "b"):
        episode = _runner(phase, individual_id=f"ind-{who}")
        _wire_collective(episode, memory)
        _place(episode, Vector2(5.0, 5.5))
        _drive(episode, Vector2(7.0, 5.5), max_steps=60)
    spatial = _spatial_records(memory, phase)
    assert sorted(r["discovery_id"] for r in spatial) == [
        "spatial-cell:5:5", "spatial-cell:6:5",
    ]
    assert len(memory.pending_rewards()) == 2


def test_individual_map_keeps_minicell_granularity(tmp_path):
    """A granularidade fina sobrevive para o movimento: o mapa individual
    continua registrando minicélulas, só a identidade da descoberta mudou."""
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    phase = _open_phase()
    episode = _runner(phase, individual_id="ind-a")
    _wire_collective(episode, memory)
    _place(episode, Vector2(5.0, 5.5))
    _drive(episode, Vector2(6.0, 5.5), max_steps=60)
    # Minicélulas atravessadas pelos passos (a de teleporte, (50,55), não é
    # "entrada" — só as alcançadas por movimento são registradas).
    assert episode.individual_map.knows((51, 55))
    assert episode.individual_map.knows((55, 55))
    assert episode.individual_map.knows((59, 55))


def test_spatial_discovery_bus_identity_is_opaque_digest(tmp_path):
    """A identidade que viaja no bus continua opaca e estável por descoberta
    (módulo 21): ``discovery-ref:<digest>`` da célula semântica — nunca a
    coordenada em claro — e o mesmo digest para a mesma célula."""
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    phase = _open_phase()
    episode = _runner(phase, individual_id="ind-a")
    _wire_collective(episode, memory)
    _place(episode, Vector2(5.0, 5.5))
    digests = {}
    for _ in range(30):
        episode.step((1.0, 0.0))
        for event in episode._evaluator_events():
            if event.name == "discovery.known":
                discovery_id = event.payload.get("discovery_id", "")
                assert discovery_id.startswith("discovery-ref:")
                assert "spatial-cell:" not in discovery_id
                # Mesma conversão do motor (world_to_cell tem o +1e-9 que
                # decide a fronteira em float64); int(x*10) truncado
                # discordaria do motor no limite da célula.
                position = episode.agent.transform.position
                cell = minicell_to_grid_cell(
                    world_to_cell(position.x, position.y)
                )
                digests.setdefault(cell, set()).add(discovery_id)
        if episode.agent.transform.position.x >= 6.9:
            break
    assert digests[(5, 5)] and len(digests[(5, 5)]) == 1
    assert digests[(6, 5)] and len(digests[(6, 5)]) == 1
    assert digests[(5, 5)] != digests[(6, 5)]


class _GoalEnv:
    """Mesmo harness do teste da célula-objetivo (módulo 04)."""

    def __init__(self, root):
        base = create_single_goal_400_phase()
        self.phase = replace(
            base,
            entities=[
                base.entities[0],
                replace(
                    base.entities[1],
                    transform=Transform2D(position=Vector2(30.0, 200.0)),
                ),
            ],
        )
        self.population_memory = PopulationMemoryManager(root / "memory")
        self.collective_memory = CollectiveMemory(
            self.population_memory.heritage_path, allow_unscoped=True,
        )
        self.world_knowledge = WorldKnowledgeMemory(
            self.population_memory.heritage_path,
            chat_database_path=self.population_memory.chat_path,
        )
        self.deposit = CollectiveExperienceDeposit(
            self.population_memory.root / "experience-deposit.sqlite3"
        )
        self.config = SimulationConfig(seed=7, max_steps_per_episode=400)

    def life(self, serial):
        return _make_life(
            phase=self.phase, config=self.config, serial=serial, seed=7,
            collective_memory=self.collective_memory, world_knowledge=self.world_knowledge,
            semantic_memory=None, learning_memory=None, semantic_knowledge=None,
            population_memory=self.population_memory, experience_deposit=self.deposit,
            experiment_id="fase-a-goal-cell", penalty_regime="legacy",
        )


def test_goal_semantic_cell_is_never_recorded(tmp_path):
    """A célula semântica de B nunca vira descoberta — nem na vitória.

    O portão de segredo é semântico: com a identidade em célula 1×1,
    publicar a célula de B a revelaria na granularidade da descoberta.
    Células legítimas do caminho continuam registradas.
    """
    env = _GoalEnv(tmp_path)
    life = env.life(0)
    steps = 0
    while life.status == "running" and steps < 400:
        life.step((1.0, 0.0))
        steps += 1
    assert life.status == "success"
    ids = {r["discovery_id"] for r in _spatial_records(env.collective_memory, env.phase)}
    assert "spatial-cell:30:200" not in ids  # célula semântica de B
    assert "spatial-cell:10:200" in ids  # célula legítima do caminho
    assert not life.individual_map.knows((300, 2000))  # minicélula de B


# ------------------------------------------------------------- 4. estagnação

def test_stagnation_signal_before_first_step():
    episode = _runner(_open_phase())
    signal = episode.stagnation_signal
    assert signal["kind"] == "idle"
    assert signal["stationary_steps"] == 0
    assert signal["ticks_in_current_cell"] == 0
    assert signal["consecutive_collision_ticks"] == 0


def test_stagnation_signal_idle():
    """Ação nula, sem deslocamento, sem colisão: parado (espera, observação
    ou ausência de decisão útil — indistinguíveis de fora)."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(5):
        episode.step((0.0, 0.0))
    signal = episode.stagnation_signal
    assert signal["kind"] == "idle"
    assert signal["stationary_steps"] == 5
    assert signal["consecutive_collision_ticks"] == 0
    assert signal["collided_last_tick"] is False


def test_stagnation_signal_pushing_obstacle():
    """Empurrar a parede em linha reta: sem deslocamento, colisão a cada tick.
    A penalidade de inatividade dispara (-50 aos 10 ticks), como antes."""
    episode = _runner(_wall_phase())
    _place(episode, Vector2(2.5, 3.5))
    for _ in range(15):
        episode.step((1.0, 0.0))
    signal = episode.stagnation_signal
    assert signal["kind"] == "pushing_obstacle"
    assert signal["stationary_steps"] >= 10
    assert signal["consecutive_collision_ticks"] >= 10
    assert signal["last_displacement"] == (0.0, 0.0)
    assert episode.score_tracker.score == -50


def test_stagnation_signal_moving():
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(5):
        episode.step((1.0, 0.0))
    signal = episode.stagnation_signal
    assert signal["kind"] == "moving"
    assert signal["stationary_steps"] == 0
    assert signal["ticks_in_current_cell"] < 20


def test_stagnation_signal_moving_without_progress():
    """Oscilar dentro de uma célula: desloca-se a cada tick, mas não troca de
    célula semântica há >= 20 ticks — movimento sem progresso líquido.

    Fase C: a oscilação agora conta como parada na MEDIÇÃO de inatividade
    (progresso líquido ~0 em 10 ticks), então stationary_steps >= 10 e o
    -50 dispara — o kind do sinal continua "moving_without_progress"
    (é o diagnóstico por célula, não o contador de inatividade)."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(5.5, 5.5))
    for tick in range(24):
        episode.step((1.0, 0.0) if (tick // 4) % 2 == 0 else (-1.0, 0.0))
    signal = episode.stagnation_signal
    assert signal["kind"] == "moving_without_progress"
    assert signal["stationary_steps"] >= 10
    assert signal["ticks_in_current_cell"] >= 20
    assert signal["entries_in_current_cell"] >= 1
    assert episode.score_tracker.score == -50


def test_stagnation_signal_interacting():
    """Coletar a chave é ação sem deslocamento relevante: no tick da coleta,
    o sinal é 'interacting', não 'idle' nem 'pushing_obstacle'."""
    episode = _runner(_key_trap_phase())
    _place(episode, Vector2(3.5, 3.5))
    for _ in range(30):
        episode.step((1.0, 0.0))
        if episode.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED:
            break
    assert episode.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED
    assert episode.stagnation_signal["kind"] == "interacting"
    assert episode.stagnation_signal["relevant_interaction_last_tick"] is True


def test_stagnation_signal_diagonal_slide_avoids_inactivity():
    """Evidência do furo da inatividade (diagnóstico, sem mudança de regra):
    empurrar a parede na diagonal desliza ao longo dela (0,0707/tick) e conta
    como atividade — 30 ticks, 30 colisões, zero de penalidade. O sinal
    distingue isso de 'pushing_obstacle' (sem deslocamento) e de 'idle'."""
    episode = _runner(_long_wall_phase())
    _place(episode, Vector2(2.5, 2.5))
    for _ in range(30):
        episode.step((0.7071, 0.7071))
    signal = episode.stagnation_signal
    assert signal["stationary_steps"] == 0
    assert signal["consecutive_collision_ticks"] >= 20
    assert episode.score_tracker.score == 0
    assert signal["kind"] == "moving"


def test_stagnation_signal_is_read_only_and_in_diagnostics():
    """O sinal não altera score, status ou observação: só leitura, e vai para
    o diagnóstico da vida (metadados do registro)."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(5):
        episode.step((1.0, 0.0))
    score = episode.score_tracker.score
    status = episode.status
    first = episode.stagnation_signal
    second = episode.stagnation_signal
    assert first == second
    assert episode.score_tracker.score == score
    assert episode.status == status
    assert episode.individual_diagnostics()["stagnation"] == first
