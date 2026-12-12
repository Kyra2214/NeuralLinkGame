"""Regressões da Fase 2: exploração válida, penalidades e conhecimento semântico."""

from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.exploration import ExplorationPressureTracker
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def test_pressure_near_origin_has_a_temporal_floor():
    tracker = ExplorationPressureTracker()
    tracker.record_green(tick=1, cell=(1, 1), distance_from_origin=0.15)
    assert tracker.threshold == 50


def test_valid_individual_exploration_defers_global_pressure_penalty():
    tracker = ExplorationPressureTracker()
    for tick in range(1, 151):
        assert tracker.advance(tick=tick, valid_exploration=True) == ()
    assert tracker.steps_since_green == 50
    assert tracker.advance(tick=151, valid_exploration=False) == (-10,)


def test_minus_thirty_is_rejected_independently_of_penalty_label():
    tracker = ScoreTracker("agent")
    try:
        tracker.apply_penalty(kind="external-alias", delta=-30, tick=1, details={})
    except RuntimeError as exc:
        assert "-30" in str(exc)
    else:
        raise AssertionError("a penalidade suspensa foi aceita por etiqueta alternativa")
    assert tracker.score == 0
    assert tracker.events == []


def test_semantic_chat_receipt_is_acceptance_as_information(tmp_path):
    """Receber é aceitar COMO INFORMAÇÃO (C-B3, commit f53dac9f).

    Regressão investigada na onda 2 (C-B6..C-B10): o teste anterior,
    ``test_semantic_chat_requires_receiver_acceptance``, afirmava que
    ``observe()`` deixava ``_interpreted_collective_knowledge == []``
    até um aceite explícito. Bissecção com o código isolado por
    PYTHONPATH (o venv tem install editável apontando para o worktree
    principal — sem isso o bisect importa o HEAD e mente):

    - b8936f1d (nascimento do teste, 2026-12-06): PASSA.
    - 0cd5156d (pai da onda C-B3): PASSA.
    - f53dac9f (fix C-B3/C-B5/C-B4): FALHA na asserção da linha 53.

    Causa exata: a correção C-B3 passou a chamar
    ``accept_collective_interaction_message`` dentro de
    ``_ingest_collective_messages``; o efeito
    (``_apply_collective_interaction_effect``) adiciona o id a
    ``_accepted_collective_semantic_message_ids`` e interpreta na hora —
    logo ``observe()`` já deixa a mensagem interpretada. Isso é o
    desenho deliberado da C-B3 ("receber é aceitar COMO INFORMAÇÃO,
    nunca comando"), não um efeito colateral a reverter: reverter
    reintroduziria a C-B3 grave (interaction-result sem efeito). O
    contrato atualizado é: a recepção interpreta; o aceite explícito
    posterior continua válido e idempotente (não duplica a evidência).
    """
    shared_chat = WorldKnowledgeMemory(tmp_path / "chat.sqlite3")
    semantic = SemanticKnowledgeMemory(tmp_path / "semantic.sqlite3")
    sender = EpisodeRunner(create_single_goal_400_phase(), individual_id="sender")
    sender.world_knowledge_memory = shared_chat
    sender.send_collective_chat(
        "interaction-result",
        {"tool": "key", "target_id": "door", "result": "success", "effect": "opened"},
    )

    receiver = EpisodeRunner(create_single_goal_400_phase(), individual_id="receiver")
    receiver.world_knowledge_memory = shared_chat
    receiver.semantic_knowledge_memory = semantic
    receiver.collective_communication_enabled = True
    receiver.observe()

    # C-B3: a recepção já interpreta (aceite como informação).
    assert len(receiver._interpreted_collective_knowledge) == 1
    assert receiver._interpreted_collective_knowledge[0]["subject"] == "key"
    # O aceite explícito continua válido e idempotente: não duplica.
    assert receiver.accept_collective_semantic_message(1) is True
    assert len(receiver._interpreted_collective_knowledge) == 1
    assert receiver.accept_collective_semantic_message(1) is True
    assert semantic.stats()["evidence"] == 1
