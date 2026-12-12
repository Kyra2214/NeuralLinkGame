"""Sondas do EMISSOR — decisão 5 (C-B1/C-B2). Caracterização, não correção.

Estado atual pinado aqui (HEAD aff47511): o publicador automático só
conhece 3 nomes (``item.collected``, ``door.opened``,
``entity.activated`` — lista fixa em ``episode.py``, bloco de publicação
de ``step()``). Estes testes afirmam o que HOJE acontece com os
desfechos fora da lista — e o que se perde no caminho — para que a
futura chegada do projetor genérico mude estes testes conscientemente.

O que cada grupo prova:

(a) ``entity.teleported`` / ``trap.triggered`` / ``door.unlocked`` NÃO
    viram ``interaction-result``; chegam ao chat SÓ como nome nu em
    ``consequences`` da ``transition-evidence`` — e os campos do evento
    (origem/destino do teleporte, ``dangerous``, dano, ``key_id``)
    perdem-se: nenhum deles viaja no payload publicado.
(b) ``entity.died`` / ``objective.failed`` / ``objective.attempt_failed``
    / ``objective.completed`` / ``phase.won`` / ``phase.failed`` /
    ``goal.reached`` NÃO chegam ao chat como falha/vitória: nenhum
    ``interaction-result``, nenhum nome em ``consequences`` (salvo o
    efeito indireto da morte no ``reward`` do tick).
(c) Não-regressão do recetor: os 3 nomes da lista fixa continuam a
    chegar com efeito (aceite + sensor).
(d) Achado de fiação: sem ``semantic_memory`` no emissor, a
    ``transition-evidence`` automática nasce com ``context_signature``
    ``None`` e o recetor descarta-a como inválida — o nome nu nem
    sequer chega. O canal de nome nu depende da fiação que o runner
    12x12 não faz (proposta decisão 5, §1.6.9).

Nada aqui enfraquece testes existentes nem muda código de produção.
Quando o projetor chegar, os testes dos grupos (a)/(b) DEVEM ser
atualizados para afirmar a projeção (o teste-guarda
``test_automatic_publication_of_failures_awaits_decision_5`` já o diz).
"""

import pytest

from neural_link_game.domain.sensors import CollectiveSemanticSensor
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _episode(memory, individual_id, *, semantic=None, semantic_knowledge=None):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id=individual_id,
    )
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    if semantic is not None:
        episode.semantic_memory = semantic
    if semantic_knowledge is not None:
        episode.semantic_knowledge_memory = semantic_knowledge
    return episode


def _interaction_results(receiver):
    return [
        item for item in receiver.collective_chat_knowledge
        if item["message_type"] == "interaction-result"
    ]


def _bank_messages(memory, map_id, reader_id):
    return memory.read_messages(
        map_id=map_id, reader_id=reader_id, after_message_id=0, limit=100,
    )


def _bank_evidence(memory, map_id, reader_id):
    return [
        item for item in _bank_messages(memory, map_id, reader_id)
        if item["message_type"] == "transition-evidence"
    ]


def _evidence_consequences(receiver):
    found: dict[str, int] = {}
    for entry in receiver._collective_context_evidence.values():
        for name, count in entry["consequences"].items():
            found[name] = found.get(name, 0) + count
    return found


# ---- (a) teleporte / armadilha / destrancar: só o nome nu -------------------

TELEPORT_PAYLOAD = {
    "agent_id": "individual-A", "entity_id": "individual-A",
    "source_entity_id": "pad-1", "destination_entity_id": "pad-2",
    "dangerous": False,
}
TRAP_PAYLOAD = {
    "agent_id": "individual-A", "damage": 5, "health_remaining": 10,
}
UNLOCK_PAYLOAD = {
    "agent_id": "individual-A", "key_id": "key-1", "entity_id": "door-1",
}


@pytest.mark.parametrize("event_name,payload,lost_fields", [
    ("entity.teleported", TELEPORT_PAYLOAD,
     ("pad-1", "pad-2", "dangerous")),
    ("trap.triggered", TRAP_PAYLOAD, ("damage", "health_remaining")),
    ("door.unlocked", UNLOCK_PAYLOAD, ("key-1",)),
])
def test_emitter_event_never_becomes_interaction_result(
    tmp_path, event_name, payload, lost_fields,
):
    """(a) O evento real NÃO vira interaction-result; só o nome nu viaja.

    Campos perdidos registados: nenhum dos campos do evento original
    aparece em nenhuma mensagem publicada no banco.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    receiver = _episode(
        memory, "individual-B", semantic_knowledge=semantic_knowledge,
    )

    sender.world.emit_event(
        event_name, dict(payload), actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    # Nenhum interaction-result — nem deste evento, nem de nenhum outro.
    assert _interaction_results(receiver) == []
    assert receiver.collective_interaction_acceptances == ()

    # O nome nu chega, agregado na transition-evidence do tick.
    assert _evidence_consequences(receiver) == {event_name: 1}

    # ...e nada mais do evento viaja: o payload publicado no banco não
    # contém nenhum dos campos perdidos (nem o id opaco, nem o escalar).
    published = _bank_messages(
        memory, sender.spatial_map_id, reader_id="individual-B",
    )
    assert len(published) == 1
    assert published[0]["message_type"] == "transition-evidence"
    blob = str(published[0]["payload"])
    for field in lost_fields:
        assert field not in blob, f"campo {field!r} viajou no payload: {blob}"
    assert set(published[0]["payload"]) == {
        "context_signature", "reward", "consequences", "outcome",
        "step", "evidence_scope",
    }


def test_emitter_teleport_and_trap_and_unlock_share_one_evidence(tmp_path):
    """(a) Três desfechos no mesmo tick: uma só evidência, três nomes nus."""
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "entity.teleported", dict(TELEPORT_PAYLOAD), actor_id=sender.agent_id,
    )
    sender.world.emit_event(
        "trap.triggered", dict(TRAP_PAYLOAD), actor_id=sender.agent_id,
    )
    sender.world.emit_event(
        "door.unlocked", dict(UNLOCK_PAYLOAD), actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    assert _interaction_results(receiver) == []
    assert _evidence_consequences(receiver) == {
        "door.unlocked": 1, "entity.teleported": 1, "trap.triggered": 1,
    }
    assert sender.collective_communication_stats["messages_sent"] == 1


def test_emitter_dangerous_teleport_plus_death_same_tick(tmp_path):
    """(a2/b4) Teleporte perigoso + morte no mesmo tick: 0 desfechos.

    A morte só aparece como ``reward`` negativo do tick — o tipo da
    falha (``entity.died``) não aparece em lado nenhum do chat.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "entity.teleported",
        {**TELEPORT_PAYLOAD, "dangerous": True},
        actor_id=sender.agent_id,
    )
    sender.world.emit_event(
        "entity.died",
        {"agent_id": sender.agent_id, "entity_id": sender.agent_id,
         "cause": "dangerous_teleporter"},
        actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    assert _interaction_results(receiver) == []
    assert _evidence_consequences(receiver) == {"entity.teleported": 1}
    evidence = _bank_evidence(
        memory, sender.spatial_map_id, reader_id="individual-B",
    )
    assert len(evidence) == 1
    assert evidence[0]["payload"]["reward"] < 0, (
        "a morte devia pesar no reward do tick: "
        f"{evidence[0]['payload']}"
    )
    assert "dangerous_teleporter" not in str(evidence[0]["payload"])
    assert "dangerous" not in str(evidence[0]["payload"])


# ---- (b) falhas e vitórias não chegam como tal -------------------------------

TERMINAL_EVENTS = [
    ("entity.died", {
        "agent_id": "individual-A", "entity_id": "individual-A",
        "cause": "trap",
    }),
    ("objective.failed", {
        "agent_id": "individual-A", "objective_id": "obj-1",
    }),
    ("objective.attempt_failed", {
        "agent_id": "individual-A", "objective_id": "obj-1",
    }),
    ("objective.completed", {
        "agent_id": "individual-A", "objective_id": "obj-2",
    }),
    ("phase.won", {"agent_id": "individual-A"}),
    ("phase.failed", {
        "agent_id": "individual-A", "cause": "agent_died",
    }),
    ("goal.reached", {"agent_id": "individual-A"}),
]


@pytest.mark.parametrize("event_name,payload", TERMINAL_EVENTS)
def test_emitter_terminal_event_never_reaches_chat_as_outcome(
    tmp_path, event_name, payload,
):
    """(b) Falha/vitória real NÃO chega ao chat como falha/vitória.

    Nenhum ``interaction-result``, nenhum aceite, e o nome do evento
    nem sequer aparece em ``consequences`` da evidência (não está em
    L2 — a lista de nomes da ``transition-evidence``).
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        event_name, dict(payload), actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    assert _interaction_results(receiver) == []
    assert receiver.collective_interaction_acceptances == ()
    assert event_name not in _evidence_consequences(receiver)
    assert _evidence_consequences(receiver) == {}


def test_emitter_death_reaches_chat_only_as_negative_reward(tmp_path):
    """(b) A morte pesa no reward do tick, sem dizer QUE morreu.

    ``entity.died`` sozinho: uma ``transition-evidence`` com reward
    negativo e ``consequences`` VAZIAS — o tipo da falha some.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic = SemanticMemory(tmp_path / "sem.sqlite3")
    sender = _episode(memory, "individual-A", semantic=semantic)
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "entity.died",
        {"agent_id": sender.agent_id, "entity_id": sender.agent_id,
         "cause": "trap"},
        actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    assert _interaction_results(receiver) == []
    evidence = _bank_evidence(
        memory, sender.spatial_map_id, reader_id="individual-B",
    )
    assert len(evidence) == 1
    payload = evidence[0]["payload"]
    assert payload["reward"] == pytest.approx(-1.0)
    assert payload["consequences"] == []
    assert payload["outcome"] == "negative"
    assert _evidence_consequences(receiver) == {}


# ---- (c) não-regressão: os 3 nomes da lista fixa, com efeito -----------------


@pytest.mark.parametrize("interaction,target", [
    ("item.collected", "key-1"),
    ("door.opened", "door-1"),
    ("entity.activated", "lever-1"),
])
def test_emitter_fixed_three_names_still_arrive_with_effect(
    tmp_path, interaction, target,
):
    """(c) Os 3 nomes publicados continuam a chegar COM efeito.

    Prova de não-regressão do recetor (C-B3): o aceite genérico é
    registado e o sensor semântico coletivo conta o sucesso.
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    semantic_knowledge = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = _episode(memory, "individual-A")
    receiver = _episode(
        memory, "individual-B", semantic_knowledge=semantic_knowledge,
    )

    sender.world.emit_event(
        interaction,
        {"agent_id": sender.agent_id, "entity_id": target},
        actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))
    receiver.observe()

    received = _interaction_results(receiver)
    assert len(received) == 1
    assert received[0]["payload"]["interaction"] == interaction
    assert received[0]["payload"]["result"] == "success"

    acceptances = {
        int(item["message_id"]): item
        for item in receiver.collective_interaction_acceptances
    }
    acceptance = acceptances.get(int(received[0]["message_id"]))
    assert acceptance is not None, "publicado chegou mas não teve efeito"
    assert acceptance["effect"]["interaction"] == interaction
    assert acceptance["effect"]["result"] == "success"

    features = CollectiveSemanticSensor(semantic_knowledge).read(
        receiver.world, receiver.agent_id,
    )
    assert features[1] == 1.0, "sucesso não contou como sucesso no sensor"


# ---- (d) o nome nu depende da fiação da memória semântica --------------------


def test_emitter_evidence_without_semantic_memory_is_dropped_by_receiver(
    tmp_path,
):
    """(d) ACHADO: sem semantic_memory no emissor, o nome nu nem chega.

    A ``transition-evidence`` automática nasce com ``context_signature``
    ``None`` (só existe com memória semântica ligada); o recetor
    descarta-a como inválida (``missing_context_signature``) — o
    ``entity.teleported`` não aparece nem como nome nu. O runner 12x12
    não liga a memória semântica (proposta decisão 5, §1.6.9).
    """
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    sender = _episode(memory, "individual-A")  # sem semantic_memory
    receiver = _episode(memory, "individual-B")

    sender.world.emit_event(
        "entity.teleported", dict(TELEPORT_PAYLOAD), actor_id=sender.agent_id,
    )
    sender.step((0.0, 0.0))

    evidence = _bank_evidence(
        memory, sender.spatial_map_id, reader_id="individual-B",
    )
    assert len(evidence) == 1
    assert evidence[0]["payload"]["context_signature"] is None
    assert evidence[0]["payload"]["consequences"] == ["entity.teleported"]

    receiver.observe()
    assert _evidence_consequences(receiver) == {}
    assert receiver.collective_chat_knowledge == ()
    assert receiver.collective_communication_stats[
        "transition_evidence_invalid"] == 1
