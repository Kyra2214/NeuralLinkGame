"""Fase 1 — chat dos vivos: ponta a ponta com o fluxo real.

Estes testes provam o canal, não apenas que métodos foram chamados:

- uma descoberta espacial validada por duas fontes produz uma oferta
  (``CollectiveMemory.validated_spatial_offers``);
- a oferta chega a outro indivíduo VIVO (nunca nascido depois) pelo
  puxão em ``_ingest_collective_messages``;
- o cérebro VÊ a oferta nas entradas de decisão por chat e, ao aceitar,
  incorpora a célula ao mapa com origem ``"chat"`` e registro
  ``accepted_from_chat`` com a proveniência do primeiro descobridor;
- B nunca vira oferta de chat (é semeado por ``validated_final_point``);
- nada é oferecido antes da validação por duas fontes;
- a fiação da ``WorldKnowledgeMemory`` no runner (factory + coordenador)
  existe e o chat semântico flui durante a vida.

Fora de escopo aqui (Fase 2): tipagem dos marcos compartilhados
(chave/inimigo/armadilha/teleporte) — as ofertas carregam a célula e a
proveniência; o tipo do marco ainda não chega ao sensor.
"""

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.spatial_grid import (
    MINI_GRID_SUBDIVISIONS,
    semantic_cell_center_world,
)
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.population_memory import IndividualMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


PHASE_ID = "single-individual-a-to-b-400"


def _metadata(cell=None):
    consequence = {"event": "spatial-cell-entered", "tick": 1}
    if cell is not None:
        consequence["cell"] = {"x": cell[0], "y": cell[1]}
    return {
        "state": [0.0, 0.0],
        "action": [1.0, 0.0],
        "consequence": consequence,
    }


def _episode(phase, collective, world_knowledge, individual_id, *,
             chat=False, individual_memory=None):
    episode = EpisodeRunner(phase, SimulationConfig(), individual_id=individual_id)
    episode.discovery_classifier = collective.classify_and_record
    episode.discovery_validation_checker = collective.is_validated
    episode.collective_memory = collective
    episode.world_knowledge_memory = world_knowledge
    episode.collective_communication_enabled = True
    episode.spatial_chat_decision_enabled = chat
    if individual_memory is not None:
        episode.individual_memory = individual_memory
    return episode


def _offers(collective, phase):
    return collective.validated_spatial_offers(
        phase_id=phase.phase_id,
        phase_revision=phase.revision,
        authorization=issue_evaluator_authorization(),
    )


def _drive_east(episode, steps):
    """Anda para o leste pelo caminho real (step -> relato de descoberta)."""
    for _ in range(steps):
        if episode.status != "running":
            break
        episode.step((1.0, 0.0))


def _wait_for_offers(a, b, collective, phase, max_steps=400):
    """Guia A e B juntos até alguma célula validar (ou esgotar os passos)."""
    for _ in range(0, max_steps, 10):
        _drive_east(a, 10)
        _drive_east(b, 10)
        offers = _offers(collective, phase)
        if offers:
            return offers
    return _offers(collective, phase)


# ---- Endurecimento H-G1: afirmar a posição REAL, não só knows(cell) ---------
# O mapa individual é de MINICÉLULAS (10× por célula semântica). Antes
# desta onda, ``knows(célula_semântica)`` e ``origin == "chat"`` eram
# afirmados sobre a coordenada semântica tratada como minicélula — o
# teste passava com o conhecimento ~10× deslocado, perto do spawn.
# Agora a prova é a posição real: as 100 minicélulas da célula
# semântica, todas com origem "chat", e a direção para o centro
# semântico (6.5, 5.5), não (0.65, 0.55).

def _semantic_minicells(cell):
    """As 100 minicélulas da célula semântica."""
    return [
        (mx, my)
        for mx in range(cell[0] * MINI_GRID_SUBDIVISIONS, (cell[0] + 1) * MINI_GRID_SUBDIVISIONS)
        for my in range(cell[1] * MINI_GRID_SUBDIVISIONS, (cell[1] + 1) * MINI_GRID_SUBDIVISIONS)
    ]


def _assert_semantic_cell_known(episode, cell, *, origin="chat"):
    """A célula semântica está no mapa NA POSIÇÃO REAL: as 100 minicélulas, com a origem dada."""
    minicells = _semantic_minicells(cell)
    assert len(minicells) == 100
    assert all(episode.individual_map.knows(mc) for mc in minicells)
    assert all(episode.individual_map.origin(mc) == origin for mc in minicells)


def _assert_semantic_cell_unknown(episode, cell):
    assert not any(episode.individual_map.knows(mc) for mc in _semantic_minicells(cell))


def _semantic_cell_accepted(episode, cell):
    """A célula semântica foi aceita via chat: 100 minicélulas, origem "chat"."""
    minicells = _semantic_minicells(cell)
    return all(
        episode.individual_map.knows(mc)
        and episode.individual_map.origin(mc) == "chat"
        for mc in minicells
    )


def _assert_offer_direction(episode, cell):
    """As features de decisão apontam para o centro SEMÂNTICO da oferta."""
    present, dx, dy = episode._spatial_chat_decision_features()
    assert present == 1.0
    position = episode.agent.transform.position
    width = float(episode.phase.world_width)
    height = float(episode.phase.world_height)
    target_x, target_y = semantic_cell_center_world(cell)
    assert dx == pytest.approx((target_x - position.x) / width)
    assert dy == pytest.approx((target_y - position.y) / height)


# ---- Leitor: validação + proveniência --------------------------------------

def test_validated_spatial_offer_carries_cell_and_first_discoverer(tmp_path):
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    phase = create_single_goal_400_phase()
    cell = (3, 4)

    assert collective.classify_and_record(
        "spatial-cell:3:4", phase_id=phase.phase_id, phase_revision=phase.revision,
        individual_id="individual-A", generation=0, episode_id="ep-a", tick=1,
        context_id="ctx", metadata=_metadata(cell), spatial_cell=cell,
    ) is True
    # Uma só fonte: candidata, nunca oferta.
    assert _offers(collective, phase) == ()

    # Segunda fonte: o retorno é is_new=False (registro já existia),
    # mas a validação acontece — é isso que o teste verifica abaixo.
    assert collective.classify_and_record(
        "spatial-cell:3:4", phase_id=phase.phase_id, phase_revision=phase.revision,
        individual_id="individual-B", generation=0, episode_id="ep-b", tick=2,
        context_id="ctx", metadata=_metadata(cell), spatial_cell=cell,
    ) is False
    assert collective.is_validated(
        "spatial-cell:3:4", phase_id=phase.phase_id,
        phase_revision=phase.revision, context_id="ctx",
    )

    offers = _offers(collective, phase)
    assert len(offers) == 1
    offer = offers[0]
    assert offer["cell"] == cell
    assert offer["discovery_id"] == "spatial-cell:3:4"
    # Proveniência: o PRIMEIRO descobridor (quem leva os pontos).
    assert offer["sender_id"] == "individual-A"
    assert offer["episode_id"] == "ep-a"
    assert offer["tick"] == 1


def test_validated_spatial_offers_require_evaluator_authorization(tmp_path):
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    phase = create_single_goal_400_phase()
    with pytest.raises(ValueError, match="capability do avaliador"):
        collective.validated_spatial_offers(
            phase_id=phase.phase_id, phase_revision=phase.revision,
            authorization=None,
        )


def test_b_is_never_offered_as_chat(tmp_path):
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    phase = create_single_goal_400_phase()
    b_cell = (30, 20)
    for individual_id, episode_id in (("individual-A", "ep-a"), ("individual-B", "ep-b")):
        collective.classify_and_record(
            f"final-point-found:{phase.phase_id}:{phase.revision}",
            phase_id=phase.phase_id, phase_revision=phase.revision,
            individual_id=individual_id, generation=0, episode_id=episode_id, tick=1,
            context_id="ctx", metadata=_metadata(), spatial_cell=b_cell,
        )
    # B validou — e continua fora do canal de ofertas.
    assert _offers(collective, phase) == ()
    # O caminho legítimo de B continua sendo a semeadura.
    assert collective.validated_final_point(
        phase_id=phase.phase_id, phase_revision=phase.revision,
        authorization=issue_evaluator_authorization(),
    ) == b_cell


# ---- Ponta a ponta: descoberta real -> oferta -> aceite -> uso --------------

def test_live_individual_receives_validated_offer_and_uses_it(tmp_path):
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    a = _episode(phase, collective, world_knowledge, "individual-A")
    b = _episode(phase, collective, world_knowledge, "individual-B")

    offers = _wait_for_offers(a, b, collective, phase)
    assert offers, "duas fontes andando juntas deveriam validar alguma célula"
    assert offers[0]["sender_id"] == "individual-A"

    memory_c = IndividualMemory(tmp_path / "c.db", slot_id="slot-c")
    c = _episode(
        phase, collective, world_knowledge, "individual-C",
        chat=True, individual_memory=memory_c,
    )
    _assert_semantic_cell_unknown(c, offers[0]["cell"])

    c.observe()  # ingestão: o puxão de ofertas roda aqui, em vida.
    pending = c.pending_collective_map_messages()
    assert len(pending) >= 1
    # A oferta em vista é a de menor message_id (ordem do consumidor);
    # ela precisa ser uma das descobertas validadas, com o primeiro
    # descobridor como remetente.
    offer = pending[0]
    cell = (offer["payload"]["area"]["x"], offer["payload"]["area"]["y"])
    assert offer["message_type"] == "map-offer"
    assert offer["sender_id"] == "individual-A"
    assert offer["payload"]["discovery_id"] == f"spatial-cell:{cell[0]}:{cell[1]}"
    assert any(item["cell"] == cell for item in offers)

    # O cérebro VÊ a oferta: a primeira entrada de decisão por chat acende,
    # e a direção aponta para o centro SEMÂNTICO da célula (H-G1).
    _assert_offer_direction(c, cell)

    # Aceite pelo caminho real da decisão (saída neural > 0 aceita).
    c._resolve_spatial_chat_choice(1.0)
    # A oferta aceita sai da pendência (outras ofertas validadas podem
    # continuar pendentes — é o comportamento esperado).
    assert offer["message_id"] not in {
        item["message_id"] for item in c.pending_collective_map_messages()
    }
    # Posição REAL (H-G1): as 100 minicélulas da célula semântica, origem
    # "chat" — e NÃO a minicélula (x, y), que era o registro deslocado.
    _assert_semantic_cell_known(c, cell, origin="chat")
    assert not c.individual_map.knows(cell)

    # Proveniência preservada no registro de aceite, com a chave no
    # namespace semântico (H-G1: não colide com visitas em minicélulas).
    evidence = memory_c.query_local_evidence(kind="spatial-cell")
    accepted = [item for item in evidence if item["outcome"] == "accepted_from_chat"]
    assert len(accepted) == 1
    assert accepted[0]["evidence"]["sender_id"] == "individual-A"
    assert accepted[0]["evidence"]["message_id"] == offer["message_id"]
    knowledge = memory_c.query_local_knowledge(kind="spatial-cell")
    accepted_knowledge = [
        item for item in knowledge
        if item["payload"].get("cell") == {"x": cell[0], "y": cell[1]}
    ]
    assert len(accepted_knowledge) == 1
    assert accepted_knowledge[0]["payload"]["shared_by"] == "individual-A"
    assert accepted_knowledge[0]["knowledge_key"].endswith(
        f":semantic:{cell[0]}:{cell[1]}"
    )
    assert accepted_knowledge[0]["payload"].get("frame") == "semantic"

    # A oferta aceita não volta: o puxão seguinte a ignora (resolvida).
    # Outras ofertas validadas podem continuar pendentes — o que não
    # pode voltar é a já aceita.
    c._map_offer_check_tick = -25
    c._pull_validated_map_offers()
    assert offer["message_id"] not in {
        item["message_id"] for item in c.pending_collective_map_messages()
    }


def test_no_offer_before_validation(tmp_path):
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    a = _episode(phase, collective, world_knowledge, "individual-A")
    _drive_east(a, 150)
    assert _offers(collective, phase) == ()

    c = _episode(phase, collective, world_knowledge, "individual-C", chat=True)
    c.observe()
    assert c.pending_collective_map_messages() == ()
    assert c._spatial_chat_decision_features() == (0.0, 0.0, 0.0)


def test_newborn_still_seeds_b_from_validated_record(tmp_path):
    """Herança de B continua funcionando (semeadura, não chat)."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    b_cell = (30, 20)
    for individual_id, episode_id in (("individual-A", "ep-a"), ("individual-B", "ep-b")):
        episode = _episode(phase, collective, world_knowledge, individual_id)
        episode.report_discovery(
            f"final-point-found:{phase.phase_id}:{phase.revision}",
            context_id="ctx", metadata=_metadata(), spatial_cell=b_cell,
        )

    newborn = _episode(phase, collective, world_knowledge, "individual-newborn")
    # B semeado ao nascer, origem "memory" — sem nenhuma oferta de chat.
    assert newborn.pending_collective_map_messages() == ()
    assert newborn.individual_map.origin((300, 200)) == "memory"
    assert newborn.individual_map.knows((300, 200))


# ---- Fiação do runner: WorldKnowledgeMemory ligada --------------------------

def test_factory_wires_world_knowledge_memory(tmp_path):
    phase = create_single_goal_400_phase()
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")

    population = PopulationFactory().create(
        phase, population_size=2, seed=7,
        world_knowledge_memory=world_knowledge,
    )
    assert population.metadata["neural_interface"]["world_knowledge_chat"] is True
    for member in population.members:
        assert member.episode.world_knowledge_memory is world_knowledge
        assert member.episode.collective_communication_enabled is True
        assert member.episode.collective_receive_mode == "continuous"


def test_factory_without_world_knowledge_keeps_chat_off(tmp_path):
    phase = create_single_goal_400_phase()
    population = PopulationFactory().create(phase, population_size=2, seed=7)
    assert population.metadata["neural_interface"]["world_knowledge_chat"] is False
    for member in population.members:
        assert member.episode.world_knowledge_memory is None
        assert member.episode.collective_communication_enabled is False


def test_coordinator_wires_world_knowledge_each_generation(tmp_path):
    phase = create_single_goal_400_phase()
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(phase, population_size=2, seed=7)
    assert population.members[0].episode.world_knowledge_memory is None

    coordinator = EvolutionCoordinator(world_knowledge_memory=world_knowledge)
    coordinator.begin_generation(population, seed=7)
    for member in population.members:
        assert member.episode.world_knowledge_memory is world_knowledge
        assert member.episode.collective_communication_enabled is True


def test_semantic_chat_flows_during_life_when_wired(tmp_path):
    phase = create_single_goal_400_phase()
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=2, seed=7,
        world_knowledge_memory=world_knowledge,
    )
    a, b = population.members[0].episode, population.members[1].episode
    a.send_collective_chat(
        "experience-note",
        {"subject": "test", "result": "discovered", "lesson": "shared-live"},
    )
    b.observe()
    received = b.collective_chat_knowledge
    assert len(received) == 1
    assert received[0]["sender_id"] == a.agent_id
    assert received[0]["payload"]["lesson"] == "shared-live"


# ---- Regressão permanente (gaps 2 e 3 da auditoria, §7) --------------------
# A auditoria provou estes dois comportamentos com sonda própria, mas
# nenhum teste os cobria: o aceite sem individual_memory e o aceite via
# decide() cerebral real. Ambos passam a fazer parte da proteção
# permanente da Fase 1 — o smoke é evidência, não regressão.

def _viewed_cell(episode):
    """Célula da oferta em vista (primeira pendente, ordem do consumidor)."""
    offer = episode.pending_collective_map_messages()[0]
    return (offer["payload"]["area"]["x"], offer["payload"]["area"]["y"]), offer


def test_live_acceptance_without_individual_memory(tmp_path):
    """Gap 2 da auditoria: receber, interpretar e utilizar o chat NÃO
    dependem de individual_memory — só o registro do aceite depende.

    O episódio C tem individual_memory = None, como no runner 12×12.
    A oferta validada chega, o cérebro a vê, o aceite marca o mapa com
    origem "chat" — e nenhum registro accepted_from_chat existe, por
    desenho (não há onde registrá-lo): a célula aceita vive só no mapa
    em memória daquela vida.
    """
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    a = _episode(phase, collective, world_knowledge, "individual-A")
    b = _episode(phase, collective, world_knowledge, "individual-B")

    offers = _wait_for_offers(a, b, collective, phase)
    assert offers, "duas fontes andando juntas deveriam validar alguma célula"

    c = _episode(phase, collective, world_knowledge, "individual-C", chat=True)
    assert c.individual_memory is None

    c.observe()  # ingestão: o puxão de ofertas roda aqui, em vida.
    assert len(c.pending_collective_map_messages()) >= 1
    cell, offer = _viewed_cell(c)
    _assert_semantic_cell_unknown(c, cell)
    assert offer["sender_id"] == "individual-A"

    # O cérebro VÊ a oferta: a primeira entrada de decisão por chat acende,
    # e a direção aponta para o centro SEMÂNTICO da célula (H-G1).
    _assert_offer_direction(c, cell)

    # Aceite pelo caminho real da decisão (saída neural > 0 aceita).
    c._resolve_spatial_chat_choice(1.0)
    # Posição REAL (H-G1): as 100 minicélulas da célula semântica, origem
    # "chat" — e NÃO a minicélula (x, y), que era o registro deslocado.
    _assert_semantic_cell_known(c, cell, origin="chat")
    assert not c.individual_map.knows(cell)
    # O aceite existe no mapa em memória — e em nenhum outro lugar:
    # sem individual_memory não há registro accepted_from_chat nem
    # célula consultável via spatial_map_knowledge (auditoria §4.3).
    assert c.query_world_cell_knowledge(cell_x=cell[0], cell_y=cell[1]) is None
    assert c.spatial_map_knowledge == ()
    # Mas a recepção em vida está registrada no episódio.
    assert any(
        item["message_id"] == offer["message_id"]
        for item in c.collective_chat_knowledge
    )


def test_live_acceptance_through_real_brain_decide(tmp_path):
    """Gap 3 da auditoria: o aceite passa pelo decide() com cérebro REAL.

    O teste ponta a ponta anterior chamava _resolve_spatial_chat_choice
    diretamente; aqui só o decide() resolve a oferta, com o cérebro
    aleatório da factory (nenhum cérebro scriptado, nenhuma ação fixa,
    nenhuma saída forçada). Varrem-se seeds da factory até o primeiro
    cérebro que aceita — a decisão continua sendo do cérebro, não do
    teste; a varredura só escolhe qual cérebro real observar.
    """
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    a = _episode(phase, collective, world_knowledge, "individual-A")
    b = _episode(phase, collective, world_knowledge, "individual-B")

    offers = _wait_for_offers(a, b, collective, phase)
    assert offers, "duas fontes andando juntas deveriam validar alguma célula"

    accepted_seed = None
    accepted_cell = None
    accepted_offer = None
    accepted_memory = None
    for seed in range(16):
        population = PopulationFactory().create(
            phase, population_size=1, seed=seed,
            individual_learning=True, spatial_chat_decision=True,
            world_knowledge_memory=world_knowledge,
        )
        member = population.members[0]
        c = member.episode
        c.discovery_classifier = collective.classify_and_record
        c.discovery_validation_checker = collective.is_validated
        c.collective_memory = collective
        memory_c = IndividualMemory(tmp_path / f"decide-{seed}.db", slot_id=f"slot-decide-{seed}")
        c.individual_memory = memory_c
        assert c.agent.brain is not None

        observation = c.observe()
        assert len(c.pending_collective_map_messages()) >= 1
        cell, offer = _viewed_cell(c)
        _assert_semantic_cell_unknown(c, cell)
        _assert_offer_direction(c, cell)

        c.decide(observation)  # só o cérebro decide: aceitar ou ignorar.
        if _semantic_cell_accepted(c, cell):
            accepted_seed = seed
            accepted_cell = cell
            accepted_offer = offer
            accepted_memory = memory_c
            break
    assert accepted_seed is not None, (
        "nenhum cérebro real da factory (seeds 0-15) aceitou a oferta via decide()"
    )

    # Proveniência preservada no registro de aceite.
    evidence = accepted_memory.query_local_evidence(kind="spatial-cell")
    accepted = [item for item in evidence if item["outcome"] == "accepted_from_chat"]
    assert len(accepted) == 1
    assert accepted[0]["evidence"]["sender_id"] == "individual-A"
    assert accepted[0]["evidence"]["message_id"] == accepted_offer["message_id"]
    knowledge = accepted_memory.query_local_knowledge(kind="spatial-cell")
    accepted_knowledge = [
        item for item in knowledge
        if item["payload"].get("cell") == {"x": accepted_cell[0], "y": accepted_cell[1]}
    ]
    assert len(accepted_knowledge) == 1
    assert accepted_knowledge[0]["payload"]["shared_by"] == "individual-A"


def test_newborn_pulls_validated_collective_knowledge_in_life(tmp_path):
    """Decisão de desenho de Alexandre (2026-12-10): o conhecimento
    validado permanece na memória coletiva; o recém-nascido NÃO precisa
    herdar cada célula aceita via chat pelo reprodutor — basta que ele
    consiga consultar e utilizar o conhecimento coletivo em vida.

    Prova: um recém-nascido (novo episódio, sem visitas próprias, sem
    nenhuma herança do reprodutor) puxa a oferta validada no observe(),
    aceita e utiliza (mapa com origem "chat", consultável via
    query_world_cell_knowledge). E o aceite individual NÃO transforma a
    informação em verdade coletiva: as ofertas validadas continuam
    exatamente as mesmas antes e depois do aceite — sem duplicação, sem
    promoção de nada não validado.
    """
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id="test-chat-vivos-fase1")
    world_knowledge = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    a = _episode(phase, collective, world_knowledge, "individual-A")
    b = _episode(phase, collective, world_knowledge, "individual-B")

    offers = _wait_for_offers(a, b, collective, phase)
    assert offers, "duas fontes andando juntas deveriam validar alguma célula"
    offers_before = [item["discovery_id"] for item in _offers(collective, phase)]

    memory_newborn = IndividualMemory(tmp_path / "newborn.db", slot_id="slot-newborn")
    newborn = _episode(
        phase, collective, world_knowledge, "individual-newborn",
        chat=True, individual_memory=memory_newborn,
    )
    for item in offers:
        _assert_semantic_cell_unknown(newborn, item["cell"])

    newborn.observe()  # o puxão de ofertas roda aqui, em vida.
    assert len(newborn.pending_collective_map_messages()) >= 1
    cell, offer = _viewed_cell(newborn)
    _assert_offer_direction(newborn, cell)

    newborn._resolve_spatial_chat_choice(1.0)
    # Posição REAL (H-G1): as 100 minicélulas da célula semântica, origem "chat".
    _assert_semantic_cell_known(newborn, cell, origin="chat")
    assert not newborn.individual_map.knows(cell)
    # Consultável: a célula aceita aparece no conhecimento do mundo
    # desta vida, com a proveniência do primeiro descobridor.
    consulted = newborn.query_world_cell_knowledge(cell_x=cell[0], cell_y=cell[1])
    assert consulted is not None
    assert consulted["status"] == "known_to_individual"
    assert consulted["payload"]["shared_by"] == "individual-A"

    # O aceite individual não toca a verdade coletiva: as mesmas
    # ofertas validadas, sem duplicação e sem nenhuma promoção nova.
    offers_after = [item["discovery_id"] for item in _offers(collective, phase)]
    assert offers_after == offers_before
    assert collective.is_validated(
        offer["payload"]["discovery_id"], phase_id=phase.phase_id,
        phase_revision=phase.revision, context_id="ctx",
    )
