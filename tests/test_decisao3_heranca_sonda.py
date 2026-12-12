"""Sondas da HERANÇA DE LINHAGEM — decisão 3 (H-G3 / D8). Caracterização.

Estado atual pinado aqui (HEAD aff47511; proposta decisão 3, §1/§7.1):
``transfer_inheritance`` transporta visitas próprias + cadeia de
herdados + paredes inferidas + habilidades validadas/refutadas. Tudo o
resto que o pai aprendeu em vida por via social (aceites via chat) ou
como identidade tipada (marcos) MORRE com ele.

O que cada teste prova:

- o que viaja: visita própria (1 célula), paredes inferidas legítimas,
  habilidades validadas/refutadas (via ``breed_replacement``);
- o que morre: as 100 minicélulas de um aceite via chat (origem
  ``"chat"``), os marcos DOOR/KEY/GOAL (todos os tipos — incluindo a
  porta, D8), e nenhum registo de marco viaja no ``inherited_knowledge``;
- a cadeia acumula o que viaja (neto recebe a visita do avô) e continua
  sem o que morre (o aceite e os marcos não reaparecem no neto);
- o portão de segredo continua a excluir registos herdados antigos de
  células secretas — incluindo um registo em quadro semântico.

Nada aqui muda código de produção nem testes existentes. Quando a
decisão 3 chegar, estes testes DEVEM ser atualizados para afirmar o
que passa a viajar (e só isso).
"""

from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import (
    LANDMARK_DOOR,
    LANDMARK_GOAL,
    LANDMARK_KEY,
    EpisodeRunner,
)
from neural_link_game.engine.individual_map import ORIGIN_CHAT
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.inheritance import (
    build_inherited_map_records,
    transfer_inheritance,
)
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.key_door_teleport_12x12 import build_phase
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.population_memory import InheritedKnowledge

# Quadro do MOTOR da fase 12x12 (como em test_chat_vivos_h_g1_h_g2.py).
GOAL_MOTOR = (11, 0)   # B
KEY_MOTOR = (6, 5)     # chave
DOOR_MOTOR = (10, 0)   # porta
LEGIT_MOTOR = (5, 5)   # célula legítima, sem nenhuma entidade
CHAT_MOTOR = (4, 4)    # célula legítima, só conhecida via chat


def _parent_with_knowledge():
    """Pai com tudo o que a linhagem podia transportar — e não transporta."""
    phase, _info = build_phase()
    parent = EpisodeRunner(phase, SimulationConfig())
    # Visita própria legítima (viaja): a minicélula (50, 50) — o 2.º
    # argumento de ``_record_spatial_visit`` é a célula visitada.
    parent._record_spatial_visit((0, 0), (50, 50))
    # Aceite via chat: as 100 minicélulas de (4, 4), origem "chat" (morre).
    parent._seed_semantic_cell(CHAT_MOTOR, origin=ORIGIN_CHAT)
    # Parede inferida legítima (viaja, H-G10).
    parent.individual_map.add_wall((3, 0))
    # Marcos de experiência própria (morrem — D8 para a porta).
    parent.individual_map.add_landmark(DOOR_MOTOR, LANDMARK_DOOR)
    parent.individual_map.add_landmark(KEY_MOTOR, LANDMARK_KEY)
    parent.individual_map.add_landmark(GOAL_MOTOR, LANDMARK_GOAL)
    return phase, parent


def _chat_minicells(cell):
    return [
        (mx, my)
        for mx in range(cell[0] * 10, (cell[0] + 1) * 10)
        for my in range(cell[1] * 10, (cell[1] + 1) * 10)
    ]


def test_inheritance_carries_visit_and_wall_but_not_chat_cells(tmp_path):
    """O que viaja vs. o que morre, no mapa: visita sim, chat não."""
    phase, parent = _parent_with_knowledge()
    assert parent.individual_map.origin((40, 40)) == "chat"
    assert len(parent.individual_map.visited_cell_set()) == 1

    child = EpisodeRunner(phase, SimulationConfig())
    summary = transfer_inheritance(
        SimpleNamespace(member_id="pai", episode=parent),
        SimpleNamespace(member_id="filho", episode=child),
    )

    assert summary["map_cells"] == 1
    assert summary["map_cells_from_parent_visits"] == 1
    assert summary["map_cells_carried_forward"] == 0
    assert summary["inherited_walls_from_parent"] == 1
    assert summary["secret_cells_excluded"] == 0

    keys = {
        record.knowledge_key for record in child.inherited_knowledge
    }
    assert keys == {
        f"spatial-cell:{parent.spatial_map_id}:default:50:50",
        f"inferred-wall:{parent.spatial_map_id}:default:3:0",
    }
    # A célula de chat não viaja em nenhuma forma: nem registo, nem
    # minicélula conhecida no mapa do filho.
    assert not any(":4:4" in key for key in keys)
    assert child.individual_map.origin((40, 40)) is None
    assert not any(
        child.individual_map.knows(cell) for cell in _chat_minicells(CHAT_MOTOR)
    )
    # A visita viaja como registo E já está semeada no mapa do filho:
    # o mapa do filho já nasce semeado na construção do episódio, por
    # isso ``transfer_inheritance`` semeia os registos novos de imediato
    # (ramo ``_individual_map_seeded`` de ``transfer_inheritance``).
    assert child.individual_map.origin((50, 50)) == "memory"
    child._ensure_individual_map_seeded()  # one-shot: segunda chamada é no-op
    assert child.individual_map.origin((50, 50)) == "memory"
    assert child.individual_map.origin((40, 40)) is None


def test_inheritance_drops_every_landmark_kind(tmp_path):
    """Marcos morrem todos: DOOR (D8), KEY e GOAL — nenhum registo viaja."""
    phase, parent = _parent_with_knowledge()
    assert parent.individual_map.landmarks() == {
        DOOR_MOTOR: LANDMARK_DOOR,
        KEY_MOTOR: LANDMARK_KEY,
        GOAL_MOTOR: LANDMARK_GOAL,
    }

    child = EpisodeRunner(phase, SimulationConfig())
    transfer_inheritance(
        SimpleNamespace(member_id="pai", episode=parent),
        SimpleNamespace(member_id="filho", episode=child),
    )

    assert child.individual_map.landmarks() == {}
    assert not any(
        getattr(record, "kind", None) == "landmark"
        for record in child.inherited_knowledge
    )
    # Nenhum registo herdado menciona as células dos marcos.
    blob = " ".join(
        str(record.knowledge_key) for record in child.inherited_knowledge
    )
    assert "10:0" not in blob and "6:5" not in blob and "11:0" not in blob


def test_inheritance_chain_carries_visit_but_never_chat_or_landmarks(tmp_path):
    """A cadeia acumula o que viaja; o que morre não reaparece no neto."""
    phase, parent = _parent_with_knowledge()
    child = EpisodeRunner(phase, SimulationConfig())
    transfer_inheritance(
        SimpleNamespace(member_id="pai", episode=parent),
        SimpleNamespace(member_id="filho", episode=child),
    )
    # O filho semeia o que herdou e vive: a visita passa a ser "sua"
    # para efeitos de cadeia (o registo herdado é a fonte que acumula).
    summary, _records = build_inherited_map_records(child, parent_id="filho")
    assert summary["map_cells"] == 1
    assert summary["map_cells_carried_forward"] == 1
    assert summary["map_cells_from_parent_visits"] == 0

    grandchild = EpisodeRunner(phase, SimulationConfig())
    transfer_inheritance(
        SimpleNamespace(member_id="filho", episode=child),
        SimpleNamespace(member_id="neto", episode=grandchild),
    )
    assert grandchild.individual_map.landmarks() == {}
    assert not any(
        ":4:4" in str(record.knowledge_key)
        for record in grandchild.inherited_knowledge
    )
    assert {
        record.knowledge_key for record in grandchild.inherited_knowledge
    } == {
        f"spatial-cell:{parent.spatial_map_id}:default:50:50",
        f"inferred-wall:{parent.spatial_map_id}:default:3:0",
    }


def test_inheritance_secret_gate_still_excludes_semantic_records(tmp_path):
    """Portão de segredo: registos antigos de B/chave/porta não viajam.

    Inclui um registo em quadro SEMÂNTICO (``...:semantic:11:0`` — a
    forma que um aceite via chat teria): comparado diretamente com as
    células secretas, também é excluído.
    """
    phase, parent = _parent_with_knowledge()
    map_id = parent.spatial_map_id
    legacy = []
    for label, semantic in (("b", GOAL_MOTOR), ("key", KEY_MOTOR), ("door", DOOR_MOTOR)):
        corner = (semantic[0] * 10, semantic[1] * 10)
        legacy.append(InheritedKnowledge(
            record_id=f"old-{label}",
            knowledge_key=f"spatial-cell:{map_id}:default:{corner[0]}:{corner[1]}",
            kind="spatial-cell",
            payload={"map_id": map_id, "cell": {"x": corner[0], "y": corner[1]}},
            original_source_id="ancestral-antigo",
        ))
    legacy.append(InheritedKnowledge(
        record_id="old-chat-b",
        knowledge_key=f"spatial-cell:{map_id}:default:semantic:11:0",
        kind="spatial-cell",
        payload={"map_id": map_id, "cell": {"x": 11, "y": 0}},
        original_source_id="ancestral-antigo",
    ))
    parent.inherited_knowledge = tuple(legacy)

    summary, records = build_inherited_map_records(parent, parent_id="pai")
    assert summary["secret_cells_excluded"] == 4
    assert summary["map_cells"] == 1  # só a visita legítima (5, 5)
    blob = " ".join(str(record.knowledge_key) for record in records)
    assert "11:0" not in blob and "6:5" not in blob and "10:0" not in blob


# ---- habilidades: o que viaja (controlo positivo, via breed_replacement) -----


def _validate_skill(repo, observation, action, *, individual_id):
    for _ in range(3):
        repo.record_outcome(
            observation=observation, action=action, reward=0.0,
            individual_id=individual_id,
            consequences=("cell.new_for_individual",),
        )


def _refute_skill(repo, observation, action, *, individual_id, failures=5):
    repo.record_outcome(
        observation=observation, action=action, reward=0.0,
        individual_id=individual_id,
        consequences=("cell.new_for_individual",),
    )
    for _ in range(failures):
        repo.record_outcome(
            observation=observation, action=action, reward=-1.0,
            individual_id=individual_id,
            consequences=("collision.resolved",),
        )


def test_inheritance_via_breeding_carries_skills_but_not_landmarks(tmp_path):
    """Via ``breed_replacement`` (caminho temporal): habilidades viajam.

    O mesmo ``transfer_inheritance`` corre nos dois caminhos (``breed``
    e ``breed_replacement``); aqui pinam-se as habilidades + a morte
    dos marcos no caminho temporal.
    """
    population = PopulationFactory().create(
        create_single_goal_400_phase(), population_size=1, seed=7,
        experiment_id="decisao3-sonda",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    episode = parent.episode
    base = episode.observe()[:episode.semantic_memory_base_size]
    _validate_skill(
        episode.learning_memory, base, (0.5, 0.0), individual_id=parent.member_id,
    )
    _refute_skill(
        episode.learning_memory, base, (-0.5, 0.0), individual_id=parent.member_id,
    )
    assert len(episode.learning_memory.validated_skills()) >= 1
    assert len(episode.learning_memory.refuted_skills()) >= 1
    episode._record_spatial_visit((0, 0), (50, 50))
    episode.individual_map.add_landmark((3, 3), LANDMARK_DOOR)
    parent_cells = set(episode.individual_map.visited_cell_set())

    child = PopulationBreeder().breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    born = child.history[0]
    assert born["event"] == "born"
    inheritance = born["inheritance"]
    assert inheritance["map_cells"] == len(parent_cells)
    assert inheritance["validated_skills"] >= 1
    assert inheritance["refuted_skills"] >= 1
    assert inheritance["skills_skipped"] is None
    assert len(child.episode.learning_memory.validated_skills()) >= 1
    assert len(child.episode.learning_memory.refuted_skills()) >= 1
    assert child.episode.individual_map.landmarks() == {}
    assert child.episode.individual_map.walls() == frozenset()
