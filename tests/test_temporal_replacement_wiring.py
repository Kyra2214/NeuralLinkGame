"""Onda P-G1 — substitutos nascidos por reposição no modo temporal.

Auditoria (AUDITORIA-COMPLETA-2026-12-11, §1 G1): todo indivíduo nascido
por ``breed_replacement`` nascia com ``collective_memory=None``,
``discovery_classifier=None``, ``world_knowledge_memory=None``,
``collective_receive_mode="off"`` e ``life_policy=None``. Suas descobertas
nunca validavam/pontuavam, nunca recebia ofertas nem chat, e vivia até
``max_steps_per_episode`` (10.000) em vez do limite da política.

Estes testes provam o comportamento real, não só a fiação: o substituto
recebe ofertas validadas e mensagens de chat EM VIDA, vive sob a mesma
política de vida que os nascidos na geração inicial, suas descobertas
validam e pontuam na memória coletiva, e mortes simultâneas repõem sem
perda nem duplicidade.
"""

import pytest

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.experiment_lifecycle import (
    BirthScheduler,
    ExperimentDuration,
    TemporalPopulationRunner,
)
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.service.live_run import wire_chat


def _metadata(cell=None):
    consequence = {"event": "spatial-cell-entered", "tick": 1}
    if cell is not None:
        consequence["cell"] = {"x": cell[0], "y": cell[1]}
    return {
        "state": [0.0, 0.0],
        "action": [1.0, 0.0],
        "consequence": consequence,
    }


def _wired_temporal(tmp_path, *, population_size=2, max_steps=100,
                    minimum_score=-30):
    """População temporal com a fiação de produção (coordenador + chat).

    Espelha ``TemporalLiveRun.__init__``: ``begin_generation`` liga a
    memória coletiva e a política de vida; ``wire_chat`` liga o chat
    semântico e fixa o cursor. É exatamente essa fiação que o substituto
    deve herdar do pai em ``breed_replacement``.
    """
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="test-p-g1"
    )
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=population_size, seed=7,
        spatial_chat_decision=True,
        world_knowledge_memory=world_knowledge,
    )
    policy = IndividualLifePolicy(max_steps=max_steps, minimum_score=minimum_score)
    coordinator = EvolutionCoordinator(
        collective_memory=collective,
        world_knowledge_memory=world_knowledge,
        life_policy=policy,
    )
    coordinator.begin_generation(population, seed=7)
    wire_chat(population, world_knowledge)
    runner = TemporalPopulationRunner(
        population,
        scheduler=BirthScheduler.initial(population_size),
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(mode="global_steps", limit=1000),
        runner=PopulationRunner(population),
        seed=7,
    )
    return {
        "phase": phase,
        "collective": collective,
        "world_knowledge": world_knowledge,
        "population": population,
        "coordinator": coordinator,
        "policy": policy,
        "runner": runner,
    }


def _kill(member):
    member.episode.score_tracker.metrics.deaths = 1
    assert member.status == "dead"


def _replace(runner, ticks=1):
    """Avança o relógio temporal e libera os nascimentos vencidos."""
    return runner._release_current_tick(runner.scheduler.advance(ticks))


def _born_replacement(env, index=0):
    """Mata o membro inicial do slot ``index`` e devolve o substituto nascido.

    Os membros da factory têm IDs próprios (``population-7-individual-...``);
    a linhagem temporal (``"1"``, ``"2"``, ...) vive no scheduler e no
    ``_lineage_by_member`` do runner — o substituto herda o ID hierárquico
    da linhagem (``"1.1"``), não o ID da factory.
    """
    population = env["population"]
    runner = env["runner"]
    before = {m.member_id for m in population.members}
    parent = population.members[index]
    lineage_root = runner._lineage_by_member[parent.member_id]
    _kill(parent)
    runner._observe_finished()
    # Drena até o substituto nascer. O agendamento atual depende do
    # estado da fila (G5 — fora desta onda): com o nascimento inicial
    # "2" ainda pendente, a reposição cai no tick 10, não no tick 0.
    # O que este helper garante é o nascimento, não a cadência.
    for _ in range(15):
        _replace(runner)
        children = [m for m in population.members if m.member_id not in before]
        if children:
            break
    assert len(children) == 1, [m.member_id for m in population.members]
    assert children[0].member_id == f"{lineage_root}.1"
    return parent, children[0]


# ---- Fiação herdada ---------------------------------------------------------

def test_replacement_inherits_collective_chat_and_life_wiring(tmp_path):
    env = _wired_temporal(tmp_path)
    parent, child = _born_replacement(env)

    assert child.member_id == "1.1"
    assert child.parent_ids == (parent.member_id,)
    episode = child.episode
    # A mesma fiação de begin_generation + wire_chat, herdada do pai.
    assert episode.collective_memory is env["collective"]
    assert episode.discovery_classifier is not None
    assert episode.discovery_classifier.__self__ is env["collective"]
    assert episode.discovery_validation_checker is not None
    assert episode.discovery_validation_checker.__self__ is env["collective"]
    assert episode.world_knowledge_memory is env["world_knowledge"]
    assert episode.collective_receive_mode == "continuous"
    assert episode.collective_publish_enabled is True
    assert episode.life_policy is env["policy"]
    assert episode.spatial_map_id == parent.episode.spatial_map_id
    # O substituto continua a conversa da linhagem: cursor do pai, não 0.
    assert episode._collective_message_cursor == parent.episode._collective_message_cursor


def test_replacement_born_from_unwired_parent_stays_unwired(tmp_path):
    """Sem fiação no pai não há o que herdar — a correção copia, não inventa."""
    phase = create_single_goal_400_phase()
    population = PopulationFactory().create(phase, population_size=1, seed=7)
    runner = TemporalPopulationRunner(
        population,
        scheduler=BirthScheduler.initial(1),
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(mode="global_steps", limit=1000),
        runner=PopulationRunner(population),
        seed=7,
    )
    parent = population.members[0]
    assert parent.episode.collective_memory is None
    _kill(parent)
    runner._observe_finished()
    # G5 (cadência fixa, REGRAS §8.3, onda 2): com a fila vazia, a reposição
    # espera um intervalo inteiro (5 ticks) — não nasce no tick da morte.
    # Drena até nascer em vez de presumir o tick, como o helper
    # ``_born_replacement`` já fazia nos demais testes desta onda.
    for _ in range(10):
        _replace(runner)
        if len(population.members) > 1:
            break
    child = population.members[-1]
    assert child.member_id == "1.1"
    assert child.episode.collective_memory is None
    assert child.episode.world_knowledge_memory is None
    assert child.episode.collective_receive_mode == "off"
    assert child.episode.life_policy is None


# ---- (a) ofertas validadas + chat em vida ----------------------------------

def test_replacement_receives_validated_offer_and_chat_message_in_life(tmp_path):
    env = _wired_temporal(tmp_path)
    phase, collective = env["phase"], env["collective"]
    parent, child = _born_replacement(env)
    survivor = env["population"].members[1]

    # Descoberta validada por duas fontes independentes (antes do nascimento
    # do substituto): vira oferta na memória coletiva.
    cell = (3, 4)
    for individual_id, episode_id in (("individual-A", "ep-a"), ("individual-B", "ep-b")):
        collective.classify_and_record(
            "spatial-cell:3:4", phase_id=phase.phase_id, phase_revision=phase.revision,
            individual_id=individual_id, generation=0, episode_id=episode_id, tick=1,
            context_id="ctx", metadata=_metadata(cell), spatial_cell=cell,
        )
    assert collective.is_validated(
        "spatial-cell:3:4", phase_id=phase.phase_id,
        phase_revision=phase.revision, context_id="ctx",
    )

    # Mensagem de chat de um vivo, publicada depois do nascimento.
    survivor.episode.send_collective_chat(
        "experience-note",
        {"subject": "test", "result": "discovered", "lesson": "shared-live"},
    )

    episode = child.episode
    # A célula semântica (3, 4) ainda não está no mapa: nenhuma das
    # suas 100 minicélulas é conhecida (H-G1 — knows((3, 4)) testava
    # a minicélula errada, perto do spawn).
    assert not any(
        episode.individual_map.knows((mx, my))
        for mx in range(30, 40) for my in range(40, 50)
    )
    episode.observe()  # ingestão em vida: puxão de ofertas + mensagens.
    pending = episode.pending_collective_map_messages()
    assert len(pending) >= 1
    offer = pending[0]
    assert offer["sender_id"] == "individual-A"
    assert offer["payload"]["discovery_id"] == "spatial-cell:3:4"
    assert (offer["payload"]["area"]["x"], offer["payload"]["area"]["y"]) == cell
    assert episode._spatial_chat_decision_features()[0] == 1.0

    # A mensagem do vivo chegou ao substituto em vida.
    received = episode.collective_chat_knowledge
    assert len(received) == 1
    assert received[0]["sender_id"] == survivor.episode.agent_id
    assert received[0]["payload"]["lesson"] == "shared-live"

    # Aceite pelo caminho real da decisão: a célula entra no mapa do
    # substituto com origem "chat" — as 100 minicélulas da célula
    # semântica (3, 4), na posição real (H-G1).
    episode._resolve_spatial_chat_choice(1.0)
    assert all(
        episode.individual_map.knows((mx, my))
        for mx in range(30, 40) for my in range(40, 50)
    )
    assert all(
        episode.individual_map.origin((mx, my)) == "chat"
        for mx in range(30, 40) for my in range(40, 50)
    )
    assert not episode.individual_map.knows(cell)


# ---- (b) mesma política de vida --------------------------------------------

def _drive_until_finished(episode, max_steps=200):
    for _ in range(max_steps):
        if episode.status != "running":
            break
        episode.step((1.0, 0.0))
    return episode.status, episode.reason, episode.world.tick


def test_replacement_lives_under_same_life_policy(tmp_path):
    # Vida curta (5 ticks) e piso inalcançável: só o limite de passos
    # pode encerrar a vida — o que prova qual limite está em vigor.
    env = _wired_temporal(tmp_path, max_steps=5, minimum_score=-10_000)
    parent, child = _born_replacement(env)

    assert child.episode.life_policy is env["policy"]
    status, reason, tick = _drive_until_finished(child.episode)
    assert status == "timeout"
    assert reason == "step_limit"
    assert tick <= 6

    # O nascido na geração inicial, sob a mesma política, termina igual —
    # e não aos 10.000 ticks do padrão sem política.
    survivor = env["population"].members[1]
    status, reason, tick = _drive_until_finished(survivor.episode)
    assert status == "timeout"
    assert reason == "step_limit"
    assert tick <= 6


# ---- (c) descoberta do substituto valida e pontua --------------------------

def test_replacement_discovery_validates_and_scores_first_discoverer(tmp_path):
    env = _wired_temporal(tmp_path)
    phase, collective = env["phase"], env["collective"]
    parent, child = _born_replacement(env)
    survivor = env["population"].members[1]

    cell = (5, 6)
    # O substituto descobre primeiro: uma fonte, candidata, nunca oferta.
    child.episode.report_discovery(
        "spatial-cell:5:6", context_id="ctx", metadata=_metadata(cell),
        spatial_cell=cell,
    )
    assert not collective.is_validated(
        "spatial-cell:5:6", phase_id=phase.phase_id,
        phase_revision=phase.revision, context_id="ctx",
    )
    assert collective.pending_rewards() == ()

    # Segunda fonte independente: valida — e a recompensa é do PRIMEIRO
    # descobridor (o substituto), nunca do segundo.
    survivor.episode.report_discovery(
        "spatial-cell:5:6", context_id="ctx", metadata=_metadata(cell),
        spatial_cell=cell,
    )
    assert collective.is_validated(
        "spatial-cell:5:6", phase_id=phase.phase_id,
        phase_revision=phase.revision, context_id="ctx",
    )
    rewards = collective.pending_rewards()
    assert len(rewards) == 1
    assert rewards[0]["individual_id"] == child.episode.agent_id
    # Tabela oficial (REGRAS_DO_PROJETO.md §3.1): descobrir área = +1.
    assert rewards[0]["amount"] == 1
    assert all(item["individual_id"] != survivor.episode.agent_id for item in rewards)

    # A descoberta validada vira oferta — inclusive para o próprio
    # sobrevivente que a confirmou (ele ainda não a conhece no mapa).
    offers = collective.validated_spatial_offers(
        phase_id=phase.phase_id, phase_revision=phase.revision,
        authorization=issue_evaluator_authorization(),
    )
    assert any(item["cell"] == cell and item["sender_id"] == child.episode.agent_id
               for item in offers)


# ---- (d) morte simultânea + substitutos ------------------------------------

def test_simultaneous_deaths_replace_without_loss_or_duplication(tmp_path):
    env = _wired_temporal(tmp_path, population_size=2)
    population, runner = env["population"], env["runner"]
    # Libera o segundo nascimento inicial (tick 5) antes das mortes.
    _replace(runner, ticks=5)
    assert len(population.members) == 2
    assert all(not m.eliminated for m in population.members)
    initial_ids = {m.member_id for m in population.members}

    for member in population.members:
        _kill(member)
    runner._observe_finished()
    assert len(runner.scheduler.pending) == 2

    # Drena a fila até o fim (a segunda reposição cai no tick 10 pelo
    # agendamento atual — cadência é objeto do G5, não desta onda).
    _replace(runner, ticks=10)
    assert runner.scheduler.pending == []
    assert len(population.members) == 4
    assert {m.member_id for m in population.members} == initial_ids | {"1.1", "2.1"}
    assert len({m.member_id for m in population.members}) == 4
    assert len(runner._lineage_by_member) == 4

    for child in population.members[2:]:
        episode = child.episode
        assert episode.collective_memory is env["collective"]
        assert episode.world_knowledge_memory is env["world_knowledge"]
        assert episode.collective_receive_mode == "continuous"
        assert episode.life_policy is env["policy"]
        assert episode.collective_publish_enabled is True
        assert child.parent_ids[0] in initial_ids
