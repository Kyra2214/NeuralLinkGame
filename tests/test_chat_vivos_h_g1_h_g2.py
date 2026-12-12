"""Onda 2 — H-G1 + H-G2/D7 (+ H-G8).

Provas de comportamento real (não só unitário):

(a) o aceite via chat semeia a célula semântica certa — as 100
    minicélulas, origem "chat", e a direção é o centro semântico
    (6.5, 5.5), não (0.65, 0.55);
(b) teste negativo de segredo: o pai visita qualquer minicélula da
    célula de B/chave/porta → o filho NÃO herda nenhuma minicélula
    dessas células (nem a forma);
(c) visita própria fora de célula secreta continua herdando
    normalmente (não quebrar a herança legítima);
(d) as ofertas de mapa continuam passando nos testes da Fase 1
    (endurecidos) — ver tests/test_chat_vivos_fase1.py.

O quadro é o ponto: o mapa individual é de MINICÉLULAS (10× por
célula semântica) e as ofertas/descobertas são SEMÂNTICAS (1×1).
Antes desta onda, o aceite tratava a célula semântica como
minicélula (H-G1) e o portão de segredo bloqueava só a minicélula
central do alvo, deixando as outras 99 herdarem a forma do
quartinho de B/chave/porta (H-G2/D7).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import (
    EpisodeRunner,
    _payload_cell_is_secret,
)
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.spatial_grid import (
    MINI_GRID_SUBDIVISIONS,
    minicell_to_grid_cell,
)
from neural_link_game.evolution.inheritance import (
    build_inherited_map_records,
    transfer_inheritance,
)
from neural_link_game.examples.key_door_teleport_12x12 import build_phase

# Quadro do MOTOR da fase 12×12 (a grade do exemplo inverte y — as
# constantes GOAL/KEY_CELL/DOOR_CELL do módulo são do quadro da grade,
# não do motor; o portão de segredo vive no quadro do motor).
GOAL_MOTOR = (11, 0)   # B
KEY_MOTOR = (6, 5)     # chave
DOOR_MOTOR = (10, 0)   # porta
LEGIT_MOTOR = (5, 5)   # célula legítima, sem nenhuma entidade
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.population_memory import (
    IndividualMemory,
    InheritedKnowledge,
)

AUTH = issue_evaluator_authorization()


def _semantic_minicells(cell):
    """As 100 minicélulas da célula semântica."""
    return [
        (mx, my)
        for mx in range(cell[0] * MINI_GRID_SUBDIVISIONS, (cell[0] + 1) * MINI_GRID_SUBDIVISIONS)
        for my in range(cell[1] * MINI_GRID_SUBDIVISIONS, (cell[1] + 1) * MINI_GRID_SUBDIVISIONS)
    ]


def _offer(message_id, x, y, tick=0):
    return {
        "message_id": message_id, "sender_id": "outro", "generation": 0,
        "episode_id": "e", "tick": tick, "message_type": "area-discovery",
        "payload": {"area": {"x": x, "y": y}},
    }


def _metadata(cell=None):
    consequence = {"event": "spatial-cell-entered", "tick": 1}
    if cell is not None:
        consequence["cell"] = {"x": cell[0], "y": cell[1]}
    return {
        "state": [0.0, 0.0],
        "action": [1.0, 0.0],
        "consequence": consequence,
    }


# ------------------------------------------------------------------ (a) H-G1

def test_accept_seeds_semantic_cell_and_points_to_semantic_center(tmp_path):
    """(a) O aceite semeia a célula semântica CERTA, na posição real.

    Oferta (6, 5): as 100 minicélulas de (6, 5) passam a ser conhecidas
    com origem "chat"; a minicélula (6, 5) — o registro deslocado do
    bug — continua desconhecida. A direção das features é o centro
    semântico (6.5, 5.5), não (0.65, 0.55).
    """
    phase = create_single_goal_400_phase()
    runner = EpisodeRunner(phase, SimulationConfig())
    runner.spatial_chat_decision_enabled = True
    runner.spatial_chat_enriched_enabled = True
    memory = IndividualMemory(tmp_path / "accept.db", slot_id="slot-accept")
    runner.individual_memory = memory

    # Uma visita própria à minicélula (6, 5) ANTES do aceite: os dois
    # quadros coexistem sem colidir (H-G1 — namespace por quadro).
    runner._record_spatial_visit((6, 4), (6, 5))
    assert runner.individual_map.origin((6, 5)) == "own"

    runner._pending_collective_map_messages[7] = _offer(7, 6, 5)
    runner.observe()  # a oferta entra em vista
    position = runner.agent.transform.position
    present, dx, dy = runner._spatial_chat_decision_features()
    assert present == 1.0
    assert dx == pytest.approx((6.5 - position.x) / float(phase.world_width))
    assert dy == pytest.approx((5.5 - position.y) / float(phase.world_height))
    # A direção antiga (minicélula) seria outra — o teste a distingue.
    assert dx != pytest.approx((0.65 - position.x) / float(phase.world_width))
    distance, known, _unknown, _age, _pending = runner._spatial_offer_context_features()
    assert known == 0.0
    assert distance == pytest.approx(
        ((6.5 - position.x) ** 2 + (5.5 - position.y) ** 2) ** 0.5
        / (float(phase.world_width) ** 2 + float(phase.world_height) ** 2) ** 0.5
    )

    assert runner.accept_collective_map_message(7) is True
    minicells = _semantic_minicells((6, 5))
    assert len(minicells) == 100
    assert all(runner.individual_map.knows(mc) for mc in minicells)
    assert all(runner.individual_map.origin(mc) == "chat" for mc in minicells)
    # O registro deslocado do bug não existe: a minicélula (6, 5)
    # continua sendo a visita própria, não o aceite.
    assert runner.individual_map.knows((6, 5))
    assert runner.individual_map.origin((6, 5)) == "own"

    # O registro do aceite vive no namespace semântico, sem colidir
    # com o registro da visita em minicélula.
    knowledge = memory.query_local_knowledge(kind="spatial-cell")
    assert len(knowledge) == 2
    by_key = {item["knowledge_key"]: item for item in knowledge}
    visit_key = next(key for key in by_key if ":semantic:" not in key)
    accept_key = next(key for key in by_key if ":semantic:" in key)
    assert accept_key.endswith(":semantic:6:5")
    assert by_key[accept_key]["payload"].get("frame") == "semantic"
    assert by_key[accept_key]["payload"].get("cell") == {"x": 6, "y": 5}
    assert by_key[visit_key]["payload"].get("cell") == {"x": 6, "y": 5}


def test_accepted_semantic_cell_is_reseeded_in_a_fresh_episode(tmp_path):
    """(a, continuação) O aceite sobrevive à vida: um episódio novo com
    a mesma memória individual re-lê o registro semântico e expande nas
    100 minicélulas — não semeia a minicélula (6, 5) como se fosse a célula."""
    phase = create_single_goal_400_phase()
    runner = EpisodeRunner(phase, SimulationConfig())
    runner.spatial_chat_decision_enabled = True
    memory = IndividualMemory(tmp_path / "accept.db", slot_id="slot-accept")
    runner.individual_memory = memory
    runner._pending_collective_map_messages[7] = _offer(7, 6, 5)
    runner.observe()
    assert runner.accept_collective_map_message(7) is True
    assert all(runner.individual_map.knows(mc) for mc in _semantic_minicells((6, 5)))

    fresh = EpisodeRunner(phase, SimulationConfig())
    fresh.individual_memory = memory
    assert all(fresh.individual_map.knows(mc) for mc in _semantic_minicells((6, 5)))
    assert not fresh.individual_map.knows((6, 5))


# ------------------------------------------------------- (b) + (c) H-G2/D7

def test_parent_visiting_secret_room_leaves_no_inheritable_trace():
    """(b) NEGATIVO: o pai atravessa o quartinho de B, da chave e da
    porta — TODAS as 100 minicélulas de cada célula — e nada disso é
    registrado nem herdado. (c) A visita legítima continua herdando.
    """
    phase, info = build_phase()
    parent = EpisodeRunner(
        phase, SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id="parent-001",
    )
    # As células secretas derivam dos alvos dos objetivos, no quadro do
    # motor — e conferem com os valores esperados (B, chave, porta).
    assert parent._secret_semantic_cells() == {GOAL_MOTOR, KEY_MOTOR, DOOR_MOTOR}
    assert set(parent._goal_semantic_cells()) == {GOAL_MOTOR}
    assert parent._semantic_cell_of_entity(info["key_entity_id"]) == KEY_MOTOR
    assert parent._semantic_cell_of_entity(info["door_entity_id"]) == DOOR_MOTOR
    assert parent._secret_cells()  # uma minicélula por alvo (o portão antigo)

    legit_cell = LEGIT_MOTOR
    for semantic in (GOAL_MOTOR, KEY_MOTOR, DOOR_MOTOR, legit_cell):
        for cell in _semantic_minicells(semantic):
            parent._record_spatial_visit((0, 0), cell)

    visited = set(parent.individual_map.visited_cell_set())
    assert visited == set(_semantic_minicells(legit_cell))
    for semantic in (GOAL_MOTOR, KEY_MOTOR, DOOR_MOTOR):
        assert not any(parent.individual_map.knows(mc) for mc in _semantic_minicells(semantic))
        assert not any(mc in visited for mc in _semantic_minicells(semantic))

    # Registros ANTIGOS (pré-correção) com minicélulas NÃO-centrais do
    # quartinho: a herança os exclui — é a defesa em profundidade.
    map_id = parent.spatial_map_id
    legacy = []
    for label, semantic in (("b", GOAL_MOTOR), ("key", KEY_MOTOR), ("door", DOOR_MOTOR)):
        corner = (semantic[0] * 10, semantic[1] * 10)  # canto, não o centro
        legacy.append(InheritedKnowledge(
            record_id=f"old-{label}",
            knowledge_key=f"spatial-cell:{map_id}:default:{corner[0]}:{corner[1]}",
            kind="spatial-cell",
            payload={"map_id": map_id, "cell": {"x": corner[0], "y": corner[1]}},
            original_source_id="ancestral-antigo",
        ))
    legit_minicell = (LEGIT_MOTOR[0] * 10 + 5, LEGIT_MOTOR[1] * 10 + 5)
    legit_record = InheritedKnowledge(
        record_id="old-legit",
        knowledge_key=f"spatial-cell:{map_id}:default:{legit_minicell[0]}:{legit_minicell[1]}",
        kind="spatial-cell",
        payload={"map_id": map_id, "cell": {"x": legit_minicell[0], "y": legit_minicell[1]}},
        original_source_id="ancestral-antigo",
    )
    parent.inherited_knowledge = tuple(legacy) + (legit_record,)

    summary, records = build_inherited_map_records(parent, parent_id="parent-001")
    assert summary["secret_cells_excluded"] == 3
    assert summary["map_cells"] == 100  # as 100 minicélulas da célula (5, 5)
    record_cells = {
        (int(record.payload["cell"]["x"]), int(record.payload["cell"]["y"]))
        for record in records
        if isinstance(record.payload.get("cell"), dict)
    }
    assert record_cells == set(_semantic_minicells(legit_cell))

    # O filho nasce sem NENHUMA minicélula das células secretas — nem
    # a forma — e COM a célula legítima (origem "memory").
    child = EpisodeRunner(
        phase, SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id="child-001",
    )
    transfer_inheritance(
        SimpleNamespace(member_id="parent-001", episode=parent),
        SimpleNamespace(member_id="child-001", episode=child),
    )
    child_map = child.individual_map  # semeia a herança
    for semantic in (GOAL_MOTOR, KEY_MOTOR, DOOR_MOTOR):
        assert not any(child_map.knows(mc) for mc in _semantic_minicells(semantic))
    assert all(child_map.knows(mc) for mc in _semantic_minicells(legit_cell))
    assert child_map.origin(legit_minicell) == "memory"


def test_secret_gate_blocks_any_minicell_of_each_target():
    """(b) O portão de segredo é semântico em TODOS os pontos de
    entrada: visita, partilha explícita e filtro de registros."""
    phase, _info = build_phase()
    parent = EpisodeRunner(
        phase, SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id="parent-001",
    )
    secret = set(parent._secret_cells())
    assert len(secret) == 3  # B, chave, porta — uma minicélula cada

    for semantic in (GOAL_MOTOR, KEY_MOTOR, DOOR_MOTOR):
        corner = (semantic[0] * 10, semantic[1] * 10)
        center = (semantic[0] * 10 + 5, semantic[1] * 10 + 5)
        # Partilha explícita de qualquer minicélula do quartinho: erro.
        for cell in (corner, center):
            with pytest.raises(ValueError, match="secreta"):
                parent.record_world_observation(
                    cell_x=cell[0], cell_y=cell[1], attributes={"observed": True},
                )
        # Filtro de registros: a minicélula de canto (legado) é secreta.
        assert _payload_cell_is_secret(
            {"cell": {"x": corner[0], "y": corner[1]}}, frozenset(secret),
        )
        # ...e o registro semântico (aceite via chat) da célula também.
        assert _payload_cell_is_secret(
            {"cell": {"x": semantic[0], "y": semantic[1]}, "frame": "semantic"},
            frozenset(secret),
            knowledge_key=f"spatial-cell:m:default:semantic:{semantic[0]}:{semantic[1]}",
        )

    # Uma célula legítima passa em todos os portões.
    assert not _payload_cell_is_secret(
        {"cell": {"x": 55, "y": 55}}, frozenset(secret),
    )
    with pytest.raises(RuntimeError, match="não está conectada"):
        parent.record_world_observation(
            cell_x=55, cell_y=55, attributes={"observed": True},
        )


# ----------------------------------------------------------------- H-G8

def test_secret_offer_is_refused_and_never_becomes_neural_input(tmp_path):
    """(H-G8) A oferta da célula semântica de B é recusada no aceite
    e nunca vira entrada neural — nos três pontos da defesa."""
    phase = create_single_goal_400_phase()
    b_semantic = minicell_to_grid_cell((3000, 2000))  # B em (300, 200)
    assert b_semantic == (300, 200)
    runner = EpisodeRunner(phase, SimulationConfig())
    runner.spatial_chat_decision_enabled = True
    runner.spatial_chat_enriched_enabled = True
    runner._pending_collective_map_messages[1] = _offer(1, *b_semantic)
    assert runner._first_offer_without_secret() is None
    assert runner._spatial_chat_decision_features() == (0.0, 0.0, 0.0)
    assert runner._spatial_offer_context_features()[0] == 0.0
    assert runner.accept_collective_map_message(1) is False
    assert 1 in runner._pending_collective_map_messages


def test_pull_skips_validated_offer_of_secret_cell(tmp_path):
    """(H-G8) Mesmo com a célula secreta validada no coletivo (só
    possível por escrita direta — o relato a bloqueia), o puxão de
    ofertas em vida NÃO a entrega ao vivo."""
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id="test-h-g8-pull"
    )
    phase = create_single_goal_400_phase()
    b_semantic = (300, 200)
    for individual_id, episode_id in (("individual-A", "ep-a"), ("individual-B", "ep-b")):
        collective.classify_and_record(
            "spatial-cell:300:200", phase_id=phase.phase_id,
            phase_revision=phase.revision, individual_id=individual_id,
            generation=0, episode_id=episode_id, tick=1,
            context_id="ctx", metadata=_metadata(b_semantic),
            spatial_cell=b_semantic,
        )
    assert collective.validated_spatial_offers(
        phase_id=phase.phase_id, phase_revision=phase.revision,
        authorization=AUTH,
    )

    receiver = EpisodeRunner(phase, SimulationConfig(), individual_id="receiver")
    receiver.collective_memory = collective
    receiver._pull_validated_map_offers()
    assert receiver.pending_collective_map_messages() == ()
