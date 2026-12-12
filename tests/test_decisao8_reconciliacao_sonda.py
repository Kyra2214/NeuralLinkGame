"""Sondas de RECONCILIAÇÃO da decisão 8 / C-B11 (2026-12-12). Caracterização.

Propósito: demonstrar divergências entre os dois dossiês
(``DECISAO-8-C-B11-D5-2026-12-12.md`` = dossiê A;
``PROPOSTA-DECISAO-8-CB11-2026-12-11.md`` = dossiê B) que a leitura do
código sozinha não fecha. Nenhum teste aqui escolhe semântica nem muda
produção; todos pinam o comportamento atual no HEAD investigado.

O que cada sonda demonstra:

1. Cursor do pai ≠ continuidade de conteúdo: o substituto herda a
   POSIÇÃO de leitura e os conjuntos de dedup/aceite (por referência),
   mas NÃO herda ``_collective_chat_knowledge`` nem
   ``_collective_context_evidence`` do pai — o que o pai já ingeriu
   (≤ cursor) fica permanentemente fora do filho. Os dois dossiês
   descrevem a variante "pai" como "continua a conversa da linhagem /
   sem perder"; a posição continua, o conteúdo não.
2. ``transition-evidence`` sem ``context_signature`` (o formato de
   100% das 68.127 mensagens desse tipo no banco real do 12×12 parado,
   medido somente-leitura na reconciliação) é LIDA com cursor 0 mas
   DESCARTADA na ingestão: não entra no overlay, não entra no dedup,
   não grava no banco individual — só avança o cursor e conta como
   inválida. O custo de leitura do cursor 0 é real; o efeito de
   conteúdo afirmado pelos dossiês para esse banco, não.
3. Latest + baseline com assinatura vazia entrega agregado vazio:
   o depósito arquiva a evidência sob ``context_signature == ""`` e
   ``load_collective_baseline`` ignora assinatura vazia — a baseline
   do exemplo, sobre o banco real, não entrega a evidência histórica
   ao recém-nascido (só entregaria evidência com assinatura válida).
4. ``wire_chat`` aplicado a uma população já viva salta mensagens não
   lidas: a função fixa o cursor de TODOS os membros em ``latest``,
   sem distinguir recém-nascido de vivo — unificar a semântica nela
   sem guarda apagaria backlog de vivos, não só de nascidos.
"""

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
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.service.live_run import wire_chat


def _map_id():
    phase = create_single_goal_400_phase()
    return f"{phase.phase_id}:revision:{phase.revision}"


def _publisher(memory):
    publisher = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="publisher",
    )
    publisher.spatial_map_id = _map_id()
    publisher.world_knowledge_memory = memory
    publisher.collective_communication_enabled = True
    return publisher


def _publish_valid_bank(memory, *, n_ir=3, n_te=3, start=0):
    publisher = _publisher(memory)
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


def _newborn(memory, cursor):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="newborn",
    )
    episode.spatial_map_id = _map_id()
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    episode._collective_message_cursor = cursor
    return episode


# ---- 1. cursor do pai: posição sim, conteúdo não -----------------------------


def test_parent_cursor_inherits_position_not_ingested_content(tmp_path):
    """Substituto: cursor/dedup/aceite do pai; chat/evidência do pai, não."""
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="decisao8-reconciliacao",
    )
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    population = PopulationFactory().create(
        phase, population_size=2, seed=7, spatial_chat_decision=True,
        world_knowledge_memory=memory,
    )
    coordinator = EvolutionCoordinator(
        collective_memory=collective, world_knowledge_memory=memory,
        life_policy=IndividualLifePolicy(
            max_steps=1000, minimum_score=-10_000),
    )
    coordinator.begin_generation(population, seed=7)
    wire_chat(population, memory)
    runner = TemporalPopulationRunner(
        population, scheduler=BirthScheduler.initial(2),
        breeder=PopulationBreeder(),
        duration=ExperimentDuration(mode="global_steps", limit=1000),
        runner=PopulationRunner(population), seed=7,
    )

    # O pai ingere conteúdo real DEPOIS da fiação.
    _publish_valid_bank(memory, n_ir=3, n_te=3)
    parent = population.members[0]
    parent.episode.observe()
    assert len(parent.episode.collective_chat_knowledge) == 3
    assert sum(
        e["count"] for e in parent.episode._collective_context_evidence.values()
    ) == 3
    parent_cursor = parent.episode._collective_message_cursor
    assert parent_cursor == memory.latest_message_id(map_id=_map_id())

    before = {m.member_id for m in population.members}
    parent.episode.score_tracker.metrics.deaths = 1
    runner._observe_finished()
    children = []
    for _ in range(15):
        runner._release_current_tick(runner.scheduler.advance(1))
        children = [m for m in population.members
                    if m.member_id not in before]
        if children:
            break
    assert len(children) == 1
    child = children[0].episode

    # Posição e registos de dedup/aceite: herdados (por referência).
    assert child._collective_message_cursor == parent_cursor
    assert child._collective_transition_evidence_message_ids is (
        parent.episode._collective_transition_evidence_message_ids)
    assert child._collective_interaction_acceptance is (
        parent.episode._collective_interaction_acceptance)
    # Conteúdo já ingerido pelo pai: NÃO herdado — e inalcançável,
    # porque o cursor já passou dessas mensagens.
    assert child.collective_chat_knowledge == ()
    assert child._collective_context_evidence == {}
    child.observe()
    assert child.collective_chat_knowledge == ()
    assert child._collective_context_evidence == {}


# ---- 2. transition-evidence sem assinatura: lida e descartada ----------------


def test_cursor_zero_reads_but_drops_signatureless_transition_evidence(tmp_path):
    """Formato do banco real 12×12: cursor avança, efeito de conteúdo é zero."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    publisher = _publisher(memory)
    for i in range(5):
        publisher.publish_collective_message(
            "transition-evidence",
            {"context_signature": None, "reward": 1.0,
             "consequences": ["discovery.known"], "outcome": "positive",
             "step": i,
             "evidence_scope": "observed_transition_without_action_or_coordinates"},
            deferred=False,
        )
    latest = memory.latest_message_id(map_id=_map_id())
    assert latest == 5

    newborn = _newborn(memory, 0)
    newborn.observe()
    # Leu (cursor no fim) mas descartou tudo: sem overlay, sem dedup.
    assert newborn._collective_message_cursor == latest
    assert newborn._collective_context_evidence == {}
    assert newborn._collective_transition_evidence_message_ids == set()
    assert newborn.collective_communication_stats[
        "transition_evidence_invalid"] == 5


# ---- 3. baseline com assinatura vazia entrega vazio ---------------------------


def test_baseline_of_signatureless_evidence_loads_nothing(tmp_path):
    """Depósito arquiva sob ""; load_collective_baseline ignora ""."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    publisher = _publisher(memory)
    for i in range(4):
        publisher.publish_collective_message(
            "transition-evidence",
            {"context_signature": None, "reward": 2.0,
             "consequences": ["discovery.known"], "outcome": "positive",
             "step": i,
             "evidence_scope": "observed_transition_without_action_or_coordinates"},
            deferred=False,
        )
    deposit = CollectiveExperienceDeposit(
        tmp_path / "deposit.sqlite3", experiment_id="decisao8-reconciliacao",
    )
    deposit.archive(
        _map_id(),
        memory._read_all_messages_unfiltered(map_id=_map_id(), after_message_id=0),
    )
    baseline = deposit.baseline(_map_id(), exclude_senders=())
    assert baseline["as_of"] == 4
    # O agregado existe, mas sob assinatura vazia…
    assert baseline["contexts"] and all(
        row["context_signature"] == "" for row in baseline["contexts"])
    # …e o carregamento no overlay descarta-o por inteiro.
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    assert semantic.load_collective_baseline(baseline["contexts"]) == 0


# ---- 4. wire_chat em população viva salta não-lidas ---------------------------


def test_wire_chat_on_living_population_skips_unread_messages(tmp_path):
    """wire_chat fixa TODOS em latest — vivo com backlog perde o backlog."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    population = PopulationFactory().create(
        phase, population_size=2, seed=7, spatial_chat_decision=True,
        world_knowledge_memory=memory,
    )
    wire_chat(population, memory)
    member = population.members[0]
    assert member.episode._collective_message_cursor == 0

    _publish_valid_bank(memory, n_ir=2, n_te=0)
    # O vivo ainda não ingeriu (cursor 0, 2 mensagens por ler).
    assert member.episode._collective_message_cursor == 0
    wire_chat(population, memory)  # re-fiação, como na sonda existente
    assert member.episode._collective_message_cursor == 2
    member.episode.observe()
    assert member.episode.collective_chat_knowledge == ()
