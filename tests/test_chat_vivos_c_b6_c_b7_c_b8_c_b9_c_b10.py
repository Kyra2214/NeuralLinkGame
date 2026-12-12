"""Onda 2 (continuação): C-B6, C-B7, C-B8, C-B9, C-B10 — comunicação, moderados/leves.

Cada teste foi escrito ANTES da correção e deve falhar no HEAD
59f675a9 (exceto onde indicado). C-B1/C-B2 (projetor genérico,
decisão 5) e C-B11 (decisão 8) NÃO estão aqui — segurados.
"""

import pytest

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.population_memory import IndividualMemory
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


class _FakeChat:
    """Só publica; ler passa pelo WorldKnowledgeMemory real quando preciso."""

    def __init__(self):
        self.sent = []

    def publish_message(self, **kwargs):
        self.sent.append(kwargs)
        return len(self.sent)

    def queue_message(self, **kwargs):
        self.sent.append(kwargs)
        return 0


def _episode(memory, individual_id, *, individual_memory=None):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id=individual_id,
    )
    episode.world_knowledge_memory = memory
    episode.collective_publish_enabled = True
    if individual_memory is not None:
        episode.individual_memory = individual_memory
    return episode


def _candidate(message_type, *, target="door", interaction="item.collected", tick=None):
    return {
        "message_type": message_type,
        "payload": {"target_id": target, "interaction": interaction, "result": "success"},
        "local_record": {
            "knowledge_key": f"interaction-result:{target}:{interaction}",
            "kind": "interaction-result",
            "payload": {"target_id": target},
            "outcome": "success",
            "evidence": {"sender_id": "probe"},
        },
        "deferred": False,
    }


# ---- (a) C-B6: descarte por tipo + prioridade da transition-evidence --------


def test_queue_overflow_drops_oldest_non_transition_evidence_first():
    """C-B6: com a fila cheia, o descarte não pode levar a transition-evidence.

    A transition-evidence (enfileirada PRIMEIRO, como em step()) carrega
    teleporte/armadilha; em ticks densos ela é a mais provável de cair
    pelo dreno FIFO de 1/decide() + teto 32. O descarte é contabilizado
    por tipo — não só o total ``overflow_dropped``.
    """
    runner = _episode(_FakeChat(), "probe")
    runner._queue_collective_publication(
        "transition-evidence",
        {"context_signature": "ctx-teleport", "reward": 1.0, "consequences": ["entity.teleported"]},
        deferred=True,
    )
    for index in range(31):
        runner._queue_collective_publication(
            "interaction-result",
            {"target_id": f"door-{index}", "interaction": "item.collected", "result": "success"},
            deferred=False,
        )
    assert len(runner._pending_collective_publications) == 32

    runner._queue_collective_publication(
        "interaction-result",
        {"target_id": "door-31", "interaction": "item.collected", "result": "success"},
        deferred=False,
    )

    assert len(runner._pending_collective_publications) == 32
    assert runner.collective_publication_stats["overflow_dropped"] == 1
    by_type = runner.collective_publication_report()["discarded_by_type"]["overflow"]
    assert by_type == {"interaction-result": 1}
    queued_types = [item["message_type"] for item in runner._pending_collective_publications]
    assert "transition-evidence" in queued_types  # a mais valiosa sobreviveu
    assert queued_types.count("interaction-result") == 31
    assert all(
        item["payload"].get("target_id") != "door-0"
        for item in runner._pending_collective_publications
        if item["message_type"] == "interaction-result"
    ), "o descarte deveria levar o interaction-result MAIS ANTIGO (door-0)"


def test_resolve_dispatches_transition_evidence_before_interaction_result():
    """C-B6: o voto neural aplica-se primeiro ao item mais valioso da fila."""
    chat = _FakeChat()
    runner = _episode(chat, "probe")
    runner._queue_collective_publication(
        "interaction-result",
        {"target_id": "door-0", "interaction": "item.collected", "result": "success"},
        deferred=False,
    )
    runner._queue_collective_publication(
        "transition-evidence",
        {"context_signature": "ctx-trap", "reward": -1.0, "consequences": ["trap.triggered"]},
        deferred=True,
    )
    runner._resolve_collective_publication_choice(1.0)
    assert len(chat.sent) == 1
    assert chat.sent[0]["message_type"] == "transition-evidence"
    assert len(runner._pending_collective_publications) == 1


def test_expiry_is_counted_by_type():
    """C-B6: a expiração (256 ticks) também é contabilizada por família."""
    runner = _episode(_FakeChat(), "probe")
    runner.collective_publication_max_age_ticks = 10
    runner._queue_collective_publication(
        "transition-evidence",
        {"context_signature": "ctx-a", "reward": 1.0, "consequences": []},
        deferred=True,
    )
    runner._queue_collective_publication(
        "interaction-result",
        {"target_id": "door", "interaction": "item.collected", "result": "success"},
        deferred=False,
    )
    for item in runner._pending_collective_publications:
        item["queued_tick"] -= 11
    assert runner._expire_collective_publications() == 2
    assert runner.collective_publication_stats["expired"] == 2
    by_type = runner.collective_publication_report()["discarded_by_type"]["expired"]
    assert by_type == {"transition-evidence": 1, "interaction-result": 1}


# ---- (b) C-B6: descarte no reset() contabilizado -----------------------------


def test_reset_counts_discarded_pending_publications_by_type():
    """C-B6: pendências descartadas no reset() não somem sem contabilização."""
    runner = _episode(_FakeChat(), "probe")
    runner._queue_collective_publication(
        "transition-evidence",
        {"context_signature": "ctx-a", "reward": 1.0, "consequences": []},
        deferred=True,
    )
    runner._queue_collective_publication(
        "interaction-result",
        {"target_id": "door", "interaction": "item.collected", "result": "success"},
        deferred=False,
    )
    runner.reset()
    assert runner._pending_collective_publications == []
    report = runner.collective_publication_report()
    assert report["reset_discarded"] == 2
    assert report["discarded_by_type"]["reset"] == {
        "transition-evidence": 1, "interaction-result": 1,
    }


# ---- (c) C-B7: publicadores respeitam collective_publish_enabled -------------


def test_inactivity_warning_respects_publish_gate_off():
    """C-B7: com o portão desligado, parado 10+ ticks NÃO publica o aviso."""
    chat = _FakeChat()
    runner = EpisodeRunner(create_single_goal_400_phase(), individual_id="still")
    runner.world_knowledge_memory = chat
    runner.collective_publish_enabled = False
    for _ in range(12):
        assert runner.step((0.0, 0.0)) is True
    assert chat.sent == []
    assert runner.collective_communication_stats["messages_sent"] == 0


def test_inactivity_warning_publishes_when_gate_on():
    """C-B7 (controlo positivo): com o portão ligado, o aviso sai 1×."""
    chat = _FakeChat()
    runner = EpisodeRunner(create_single_goal_400_phase(), individual_id="still")
    runner.world_knowledge_memory = chat
    runner.collective_publish_enabled = True
    for _ in range(12):
        assert runner.step((0.0, 0.0)) is True
    warnings = [item for item in chat.sent if item["message_type"] == "inactivity-warning"]
    assert len(warnings) == 1
    assert warnings[0]["payload"]["penalty"] == -50


def test_cell_discovery_experience_note_respects_publish_gate():
    """C-B7: o experience-note de report_discovery não fura o portão."""
    chat = _FakeChat()
    metadata = {
        "state": {"cell": (3, 4)},
        "action": "move",
        "consequence": {"cell": {"x": 3, "y": 4}},
    }
    runner = EpisodeRunner(create_single_goal_400_phase(), individual_id="scout")
    runner.world_knowledge_memory = chat
    runner.collective_publish_enabled = False
    runner.report_discovery(
        "spatial-cell:3:4", is_new=True, context_id="ctx",
        metadata=dict(metadata),
    )
    assert chat.sent == []

    runner.collective_publish_enabled = True
    runner.report_discovery(
        "spatial-cell:3:5", is_new=True, context_id="ctx",
        metadata={
            "state": {"cell": (3, 5)},
            "action": "move",
            "consequence": {"cell": {"x": 3, "y": 5}},
        },
    )
    notes = [item for item in chat.sent if item["message_type"] == "experience-note"]
    assert len(notes) == 1
    assert notes[0]["payload"]["subject"] == "spatial-cell-discovery"


# ---- (d) C-B8(i): modo batch ingere ------------------------------------------


def test_batch_mode_ingests_at_cycle_close_not_on_observe(tmp_path):
    """C-B8(i): batch ingere no fechamento do ciclo (fim do step), não no observe.

    Antes, batch nunca ingeria em vida: _observe e decide só ingere em
    ``continuous``. A semântica documentada é ``batch`` = ingestão em
    lote no fechamento do ciclo — as mensagens acumuladas no tick são
    consumidas juntas para a PRÓXIMA decisão.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")
    receiver.semantic_knowledge_memory = semantic
    receiver.collective_receive_mode = "batch"
    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "key-1", "interaction": "item.collected",
         "result": "success", "tool": "key"},
    )

    receiver.observe()
    assert receiver._interpreted_collective_knowledge == []
    assert receiver.collective_communication_stats["messages_received"] == 0

    assert receiver.step((0.0, 0.0)) is True  # fecha o ciclo: ingere o lote
    assert len(receiver._interpreted_collective_knowledge) == 1
    assert receiver.collective_communication_stats["messages_received"] == 1


def test_batch_mode_does_not_ingest_twice_in_the_same_tick(tmp_path):
    """C-B8(i): o lote é ingerido 1× por tick, mesmo com observe+step."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")
    receiver.semantic_knowledge_memory = semantic
    receiver.collective_receive_mode = "batch"
    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "key-1", "interaction": "item.collected",
         "result": "success", "tool": "key"},
    )
    receiver.observe()
    assert receiver.step((0.0, 0.0)) is True
    assert receiver.collective_communication_stats["messages_received"] == 1
    receiver.observe()
    assert receiver.step((0.0, 0.0)) is True
    assert receiver.collective_communication_stats["messages_received"] == 1


# ---- (e) C-B8(ii/iii): warning armazenado; evidência inválida registrada -----


def test_inactivity_warning_received_is_stored_not_only_counted(tmp_path):
    """C-B8(ii): o aviso de inatividade recebido fica guardado (DB individual).

    Antes, a ingestão só incrementava ``messages_received`` e descartava
    o conteúdo. O aviso é informação (parado sem ação = eliminação) e,
    como o ``repeated-cell-warning``, fica registado no banco individual
    com proveniência — sem efeito no mapa nem no cérebro.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    individual_memory = IndividualMemory(tmp_path / "recv.db", slot_id="slot-recv")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", individual_memory=individual_memory)
    receiver.collective_receive_mode = "continuous"
    sender.publish_collective_message(
        "inactivity-warning",
        {"penalty": -50, "stationary_steps": 10,
         "lesson": "inactivity-without-action-causes-elimination"},
    )
    receiver.observe()
    assert receiver.collective_communication_stats["messages_received"] == 1
    stored = individual_memory.query_local_knowledge(kind="inactivity-warning")
    assert len(stored) == 1
    assert stored[0]["payload"]["penalty"] == -50


def test_invalid_transition_evidence_is_counted_not_silently_lost(tmp_path):
    """C-B8(iii): evidência inválida é registada (contador) antes de sumir.

    O cursor avança no topo do laço — a mensagem inválida nunca é
    relida. Antes, os três ``continue`` de validação não deixavam
    nenhum rasto. O contador prova a perda sem re-ingestão.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")
    receiver.collective_receive_mode = "continuous"
    sender.publish_collective_message(
        "transition-evidence",
        {"reward": 1.0, "consequences": ["item.collected"]},  # sem context_signature
    )
    sender.publish_collective_message(
        "transition-evidence",
        {"context_signature": "ctx-b", "reward": "muito", "consequences": []},
    )
    sender.publish_collective_message(
        "transition-evidence",
        {"context_signature": "ctx-c", "reward": 1.0, "consequences": "item.collected"},
    )
    receiver.observe()
    stats = receiver.collective_communication_stats
    assert stats["transition_evidence_invalid"] == 3
    assert receiver._collective_context_evidence == {}
    receiver.observe()  # cursor avançou: nada é relido nem recontado
    assert stats["transition_evidence_invalid"] == 3


# ---- (f/g) C-B10: um só registo; chave com tick ------------------------------


def test_own_publication_is_recorded_exactly_once_per_path(tmp_path):
    """C-B10(i): cada publicação gera UM registo próprio — nos 3 caminhos.

    A auditoria afirmava duplo registo (queue + dispatch), mas a
    medição nesta onda mostra que cada caminho já regista 1×: a fila
    regista e anula ``local_record`` no item enfileirado, e o despacho
    directo regista 1×. Este teste fixa o invariante — se um caminho
    passar a registar 2×, ele falha.
    """
    calls = []

    def _counting_runner(name):
        runner = _episode(_FakeChat(), name)
        individual_memory = IndividualMemory(tmp_path / f"{name}.db", slot_id=f"slot-{name}")
        original = individual_memory.record_knowledge

        def counting(*args, **kwargs):
            calls.append(kwargs.get("knowledge_key"))
            return original(*args, **kwargs)

        individual_memory.record_knowledge = counting
        runner.individual_memory = individual_memory
        return runner

    runner = _counting_runner("direct")
    runner._dispatch_collective_publication(_candidate("interaction-result"))
    assert calls.count("interaction-result:door:item.collected") == 1

    calls.clear()
    runner = _counting_runner("queued")
    runner._queue_collective_publication(
        "interaction-result",
        {"target_id": "door", "interaction": "item.collected", "result": "success"},
        local_record={
            "knowledge_key": "interaction-result:door:item.collected",
            "kind": "interaction-result",
            "payload": {"target_id": "door"},
            "outcome": "success",
            "evidence": {"sender_id": "queued"},
        },
        deferred=False,
    )
    runner._resolve_collective_publication_choice(1.0)
    assert calls.count("interaction-result:door:item.collected") == 1

    calls.clear()
    runner = _counting_runner("withheld")
    runner._queue_collective_publication(
        "interaction-result",
        {"target_id": "door", "interaction": "item.collected", "result": "success"},
        local_record={
            "knowledge_key": "interaction-result:door:item.collected",
            "kind": "interaction-result",
            "payload": {"target_id": "door"},
            "outcome": "success",
            "evidence": {"sender_id": "withheld"},
        },
        deferred=False,
    )
    runner._resolve_collective_publication_choice(-1.0)
    # A recusa afecta só o compartilhamento: o autor conserva a evidência (1×).
    assert calls.count("interaction-result:door:item.collected") == 1


def test_repeated_interaction_with_same_target_keeps_distinct_rows(tmp_path):
    """C-B10(ii): a chave do interaction-result inclui o tick — sem sobrescrita.

    Antes, ``interaction-result:{target}:{event}`` sem tick fazia o
    upsert sobrescrever a linha: duas recolhas da mesma chave em ticks
    diferentes deixavam 1 linha (a última). A transition-evidence já
    incluía o tick; o interaction-result passa a incluir também.
    """
    individual_memory = IndividualMemory(tmp_path / "recv.db", slot_id="slot-recv")
    runner = _episode(_FakeChat(), "probe", individual_memory=individual_memory)
    first_tick = runner.world.tick
    key_first = runner._interaction_result_knowledge_key("door", "item.collected")
    assert runner.step((0.0, 0.0)) is True
    assert runner.world.tick == first_tick + 1
    key_second = runner._interaction_result_knowledge_key("door", "item.collected")
    assert key_first != key_second
    assert key_first.endswith(f":{first_tick}")
    assert key_second.endswith(f":{first_tick + 1}")

    runner._dispatch_collective_publication({
        "message_type": "interaction-result",
        "payload": {"target_id": "door", "interaction": "item.collected", "result": "success"},
        "local_record": {
            "knowledge_key": key_first, "kind": "interaction-result",
            "payload": {"target_id": "door"}, "outcome": "success",
            "evidence": {"sender_id": "probe"},
        },
        "deferred": False,
    })
    runner._dispatch_collective_publication({
        "message_type": "interaction-result",
        "payload": {"target_id": "door", "interaction": "item.collected", "result": "success"},
        "local_record": {
            "knowledge_key": key_second, "kind": "interaction-result",
            "payload": {"target_id": "door"}, "outcome": "success",
            "evidence": {"sender_id": "probe"},
        },
        "deferred": False,
    })
    rows = individual_memory.query_local_knowledge(kind="interaction-result")
    assert len(rows) == 2


# ---- C-B9: green-discovery é tipo morto; os outros dois são manuais ---------


def test_green_discovery_is_unhandled_not_accepted(tmp_path):
    """C-B9: green-discovery não tem produtor — sai das allowlists de aceite.

    Não está na allowlist de ``send_collective_chat`` (envio manual
    levanta ValueError) e nenhum produtor em src/ o emite. Uma mensagem
    legada no banco (do produtor ``area-discovery``, descontinuado)
    passa a cair em ``unhandled`` — preservada para diagnóstico, sem
    aceite nem interpretação.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")
    receiver.semantic_knowledge_memory = semantic
    receiver.collective_receive_mode = "continuous"
    with pytest.raises(ValueError):
        sender.send_collective_chat("green-discovery", {"area": {"x": 1, "y": 2}})
    sender.publish_collective_message(
        "green-discovery",
        {"subject": "area", "result": "discovered", "classification": "green"},
    )
    receiver.observe()
    assert receiver.collective_chat_knowledge == ()
    assert receiver._interpreted_collective_knowledge == []
    assert len(receiver.unhandled_collective_messages) == 1
    assert receiver.unhandled_collective_messages[0]["message_type"] == "green-discovery"
    assert receiver.accept_collective_interaction_message(1) is False


def test_automatic_publication_never_emits_dead_types(tmp_path):
    """C-B9: os caminhos automáticos de publicação nunca emitem os 3 tipos.

    Prova comportamental (não grep): step com eventos + descoberta de
    célula + inatividade só publicam os tipos vivos
    (transition-evidence, interaction-result, experience-note,
    inactivity-warning). object-property e npc-dialogue continuam
    existindo SÓ no canal manual (send_collective_chat + entrega
    endereçada, testada em test_collective_chat.py) — por isso ficam
    nas allowlists; green-discovery, sem nem canal manual, sai.
    """
    chat = _FakeChat()
    runner = EpisodeRunner(create_single_goal_400_phase(), individual_id="probe")
    runner.world_knowledge_memory = chat
    runner.collective_publish_enabled = True
    runner.world.emit_event(
        "item.collected",
        {"agent_id": runner.agent_id, "entity_id": "key-1"},
        actor_id=runner.agent_id,
    )
    assert runner.step((0.0, 0.0)) is True
    runner.report_discovery(
        "spatial-cell:3:4", is_new=True, context_id="ctx",
        metadata={
            "state": {"cell": (3, 4)},
            "action": "move",
            "consequence": {"cell": {"x": 3, "y": 4}},
        },
    )
    for _ in range(12):
        assert runner.step((0.0, 0.0)) is True
    published = {item["message_type"] for item in chat.sent}
    assert published <= {
        "transition-evidence", "interaction-result",
        "experience-note", "inactivity-warning",
    }
    assert published & {"green-discovery", "object-property", "npc-dialogue"} == set()
    assert "interaction-result" in published
    assert "experience-note" in published
