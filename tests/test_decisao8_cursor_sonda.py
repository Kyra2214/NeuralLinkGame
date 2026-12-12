"""Sondas do CURSOR do recém-nascido — decisão 8 / C-B11. Medição.

Estado atual pinado aqui (HEAD aff47511; proposta decisão 8, §1/§2/§7):
o cursor de nascimento diverge por caminho — 0 na fábrica crua
(latente, sem fiação), ``latest`` no ``wire_chat`` / ``_make_life``,
cursor do pai no ``breed_replacement`` (provisório). Estes testes
travam o comportamento atual por caminho e MEDEM quantas mensagens um
recém-nascido re-ingere em cada variante, num banco pequeno controlado
(10 ``interaction-result`` + 10 ``transition-evidence``) — não no banco
real do experimento.

O que cada teste mede:

- fábrica/coordenador crus (sem ``wire_chat``): cursor 0, mesmo com o
  episódio ligado ao banco;
- ``wire_chat``: cursor == ``latest_message_id`` no instante da fiação;
- ``breed_replacement``: cursor == cursor do pai (não 0, não latest);
- contagem de re-ingestão: cursor 0 lê 10+10 na 1.ª ingestão e 0 na
  2.ª (dedup); cursor latest lê 0+0; com +5 mensagens novas, as duas
  variantes leem exatamente as 5 novas — o backlog só difere no
  histórico.

Nada aqui muda código de produção nem testes existentes. Quando a
decisão 8 chegar, os testes de valor por caminho DEVEM ser atualizados
para o valor decidido (não apagados).
"""

import pytest

from neural_link_game.engine.episode import EpisodeRunner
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
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.service.live_run import wire_chat

N_IR = 10
N_TE = 10


def _bank_map_id():
    """O map_id que ``wire_chat`` fixa nos episódios.

    NOTA: o default do episódio (``...:revision:1:grid:10``) difere do
    que ``wire_chat`` escreve (``...:revision:1``) — sem ``wire_chat``,
    um episódio publica/lê noutro ``map_id`` e não cruza mensagens com
    os fiados. Os testes usam o id do ``wire_chat`` em todo o lado.
    """
    phase = create_single_goal_400_phase()
    return f"{phase.phase_id}:revision:{phase.revision}"


def _publish_bank(memory, *, n_ir=N_IR, n_te=N_TE, start=0):
    """Banco pequeno controlado: n_ir interaction-result + n_te evidências."""
    publisher = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="publisher",
    )
    publisher.spatial_map_id = _bank_map_id()
    publisher.world_knowledge_memory = memory
    publisher.collective_communication_enabled = True
    for i in range(start, start + n_ir):
        publisher.send_collective_chat(
            "interaction-result",
            {"target_id": f"t-{i}", "interaction": "item.collected",
             "result": "success"},
        )
    for i in range(start, start + n_te):
        publisher.publish_collective_message(
            "transition-evidence",
            {"context_signature": f"ctx-{i}", "reward": 1.0,
             "consequences": ["item.collected"], "outcome": "positive",
             "step": i,
             "evidence_scope": "observed_transition_without_action_or_coordinates"},
            deferred=False,
        )
    return publisher


def _newborn(memory, cursor, semantic_knowledge):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="newborn",
    )
    episode.spatial_map_id = _bank_map_id()
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    episode.semantic_knowledge_memory = semantic_knowledge
    episode._collective_message_cursor = cursor
    return episode


def _ingested_counts(episode):
    chat = len(episode.collective_chat_knowledge)
    evidence = sum(
        entry["count"] for entry in episode._collective_context_evidence.values()
    )
    return chat, evidence


def _wired_temporal(tmp_path, *, population_size=2, max_steps=1000):
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="decisao8-sonda",
    )
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=population_size, seed=7,
        spatial_chat_decision=True,
        world_knowledge_memory=world_knowledge,
    )
    policy = IndividualLifePolicy(max_steps=max_steps, minimum_score=-10_000)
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
        "population": population, "runner": runner,
        "collective": collective, "world_knowledge": world_knowledge,
    }


def _release(runner, ticks=1):
    return runner._release_current_tick(runner.scheduler.advance(ticks))


def _born_replacement(env, index=0):
    """Mata o membro inicial e devolve (pai, substituto) — como no teste de fiação."""
    population = env["population"]
    runner = env["runner"]
    before = {m.member_id for m in population.members}
    parent = population.members[index]
    lineage_root = runner._lineage_by_member[parent.member_id]
    parent.episode.score_tracker.metrics.deaths = 1
    assert parent.status == "dead"
    runner._observe_finished()
    children = []
    for _ in range(15):
        _release(runner)
        children = [m for m in population.members if m.member_id not in before]
        if children:
            break
    assert len(children) == 1, [m.member_id for m in population.members]
    assert children[0].member_id == f"{lineage_root}.1"
    return parent, children[0]


# ---- cursor inicial por caminho ----------------------------------------------


def test_factory_and_coordinator_newborn_cursor_is_zero(tmp_path):
    """Fábrica/coordenador crus: cursor 0 — o caminho latente sem fiação.

    Hoje nenhum teste travava o 0: é o único sítio onde a decisão 8
    muda comportamento observável sem tocar num teste existente.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _publish_bank(memory)
    latest = memory.latest_message_id(map_id=_bank_map_id())
    assert latest == N_IR + N_TE

    phase = create_single_goal_400_phase()
    population = PopulationFactory().create(
        phase, population_size=2, seed=7, world_knowledge_memory=memory,
    )
    coordinator = EvolutionCoordinator(
        collective_memory=CollectiveMemory(
            tmp_path / "collective.sqlite3", experiment_id="decisao8-sonda",
        ),
        world_knowledge_memory=memory,
        life_policy=IndividualLifePolicy(max_steps=1000, minimum_score=-10_000),
    )
    coordinator.begin_generation(population, seed=7)

    # Ligado ao banco, mas sem wire_chat: o cursor continua 0.
    assert [m.episode._collective_message_cursor for m in population.members] == [0, 0]
    assert all(
        m.episode.world_knowledge_memory is memory for m in population.members
    )


def test_wire_chat_newborn_cursor_is_latest(tmp_path):
    """``wire_chat``: cursor == latest no instante da fiação."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    publisher = _publish_bank(memory)
    latest = memory.latest_message_id(map_id=publisher.spatial_map_id)

    phase = create_single_goal_400_phase()
    population = PopulationFactory().create(
        phase, population_size=2, seed=7, world_knowledge_memory=memory,
    )
    map_id = wire_chat(population, memory)
    assert map_id == publisher.spatial_map_id
    assert [m.episode._collective_message_cursor for m in population.members] == [
        latest, latest,
    ]


def test_breed_replacement_newborn_cursor_is_parent_cursor(tmp_path):
    """``breed_replacement``: cursor == cursor do pai — nem 0, nem latest.

    Publicam-se mensagens novas DEPOIS da última ingestão do pai e
    ANTES do nascimento do substituto: o latest avança, o cursor do
    pai não — e o filho herda o do pai.
    """
    env = _wired_temporal(tmp_path)
    memory = env["world_knowledge"]
    # Banco pré-povoado ANTES da fiação: o cursor do pai nasce em 20
    # (não em 0 — o banco vazio da fiação original não distinguia os
    # três valores). Re-fiar é o mesmo ``wire_chat`` da produção.
    _publish_bank(memory)
    wire_chat(env["population"], memory)
    parent = env["population"].members[0]
    assert parent.episode._collective_message_cursor == N_IR + N_TE
    parent.episode.observe()  # o pai ingere o (vazio) histórico até aqui
    parent_cursor = parent.episode._collective_message_cursor

    # 3 mensagens novas depois da última ingestão do pai.
    _publish_bank(memory, n_ir=2, n_te=1, start=100)
    latest_at_birth = memory.latest_message_id(map_id=parent.episode.spatial_map_id)
    assert latest_at_birth == parent_cursor + 3

    _parent, child = _born_replacement(env)
    assert child.episode._collective_message_cursor == parent_cursor
    assert child.episode._collective_message_cursor != latest_at_birth
    assert child.episode._collective_message_cursor != 0


# ---- medição: quantas mensagens o recém-nascido re-ingere --------------------


def test_cursor_zero_reingests_whole_controlled_bank_once(tmp_path):
    """Cursor 0: 10 chat + 10 evidências na 1.ª ingestão; 0 na 2.ª."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    _publish_bank(memory)
    latest = memory.latest_message_id(map_id=_bank_map_id())

    newborn = _newborn(memory, 0, semantic_knowledge)
    newborn.observe()
    assert _ingested_counts(newborn) == (N_IR, N_TE)
    assert newborn._collective_message_cursor == latest
    assert len(newborn._collective_transition_evidence_message_ids) == N_TE
    assert len(newborn._collective_chat_message_ids) == N_IR

    # 2.ª ingestão, noutro tick: dedup por message_id — nada dobra.
    newborn.step((0.0, 0.0))
    newborn.observe()
    assert _ingested_counts(newborn) == (N_IR, N_TE)
    assert len(newborn._collective_transition_evidence_message_ids) == N_TE


def test_cursor_latest_reingests_nothing(tmp_path):
    """Cursor latest: 0 + 0 — o recém-nascido só vê o futuro."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    publisher = _publish_bank(memory)
    latest = memory.latest_message_id(map_id=publisher.spatial_map_id)

    newborn = _newborn(memory, latest, semantic_knowledge)
    newborn.observe()
    assert _ingested_counts(newborn) == (0, 0)
    assert newborn._collective_message_cursor == latest
    assert len(newborn._collective_transition_evidence_message_ids) == 0
    assert len(newborn._collective_chat_message_ids) == 0


def test_both_variants_read_only_new_messages_after_birth(tmp_path):
    """Depois do nascimento, as variantes só diferem no backlog.

    Com +5 mensagens novas (3 chat + 2 evidências), as duas leem
    exatamente as 5 — o fluxo futuro é idêntico (proposta §2.2).
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    publisher = _publish_bank(memory)
    latest = memory.latest_message_id(map_id=publisher.spatial_map_id)

    newborn_zero = _newborn(memory, 0, semantic_knowledge)
    newborn_latest = _newborn(memory, latest, semantic_knowledge)
    newborn_zero.observe()
    newborn_latest.observe()
    assert _ingested_counts(newborn_zero) == (N_IR, N_TE)
    assert _ingested_counts(newborn_latest) == (0, 0)

    _publish_bank(memory, n_ir=3, n_te=2, start=100)
    # Avançar o tick (o ``observe()`` só ingere 1x por tick): sem isto
    # a 2.ª leitura seria um no-op da guarda, não do dedup.
    newborn_zero.step((0.0, 0.0))
    newborn_latest.step((0.0, 0.0))
    newborn_zero.observe()
    newborn_latest.observe()
    assert _ingested_counts(newborn_zero) == (N_IR + 3, N_TE + 2)
    assert _ingested_counts(newborn_latest) == (3, 2)
    assert (
        newborn_zero._collective_message_cursor
        == newborn_latest._collective_message_cursor
        == latest + 5
    )
