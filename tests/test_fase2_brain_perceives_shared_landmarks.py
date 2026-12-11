"""Fase 2 — o cérebro percebe e utiliza os marcos compartilhados.

O teste portado do re-run (``test_shared_locations.py``) prova que a
localização validada é semeada no mapa do recém-nascido, mas para no
``individual_map.knows()``: nenhuma asserção sobre o TIPO do marco, nenhuma
sobre o bloco de 12 features de rota, e o ``decide()`` real com o sensor
tipado ligado nunca é exercitado (o teste "nada força" usava observação de
54 entradas, antes de ``route_planning`` ser sempre ligado em 2026-12-11).

Estes testes fecham o percurso exigido por Alexandre: conhecimento
coletivo → leitura → sensor tipado → percepção pelo cérebro. O marco
compartilhado só chega ao cérebro pelo bloco de rota (``landmark_features``
só é lido por ``_route_features``, que só entra na observação com
``route_planning_enabled``), por isso todos os testes aqui ligam a rota.

A prova de utilização é causal e isolada: o episódio COM o marco e o
episódio controle têm o MESMO cérebro (mesma seed), as MESMAS células
conhecidas (a célula é semeada nos dois — num, com o marco tipado; no
outro, só conhecida) e a observação difere SOMENTE dentro do bloco de
rota (índices 54–65). Se o ``decide()`` real muda, a única causa possível
é o sensor tipado.
"""

from __future__ import annotations

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.route_planning import ROUTE_FEATURE_COUNT
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.key_door_teleport_12x12 import (
    ENEMY_ENTITY_IDS,
    EXPERIMENT_ID,
    TELEPORTER_ENTITY_IDS,
    TRAP_ENTITY_IDS,
    build_phase,
)
from neural_link_game.engine.spatial_grid import minicell_to_grid_cell, world_to_cell
from neural_link_game.memory.collective_memory import CollectiveMemory

AUTH = issue_evaluator_authorization()
PHASE_ID = "key-door-teleport-12x12"
REVISION = 1
KEY_DISCOVERY_ID = f"item-collected:{PHASE_ID}:{REVISION}:gold-key"
KEY_CELL = (6, 5)
METADATA = {
    "state": [0.0] * 5,
    "action": [0.5, 0.0],
    "consequence": {"event": "test", "tick": 5},
}


def _validate_two_sources(collective, discovery_id, **kwargs):
    """Duas fontes distintas relatam a mesma descoberta (valida o registro)."""
    for individual_id, context_id in (("agent-1", "ctx-a"), ("agent-2", "ctx-b")):
        collective.classify_and_record(
            discovery_id, phase_id=PHASE_ID, phase_revision=REVISION,
            individual_id=individual_id, generation=0,
            episode_id=f"ep-{individual_id}", tick=5,
            context_id=context_id, metadata=dict(METADATA), **kwargs,
        )


def _member(tmp_path, seed, *, collective=None):
    """Membro da factory com rota ligada (sensor tipado no cérebro)."""
    phase, _info = build_phase()
    population = PopulationFactory().create(
        phase, population_size=1, seed=seed, experiment_id=EXPERIMENT_ID,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_learning=True, spatial_chat_decision=True,
        route_planning=True, learning_memory_dir=tmp_path / f"learning-{seed}",
    )
    episode = population.members[0].episode
    if collective is not None:
        episode.discovery_classifier = collective.classify_and_record
        episode.discovery_validation_checker = collective.is_validated
        episode.collective_memory = collective
    return episode


def _route_block(episode):
    observation = episode.observe()
    assert len(observation) == 66  # 54 base + 12 de rota
    return observation, tuple(observation[-ROUTE_FEATURE_COUNT:])


def _semantic_cell(phase, entity_id):
    for entity in phase.entities:
        if entity.entity_id == entity_id:
            return minicell_to_grid_cell(
                world_to_cell(
                    entity.transform.position.x, entity.transform.position.y
                )
            )
    raise AssertionError(f"entidade {entity_id} não encontrada na fase")


# ------------------------------------------------------------ chave: sensor


def test_shared_key_landmark_reaches_typed_sensor(tmp_path):
    """Chave validada vira marco KEY tipado, com rota própria até ela.

    O recém-nascido (sem visitas) nasce com o marco KEY em (6, 5): a
    feature de marco no setor SE (índice 7) é +0,3 (peso 0,6 atenuado
    pela distância) e a rota existe, com alvo KEY e waypoint para o
    leste. Sem validação, o bloco de 12 é todo zero.
    """
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id=EXPERIMENT_ID
    )
    _validate_two_sources(collective, KEY_DISCOVERY_ID, spatial_cell=KEY_CELL)
    assert collective.validated_discovery_location(
        discovery_id=KEY_DISCOVERY_ID, phase_id=PHASE_ID,
        phase_revision=REVISION, authorization=AUTH,
    ) == KEY_CELL

    episode = _member(tmp_path, seed=7, collective=collective)
    observation, block = _route_block(episode)
    landmark_values, route_values = block[:8], block[8:]
    assert episode.individual_map.landmark_kind(KEY_CELL) == "key"
    assert episode.individual_map.visits(
        (KEY_CELL[0] * 10 + 5, KEY_CELL[1] * 10 + 5)
    ) == 0  # conhecido, não visitado
    route = episode._current_route()
    assert route is not None
    assert route.target_kind == "key"
    assert route.target_cell == KEY_CELL
    assert landmark_values[7] == pytest.approx(0.3, abs=0.05)
    assert all(v == 0.0 for i, v in enumerate(landmark_values) if i != 7)
    assert route_values[0] == 1.0  # tem rota
    assert route_values[1] == pytest.approx(1.0)  # waypoint para o leste
    assert route_values[2] == pytest.approx(0.0)
    assert 0.0 < route_values[3] <= 1.0

    # Controle: sem validação, nada no sensor tipado.
    empty = CollectiveMemory(
        tmp_path / "empty.sqlite3", experiment_id=EXPERIMENT_ID
    )
    control = _member(tmp_path, seed=7, collective=empty)
    _, control_block = _route_block(control)
    assert control_block == (0.0,) * ROUTE_FEATURE_COUNT
    assert control.individual_map.landmark_kind(KEY_CELL) is None
    assert control._current_route() is None


# ------------------------------------------------------------ chave: cérebro


def test_real_brain_decide_uses_shared_key_landmark(tmp_path):
    """O cérebro REAL muda a decisão por causa do marco compartilhado.

    Mesmo cérebro (mesma seed), mesmas células conhecidas: a única
    diferença na observação está dentro do bloco de rota (o marco KEY
    tipado + a proposta de rota). Se ``decide()`` muda, a causa é o
    sensor tipado — não o mapa, não o cérebro, não o acaso. Varrem-se
    seeds até o primeiro cérebro sensível ao sensor; a decisão continua
    sendo do cérebro, a varredura só escolhe qual observar.
    """
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id=EXPERIMENT_ID
    )
    _validate_two_sources(collective, KEY_DISCOVERY_ID, spatial_cell=KEY_CELL)

    sensitive_seed = None
    for seed in range(8):
        with_landmark = _member(tmp_path, seed, collective=collective)
        observation = with_landmark.observe()
        assert with_landmark.individual_map.landmark_kind(KEY_CELL) == "key"

        # Controle: mesma seed, mesma célula conhecida, SEM o marco.
        control = _member(tmp_path, seed)
        control._seed_semantic_cell(KEY_CELL)  # 100 minicélulas, sem marco
        control_observation = control.observe()
        assert control.individual_map.landmark_kind(KEY_CELL) is None

        diff = [
            i for i, (a, b) in enumerate(zip(observation, control_observation))
            if abs(a - b) > 1e-9
        ]
        # A única diferença está no bloco de rota (índices 54–65).
        assert diff, f"seed {seed}: o marco não chegou à observação"
        assert all(54 <= i < 66 for i in diff), f"seed {seed}: diff fora do bloco de rota: {diff}"

        action_with = with_landmark.decide(observation)
        action_without = control.decide(control_observation)
        if action_with != action_without:
            sensitive_seed = seed
            break
    assert sensitive_seed is not None, (
        "nenhum cérebro real da factory (seeds 0-7) mudou a decisão "
        "com o marco compartilhado de chave"
    )


# ------------------------------------------------------------ inimigo: ameaça


def test_shared_enemy_landmark_is_perceived_as_threat(tmp_path):
    """Inimigo validado vira marco ENEMY tipado, com peso negativo.

    O marco ENEMY aparece no sensor como valor negativo (peso −1,0
    atenuado) — o cérebro percebe a ameaça, não um alvo: não há rota
    para o inimigo (nunca é alvo de rota). E a decisão real muda em
    relação ao controle com a mesma célula conhecida sem o marco.
    """
    enemy_id = ENEMY_ENTITY_IDS[0]
    enemy_cell = (6, 7)
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id=EXPERIMENT_ID
    )
    _validate_two_sources(
        collective, f"enemy-found:{PHASE_ID}:{REVISION}:{enemy_id}",
        spatial_cell=enemy_cell,
    )
    assert collective.validated_discovery_location(
        discovery_id=f"enemy-found:{PHASE_ID}:{REVISION}:{enemy_id}",
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    ) == enemy_cell

    episode = _member(tmp_path, seed=7, collective=collective)
    _, block = _route_block(episode)
    landmark_values, route_values = block[:8], block[8:]
    assert episode.individual_map.landmark_kind(enemy_cell) == "enemy"
    assert episode._current_route() is None  # inimigo nunca é alvo de rota
    assert route_values == (0.0, 0.0, 0.0, 0.0)
    nonzero = [v for v in landmark_values if v != 0.0]
    assert len(nonzero) == 1
    assert nonzero[0] < 0.0  # peso negativo: ameaça, não atração
    assert nonzero[0] == pytest.approx(-0.575, abs=0.05)

    control = _member(tmp_path, seed=7)
    control._seed_semantic_cell(enemy_cell)
    control_observation = control.observe()
    observation = episode.observe()
    diff = [
        i for i, (a, b) in enumerate(zip(observation, control_observation))
        if abs(a - b) > 1e-9
    ]
    assert diff and all(54 <= i < 66 for i in diff)
    assert episode.decide(observation) != control.decide(control_observation)


# ------------------------------------------------- armadilha + teleporte


def test_shared_trap_and_teleport_landmarks_are_typed(tmp_path):
    """Armadilha e teleporte validados viram marcos TRAP e TELEPORT tipados.

    A armadilha aparece com peso negativo (−0,6 atenuado) e os dois pads
    do teleporte com peso positivo pequeno (+0,15 atenuado). Nenhum dos
    dois é alvo de rota (não há rota proposta), mas o TIPO chega ao
    sensor: o cérebro distingue armadilha de teleporte pelo sinal e
    pela magnitude, não só pela posição.
    """
    phase, _info = build_phase()
    trap_id = TRAP_ENTITY_IDS[0]
    trap_cell = _semantic_cell(phase, trap_id)
    collective = CollectiveMemory(
        tmp_path / "collective.sqlite3", experiment_id=EXPERIMENT_ID
    )
    _validate_two_sources(
        collective, f"trap-found:{PHASE_ID}:{REVISION}:{trap_id}",
        spatial_cell=trap_cell,
    )
    _validate_two_sources(
        collective,
        f"teleporter-link:{PHASE_ID}:{REVISION}:block-0009-block-0010",
        spatial_link=((10, 7), (1, 3)),
    )
    assert collective.validated_discovery_location(
        discovery_id=f"trap-found:{PHASE_ID}:{REVISION}:{trap_id}",
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    ) == trap_cell
    links = collective.validated_teleporter_links(
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    )
    assert len(links) == 1
    assert set(links[0]) == {(10, 7), (1, 3)}

    episode = _member(tmp_path, seed=7, collective=collective)
    _, block = _route_block(episode)
    landmark_values, route_values = block[:8], block[8:]
    assert episode.individual_map.landmark_kind(trap_cell) == "trap"
    assert episode.individual_map.landmark_kind((10, 7)) == "teleport"
    assert episode.individual_map.landmark_kind((1, 3)) == "teleport"
    assert episode._current_route() is None  # armadilha/teleporte não são alvo
    assert route_values == (0.0, 0.0, 0.0, 0.0)
    assert any(v < 0.0 for v in landmark_values)  # armadilha: repulsão
    assert any(0.0 < v < 0.2 for v in landmark_values)  # teleporte: +0,15 atenuado
    # Valores exatos do sensor (aritmética independente: peso × atenuação
    # pela distância): armadilha −0,284 no setor SE (índice 7); pads
    # +0,055 (leste, índice 0) e +0,079 (índice 6); o resto é zero.
    assert landmark_values[7] == pytest.approx(-0.284, abs=0.01)
    assert landmark_values[0] == pytest.approx(0.055, abs=0.01)
    assert landmark_values[6] == pytest.approx(0.079, abs=0.01)
    assert all(
        v == 0.0 for i, v in enumerate(landmark_values) if i not in (0, 6, 7)
    )

    # O cérebro real também percebe armadilha/teleporte: mesma seed,
    # mesmas células conhecidas sem os marcos, decisão diferente.
    control = _member(tmp_path, seed=7)
    control._seed_semantic_cell(trap_cell)
    control._seed_semantic_cell((10, 7))
    control._seed_semantic_cell((1, 3))
    control_observation = control.observe()
    observation = episode.observe()
    diff = [
        i for i, (a, b) in enumerate(zip(observation, control_observation))
        if abs(a - b) > 1e-9
    ]
    assert diff and all(54 <= i < 66 for i in diff)
    assert episode.decide(observation) != control.decide(control_observation)
