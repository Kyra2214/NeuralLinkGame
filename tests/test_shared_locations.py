"""Localizações compartilhadas: chave, inimigo, armadilha, teleporte (e B).

Decisão do usuário (2026-12-10): todo o aprendizado é compartilhado.
Quando alguém descobre a chave, um inimigo, uma armadilha ou um
teleporte, a localização (e, no teleporte, a ligação entre os pads)
entra no conhecimento compartilhado como a célula de B entra — como
informação validada por duas fontes, sem rota, sem direção, sem vetor,
sem comando. Cada indivíduo recebe a informação e decide o que fazer.

Estes testes provam, por tipo: (a) a localização validada é semeada no
mapa do recém-nascido (origem "memory", 0 visitas); (b) nada força o
comportamento — a decisão continua sendo a do cérebro.
"""

from __future__ import annotations

import json
from math import hypot

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.spatial_grid import minicell_to_grid_cell, world_to_cell
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.key_door_teleport_12x12 import (
    ENEMY_ENTITY_IDS,
    EXPERIMENT_ID,
    KEY_ENTITY_ID,
    TELEPORTER_ENTITY_IDS,
    TRAP_ENTITY_IDS,
    build_phase,
)
from neural_link_game.memory.collective_memory import CollectiveMemory

AUTH = issue_evaluator_authorization()
PHASE_ID = "key-door-teleport-12x12"
REVISION = 1
KEY_DISCOVERY_ID = f"item-collected:{PHASE_ID}:{REVISION}:gold-key"
METADATA = {
    "state": [0.0] * 5,
    "action": [0.5, 0.0],
    "consequence": {"event": "test", "tick": 5},
}


def _runner(phase, individual_id="test-agent") -> EpisodeRunner:
    return EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id=individual_id,
    )


def _wire_collective(runner, collective) -> None:
    runner.discovery_classifier = collective.classify_and_record
    runner.discovery_validation_checker = collective.is_validated
    runner.collective_memory = collective


def _place(runner, position) -> None:
    runner.agent.transform = Transform2D(
        position=position,
        rotation_radians=runner.agent.transform.rotation_radians,
        scale=runner.agent.transform.scale,
    )
    body = runner.agent.components.try_get(PhysicsBody)
    if body is not None:
        body.velocity = Vector2()
        body.acceleration = Vector2()


def _drive(runner, target, max_steps=400) -> int:
    """Guia o agente até perto do alvo; devolve os passos usados."""
    for step in range(max_steps):
        if runner.status != "running":
            return step
        offset = target - runner.agent.transform.position
        if hypot(offset.x, offset.y) < 0.15:
            return step
        magnitude = hypot(offset.x, offset.y)
        runner.step((offset.x / magnitude, offset.y / magnitude))
    return max_steps


def _semantic_cell(phase, entity_id):
    """Célula semântica (quadro do motor) de uma entidade da fase."""
    for entity in phase.entities:
        if entity.entity_id == entity_id:
            return minicell_to_grid_cell(
                world_to_cell(
                    entity.transform.position.x, entity.transform.position.y
                )
            )
    raise AssertionError(f"entidade {entity_id} não encontrada na fase")


def _minicell_center(semantic_cell):
    """Minicélula central de uma célula semântica."""
    return (semantic_cell[0] * 10 + 5, semantic_cell[1] * 10 + 5)


def _collective(tmp_path):
    return CollectiveMemory(tmp_path / "collective.sqlite3", experiment_id=EXPERIMENT_ID)


def _validate_two_sources(collective, discovery_id, *, spatial_cell=None, spatial_link=None):
    """Duas fontes distintas relatam a mesma descoberta (valida o registro).

    Contextos de decisão DIFERENTES: registros de localização são
    globais por identidade — dois descobridores em estados de objetivo
    diferentes validam o MESMO registro.
    """
    for individual_id, context_id in (("agent-1", "ctx-a"), ("agent-2", "ctx-b")):
        collective.classify_and_record(
            discovery_id, phase_id=PHASE_ID, phase_revision=REVISION,
            individual_id=individual_id, generation=0,
            episode_id=f"ep-{individual_id}", tick=5,
            context_id=context_id, metadata=dict(METADATA),
            **({"spatial_cell": spatial_cell} if spatial_cell is not None else {}),
            **({"spatial_link": spatial_link} if spatial_link is not None else {}),
        )


def _newborn_knows(collective, semantic_cell):
    """Recém-nascido com o coletivo ligado: conhece a célula? (origem, visitas)."""
    phase, _info = build_phase()
    newborn = _runner(phase, "agent-3")
    _wire_collective(newborn, collective)
    newborn.observe()
    center = _minicell_center(semantic_cell)
    return (
        newborn.individual_map.knows(center),
        newborn.individual_map.origin(center),
        newborn.individual_map.visits(center),
    )


# ------------------------------------------------------------ chave


def test_key_location_shared_and_seeded(tmp_path):
    """Dois agentes coletam a chave; o terceiro nasce conhecendo a célula dela."""
    collective = _collective(tmp_path)
    phase, _info = build_phase()
    key_cell = _semantic_cell(phase, KEY_ENTITY_ID)
    assert key_cell == (6, 5)  # célula da chave no quadro do motor
    waypoints = [
        Vector2(2.5, 11.5), Vector2(2.5, 9.5), Vector2(6.5, 9.5),
        Vector2(6.5, 5.5),  # chave
    ]
    for individual_id in ("agent-1", "agent-2"):
        phase, _info = build_phase()
        runner = _runner(phase, individual_id)
        _wire_collective(runner, collective)
        for waypoint in waypoints:
            _drive(runner, waypoint)
            if runner.status != "running":
                break
        assert runner.individual_diagnostics()["mission_funnel"][
            "key_collected_tick"
        ] is not None, individual_id
    assert collective.validated_discovery_location(
        discovery_id=KEY_DISCOVERY_ID, phase_id=PHASE_ID,
        phase_revision=REVISION, authorization=AUTH,
    ) == (6, 5)
    knows, origin, visits = _newborn_knows(collective, (6, 5))
    assert knows is True
    assert origin == "memory"
    assert visits == 0  # conhecido, não visitado


def test_key_location_not_shared_before_validation(tmp_path):
    """Uma só fonte não basta: sem validação, o recém-nascido não sabe onde está a chave."""
    collective = _collective(tmp_path)
    collective.classify_and_record(
        KEY_DISCOVERY_ID, phase_id=PHASE_ID, phase_revision=REVISION,
        individual_id="agent-1", generation=0, episode_id="ep-1", tick=5,
        context_id="ctx-a", metadata=dict(METADATA), spatial_cell=(6, 5),
    )
    assert collective.validated_discovery_location(
        discovery_id=KEY_DISCOVERY_ID, phase_id=PHASE_ID,
        phase_revision=REVISION, authorization=AUTH,
    ) is None
    knows, _, _ = _newborn_knows(collective, (6, 5))
    assert knows is False


# ------------------------------------------------------------ inimigo


def test_enemy_last_known_location_shared_and_seeded(tmp_path):
    """Dois agentes veem o mesmo inimigo; o terceiro nasce conhecendo a última localização dele."""
    collective = _collective(tmp_path)
    phase, _info = build_phase()
    enemy_id = ENEMY_ENTITY_IDS[0]
    for individual_id in ("agent-1", "agent-2"):
        phase, _info = build_phase()
        runner = _runner(phase, individual_id)
        _wire_collective(runner, collective)
        for _ in range(10):  # inimigo a <= 8.0 do spawn já no início
            if runner.status != "running":
                break
            runner.step((0.0, 0.0))
    cell = collective.validated_discovery_location(
        discovery_id=f"enemy-found:{PHASE_ID}:{REVISION}:{enemy_id}",
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    )
    assert cell is not None  # última localização conhecida (o inimigo patrulha)
    knows, origin, visits = _newborn_knows(collective, cell)
    assert knows is True
    assert origin == "memory"
    assert visits == 0


def test_enemy_location_updates_to_latest_observation(tmp_path):
    """Inimigos se movem: a célula guardada é a ÚLTIMA observada, não a primeira."""
    collective = _collective(tmp_path)
    discovery_id = f"enemy-found:{PHASE_ID}:{REVISION}:block-0011"
    _validate_two_sources(collective, discovery_id, spatial_cell=(6, 7))
    assert collective.validated_discovery_location(
        discovery_id=discovery_id, phase_id=PHASE_ID,
        phase_revision=REVISION, authorization=AUTH,
    ) == (6, 7)
    # Terceira fonte, noutro contexto: o mesmo registro global é
    # atualizado — a localização é um fato da fase, não do contexto.
    collective.classify_and_record(
        discovery_id, phase_id=PHASE_ID, phase_revision=REVISION,
        individual_id="agent-3", generation=1, episode_id="ep-3", tick=50,
        context_id="ctx-c", metadata=dict(METADATA), spatial_cell=(5, 7),
    )
    assert collective.validated_discovery_location(
        discovery_id=discovery_id, phase_id=PHASE_ID,
        phase_revision=REVISION, authorization=AUTH,
    ) == (5, 7)
    assert collective.is_validated(
        discovery_id, phase_id=PHASE_ID, phase_revision=REVISION,
        context_id="ctx-c",
    ) is True


def test_location_records_are_global_across_decision_contexts(tmp_path):
    """Localização é fato da fase: duas fontes em contextos diferentes validam UM registro."""
    collective = _collective(tmp_path)
    _validate_two_sources(collective, KEY_DISCOVERY_ID, spatial_cell=(6, 5))
    assert collective.is_validated(
        KEY_DISCOVERY_ID, phase_id=PHASE_ID, phase_revision=REVISION,
        context_id="ctx-a",
    ) is True
    assert collective.is_validated(
        KEY_DISCOVERY_ID, phase_id=PHASE_ID, phase_revision=REVISION,
        context_id="ctx-b",
    ) is True
    found = collective.search(
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    )
    assert [item["discovery_id"] for item in found] == [KEY_DISCOVERY_ID]


# ------------------------------------------------------------ armadilha


def test_trap_location_shared_and_seeded(tmp_path):
    """Dois agentes disparam a mesma armadilha; o terceiro nasce conhecendo a célula dela."""
    collective = _collective(tmp_path)
    phase, _info = build_phase()
    trap_id = TRAP_ENTITY_IDS[0]
    trap_cell = _semantic_cell(phase, trap_id)
    trap_pos = Vector2(trap_cell[0] + 0.5, trap_cell[1] + 0.5)
    for individual_id in ("agent-1", "agent-2"):
        phase, _info = build_phase()
        runner = _runner(phase, individual_id)
        _wire_collective(runner, collective)
        _place(runner, Vector2(trap_pos.x, trap_pos.y - 1.0))  # uma célula ao lado
        _drive(runner, trap_pos, max_steps=50)  # pisa na armadilha
        assert runner.status == "running"  # 1.0 de dano não mata
    assert collective.validated_discovery_location(
        discovery_id=f"trap-found:{PHASE_ID}:{REVISION}:{trap_id}",
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    ) == trap_cell
    knows, origin, visits = _newborn_knows(collective, trap_cell)
    assert knows is True
    assert origin == "memory"
    assert visits == 0


# ------------------------------------------------------------ teleporte


def test_teleporter_link_shared_and_seeded(tmp_path):
    """Dois agentes usam o teleporte; o terceiro nasce conhecendo os DOIS pads e a ligação."""
    collective = _collective(tmp_path)
    phase, _info = build_phase()
    pad_a = _semantic_cell(phase, TELEPORTER_ENTITY_IDS[0])
    pad_b = _semantic_cell(phase, TELEPORTER_ENTITY_IDS[1])
    for individual_id in ("agent-1", "agent-2"):
        phase, _info = build_phase()
        runner = _runner(phase, individual_id)
        _wire_collective(runner, collective)
        _place(runner, Vector2(pad_a[0] + 0.5, pad_a[1] + 0.5))
        runner.step((0.0, 0.0))  # teleporta para o outro pad
        assert runner.score_tracker.metrics.teleports_used == 1, individual_id
    links = collective.validated_teleporter_links(
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    )
    assert len(links) == 1
    assert set(links[0]) == {pad_a, pad_b}  # a ligação: os dois pads
    for pad in (pad_a, pad_b):
        knows, origin, visits = _newborn_knows(collective, pad)
        assert knows is True
        assert origin == "memory"
        assert visits == 0


# ------------------------------------------------------------ leitores: segredo


def test_shared_locations_never_leak_in_agent_views(tmp_path):
    """A visão do agente (query_for_agent) e o acervo bruto (search) nunca carregam a célula."""
    collective = _collective(tmp_path)
    _validate_two_sources(collective, KEY_DISCOVERY_ID, spatial_cell=(6, 5))
    _validate_two_sources(
        collective, f"teleporter-link:{PHASE_ID}:{REVISION}:block-0009-block-0010",
        spatial_link=((10, 7), (1, 3)),
    )
    seen = collective.query_for_agent(
        phase_id=PHASE_ID, phase_revision=REVISION, context_id="ctx-a",
    )
    assert "cell" not in str(seen)
    found = collective.search(
        phase_id=PHASE_ID, phase_revision=REVISION, authorization=AUTH,
    )
    assert "cell" not in json.dumps(found)
    with pytest.raises(ValueError):
        collective.validated_discovery_location(
            discovery_id=KEY_DISCOVERY_ID, phase_id=PHASE_ID,
            phase_revision=REVISION,
        )
    with pytest.raises(ValueError):
        collective.validated_teleporter_links(
            phase_id=PHASE_ID, phase_revision=REVISION,
        )


def test_spatial_cell_and_link_cannot_combine(tmp_path):
    collective = _collective(tmp_path)
    with pytest.raises(ValueError):
        collective.classify_and_record(
            KEY_DISCOVERY_ID, phase_id=PHASE_ID, phase_revision=REVISION,
            individual_id="agent-1", generation=0, episode_id="ep-1", tick=5,
            context_id="ctx-a", metadata=dict(METADATA),
            spatial_cell=(6, 5), spatial_link=((6, 5), (1, 3)),
        )


# ------------------------------------------------------------ nada força comportamento


def test_shared_locations_do_not_force_behavior(tmp_path):
    """Informação, não comando: com tudo semeado, decide() devolve a saída do próprio cérebro.

    O recém-nascido nasce sabendo onde estão B, chave, inimigo,
    armadilha e os dois pads — e mesmo assim a ação é exatamente a que
    o cérebro dele computa (nenhum replay, nenhuma substituição por
    memória), e a interface não contém nenhum vetor ou alvo dado: o
    bloco ``route_planning`` é a rota proposta pelo próprio agente.
    """
    collective = _collective(tmp_path)
    _validate_two_sources(
        collective, f"final-point-found:{PHASE_ID}:{REVISION}", spatial_cell=(11, 0),
    )
    _validate_two_sources(collective, KEY_DISCOVERY_ID, spatial_cell=(6, 5))
    _validate_two_sources(
        collective, f"enemy-found:{PHASE_ID}:{REVISION}:block-0011",
        spatial_cell=(6, 7),
    )
    _validate_two_sources(
        collective, f"trap-found:{PHASE_ID}:{REVISION}:block-0014",
        spatial_cell=(8, 7),
    )
    _validate_two_sources(
        collective, f"teleporter-link:{PHASE_ID}:{REVISION}:block-0009-block-0010",
        spatial_link=((10, 7), (1, 3)),
    )
    phase, _info = build_phase()
    population = PopulationFactory().create(
        phase, population_size=1, seed=7, experiment_id=EXPERIMENT_ID,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_learning=True, spatial_chat_decision=True,
        learning_memory_dir=tmp_path / "learning",
    )
    member = population.members[0]
    episode = member.episode
    _wire_collective(episode, collective)
    assert episode.memory_decision_policy is None  # sem replay/substituição
    observation = episode.observe()
    assert len(observation) == 74  # 62 com canal ligado + 12 da rota (sempre ligada)
    # A interface não tem vetor, alvo ou comando: só sensores,
    # decisão de chat (3), mapa (20) e estagnação (4) — mais o bloco
    # ``route_planning`` (12), que é a rota PROPOSTA pelo próprio agente
    # a partir do SEU mapa, não uma rota dada (informação, não comando).
    interface = str(episode.observation_interface())
    for forbidden in ("goal", "vector", "target", "command", "waypoint"):
        assert forbidden not in interface.lower()
    assert "route_planning" in interface.lower()
    # A ação é a do cérebro — com o mapa semeado e sem ele.
    brain_action = tuple(member.brain.forward(observation)[:2])
    assert episode.decide(observation) == brain_action
    assert episode.last_memory_decision is None
