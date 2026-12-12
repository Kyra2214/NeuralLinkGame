"""Fase D — Memória coletiva e herança (missão pós-forense 12×12).

Causa raiz (módulo 02): só os pesos do cérebro atravessavam gerações;
mapa, memória, trajetória e histórico eram zerados no nascimento e
nenhum elo levava o conhecimento à decisão do descendente. A Fase C
ligou o canal dentro da vida; aqui a cadeia entre vidas:

- mapa espacial do pai (visitas próprias + o que ele herdou) semeia o
  mapa do filho com origem "memory" — nunca "own";
- habilidades validadas do pai chegam ao ``LearnedSkillSensor`` do
  filho como contexto (fora do banco: não viram experiência pessoal);
- habilidades refutadas do pai viram evidência negativa semeada (o
  sensor nunca as sugere; o filho precisa superar o saldo herdado);
- placar, rota, trajetória e recompensas NÃO viajam (herança de
  conhecimento ≠ herança de resultados);
- a célula de B (e de qualquer alvo de objetivo) nunca viaja no mapa.

A memória coletiva é o acervo durável por experimento: os testes abaixo
verificam o isolamento por ``experiment_id`` (dois experimentos não se
contaminam) e a recuperação pelo descendente.
"""
from __future__ import annotations

import json
import sqlite3

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.sensors import LearnedSkillSensor, SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.evaluation import PopulationEvaluator
from neural_link_game.evolution.inheritance import (
    build_inherited_map_records,
    transfer_inheritance,
)
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.population_memory import InheritedKnowledge
from neural_link_game.service.grid_phase import build_grid_phase

COLS = ROWS = 8
KEY_ID = "gold-key"


def _build_phase(blocks, *, key_entity_id="block-0001", with_key_objective=True,
                 goal=(7, 7)):
    params = {
        "name": "fase-d",
        "phase_id": "fase-d",
        "cols": COLS,
        "rows": ROWS,
        "start": {"col": 0, "row": 0},
        "goal": {"col": goal[0], "row": goal[1]},
        "blocks": blocks,
    }
    phase, _ = build_grid_phase(params, existing_phase_ids=[])
    objectives = []
    if with_key_objective:
        objectives.append(ObjectiveDefinition(
            "collect-gold-key", ObjectiveKind.COLLECT,
            target_entity_id=key_entity_id, description="Coletar a chave.",
        ))
    objectives.append(ObjectiveDefinition(
        "reach-point-b", ObjectiveKind.REACH, target_entity_id="goal",
        prerequisites=("collect-gold-key",) if with_key_objective else (),
        description="Chegar a B.",
    ))
    phase.objectives = ObjectiveGraph(objectives=objectives)
    return phase


def _open_phase():
    return _build_phase([], with_key_objective=False)


def _key_phase():
    return _build_phase([
        {"type": "key", "col": 4, "row": 4, "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
    ])


def _runner(phase, individual_id="test-agent"):
    return EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id=individual_id,
    )


def _place(runner, position):
    runner.agent.transform = Transform2D(
        position=position,
        rotation_radians=runner.agent.transform.rotation_radians,
        scale=runner.agent.transform.scale,
    )
    body = runner.agent.components.try_get(PhysicsBody)
    if body is not None:
        body.velocity = Vector2()
        body.acceleration = Vector2()
    from collections import deque
    runner._recent_positions = deque([position], maxlen=11)


def _skill_brain(episode, *, skill_action=(0.5, 0.0)):
    """Cérebro determinístico que só lê as entradas de habilidade validada.

    Pesos zero em tudo, exceto: confiança da habilidade -> saída x,
    componente x da ação sugerida -> saída y. Antes de qualquer habilidade
    validar, a ação é (0, 0); depois, é a ação sugerida (via tanh). A
    decisão muda SÓ porque a memória mudou — nenhuma outra entrada influi.
    (Mesmo desenho da Fase C, para comparar pai e filho com o mesmo cérebro.)
    """
    input_size = episode.agent.get_component(SensorSuite).input_size + episode.extra_input_size
    output_size = episode.agent.action_size + episode.extra_output_size
    skill_offset = input_size - episode.extra_input_size - 3
    hidden = [[0.0] * input_size for _ in range(2)]
    hidden[0][skill_offset] = 1.0
    hidden[1][skill_offset + 1] = 1.0
    outputs = [[0.0, 0.0] for _ in range(output_size)]
    outputs[0][0] = 1.0
    outputs[1][1] = 1.0
    return NeuralNetwork(
        NeuralNetworkConfig(
            input_size=input_size, hidden_layers=(2,), output_size=output_size,
        ),
        seed=1,
        weights=[hidden, outputs],
        biases=[[0.0, 0.0], [0.0] * output_size],
        interface=episode.observation_interface(),
    )


def _zero_brain(episode):
    """Cérebro que decide sempre (0, 0): fica parado, sem validar nada."""
    input_size = episode.agent.get_component(SensorSuite).input_size + episode.extra_input_size
    output_size = episode.agent.action_size + episode.extra_output_size
    hidden = [[0.0] * input_size for _ in range(2)]
    outputs = [[0.0, 0.0] for _ in range(output_size)]
    return NeuralNetwork(
        NeuralNetworkConfig(
            input_size=input_size, hidden_layers=(2,), output_size=output_size,
        ),
        seed=2,
        weights=[hidden, outputs],
        biases=[[0.0, 0.0], [0.0] * output_size],
        interface=episode.observation_interface(),
    )


def _wire_skill_only(episode, repo):
    """Fiação mínima (só o sensor de habilidade) para isolar o canal."""
    suite = episode.agent.get_component(SensorSuite)
    base = tuple(suite.sensors)
    suite.sensors = base + (LearnedSkillSensor(repo, base),)
    episode.learning_memory = repo
    episode.semantic_memory_base_size = sum(
        sensor.descriptor.output_size for sensor in base
    )
    return episode.semantic_memory_base_size  # tamanho em VALORES (23)


def _drive(runner, target, max_steps=200):
    """Guia o agente até perto do alvo; devolve os passos usados."""
    from math import hypot

    for step in range(max_steps):
        if runner.status != "running":
            return step
        offset = target - runner.agent.transform.position
        if hypot(offset.x, offset.y) < 0.15:
            return step
        magnitude = hypot(offset.x, offset.y)
        runner.step((offset.x / magnitude, offset.y / magnitude))
    return max_steps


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


def _base_observation(episode):
    return episode.observe()[:episode.semantic_memory_base_size]


# ------------------------------------------------- 1. repositório: exportar/herdar

def test_validated_skills_export_and_inherit_as_context_not_experience(tmp_path):
    """A habilidade validada do pai chega ao sensor do filho, sem virar
    experiência pessoal: fora do banco (stats zerado), sem contar como
    competência própria, com os contribuidores do pai preservados."""
    parent_repo = LearningMemoryRepository(tmp_path / "parent.sqlite3")
    episode = _runner(_open_phase())
    repo = LearningMemoryRepository(tmp_path / "child.sqlite3")
    base_size = _wire_skill_only(episode, repo)
    base = tuple(
        value
        for sensor in episode.agent.get_component(SensorSuite).sensors[:5]
        for value in sensor.read(episode.world, episode.agent_id)
    )
    assert len(base) == base_size
    _validate_skill(parent_repo, base, (0.5, -0.25), individual_id="parent-001")
    assert parent_repo.stats() == {"validated": 1, "candidate": 0, "refuted": 0}

    exported = parent_repo.validated_skills()
    assert len(exported) == 1
    assert exported[0]["status"] == "validated"
    assert json.loads(exported[0]["contributors_json"]) == ["parent-001"]
    assert repo.inherit_validated_skills(exported) == 1
    # Herdar de novo não duplica.
    assert repo.inherit_validated_skills(exported) == 0
    assert len(repo.inherited_skills()) == 1
    assert repo.inherited_skills()[0]["contributors_json"] == '["parent-001"]'
    # Fora do banco: não é experiência pessoal nem competência própria.
    assert repo.stats() == {"validated": 0, "candidate": 0, "refuted": 0}
    assert repo.validated_skill_count("child-001") == 0
    # Mas chega ao sensor como contexto.
    assert episode.observe()[base_size:base_size + 3] == (1.0, 0.5, -0.25)


def test_inherit_validated_skills_rejects_bad_payloads(tmp_path):
    """Carga herdada inválida falha alto, em vez de envenenar a memória."""
    repo = LearningMemoryRepository(tmp_path / "child.sqlite3")
    good = {
        "context_hash": "a" * 64, "action_json": "[0.5, 0.0]",
        "evidence_count": 3, "success_count": 3, "failure_count": 0,
        "reward_sum": 0.0, "contributors_json": '["parent-001"]',
        "status": "validated",
    }
    assert repo.inherit_validated_skills([good]) == 1
    import pytest
    for bad in (
        {**good, "status": "refuted"},  # estado errado para este canal
        {**good, "context_hash": "xyz"},  # não é hash sha256
        {**good, "action_json": "not-json"},
        {**good, "contributors_json": "[1, 2]"},  # contribuidor não é id
    ):
        with pytest.raises(ValueError):
            repo.inherit_validated_skills([bad])


def test_inherited_refuted_skill_is_never_suggested_and_costs_more_to_overcome(tmp_path):
    """EVIDÊNCIA NEGATIVA HERDADA: o sensor nunca sugere a estratégia
    refutada pelo pai, e o filho precisa de 6 sucessos (não 3) para
    validá-la — o saldo herdado (1 sucesso, 5 falhas, +1 falha isolada
    do filho) tem de ser superado. O controle sem herança valida com 3."""
    episode = _runner(_open_phase())
    repo = LearningMemoryRepository(tmp_path / "child.sqlite3")
    base_size = _wire_skill_only(episode, repo)
    base = tuple(
        value
        for sensor in episode.agent.get_component(SensorSuite).sensors[:5]
        for value in sensor.read(episode.world, episode.agent_id)
    )
    parent_repo = LearningMemoryRepository(tmp_path / "parent.sqlite3")
    _refute_skill(parent_repo, base, (0.5, 0.0), individual_id="parent-001", failures=5)
    assert parent_repo.stats() == {"validated": 0, "candidate": 0, "refuted": 1}

    refuted = parent_repo.refuted_skills()
    assert len(refuted) == 1
    assert repo.inherit_refuted_skills(refuted) == 1
    assert repo.stats() == {"validated": 0, "candidate": 0, "refuted": 1}
    # O sensor nunca sugere a estratégia refutada.
    assert episode.observe()[base_size:base_size + 3] == (0.0, 0.0, 0.0)
    # Falha isolada do filho acumula sobre a linha herdada (ela já existe).
    assert repo.record_outcome(
        observation=base, action=(0.5, 0.0), reward=-1.0,
        individual_id="child-001", consequences=("collision.resolved",),
    ) is False
    assert repo.stats()["refuted"] == 1
    # 4 sucessos ainda não bastam: o saldo herdado é (1, 5) e a falha
    # isolada acima o levou a (1, 6) — validar exige sucessos > falhas.
    validated_at = None
    for attempt in range(1, 8):
        if repo.record_outcome(
            observation=base, action=(0.5, 0.0), reward=0.0,
            individual_id="child-001", consequences=("cell.new_for_individual",),
        ):
            validated_at = attempt
            break
    # (1+6, 6): 7 sucessos > 6 falhas — o filho precisa de 6 sucessos,
    # o dobro do controle sem herança (3). A estratégia refutada continua
    # testável, mas não é esquecida.
    assert validated_at == 6
    assert repo.stats()["validated"] == 1


def test_control_without_inheritance_validates_with_three_successes(tmp_path):
    """Controle do teste anterior: sem herança, 3 sucessos validam."""
    repo = LearningMemoryRepository(tmp_path / "control.sqlite3")
    base = (0.1,) * 32  # observação-base sintética (Onda 2, D5.4: 32 entradas)
    validated_at = None
    for attempt in range(1, 5):
        if repo.record_outcome(
            observation=base, action=(0.5, 0.0), reward=0.0,
            individual_id="child-001", consequences=("cell.new_for_individual",),
        ):
            validated_at = attempt
            break
    assert validated_at == 3


# ------------------------------------------------- 2. mapa herdado e segredo

def test_parent_map_never_records_secret_cells_and_inheritance_filters_them():
    """O pai entra numa célula secreta de objetivo e o mapa dele não a
    registra; um registro antigo/importado com essa célula é excluído na
    herança (defesa em profundidade — a visão espacial filtra de novo na
    leitura, por isso nem chegaria ao mapa do filho)."""
    episode = _runner(_key_phase())
    secret = set(episode._secret_cells())
    assert secret  # há células secretas de objetivo nesta fase
    # A célula de B: a secreta cuja célula semântica é a do objetivo REACH.
    # (A célula da chave empurra o agente na física ao entrar — por isso
    # o teste ao vivo mira B, não a chave.)
    from neural_link_game.engine.spatial_grid import minicell_to_grid_cell, world_to_cell
    goal_semantic = set(episode._goal_semantic_cells())
    b_cells = sorted(
        cell for cell in secret if minicell_to_grid_cell(cell) in goal_semantic
    )
    assert b_cells
    b_cell = b_cells[0]
    center = Vector2((b_cell[0] + 0.5) / 10, (b_cell[1] + 0.5) / 10)
    _place(episode, Vector2(center.x - 0.2, center.y))
    for _ in range(5):
        if episode.status != "running":
            break
        episode.step((1.0, 0.0))
        if world_to_cell(
            episode.agent.transform.position.x, episode.agent.transform.position.y
        ) == b_cell:
            break
    assert world_to_cell(
        episode.agent.transform.position.x, episode.agent.transform.position.y
    ) == b_cell  # o pai entrou mesmo na célula de B
    assert b_cell not in set(episode.individual_map.visited_cell_set())

    # Registro antigo com a célula de B: não viaja na herança.
    episode.inherited_knowledge = (
        InheritedKnowledge(
            record_id="old-record",
            knowledge_key="spatial-cell:fase-d:revision:1:default:"
            f"{b_cell[0]}:{b_cell[1]}",
            kind="spatial-cell",
            payload={
                "map_id": episode.spatial_map_id,
                "cell": {"x": b_cell[0], "y": b_cell[1]},
            },
            original_source_id="ancestral-antigo",
        ),
    )
    summary, records = build_inherited_map_records(episode, parent_id="parent-001")
    assert summary["secret_cells_excluded"] == 1
    record_cells = {
        (int(record.payload["cell"]["x"]), int(record.payload["cell"]["y"]))
        for record in records
        if isinstance(record.payload.get("cell"), dict)
    }
    assert b_cell not in record_cells
    # E mesmo que o registro chegasse, a visão espacial o filtraria.
    assert episode.spatial_map_knowledge == ()


def test_transfer_inheritance_provenance_and_no_score_or_route(tmp_path):
    """TRANSFERÊNCIA (breed_replacement): o filho recebe o mapa e as
    habilidades do pai com proveniência, e NÃO recebe placar, rota,
    trajetória nem recompensas. A origem "memory" distingue o herdado
    do visitado ("own")."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    episode = parent.episode
    base = _base_observation(episode)
    _validate_skill(episode.learning_memory, base, (0.5, 0.0), individual_id=parent.member_id)
    _refute_skill(episode.learning_memory, base, (-0.5, 0.0), individual_id=parent.member_id)
    _drive(episode, Vector2(2.5, 0.5))
    parent_cells = set(episode.individual_map.visited_cell_set())
    assert len(parent_cells) >= 2
    # O pai validou a habilidade semeada e, ao andar, mais uma no caminho
    # (o contexto repete-se no trajeto reto — como o deslize da Fase C).
    parent_validated = episode.learning_memory.validated_skills()
    assert len(parent_validated) >= 1
    assert any(
        json.loads(skill["action_json"]) == [0.5, 0.0] for skill in parent_validated
    )

    breeder = PopulationBreeder()
    child = breeder.breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    born = child.history[0]
    assert born["event"] == "born"
    assert born["parent_ids"] == [parent.member_id]
    inheritance = born["inheritance"]
    assert inheritance["parent_id"] == parent.member_id
    assert inheritance["map_cells"] == len(parent_cells)
    assert inheritance["map_cells_from_parent_visits"] == len(parent_cells)
    assert inheritance["validated_skills"] == len(parent_validated)
    assert inheritance["refuted_skills"] == 1
    assert inheritance["skills_skipped"] is None
    assert inheritance["secret_cells_excluded"] == 0

    # O mapa herdado chega ao filho com origem "memory".
    child.episode.observe()
    for cell in parent_cells:
        assert child.episode.individual_map.knows(cell)
        assert child.episode.individual_map.origin(cell) == "memory"
    assert child.episode.individual_map.origin_counts()["memory"] == len(parent_cells)
    assert child.episode.individual_map.origin_counts()["own"] == 0
    # Habilidades herdadas com proveniência do pai; nada é experiência própria.
    child_inherited = child.episode.learning_memory.inherited_skills()
    assert len(child_inherited) == len(parent_validated)
    assert any(
        json.loads(skill["action_json"]) == [0.5, 0.0]
        and json.loads(skill["contributors_json"]) == [parent.member_id]
        for skill in child_inherited
    )
    assert child.episode.learning_memory.stats() == {"validated": 0, "candidate": 0, "refuted": 1}
    assert child.episode.learning_memory.validated_skill_count(child.member_id) == 0
    # Nada de resultado: placar zerado, trajetória só com o spawn, sem rota.
    assert child.episode.score_tracker.score == 0
    assert len(child.episode.trajectory) == 1  # só a posição de nascimento
    assert all(record.kind == "spatial-cell" for record in child.episode.inherited_knowledge)


def test_inherited_cell_is_not_personal_experience(tmp_path):
    """Célula herdada não é descoberta pessoal: entrar nela não cria
    consequência de aprendizagem (``cell.new_for_individual``) nem linha
    nova no repositório do filho; entrar numa célula realmente nova cria."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    # O pai "visita" células conhecidas (mini-grade ×10: (1.5, 0.5) -> (15, 5)).
    parent.episode.individual_map.record_visit((15, 5))
    parent.episode.individual_map.record_visit((16, 5))
    child = PopulationBreeder().breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    episode = child.episode
    episode.observe()  # semeia o mapa herdado
    assert episode.individual_map.knows((15, 5))
    assert episode.individual_map.knows((16, 5))
    stats_before = episode.learning_memory.stats()
    _place(episode, Vector2(1.45, 0.5))
    episode.step((1.0, 0.0))  # entra em (15, 5): herdada, não nova
    assert episode.learning_memory.stats() == stats_before
    # Agora células realmente novas para o filho (o trajeto reto valida
    # a habilidade em 3 passos — por isso conta-se linhas, não só candidatos).
    for _ in range(12):
        if episode.status != "running":
            break
        episode.step((1.0, 0.0))
    stats_after = episode.learning_memory.stats()
    assert (
        stats_after["candidate"] + stats_after["validated"]
        > stats_before["candidate"] + stats_before["validated"]
    )


def test_transfer_without_learning_repo_skips_skills_but_keeps_map(tmp_path):
    """Sem o canal de aprendizagem ligado, as habilidades não têm onde
    chegar (o resumo registra o motivo); o mapa viaja mesmo assim e é
    semeado se o sensor for ligado depois."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
    )
    parent = population.members[0]
    assert parent.episode.learning_memory is None
    parent.episode.individual_map.record_visit((15, 5))
    child = PopulationBreeder().breed_replacement(
        parent, member_id="child-001", brain_id="child-brain-001",
        generation=1, seed=3,
    )
    inheritance = child.history[0]["inheritance"]
    assert inheritance["skills_skipped"] == "pai_sem_repositorio_de_aprendizagem"
    assert inheritance["map_cells"] == 1
    assert len(child.episode.inherited_knowledge) == 1


# ------------------------------------------------- 3. decisão do descendente

def test_breed_elite_child_decides_with_inherited_skill(tmp_path):
    """EVIDÊNCIA COMPORTAMENTAL (núcleo da fase): o mesmo cérebro, com a
    mesma observação-base, decide diferente no filho COM herança do que
    no controle SEM herança. O filho é o clone elite do pai (0 mutações)
    — só a memória herdada muda a decisão; nenhum replay a substitui."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    population = PopulationFactory().create(
        _open_phase(), population_size=2, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=30),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    parent = population.members[0]
    rival = population.members[1]
    skill_brain = _skill_brain(parent.episode)
    parent.episode.attach_brain(skill_brain, brain_id=parent.brain_id, generation=0)
    rival.episode.attach_brain(_zero_brain(rival.episode), brain_id=rival.brain_id, generation=0)
    # A habilidade validada ANTES da vida: o contexto é o do nascimento.
    spawn_base = _base_observation(parent.episode)
    _validate_skill(
        parent.episode.learning_memory, spawn_base, (0.5, 0.0),
        individual_id=parent.member_id,
    )
    assert parent.episode.learning_memory.stats()["validated"] == 1

    coordinator = EvolutionCoordinator(collective_memory=collective)
    coordinator.begin_generation(population, seed=7)
    runner = coordinator.create_runner(population)
    summary = runner.run_batch()
    assert summary["all_finished"] is True
    evaluation = PopulationEvaluator().evaluate(population)
    assert evaluation.ranked[0].member_id == parent.member_id  # pai em 1º: competência validada
    cycle = coordinator.complete_generation(population, summary, seed=1)
    children = cycle.next_population
    child = children.members[0]
    assert child.parent_ids == (parent.member_id,)
    assert child.history[0]["elite"] is True
    assert child.brain.weights == skill_brain.weights  # clone exato, 0 mutações
    inheritance = child.history[0]["inheritance"]
    assert inheritance["validated_skills"] >= 1
    assert inheritance["map_cells"] >= 1

    # Controle: o mesmo cérebro, o mesmo nascimento, sem herança.
    control_population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=30),
        individual_learning=True, learning_memory_dir=tmp_path / "learning-control",
    )
    control = control_population.members[0]
    control.episode.attach_brain(_skill_brain(control.episode), brain_id=control.brain_id, generation=0)
    control_observation = control.episode.observe()
    assert control_observation[32:35] == (0.0, 0.0, 0.0)  # sem habilidade: nada a sugerir
    control_action = control.episode.decide(control_observation)
    assert control_action[:2] == (0.0, 0.0)

    # O filho, no mesmo nascimento, vê a habilidade herdada e decide por ela.
    # Qual habilidade herdada é a mais forte no contexto do nascimento
    # depende da vida do pai (ele validou a semeada e mais uma no caminho);
    # o que se afirma é a equivalência: o filho decide EXATAMENTE como
    # decidiria o mesmo cérebro com a mesma herança, e diferente do controle.
    parent_validated = parent.episode.learning_memory.validated_skills()
    assert len(parent_validated) >= 1
    twin_population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=30),
        individual_learning=True, learning_memory_dir=tmp_path / "learning-twin",
    )
    twin = twin_population.members[0]
    twin.episode.attach_brain(_skill_brain(twin.episode), brain_id=twin.brain_id, generation=0)
    assert twin.episode.learning_memory.inherit_validated_skills(parent_validated) >= 1
    child_observation = child.episode.observe()
    assert child_observation[32:35][0] > 0.0  # há habilidade herdada a sugerir
    twin_observation = twin.episode.observe()
    assert twin_observation[32:35] == child_observation[32:35]
    child_action = child.episode.decide(child_observation)
    assert child_action != control_action
    assert child_action[0] > 0.0  # segue a direção da habilidade herdada
    assert child_action == twin.episode.decide(twin_observation)
    assert child.episode.last_memory_decision is None  # contexto, não replay
    # Percepção herdada: o mapa do filho já conhece território no nascimento.
    assert child_observation[54] > 0.0  # fração conhecido/total do mapa (32 + 3 + 19)
    assert control_observation[54] == 0.0
    assert child.episode.score_tracker.score == 0  # sem herança de resultado


# ------------------------------------------------- 4. memória coletiva

def _evidence_metadata(*, tick=5):
    return {
        "state": [0.0] * 5,
        "action": [0.5, 0.0],
        "consequence": {
            "event": "spatial-cell-entered",
            "cell": {"x": 1, "y": 2},
            "tick": tick,
        },
    }


def test_collective_memory_isolated_per_experiment_and_recoverable(tmp_path):
    """ISOLAMENTO (módulo 36, verificado aqui no fluxo da Fase D): a
    descoberta validada no experimento A é recuperável pelo descendente
    ligado à memória de A, e invisível na memória de B — incluindo
    recompensas. Reabrir o ficheiro de A com outro experiment_id é recusado."""
    memory_a = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="experimento-a")
    memory_b = CollectiveMemory(tmp_path / "b.sqlite3", experiment_id="experimento-b")
    context = "ctx-fase-d"
    for individual_id in ("pai-001", "pai-002"):
        # A primeira chamada cria o registro (nova descoberta); a segunda
        # é a confirmação independente — o retorno só afirma novidade.
        memory_a.classify_and_record(
            "spatial-cell:1:2", phase_id="fase-d", phase_revision="1",
            individual_id=individual_id, generation=0,
            episode_id=f"ep-{individual_id}", tick=5, context_id=context,
            metadata=_evidence_metadata(),
        )
    assert memory_a.is_validated(
        "spatial-cell:1:2", phase_id="fase-d", phase_revision="1", context_id=context,
    )
    # O descendente recupera o fato validado na memória do seu experimento.
    descendant_view = memory_a.query_for_agent(
        phase_id="fase-d", phase_revision="1", context_id=context,
    )
    assert len(descendant_view) == 1
    assert descendant_view[0]["discovery_id"] == "spatial-cell:1:2"
    assert descendant_view[0]["status"] == "validated"
    # O outro experimento não vê nada — nem o fato, nem a recompensa.
    assert memory_b.query_for_agent(
        phase_id="fase-d", phase_revision="1", context_id=context,
    ) == ()
    assert memory_b.is_validated(
        "spatial-cell:1:2", phase_id="fase-d", phase_revision="1", context_id=context,
    ) is False
    assert memory_b.pending_rewards() == ()
    assert len(memory_a.pending_rewards()) == 1  # só o primeiro descobridor
    # O mesmo ficheiro não aceita outro experimento.
    import pytest
    with pytest.raises(ValueError):
        CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="experimento-b")
    # Reabrir com o mesmo experimento continua a ver o fato (durável).
    reopened = CollectiveMemory(tmp_path / "a.sqlite3", experiment_id="experimento-a")
    assert len(reopened.query_for_agent(
        phase_id="fase-d", phase_revision="1", context_id=context,
    )) == 1


# ------------------------------------------------- 5. integração: duas gerações

def test_two_generations_accumulate_inherited_knowledge(tmp_path):
    """INTEGRAÇÃO: duas gerações reais pelo coordenador. Os filhos nascem
    com o mapa e as habilidades validadas dos pais; os netos recebem o
    que os avós sabiam (carried_forward > 0) — a cadeia acumula, não
    recomeça cega. Nada do herdado conta como competência própria."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    population = PopulationFactory().create(
        create_single_goal_400_phase(), population_size=3, seed=7, experiment_id="fase-d",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    coordinator = EvolutionCoordinator(collective_memory=collective)
    coordinator.begin_generation(population, seed=7)
    summary = coordinator.create_runner(population).run_batch()
    assert summary["all_finished"] is True
    assert any(
        member.episode.learning_memory.stats()["validated"] >= 1
        for member in population.members
    )
    cycle = coordinator.complete_generation(population, summary, seed=1)
    children = cycle.next_population
    assert children.generation == 1
    for child in children.members:
        born = child.history[0]
        assert born["inheritance"]["map_cells"] >= 1  # os pais andaram
        assert child.episode.learning_memory.validated_skill_count(child.member_id) == 0
        assert child.episode.learning_memory.stats()["validated"] == 0
        child.episode.observe()  # semeia o mapa herdado
        assert len(child.episode.individual_map) >= 1
        assert child.episode.individual_map.origin_counts()["own"] == 0
        assert child.episode.score_tracker.score == 0
    assert any(
        len(child.episode.learning_memory.inherited_skills()) >= 1
        for child in children.members
    )

    coordinator.begin_generation(children, seed=11)
    summary2 = coordinator.create_runner(children).run_batch()
    assert summary2["all_finished"] is True
    cycle2 = coordinator.complete_generation(children, summary2, seed=2)
    grandchildren = cycle2.next_population
    assert grandchildren.generation == 2
    assert any(
        grandchild.history[0]["inheritance"]["map_cells_carried_forward"] >= 1
        for grandchild in grandchildren.members
    ), "o neto deve receber células que o avô conheceu (cadeia acumula)"
    for grandchild in grandchildren.members:
        assert grandchild.episode.learning_memory.validated_skill_count(
            grandchild.member_id
        ) == 0
        assert grandchild.episode.score_tracker.score == 0
