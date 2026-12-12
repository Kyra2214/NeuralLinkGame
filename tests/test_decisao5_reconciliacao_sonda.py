"""Sondas de RECONCILIAÇÃO — decisão 5 (C-B1/C-B2). Caracterização.

Propósito: demonstrar comportamentalmente as divergências entre os
dois dossiês da decisão 5 que a leitura de código sozinha não fecha
(ver ``docs/experiments/chat-vivos-fase1/RECONCILIACAO-DECISAO-5-2026-12-12.md``):

(a) ``spatial_map_id`` diverge entre episódio cru (``...:grid:10``,
    default de ``EpisodeRunner`` e do runner 12×12) e ``wire_chat``
    (``...:revision:N``, sem ``:grid:``): uma mensagem publicada sob um
    id é invisível para leitores do outro. Nenhum dos dois dossiês da
    decisão 5 regista isto (a sonda da decisão 8 já o anotava).
(b) Precedente de derivação: ``item.collected`` é emitido
    ``MISSION_SECRET`` (``objectives.py``, COLLECT) e mesmo assim o
    publicador automático já o projeta para o chat como
    ``interaction-result`` PUBLIC — ou seja, derivar artefato público
    de evento secreto já acontece hoje, sem allowlist (copia o payload
    integral em ``consequence``). A tensão R3 não é hipotética nem nova.
(c) Timing do terminal de morte: ``entity.died`` num tick gera
    ``phase.failed`` DENTRO do mesmo ``step()``
    (``finalize_pending_death`` é chamado antes do bloco de
    publicação), e o evento está visível em ``_evaluator_events()``
    quando o publicador corre — mas nada chega ao chat. Refuta a
    afirmação de que esse ``phase.failed`` só dispararia depois de
    ``step()`` (proposta decisão 5, §4.2); o buraco é a lista fixa,
    não o timing.
(d) Morte por piso de score não emite evento nenhum: o episódio
    termina ``failure``/``score_floor`` sem ``entity.died`` nem
    ``phase.failed`` nos eventos do tick e sem desfecho no chat —
    um projetor que só lê eventos do mundo não a vê (505/510 mortes
    do experimento parado foram assim).
(e) Sinal do tick ≠ desfecho do evento (bifurcação F1): armadilha +
    morte por armadilha no mesmo tick produzem UMA
    ``transition-evidence`` com ``outcome`` negativo (sinal do reward
    do tick) — atribuir esse sinal ao desfecho do teleporte seria
    falsa atribuição.

Nada aqui muda código de produção nem enfraquece testes existentes.
Quando o projetor chegar, (b)/(c)/(d) devem ser atualizados para
afirmar a projeção decidida; (a) deve ser atualizado quando o
``map_id`` for unificado.
"""

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import AccessClass, issue_evaluator_authorization
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _episode(memory, individual_id, *, semantic=None):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id=individual_id,
    )
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    if semantic is not None:
        episode.semantic_memory = semantic
    return episode


def _bank(memory, map_id, reader_id="individual-B"):
    return memory.read_messages(
        map_id=map_id, reader_id=reader_id, after_message_id=0, limit=100,
    )


# ---- (a) spatial_map_id: episódio cru vs wire_chat ---------------------------

def test_spatial_map_id_raw_diverges_from_wire_chat_and_hides_messages(tmp_path):
    """(a) O default cru tem ``:grid:10``; o ``wire_chat`` não.

    Comportamento: mensagem publicada sob o id cru não aparece numa
    leitura sob o id do ``wire_chat`` (e vice-versa) — são dois canais
    disjuntos no mesmo banco.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    raw = _episode(memory, "individual-A")
    phase = raw.phase
    wire_id = f"{phase.phase_id}:revision:{phase.revision}"

    assert raw.spatial_map_id == f"{wire_id}:grid:10"
    assert raw.spatial_map_id != wire_id

    raw.send_collective_chat(
        "interaction-result",
        {"target_id": "key-1", "interaction": "item.collected",
         "result": "success"},
    )
    assert len(_bank(memory, raw.spatial_map_id)) == 1
    assert _bank(memory, wire_id) == ()


# ---- (b) precedente: MISSION_SECRET já é projetado hoje ----------------------

def test_mission_secret_item_collected_is_already_projected_to_chat(tmp_path):
    """(b) ``item.collected`` MISSION_SECRET vira interaction-result.

    O publicador não consulta ``access_class``: deriva o artefato
    PUBLIC do evento secreto e copia o payload integral em
    ``consequence`` (sem allowlist). É o precedente vivo da
    re-derivação R3 — e também do seu risco (payload integral).
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "item.collected",
        {"agent_id": sender.agent_id, "item_id": "key-1", "key_id": "gold-key"},
        actor_id=sender.agent_id,
        access_class=AccessClass.MISSION_SECRET,
        authorization=issue_evaluator_authorization(),
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    published = _bank(memory, sender.spatial_map_id)
    results = [m for m in published if m["message_type"] == "interaction-result"]
    assert len(results) == 1
    assert results[0]["payload"]["interaction"] == "item.collected"
    assert results[0]["payload"]["result"] == "success"
    # Payload integral copiado — nenhum campo foi filtrado por allowlist.
    assert results[0]["payload"]["consequence"]["key_id"] == "gold-key"


# ---- (c) phase.failed da morte nasce dentro do step, antes do publicador -----

def test_death_phase_failed_is_visible_to_publisher_same_step_but_not_published(tmp_path):
    """(c) O terminal existe no tick do publicador; a lista fixa o descarta.

    ``finalize_pending_death`` corre dentro de ``step()`` antes do
    bloco de publicação: após o passo, ``phase.failed`` está nos
    eventos do avaliador e a fase está ``failed`` — e mesmo assim
    nenhum ``interaction-result`` chega ao chat.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "entity.died",
        {"entity_id": sender.agent_id, "cause": "trap"},
        actor_id=sender.agent_id,
        access_class=AccessClass.RESTRICTED,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    assert sender.objectives.phase_state == "failed"
    names = [event.name for event in sender._evaluator_events()]
    assert "entity.died" in names
    assert "phase.failed" in names, (
        f"phase.failed devia existir no mesmo tick: {names}"
    )
    published = _bank(memory, sender.spatial_map_id)
    assert [m for m in published if m["message_type"] == "interaction-result"] == []
    assert receiver.collective_interaction_acceptances == ()


# ---- (d) morte por piso de score: nenhum evento, nenhum desfecho -------------

def test_score_floor_death_emits_no_event_and_no_chat_outcome(tmp_path):
    """(d) Piso de score encerra a vida sem evento do mundo.

    Com o piso acima do score, o primeiro ``step()`` termina o
    episódio ``failure``/``score_floor`` sem ``entity.died`` nem
    ``phase.failed`` — um projetor de eventos não tem o que projetar.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    sender.life_policy = IndividualLifePolicy(max_steps=400, minimum_score=10**9)
    receiver = _episode(memory, "individual-B")

    sender.step((0.0, 0.0))
    receiver.observe()

    assert sender.status == "failure"
    assert sender.reason == "score_floor"
    names = [event.name for event in sender._evaluator_events()]
    assert "entity.died" not in names
    assert "phase.failed" not in names
    published = _bank(memory, sender.spatial_map_id)
    assert [m for m in published if m["message_type"] == "interaction-result"] == []
    assert receiver.collective_interaction_acceptances == ()


# ---- (e) F1: o sinal do tick não é o desfecho do evento ----------------------

def test_tick_reward_sign_misattributes_teleport_outcome(tmp_path):
    """(e) Teleporte seguro + morte por armadilha no mesmo tick.

    A única ``transition-evidence`` do tick carrega o nome do teleporte
    e ``outcome == "negative"`` (reward do tick, dominado pela morte
    ``-1``). Derivar o ``result`` do teleporte do sinal do tick (F1-a)
    publicaria um teleporte seguro como falha.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)

    sender.world.emit_event(
        "entity.teleported",
        {"entity_id": sender.agent_id, "source_entity_id": "pad-1",
         "destination_entity_id": "pad-2", "dangerous": False},
        actor_id=sender.agent_id,
        access_class=AccessClass.RESTRICTED,
    )
    sender.world.emit_event(
        "entity.died",
        {"entity_id": sender.agent_id, "cause": "trap", "trap_id": "trap-1"},
        actor_id=sender.agent_id,
        access_class=AccessClass.RESTRICTED,
    )
    sender.step((0.0, 0.0))

    evidence = [
        m for m in _bank(memory, sender.spatial_map_id)
        if m["message_type"] == "transition-evidence"
    ]
    assert len(evidence) == 1
    payload = evidence[0]["payload"]
    assert payload["consequences"] == ["entity.teleported"]
    assert payload["reward"] < 0
    assert payload["outcome"] == "negative"
