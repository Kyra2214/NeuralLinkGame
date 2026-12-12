"""Onda 2 — caminho completo da comunicação interação↔chat (C-B3, C-B4, C-B5).

Estes testes foram escritos ANTES da correção, e devem FALHAR no HEAD
0cd5156d: hoje não há teste que prove que um ``interaction-result``
recebido tem efeito — e é por isso que C-B3 passou despercebido.

O que cada teste prova (evento → publicação → distribuição → recebimento → efeito):

- (a) ``interaction-result`` (item.collected, door.opened,
  entity.activated) recebido por outro vivo produz efeito observável:
  aceite genérico registrado (message_id → aceito + efeito) e entrada
  no cérebro (sensor semântico coletivo) — com e sem o publicador
  automático de eventos.
- (b) falha (entity.died / objective.failed) e vitória
  (objective.completed / phase.won) publicadas e recebidas COMO TAL,
  sem sumir — e o guarda de que a publicação AUTOMÁTICA dessas ainda
  depende do projetor genérico (decisão 5, pendente).
- (c) ``transition-evidence`` (teleporte, armadilha, destrancar)
  recebida por outro vivo chega ao cérebro no modo ``continuous`` (o do
  experimento) e NÃO é re-ingerida pelo próprio remetente (sem auto-eco).
- (d) ``reset()`` entre gerações NÃO duplica agregados (reward_sum/count
  estáveis após reset + re-ingestão; cursor preservado).
- (e) o caminho completo não depende de ``individual_memory`` ligada
  para ter efeito em vida (Fase 1 já provou isso para ofertas de mapa;
  aqui prova-se para interaction-result e transition-evidence).

Regras que estes testes protegem: B nunca vaza (o aceite semântico
nunca escreve no mapa); tudo como informação, nunca comando; sem
ampliação da lista fixa de 3 nomes do publicador automático
(episode.py, decisão 5 pendente).
"""

import pytest

from neural_link_game.domain.sensors import CollectiveSemanticSensor
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.population_memory import IndividualMemory
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


OBSERVATION = (0.1, 0.2, 0.3)


def _episode(memory, individual_id, *, semantic=None, semantic_knowledge=None,
             individual_memory=None):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id=individual_id,
    )
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    if semantic is not None:
        episode.semantic_memory = semantic
    if semantic_knowledge is not None:
        episode.semantic_knowledge_memory = semantic_knowledge
    if individual_memory is not None:
        episode.individual_memory = individual_memory
    return episode


def _publish_transition_evidence(sender, context_signature, reward, consequences):
    """Publica evidência de transição pelo mesmo caminho do dispatcher."""
    return sender.publish_collective_message(
        "transition-evidence",
        {
            "context_signature": context_signature,
            "reward": float(reward),
            "consequences": list(consequences),
            "outcome": (
                "positive" if reward > 0 else "negative" if reward < 0 else "neutral"
            ),
            "step": sender.world.tick,
            "evidence_scope": "observed_transition_without_action_or_coordinates",
        },
        deferred=False,
    )


def _accepted(receiver, message_id):
    acceptances = {
        int(item["message_id"]): item
        for item in receiver.collective_interaction_acceptances
    }
    return acceptances.get(int(message_id))


# ---- (a) interaction-result recebido tem efeito observável ------------------


def test_interaction_result_received_has_observable_effect(tmp_path):
    """C-B3: o recebido não pode parar numa lista sem consumidor.

    O aceite genérico é registrado (message_id → aceito + efeito), a
    interpretação semântica é armazenada (consultável e visível no sensor
    coletivo — a entrada do cérebro) e, quando há banco individual, o
    aceite fica registrado nele com proveniência.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    individual_memory = IndividualMemory(tmp_path / "recv.db", slot_id="slot-recv")
    sender = _episode(memory, "individual-A")
    receiver = _episode(
        memory, "individual-B",
        semantic_knowledge=semantic_knowledge,
        individual_memory=individual_memory,
    )

    before = CollectiveSemanticSensor(semantic_knowledge).read(receiver.world, receiver.agent_id)
    assert before == (0.0, 0.0, 0.0, 0.0)

    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "key-1", "interaction": "item.collected",
         "result": "success", "tool": "key"},
    )
    receiver.observe()

    assert len(receiver.collective_chat_knowledge) == 1
    message_id = receiver.collective_chat_knowledge[0]["message_id"]

    acceptance = _accepted(receiver, message_id)
    assert acceptance is not None, "aceite genérico não registrado"
    assert acceptance["outcome"] == "accepted"
    assert acceptance["effect"]["interaction"] == "item.collected"
    assert acceptance["effect"]["result"] == "success"

    # Entrada no cérebro: o sensor semântico coletivo muda (0 → 1 sucesso).
    after = CollectiveSemanticSensor(semantic_knowledge).read(receiver.world, receiver.agent_id)
    assert after[0] == pytest.approx(0.05)  # presença: min(1, total/20)
    assert after[1] == 1.0  # proporção de sucessos
    assert semantic_knowledge.query_relation(
        subject="key", relation="used_on", object="key-1",
    )["successes"] == 1
    assert receiver._interpreted_collective_knowledge, "nada interpretado"

    # Registro no banco individual, com proveniência do remetente.
    accepted = [
        item for item in individual_memory.query_local_evidence(
            kind="collective-interaction-acceptance")
        if item["outcome"] == "accepted_from_chat"
    ]
    assert len(accepted) == 1
    assert accepted[0]["evidence"]["sender_id"] == "individual-A"
    assert accepted[0]["evidence"]["message_id"] == message_id


@pytest.mark.parametrize("interaction", ["item.collected", "door.opened", "entity.activated"])
def test_each_published_interaction_result_has_effect(tmp_path, interaction):
    """C-B3: cada um dos 3 nomes publicados tem efeito — não só um deles."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic_knowledge=semantic_knowledge)

    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "target-1", "interaction": interaction,
         "result": "success", "tool": "key"},
    )
    receiver.observe()

    message_id = receiver.collective_chat_knowledge[0]["message_id"]
    acceptance = _accepted(receiver, message_id)
    assert acceptance is not None
    assert acceptance["effect"]["interaction"] == interaction
    assert semantic_knowledge.stats()["evidence"] == 1


def test_interaction_result_from_real_event_reaches_receiver_with_effect(tmp_path):
    """C-B3 ponta a ponta: evento → publicador automático → chat → efeito.

    O publicador automático (lista fixa de 3 nomes, NÃO ampliada aqui)
    publica o ``item.collected`` do passo; o receptor ingere e o aceite
    genérico + efeito acontecem — sem o teste chamar o aceite à mão.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic_knowledge=semantic_knowledge)

    sender.world.emit_event(
        "item.collected",
        {"agent_id": sender.agent_id, "entity_id": "key-1"},
        actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    assert sender.collective_communication_stats["messages_sent"] >= 1

    receiver.observe()
    received = [item for item in receiver.collective_chat_knowledge
                if item["message_type"] == "interaction-result"]
    assert len(received) == 1
    assert received[0]["payload"]["interaction"] == "item.collected"

    acceptance = _accepted(receiver, received[0]["message_id"])
    assert acceptance is not None, "evento publicado chegou mas não teve efeito"
    assert acceptance["effect"]["result"] == "success"
    # Sem "tool" no payload do publicador, o sujeito é o próprio tipo.
    assert semantic_knowledge.query_relation(
        subject="interaction-result", relation="used_on", object="key-1",
    )["evidence_count"] == 1


def test_semantic_acceptance_never_writes_the_map(tmp_path):
    """Portão de segredo: aceitar um interaction-result nunca escreve no mapa.

    O efeito é semântico (relação interpretada), nunca espacial — nenhuma
    célula nova aparece no mapa individual, e B continua fora dele.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic_knowledge=semantic_knowledge)

    known_before = (len(receiver._individual_map), receiver._individual_map.origin_counts())
    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "door-83", "interaction": "door.opened",
         "result": "success", "tool": "key"},
    )
    receiver.observe()
    assert _accepted(receiver, receiver.collective_chat_knowledge[0]["message_id"]) is not None
    known_after = (len(receiver._individual_map), receiver._individual_map.origin_counts())
    assert known_after == known_before


# ---- (b) falha e vitória chegam como tal, não somem --------------------------


@pytest.mark.parametrize("interaction,result,outcome", [
    ("entity.died", "failure", "failure"),
    ("objective.failed", "failure", "failure"),
    ("objective.completed", "success", "success"),
    ("phase.won", "success", "success"),
])
def test_failure_and_victory_are_received_as_such(tmp_path, interaction, result, outcome):
    """C-B2 (lado receptor): falha e vitória recebidas como tal, não somem.

    O lado receptor é genérico por família: o efeito deriva dos campos
    do payload (``interaction``/``result``), nunca de uma lista fixa de
    nomes — por isso estes 4 desfechos chegam, são aceitos e contam como
    falha/vitória no sensor. A publicação AUTOMÁTICA deles ainda depende
    do projetor genérico (decisão 5, pendente) — ver o teste-guarda abaixo.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic_knowledge=semantic_knowledge)

    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "target-1", "interaction": interaction, "result": result},
    )
    receiver.observe()

    assert receiver.unhandled_collective_messages == ()
    message_id = receiver.collective_chat_knowledge[0]["message_id"]
    acceptance = _accepted(receiver, message_id)
    assert acceptance is not None
    assert acceptance["effect"]["interaction"] == interaction
    assert acceptance["effect"]["outcome"] == outcome

    features = CollectiveSemanticSensor(semantic_knowledge).read(
        receiver.world, receiver.agent_id)
    if outcome == "failure":
        assert features[2] == 1.0, "falha não contou como falha no sensor"
    else:
        assert features[1] == 1.0, "vitória não contou como sucesso no sensor"


def test_automatic_publication_of_failures_awaits_decision_5(tmp_path):
    """Guarda: a publicação AUTOMÁTICA de falhas/vitória ainda não existe.

    O publicador automático só conhece 3 nomes (item.collected,
    door.opened, entity.activated). Ampliar essa lista é o projetor
    genérico de desfechos — decisão 5 da auditoria, PENDENTE. Este teste
    documenta o buraco e DEVE ser atualizado quando o projetor chegar:
    um ``entity.died``/``objective.failed`` do passo não vira
    ``interaction-result`` hoje.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "entity.died",
        {"agent_id": sender.agent_id, "entity_id": sender.agent_id},
        actor_id=sender.agent_id,
    )
    sender.world.emit_event(
        "objective.failed",
        {"agent_id": sender.agent_id, "objective_id": "obj-1"},
        actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    assert [
        item for item in receiver.collective_chat_knowledge
        if item["message_type"] == "interaction-result"
    ] == []


# ---- (c) transition-evidence chega ao cérebro em continuous, sem auto-eco ---


def test_transition_evidence_reaches_brain_in_continuous_mode(tmp_path):
    """C-B4: em ``continuous`` (o modo do experimento) a evidência chega
    ao cérebro — via overlay na memória semântica, lido pelo sensor.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic=semantic)
    assert receiver.collective_receive_mode == "continuous"
    assert receiver.individual_memory is None  # (e): sem banco individual
    assert not receiver.collective_evidence_overlay  # o flag NÃO está ligado

    signature = semantic.signature(OBSERVATION)
    assert semantic.query(OBSERVATION)["evidence_count"] == 0
    assert semantic.features(OBSERVATION) == (0.0, 0.0, 0.0)

    _publish_transition_evidence(sender, signature, 2.0, ["item.collected"])
    receiver.observe()  # ingestão em continuous, antes da leitura sensorial

    summary = semantic.query(OBSERVATION)
    assert summary["evidence_count"] == 1
    assert summary["mean_reward"] == pytest.approx(2.0)
    features = semantic.features(OBSERVATION)
    assert features[0] > 0.0, "confiança do cérebro não mudou"
    assert features[1] == pytest.approx(0.2)  # mean_reward 2.0 / 10
    assert features[2] == pytest.approx(1.0)  # positive_rate
    evidence = receiver._collective_context_evidence[signature]
    assert evidence["reward_sum"] == pytest.approx(2.0)
    assert evidence["count"] == 1


@pytest.mark.parametrize("consequence,reward", [
    ("entity.teleported", 2.0),
    ("trap.triggered", -1.0),
    ("door.unlocked", 1.0),
])
def test_transition_evidence_names_only_in_evidence_reach_brain(tmp_path, consequence, reward):
    """C-B4/C-B1: teleporte, armadilha e destrancar só existem como
    ``transition-evidence`` — e mesmo assim têm de chegar ao cérebro.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic=semantic)

    signature = semantic.signature(OBSERVATION)
    _publish_transition_evidence(sender, signature, reward, [consequence])
    receiver.observe()

    summary = semantic.query(OBSERVATION)
    assert summary["evidence_count"] == 1
    assert summary["mean_reward"] == pytest.approx(float(reward))
    assert consequence in receiver._collective_context_evidence[signature]["consequences"]


def test_transition_evidence_is_not_reingested_by_sender(tmp_path):
    """C-B4 (segundo defeito): o remetente NÃO re-ingere a própria evidência."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    receiver = _episode(memory, "individual-B")

    signature = semantic.signature(OBSERVATION)
    _publish_transition_evidence(sender, signature, 2.0, ["item.collected"])

    received_before = sender.collective_communication_stats["messages_received"]
    sender._ingest_collective_messages()

    assert signature not in sender._collective_context_evidence
    assert semantic.query(OBSERVATION)["evidence_count"] == 0
    assert sender.collective_communication_stats["messages_received"] == received_before

    # O outro vivo recebe normalmente — o filtro é só o auto-eco.
    receiver._ingest_collective_messages()
    assert receiver._collective_context_evidence[signature]["count"] == 1


# ---- (d) reset() não duplica agregados ---------------------------------------


def test_reset_does_not_duplicate_transition_evidence_aggregates(tmp_path):
    """C-B5: o cursor do chat sobrevive ao reset; a re-ingestão não dobra nada."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    individual_memory = IndividualMemory(tmp_path / "recv.db", slot_id="slot-recv")
    sender = _episode(memory, "individual-A")
    receiver = _episode(
        memory, "individual-B", semantic=semantic, individual_memory=individual_memory,
    )

    signature = semantic.signature(OBSERVATION)
    message_id = _publish_transition_evidence(sender, signature, 2.0, ["item.collected"])
    receiver._ingest_collective_messages()
    assert receiver._collective_context_evidence[signature]["count"] == 1

    receiver.reset()
    assert receiver._collective_message_cursor == message_id, "cursor perdido no reset"
    receiver._ingest_collective_messages()

    evidence = receiver._collective_context_evidence[signature]
    assert evidence["reward_sum"] == pytest.approx(2.0), "reward_sum dobrou após reset"
    assert evidence["count"] == 1, "count dobrou após reset"
    # As estatísticas são por episódio e recomeçam no reset (por desenho);
    # o que prova a ausência de re-ingestão é que NADA novo é contado
    # no episódio novo — antes da correção, a re-leitura contava +1 aqui.
    assert receiver.collective_communication_stats["messages_received"] == 0
    assert semantic.query(OBSERVATION)["evidence_count"] == 1

    # Persistido: o agregado no banco individual não dobrou e não há
    # segunda linha de evidência local para a mesma mensagem.
    knowledge = individual_memory.query_local_knowledge(kind="transition-evidence")
    assert len(knowledge) == 1
    assert knowledge[0]["payload"]["reward_sum"] == pytest.approx(2.0)
    assert knowledge[0]["payload"]["count"] == 1
    rows = [
        item for item in individual_memory.query_local_evidence(kind="transition-evidence")
        if item["knowledge_key"] == f"transition-evidence:{signature}"
    ]
    assert len(rows) == 1


def test_reset_preserves_chat_cursor_for_semantic_messages(tmp_path):
    """C-B5: o cursor vale para todos os tipos — o histórico não é relido."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")

    sender.send_collective_chat("experience-note", {"lesson": "um"})
    sender.send_collective_chat("experience-note", {"lesson": "dois"})
    receiver._ingest_collective_messages()
    assert len(receiver.collective_chat_knowledge) == 2

    receiver.reset()
    assert receiver._collective_message_cursor == 2
    receiver._ingest_collective_messages()
    assert len(receiver.collective_chat_knowledge) == 2


# ---- (e) efeito em vida sem individual_memory --------------------------------


def test_interaction_result_effect_without_individual_memory(tmp_path):
    """Gap 2 (Fase 1) para interaction-result: sem banco individual, o
    efeito em vida continua — aceite registrado em memória e entrada no
    cérebro via sensor semântico coletivo.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic_knowledge=semantic_knowledge)
    assert receiver.individual_memory is None

    sender.send_collective_chat(
        "interaction-result",
        {"target_id": "key-1", "interaction": "item.collected",
         "result": "success", "tool": "key"},
    )
    receiver.observe()

    message_id = receiver.collective_chat_knowledge[0]["message_id"]
    acceptance = _accepted(receiver, message_id)
    assert acceptance is not None
    assert acceptance["outcome"] == "accepted"
    features = CollectiveSemanticSensor(semantic_knowledge).read(
        receiver.world, receiver.agent_id)
    assert features[0] > 0.0 and features[1] == 1.0


def test_transition_evidence_effect_without_individual_memory(tmp_path):
    """(e) para transition-evidence: overlay e agregado funcionam sem
    banco individual — só o registro persistido depende dele.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B", semantic=semantic)
    assert receiver.individual_memory is None

    signature = semantic.signature(OBSERVATION)
    _publish_transition_evidence(sender, signature, -1.0, ["trap.triggered"])
    receiver.observe()

    assert semantic.query(OBSERVATION)["evidence_count"] == 1
    assert semantic.query(OBSERVATION)["mean_reward"] == pytest.approx(-1.0)
    assert receiver._collective_context_evidence[signature]["count"] == 1
