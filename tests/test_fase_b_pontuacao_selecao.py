"""Fase B — tabela oficial de pontuação e correção de fitness/seleção.

Missão pós-forense 12×12 (2026-12-09). Cobre, contra a evidência forense
(módulos 01 e 07, relatório consolidado §3 P0-1/P1-3):

- a tabela oficial de pontuação (valores exatos, regras 1–10);
- B_FOUND (+50) e B_ENTERED (+100) como eventos separados, com a
  semântica encontrar ≠ concluir;
- o ranking padrão missão-primeiro (vitória > marcos > competência
  validada > descobertas > exploração) e o clone da elite sem herança
  de recompensa de novidade;
- competência validada após três sucessos (contrato existente em
  ``memory/learning_memory.py``);
- claims tardios/órfãos entre gerações (baixa auditada, sem distorção
  do ranking).
"""
from __future__ import annotations

import json
import math
from dataclasses import replace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.objectives import ObjectiveStatus
from neural_link_game.domain.scoring import ScoreEvent, ScoreTracker
from neural_link_game.domain.scoring_table import (
    OFFICIAL_DISCOVERY_REWARDS,
    TYPES_WITHOUT_PRODUCER,
    discovery_kind,
    reward_for_discovery,
)
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.evaluation import PopulationEvaluator
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import (
    create_compound_interaction_phase,
    create_single_goal_400_phase,
)
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.memory.access_policy import classify_identifier
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

AUTH = issue_evaluator_authorization()
PHASE = create_single_goal_400_phase()
# Mesmo mapa e objetivo, com B a 30 unidades de A em vez de 300: o agente
# anda ~0,1 unidade por tick e o episódio tem 400 passos, então B a 300
# seria inalcançável no teste. O raio da zona de B é 0,45 (como no
# experimento 12×12): o REACH vence a 0,45 + 0,5 = 0,95 do centro, de
# modo que entrar na célula de B pelo canto afastado (distância 1,34)
# encontra B sem vencer — encontrar ≠ concluir.
CLOSE_PHASE = replace(
    PHASE,
    entities=[
        PHASE.entities[0],
        replace(
            PHASE.entities[1],
            transform=Transform2D(position=Vector2(30.0, 200.0)),
            properties={"radius": 0.45, "color": "#48a878"},
        ),
    ],
)
CTX = "phase:x:revision:1:objectives:reach-point-b=active"
EV = {
    "state": [0.1],
    "action": [1.0],
    "consequence": {"event": "test", "tick": 10},
}


def _report(memory, discovery_id, individual_id, episode_id, tick, *, context_id=CTX):
    return memory.classify_and_record(
        discovery_id,
        phase_id="phase-x",
        phase_revision=1,
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=tick,
        context_id=context_id,
        metadata=dict(EV),
    )


def _validated(memory, discovery_id, *, first=("ind-a", "ep-a"), second=("ind-b", "ep-b")):
    assert _report(memory, discovery_id, first[0], first[1], 10)
    _report(memory, discovery_id, second[0], second[1], 12)
    assert memory.is_validated(
        discovery_id, phase_id="phase-x", phase_revision=1, context_id=CTX
    )


def _population(seed=9301, size=2, phase=None, population_id="fase-b-pontuacao-selecao"):
    return PopulationFactory().create(
        phase or PHASE,
        population_size=size,
        seed=seed,
        population_id=population_id,
    )


def _finish(member, *, events, cells, discovery_id=None, discovery_ids=None, completed=False):
    episode = member.episode
    episode.status = "success" if completed else "failure"
    tracker = episode.score_tracker
    tracker.events = [
        ScoreEvent(
            kind=kind,
            tick=index + 1,
            delta=delta,
            details=(
                {"discovery_id": discovery_ids[index]}
                if discovery_ids is not None
                else {"discovery_id": discovery_id} if discovery_id else {}
            ),
        )
        for index, (kind, delta) in enumerate(events)
    ]
    tracker.score = sum(delta for _, delta in events)
    tracker.metrics.steps = 10
    tracker.metrics.completed = completed
    episode.trajectory = [Vector2(float(x) + 0.5, 0.5) for x in range(cells)]


# ---------------------------------------------------------- tabela oficial
def test_official_table_has_exactly_the_mission_values():
    assert OFFICIAL_DISCOVERY_REWARDS == {
        "spatial-cell": 1,
        "door-opened": 2,
        "entity-activated": 2,
        "enemy-found": 2,
        "enemy-defeated": 10,
        "item-collected": 2,
        "item-used": 3,
        "trap-found": 2,
        "final-point-found": 50,
        "phase-solution": 100,
    }
    # Os tipos sem produtor nesta fase têm valor oficial, mas nada os emite.
    assert TYPES_WITHOUT_PRODUCER == {"enemy-found", "enemy-defeated", "item-used"}


def test_reward_for_discovery_returns_none_without_official_value():
    # Regra 10: nenhum valor inventado. A conclusão de objetivo
    # intermediário não tem valor próprio — o feito já é pago pela
    # descoberta que o produziu (regra 1: pontuar uma única vez).
    assert reward_for_discovery("objective-completion:ph:1:collect-key") is None
    assert reward_for_discovery("unknown-kind:ph:1") is None
    assert discovery_kind("spatial-cell:5:5") == "spatial-cell"
    assert discovery_kind("final-point-found:ph:1") == "final-point-found"
    with pytest.raises(ValueError):
        discovery_kind("")


def test_spatial_claim_is_1_and_phase_solution_claim_is_100(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _validated(memory, "spatial-cell:5:5")
    _validated(memory, "phase-solution:ph:1")
    rewards = memory.pending_rewards()
    assert len(rewards) == 2
    # Dois registros distintos, mesmo primeiro observador: um claim cada.
    amounts = sorted(r["amount"] for r in rewards)
    assert amounts == [1, 100]  # área +1, concluir o final +100


def test_objective_completion_validates_knowledge_but_creates_no_claim(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _validated(memory, "objective-completion:ph:1:collect-key")
    assert memory.pending_rewards() == ()
    assert memory.is_validated(
        "objective-completion:ph:1:collect-key",
        phase_id="phase-x", phase_revision=1, context_id=CTX,
    )


def test_same_global_discovery_pays_only_once(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    _validated(memory, "item-collected:ph:1:gold-key")
    # Terceira fonte e re-relato não criam novo claim (regras 1 e 2).
    _report(memory, "item-collected:ph:1:gold-key", "ind-c", "ep-c", 20)
    _report(memory, "item-collected:ph:1:gold-key", "ind-a", "ep-a", 22)
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == "ind-a"
    assert rewards[0]["amount"] == 2  # item
    assert memory.mark_reward_applied(rewards[0]["record_id"]) is True
    assert memory.pending_rewards() == ()


def test_consume_uses_official_table_by_kind():
    tracker = ScoreTracker("me")
    events = (
        # spatial-cell no bus viaja como digest; o tipo vem de discovery_kind.
        _event(1, "discovery.new", individual_id="me",
               discovery_id="discovery-ref:abc", discovery_kind="spatial-cell"),
        _event(2, "discovery.new", individual_id="me",
               discovery_id="final-point-found:ph:1", discovery_kind="final-point-found"),
        _event(3, "discovery.new", individual_id="me",
               discovery_id="phase-solution:ph:1", discovery_kind="phase-solution"),
        # Sem tipo reconhecível: fallback legado da política (+2), nunca inventado.
        _event(4, "discovery.new", individual_id="me"),
    )
    assert tracker.consume(events, world=None) == 1 + 50 + 100 + 2
    assert tracker.score == 153


def _event(seq, name, tick=1, **payload):
    from neural_link_game.engine.events import WorldEvent

    return WorldEvent(seq, tick, name, payload)


# ------------------------------------------------- competência validada (3 sucessos)
def test_validated_skill_requires_three_successes(tmp_path):
    repo = LearningMemoryRepository(tmp_path / "l.sqlite3")
    assert repo.VALIDATION_SUCCESSES == 3
    kwargs = dict(
        observation=[0.1, 0.2, 0.3], action=[1.0, 0.0], reward=1.0,
        individual_id="ind-a", consequences=("item.collected",),
    )
    assert repo.record_outcome(**kwargs) is False
    assert repo.record_outcome(**kwargs) is False
    assert repo.validated_skill_count("ind-a") == 0
    assert repo.record_outcome(**kwargs) is True  # 3º sucesso valida
    assert repo.validated_skill_count("ind-a") == 1
    assert repo.validated_skill_count("ind-b") == 0
    assert repo.stats()["validated"] == 1


def test_attempt_is_not_competence(tmp_path):
    repo = LearningMemoryRepository(tmp_path / "l.sqlite3")
    # Tentativas com recompensa 0 e sem consequência nem viram evidência.
    assert repo.record_outcome(
        observation=[0.1], action=[1.0], reward=0.0,
        individual_id="ind-a", consequences=(),
    ) is False
    # Falhas isoladas não validam nem criam habilidade permanente.
    assert repo.record_outcome(
        observation=[0.1], action=[1.0], reward=-1.0,
        individual_id="ind-a", consequences=("collision.resolved",),
    ) is False
    assert repo.validated_skill_count("ind-a") == 0
    assert repo.stats() == {"validated": 0, "candidate": 0, "refuted": 0}


# ------------------------------------------------------- fitness e seleção
def test_default_ranking_is_mission_first_winner_beats_discovery_farmer():
    """O caso 12×12 em miniatura: fazendeiro (142) vs vencedor (38).

    No modo "score" (legado) o fazendeiro vence; no padrão oficial
    (stable, missão-primeiro) o vencedor é o 1º — a conclusão decide
    antes de qualquer recompensa de descoberta.
    """
    population = _population()
    farmer, winner = population.members
    # Fazendeiro: 106 descobertas com identidades distintas; o vencedor
    # concluiu com score 38. O score bruto do fazendeiro supera o do
    # vencedor — o ponto é que o ranking oficial não usa o score bruto.
    _finish(farmer, events=[("discovery.new", 2)] * 106, cells=12,
            discovery_ids=[f"farm-{index}" for index in range(106)])
    _finish(winner, events=[("discovery.new", 2)] * 19, cells=22,
            discovery_ids=[f"win-{index}" for index in range(19)],
            completed=True)
    # O score bruto do fazendeiro (142) supera o do vencedor (38).
    farmer.episode.score_tracker.score = 142
    winner.episode.score_tracker.score = 38

    legacy = PopulationEvaluator(ranking_mode="score").evaluate(population)
    assert legacy.best.member_id == farmer.member_id

    official = PopulationEvaluator().evaluate(population)
    assert official.best.member_id == winner.member_id
    assert official.best.completed is True
    assert official.best.fitness_key == official.best.reevaluable_fitness


def test_mission_milestones_beat_raw_discovery_counts():
    """Vitória > chave > porta > exploração: quem tem marcos da missão
    vence quem só acumulou novidades, mesmo com menos descobertas."""
    population = _population(size=2, phase=create_compound_interaction_phase())
    farmer, key_holder = population.members
    _finish(farmer, events=[("discovery.new", 1)] * 40, cells=40,
            discovery_ids=[f"farm-{index}" for index in range(40)])
    _finish(key_holder, events=[("discovery.new", 1)] * 3, cells=5,
            discovery_ids=["k-0", "k-1", "k-2"])
    key_holder.episode.objectives.statuses["collect-red-key"] = ObjectiveStatus.COMPLETED
    key_holder.episode.objectives.statuses["open-red-door"] = ObjectiveStatus.COMPLETED

    result = PopulationEvaluator().evaluate(population)
    assert result.best.member_id == key_holder.member_id
    assert result.best.mission_milestones == 2
    assert result.ranked[1].mission_milestones == 0


def test_validated_competence_breaks_ties_after_milestones(tmp_path):
    """Competência comprovada e repetida conta; tentativa não conta."""
    population = _population()
    plain, competent = population.members
    for member in (plain, competent):
        _finish(member, events=[("discovery.new", 1)], cells=5, discovery_id="d")
    repo = LearningMemoryRepository(tmp_path / "l.sqlite3")
    kwargs = dict(
        observation=[0.1, 0.2, 0.3], action=[1.0, 0.0], reward=1.0,
        individual_id=competent.member_id, consequences=("item.collected",),
    )
    repo.record_outcome(**kwargs)
    repo.record_outcome(**kwargs)
    assert repo.record_outcome(**kwargs) is True
    competent.episode.learning_memory = repo

    result = PopulationEvaluator().evaluate(population)
    assert result.best.member_id == competent.member_id
    assert result.best.validated_skills == 1
    assert result.ranked[1].validated_skills == 0


def test_clone_of_elite_does_not_inherit_novelty_reward():
    """O caso 142 → −50: o mesmo genoma, mesma trajetória, com o estado
    global mudado. O score bruto muda; a chave estável não muda — o clone
    não herda a recompensa de novidade da geração anterior."""
    first = _population(seed=9301)
    later = _population(seed=9301)
    first.generation = 0
    later.generation = 1
    for member in first.members:
        _finish(member, events=[("discovery.new", 2)], cells=5, discovery_id="d-1")
    for member in later.members:
        _finish(member, events=[("discovery.known", 0)], cells=5, discovery_id="d-1")
    first_item = PopulationEvaluator().evaluate(first).ranked[0]
    later_item = PopulationEvaluator().evaluate(later).ranked[0]
    assert first_item.score == 2 and later_item.score == 0
    assert first_item.discovery_count == later_item.discovery_count == 1
    assert first_item.fitness_key == later_item.fitness_key


def test_death_is_never_an_advantage_in_stable_ranking():
    """Morrer cedo não ranqueia acima de sobreviver: com o resto igual,
    o sobrevivente vence (o morto só perdia pressão no modo score)."""
    population = _population()
    dead, alive = population.members
    for member in (dead, alive):
        _finish(member, events=[("discovery.new", 1)], cells=5, discovery_id="d")
    dead.episode.score_tracker.metrics.deaths = 1
    dead.episode.score_tracker.score = -1  # morte interrompeu a pressão
    alive.episode.score_tracker.score = -30  # sobreviveu acumulando pressão

    result = PopulationEvaluator().evaluate(population)
    assert result.best.member_id == alive.member_id
    assert result.best.survived is True


# ------------------------------------------------------- claims órfãos
def _coordinator_with_memory(tmp_path, *, episode_memory=None):
    memory = CollectiveMemory(tmp_path / "c.sqlite3", allow_unscoped=True)
    coordinator = EvolutionCoordinator(
        collective_memory=memory, episode_memory_repository=episode_memory
    )
    return coordinator, memory


def test_orphan_claim_between_generations_is_resolved_with_audit(tmp_path):
    coordinator, memory = _coordinator_with_memory(tmp_path)
    first_population = _population(seed=9401, population_id="fase-b-geracao-0")
    first_member = first_population.members[0]
    second_member = first_population.members[1]
    _validated(
        memory, "spatial-cell:5:5",
        first=(first_member.member_id, first_member.episode.episode_id),
        second=(second_member.member_id, second_member.episode.episode_id),
    )
    assert len(memory.pending_rewards()) == 1

    # A geração seguinte tem outros member_ids: o autor não existe mais.
    next_population = _population(seed=9402, population_id="fase-b-geracao-1")
    assert first_member.member_id not in {
        m.member_id for m in next_population.members
    }
    applied = coordinator.apply_pending_discovery_rewards(next_population)
    assert applied == ()
    assert memory.pending_rewards() == ()  # não fica pendente para sempre
    assert coordinator.last_orphaned_rewards != ()
    orphans = memory.orphaned_rewards()
    assert len(orphans) == 1
    assert orphans[0]["individual_id"] == first_member.member_id
    assert orphans[0]["amount"] == 1
    assert orphans[0]["reason"] == "author-not-in-population"
    # O conhecimento validado permanece: só o pagamento caducou.
    assert memory.is_validated(
        "spatial-cell:5:5", phase_id="phase-x", phase_revision=1, context_id=CTX
    )
    # Segunda chamada não resolve de novo (idempotente).
    assert coordinator.apply_pending_discovery_rewards(next_population) == ()
    assert len(memory.orphaned_rewards()) == 1


def test_claim_credited_to_episode_record_is_not_orphaned(tmp_path):
    class _EpisodeMemoryStub:
        def __init__(self):
            self.applied = []

        def apply_discovery_reward(self, *, episode_id, record_id, delta, tick):
            self.applied.append((episode_id, record_id, delta))
            return True

    stub = _EpisodeMemoryStub()
    coordinator, memory = _coordinator_with_memory(tmp_path, episode_memory=stub)
    population = _population(seed=9403, population_id="fase-b-geracao-0")
    first_member = population.members[0]
    _validated(
        memory, "spatial-cell:5:5",
        first=(first_member.member_id, first_member.episode.episode_id),
        second=(population.members[1].member_id,
                population.members[1].episode.episode_id),
    )
    # Autor fora da população, mas o registro episódico existe: o claim é
    # aplicado ao registro (a linhagem o conserva), não é órfão.
    other = _population(seed=9404, population_id="fase-b-geracao-1")
    applied = coordinator.apply_pending_discovery_rewards(other)
    assert len(applied) == 1
    assert coordinator.last_orphaned_rewards == ()
    assert memory.orphaned_rewards() == ()
    assert stub.applied[0][2] == 1


def test_shared_discovery_is_scored_once_across_individuals(tmp_path):
    """Integração: dois indivíduos, uma descoberta global, um único +1
    ao primeiro observador; consultar o que já existe não pontua."""
    coordinator, memory = _coordinator_with_memory(tmp_path)
    population = _population(seed=9405)
    first, second = population.members
    _validated(
        memory, "spatial-cell:5:5",
        first=(first.member_id, first.episode.episode_id),
        second=(second.member_id, second.episode.episode_id),
    )
    applied = coordinator.apply_pending_discovery_rewards(population)
    assert len(applied) == 1
    assert first.episode.score_tracker.score == 1
    assert second.episode.score_tracker.score == 0
    assert memory.pending_rewards() == ()
    assert coordinator.apply_pending_discovery_rewards(population) == ()
    assert first.episode.score_tracker.score == 1  # idempotente


# ------------------------------------------------- integração: B_FOUND / B_ENTERED
class _Env:
    """Mesmo ambiente dos testes de integração do pacote 8."""

    def __init__(self, root, *, phase=PHASE):
        self.phase = phase
        self.population_memory = PopulationMemoryManager(root / "memory")
        self.collective_memory = CollectiveMemory(
            self.population_memory.heritage_path, allow_unscoped=True
        )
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
            experiment_id="fase-b-pontuacao-selecao",
            penalty_regime="legacy",
        )
        options.update(overrides)
        return _make_life(**options)


def _steer_toward(life, target, *, max_steps=400):
    """Guia o agente até perto do alvo (controle do teste, não do agente).

    Devolve True quando chega perto OU quando o episódio termina antes
    (vitória/fracasso) — o chamador verifica o ``status`` esperado.
    """
    steps = 0
    while life.status == "running" and steps < max_steps:
        position = life.agent.transform.position
        dx, dy = target[0] - position.x, target[1] - position.y
        norm = math.hypot(dx, dy)
        if norm < 0.05:
            return True
        life.step((dx / norm, dy / norm))
        steps += 1
    return life.status != "running"


def _records(memory, discovery_prefix):
    found = memory.search(
        phase_id=PHASE.phase_id, phase_revision=PHASE.revision, authorization=AUTH
    )
    return [r for r in found if r["discovery_id"].startswith(discovery_prefix)]


def _validate_with_second_source(memory, record, *, second_id="agent-b"):
    """Segunda fonte independente para o registro; devolve o claim criado."""
    assert memory.classify_and_record(
        record["discovery_id"],
        phase_id=record["phase_id"],
        phase_revision=record["phase_revision"],
        individual_id=second_id,
        generation=0,
        episode_id="ep-b",
        tick=300,
        context_id=record["context_id"],
        metadata={
            "state": record["payload"]["state"],
            "action": record["payload"]["action"],
            "consequence": record["payload"]["consequence"],
        },
    ) is False
    rewards = memory.pending_rewards()
    assert len(rewards) == 1
    return rewards[0]


def test_winning_by_radius_records_conclusion_only(tmp_path):
    """Vitória pelo raio do REACH sem entrar na célula de B: B_ENTERED
    (+100) existe; B_FOUND não — encontrar ≠ concluir (regras 7 e 9)."""
    env = _Env(tmp_path, phase=CLOSE_PHASE)
    life = env.life(0)
    steps = 0
    while life.status == "running" and steps < 400:
        life.step((1.0, 0.0))
        steps += 1
    assert life.status == "success", life.status
    assert life._goal_found_reported is False

    solutions = _records(env.collective_memory, "phase-solution:")
    assert len(solutions) == 1
    assert _records(env.collective_memory, "final-point-found:") == []

    claim = _validate_with_second_source(env.collective_memory, solutions[0])
    assert claim["amount"] == 100


def test_entering_b_cell_without_prerequisites_records_found_only(tmp_path):
    """Encontrar sem concluir: o agente entra na célula de B com os
    pré-requisitos por cumprir — B_FOUND (+50) existe, sem vitória e
    sem B_ENTERED."""
    phase = create_compound_interaction_phase()
    env = _Env(tmp_path, phase=phase)
    life = env.life(0)
    steps = 0
    while (
        life.status == "running"
        and not life._goal_found_reported
        and steps < 400
    ):
        position = life.agent.transform.position
        dx, dy = 18.0 - position.x, 10.0 - position.y
        norm = math.hypot(dx, dy)
        if norm < 0.05:
            break
        life.step((dx / norm, dy / norm))
        steps += 1
    assert life._goal_found_reported is True
    assert life.status == "running", life.status  # não venceu
    assert life._current_grid_cell == (18, 10)

    found = env.collective_memory.search(
        phase_id=phase.phase_id, phase_revision=phase.revision, authorization=AUTH
    )
    b_found = [r for r in found if r["discovery_id"].startswith("final-point-found:")]
    assert len(b_found) == 1
    assert not [r for r in found if r["discovery_id"].startswith("phase-solution:")]
    # A descoberta não carrega coordenadas em nenhuma parte.
    assert "cell" not in json.dumps(b_found[0]["payload"])
    assert b_found[0]["payload"]["consequence"] == {
        "event": "final-point-found",
        "tick": b_found[0]["payload"]["consequence"]["tick"],
    }

    claim = _validate_with_second_source(env.collective_memory, b_found[0])
    assert claim["amount"] == 50


def test_entering_b_cell_then_winning_records_both_events(tmp_path):
    """Encontrar e concluir: entrar na célula de B pelo canto afastado
    (sem vencer) e depois caminhar até B — os dois registros existem,
    com claims distintos de +50 e +100."""
    env = _Env(tmp_path, phase=CLOSE_PHASE)
    life = env.life(0)
    assert _steer_toward(life, (30.9, 201.5)), "não chegou ao norte de B"
    assert life.status == "running", "não podia ter vencido ainda"
    assert life._goal_found_reported is False
    assert _steer_toward(life, (30.9, 200.9)), "não entrou na célula de B"
    assert life._goal_found_reported is True
    assert life.status == "running", "entrar na célula não é concluir"
    assert _steer_toward(life, (30.0, 200.0)), "não chegou a B"
    assert life.status == "success", life.status

    found = _records(env.collective_memory, "final-point-found:")
    solutions = _records(env.collective_memory, "phase-solution:")
    assert len(found) == 1 and len(solutions) == 1
    assert found[0]["discovery_id"] != solutions[0]["discovery_id"]

    claim_found = _validate_with_second_source(env.collective_memory, found[0])
    assert claim_found["amount"] == 50
    assert env.collective_memory.mark_reward_applied(claim_found["record_id"])
    claim_solution = _validate_with_second_source(
        env.collective_memory, solutions[0], second_id="agent-c"
    )
    assert claim_solution["amount"] == 100


def test_final_point_found_id_is_public_and_opaque():
    """O id que viaja no bus não pode denotar segredo de missão: o token
    "goal" é segredo em access_policy — por isso o id é
    "final-point-found", sem coordenadas e sem o token."""
    from neural_link_game.memory.access_policy import (
        AccessClass,
        classify_payload,
    )

    assert classify_identifier("final-point-found:ph:1") is AccessClass.PUBLIC
    assert classify_identifier("goal-found:ph:1") is not AccessClass.PUBLIC
    payload = {
        "individual_id": "me",
        "discovery_id": "final-point-found:ph:1",
        "discovery_kind": "final-point-found",
        "context_id": "ctx",
        "globally_validated": False,
    }
    assert classify_payload(payload) is AccessClass.PUBLIC
