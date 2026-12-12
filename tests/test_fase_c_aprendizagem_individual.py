"""Fase C — Aprendizagem individual (missão pós-forense 12×12, 2026-12-09).

Cobre os três itens da fase, cada um contra a causa raiz confirmada na
investigação forense (``~/workspace/investigacao-forense-12x12/``):

1. Canal conhecimento→decisão (forense P1-1, módulos 02/03): os 3 mecanismos
   existiam e os 3 estavam desligados/sem fonte. A Fase C liga uma combinação
   mínima coerente, SÓ como contexto — o cérebro continua responsável pela
   decisão; replay como substituição (``memory_decision_policy`` / replay
   episódico) continua desligado por desenho.
2. Aprendizagem durante a vida: memória temporal, consequência, hipóteses
   (formação/validação/refutação), adaptação de estratégia, reconhecimento
   de padrões, ação↔consequência — sem lista de regras. A evidência é
   comportamental: o mesmo cérebro decide diferente depois da experiência.
3. Estagnação (forense P1-2, módulos 03/06; Fase A deixou o diagnóstico
   pronto): sinal na observação (limite de 20 ticks validado contra dados
   reais), furo da inatividade fechado (atividade = progresso líquido) e
   D9 (``aimless_repetition``) religada.

Não é objeto desta fase: herança entre gerações (Fase D),
compartilhamento global de B e semântica chave/porta/teleporte (Fase E),
persistência/desempenho (Fase F).
"""
from __future__ import annotations

import json
import sqlite3
from collections import deque

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
    ObjectiveStatus,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.sensors import LearnedSkillSensor, SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.evaluation import PopulationEvaluator
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import (
    PopulationFactory,
    enable_individual_learning,
)
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.service.grid_phase import build_grid_phase

COLS = ROWS = 8
KEY_ID = "gold-key"


def _build_phase(blocks, *, key_entity_id="block-0001", with_key_objective=True,
                 goal=(7, 7)):
    params = {
        "name": "fase-c",
        "phase_id": "fase-c",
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


def _long_wall_phase():
    return _build_phase([
        {"type": "wall", "col": 3, "row": 1, "w": 1, "h": 6},
    ], with_key_objective=False)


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
    # O teleporte não é movimento: a janela de progresso (10 ticks) recomeça
    # na posição nova — senão o salto contam o deslocamento e os 10 ticks
    # seguintes contam como progresso, adiando qualquer sinal de parada.
    runner._recent_positions = deque([position], maxlen=11)


def _skill_brain(episode, *, skill_action=(0.5, 0.0)):
    """Cérebro determinístico que só lê as entradas de habilidade validada.

    Pesos zero em tudo, exceto: confiança da habilidade -> saída x,
    componente x da ação sugerida -> saída y. Antes de qualquer habilidade
    validar, a ação é (0, 0); depois, é a ação sugerida (via tanh). A
    decisão muda SÓ porque a memória mudou — nenhuma outra entrada influi.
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


def _wire_skill_only(episode, repo):
    """Fiação mínima (só o sensor de habilidade) para isolar o canal."""
    suite = episode.agent.get_component(SensorSuite)
    base = tuple(suite.sensors)
    suite.sensors = base + (LearnedSkillSensor(repo, base),)
    episode.learning_memory = repo
    episode.semantic_memory_base_size = sum(
        sensor.descriptor.output_size for sensor in base
    )
    return episode.semantic_memory_base_size  # tamanho em VALORES (32, Onda 2, D5.4)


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


# ------------------------------------------------------- 1. fiação do canal

def test_factory_individual_learning_wires_all_channels(tmp_path):
    """A flag liga os três canais de contexto + D9, com o cérebro adaptado."""
    population = PopulationFactory().create(
        _open_phase(), population_size=2, seed=7, experiment_id="fase-c",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    member = population.members[0]
    episode = member.episode
    assert member.brain.config.input_size == 71  # 32 sensores + 3 habilidade + 20 mapa + 4 estagnação + 12 rota (sempre ligada desde 2026-12-11; Onda 2, D5.4: 24 -> 32)
    assert member.brain.config.output_size == 3  # ação 2 + plan_mode
    assert episode.individual_map_sensor_enabled is True
    assert episode.stagnation_features_enabled is True
    assert episode.contextual_planning_enabled is True
    assert episode.learning_memory is not None
    assert episode.semantic_memory_base_size == 32
    assert len(episode.observe()) == 71
    assert population.metadata["neural_interface"]["individual_learning"] is True
    assert population.metadata["learning_memory_dir"] == str(tmp_path / "learning")
    assert (tmp_path / "learning" / f"{member.member_id}.sqlite3").exists()
    # Cada vida tem o seu repositório: nada de outra vida nele.
    assert episode.learning_memory.stats() == {"validated": 0, "candidate": 0, "refuted": 0}


def test_factory_default_keeps_historical_interface():
    """Sem a flag de aprendizagem, nada mais muda — EXCETO a rota: desde
    2026-12-11 o planejamento de rota é sempre ligado (decisão de
    Alexandre), por isso a interface padrão é 44/2 (32 sensores + 12 da
    rota), não mais a histórica 24/2."""
    population = PopulationFactory().create(
        _open_phase(), population_size=2, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
    )
    member = population.members[0]
    assert member.brain.config.input_size == 44  # 32 sensores + 12 rota
    assert member.brain.config.output_size == 2
    assert population.metadata["neural_interface"]["route_planning"] is True
    assert member.episode.learning_memory is None
    assert member.episode.individual_map_sensor_enabled is False
    assert member.episode.stagnation_features_enabled is False
    assert member.episode.contextual_planning_enabled is False
    assert population.metadata["neural_interface"]["individual_learning"] is False


def test_enable_individual_learning_upgrades_legacy_member(tmp_path):
    """Grupo C (A1): membro legado (sem interface, largura diferente) não
    derruba a retoma — expande pelo ramo legado, com carimbo do destino."""
    population = PopulationFactory().create(
        _open_phase(), population_size=2, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
    )
    legacy = NeuralNetwork(
        NeuralNetworkConfig(input_size=4, hidden_layers=(5,), output_size=2), seed=3)
    population.members[0].episode.agent.brain = legacy
    assert enable_individual_learning(
        population, learning_memory_dir=tmp_path / "learning", seed=3,
    ) is True
    upgraded = population.members[0].brain
    assert upgraded.input_size == 71  # Onda 2, D5.4: 32 + 3 + 20 + 4 + 12 rota
    assert upgraded.output_size == 3
    assert upgraded.interface == population.members[0].episode.observation_interface()
    # O cérebro expandido decide sobre a observação completa (71 entradas,
    # 3 saídas); `episode.decide()` devolve só a ação (2 valores).
    assert len(upgraded.decide(population.members[0].episode.observe())) == 3
    assert len(population.members[0].episode.decide(
        population.members[0].episode.observe())) == 2


def test_enable_individual_learning_retrofits_existing_population(tmp_path):
    """O helper expande cérebros existentes com peso zero nas entradas novas:
    a decisão antiga fica idêntica até a mutação usar o canal."""
    population = PopulationFactory().create(
        _open_phase(), population_size=2, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
    )
    episode = population.members[0].episode
    before = episode.decide(episode.observe())
    assert enable_individual_learning(
        population, learning_memory_dir=tmp_path / "learning", seed=3,
    ) is True
    assert enable_individual_learning(population, seed=3) is False  # idempotente
    assert population.members[0].brain.config.input_size == 71  # Onda 2, D5.4: 32 + 3 + 20 + 4 + 12 rota
    assert population.members[0].brain.config.output_size == 3
    after = episode.decide(episode.observe())
    assert after[:2] == before  # entradas novas com peso zero: mesma ação
    assert episode.learning_memory is not None


def test_coordinator_keeps_collective_replay_off(tmp_path):
    """O replay coletivo continua desligado: memória é contexto, nunca
    substituição da ação neural por ação gravada."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    population = PopulationFactory().create(
        _open_phase(), population_size=2, seed=7, experiment_id="fase-c",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    coordinator = EvolutionCoordinator(collective_memory=collective)
    coordinator.begin_generation(population, seed=7)
    for member in population.members:
        assert member.episode.memory_decision_policy is None
        assert member.episode.episodic_replay_policy is None
        assert member.episode.collective_memory is collective
        assert member.episode.learning_memory is not None


def test_reset_keeps_learning_channel(tmp_path):
    """O reset da vida preserva o sensor de habilidade, as flags e o repo."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    episode = population.members[0].episode
    repo = episode.learning_memory
    episode.step(episode.decide(episode.observe()))
    episode.reset()
    assert episode.learning_memory is repo
    assert episode.stagnation_features_enabled is True
    assert episode.individual_map_sensor_enabled is True
    assert episode.contextual_planning_enabled is True
    assert any(
        isinstance(sensor, LearnedSkillSensor)
        for sensor in episode.agent.get_component(SensorSuite).sensors
    )
    assert len(episode.observe()) == 71  # Onda 2, D5.4 + rota sempre ligada


# ------------------------------------------- 2. aprendizagem por consequência

def test_new_cell_for_individual_validates_a_skill(tmp_path):
    """Entrar numa célula nova para o indivíduo é consequência positiva:
    3 ocorrências do mesmo (contexto, ação) validam a habilidade."""
    memory = LearningMemoryRepository(tmp_path / "skills.sqlite3")
    observation = (0.1, 0.2, -0.3)
    action = (0.0, 1.0)
    for number in range(2):
        assert memory.record_outcome(
            observation=observation, action=action, reward=0.0,
            individual_id=f"agent-{number}",
            consequences=("cell.new_for_individual",),
        ) is False
    assert memory.query(observation) == ()
    assert memory.record_outcome(
        observation=observation, action=action, reward=0.0,
        individual_id="agent-2", consequences=("cell.new_for_individual",),
    ) is True
    skills = memory.query(observation)
    assert len(skills) == 1
    assert skills[0]["action"] == [0.0, 1.0]
    assert skills[0]["successes"] == 3
    assert skills[0]["confidence"] == 1.0


def test_repeated_failures_refute_an_exploration_hypothesis(tmp_path):
    """Hipótese que falhou é abandonada: 3 falhas refutam o padrão e o
    sensor deixa de sugeri-lo."""
    memory = LearningMemoryRepository(tmp_path / "skills.sqlite3")
    observation = (0.4, 0.5)
    action = (0.0, 1.0)
    for number in range(3):
        memory.record_outcome(
            observation=observation, action=action, reward=0.0,
            individual_id=f"success-{number}",
            consequences=("cell.new_for_individual",),
        )
    assert len(memory.query(observation)) == 1
    for number in range(3):
        memory.record_outcome(
            observation=observation, action=action, reward=-1.0,
            individual_id=f"failure-{number}",
            consequences=("collision.resolved",),
        )
    assert memory.query(observation) == ()
    assert memory.stats()["refuted"] == 1


def test_skill_sensor_exposes_validated_and_withdraws_refuted(tmp_path):
    """O sensor é só contexto: (confiança, ação sugerida) quando há habilidade
    validada; (0, 0, 0) quando não há — ou quando ela foi refutada."""
    episode = _runner(_open_phase())
    repo = LearningMemoryRepository(tmp_path / "skills.sqlite3")
    base_size = _wire_skill_only(episode, repo)
    base = tuple(
        value
        for sensor in episode.agent.get_component(SensorSuite).sensors[:5]
        for value in sensor.read(episode.world, episode.agent_id)
    )
    assert episode.observe()[base_size:base_size + 3] == (0.0, 0.0, 0.0)
    for number in range(3):
        repo.record_outcome(
            observation=base, action=(0.5, -0.25), reward=0.0,
            individual_id=f"agent-{number}",
            consequences=("cell.new_for_individual",),
        )
    assert episode.observe()[base_size:base_size + 3] == (1.0, 0.5, -0.25)
    for number in range(3):
        repo.record_outcome(
            observation=base, action=(0.5, -0.25), reward=-1.0,
            individual_id=f"failure-{number}",
            consequences=("collision.resolved",),
        )
    assert episode.observe()[base_size:base_size + 3] == (0.0, 0.0, 0.0)


def test_fixed_brain_changes_decision_after_skill_validates(tmp_path):
    """EVIDÊNCIA COMPORTAMENTAL (núcleo da fase): o mesmo cérebro, com a
    mesma observação-base, decide diferente depois que a experiência
    validou uma habilidade. A memória altera a decisão sem tocar nos pesos
    — o contexto muda, a decisão muda."""
    episode = _runner(_open_phase())
    repo = LearningMemoryRepository(tmp_path / "skills.sqlite3")
    _wire_skill_only(episode, repo)
    brain = _skill_brain(episode)
    episode.attach_brain(brain, brain_id="fase-c-fixed-brain")
    observation = episode.observe()
    action_before = episode.decide(observation)
    assert action_before == (0.0, 0.0)  # sem habilidade: nada a sugerir
    base = observation[:32]
    for number in range(3):
        repo.record_outcome(
            observation=base, action=(0.5, 0.0), reward=0.0,
            individual_id=f"agent-{number}",
            consequences=("cell.new_for_individual",),
        )
    assert episode.observe()[32:35] == (1.0, 0.5, 0.0)
    action_after = episode.decide(episode.observe())
    assert action_after != action_before
    assert action_after[0] > 0.5  # segue a direção da habilidade validada
    assert episode.last_memory_decision is None  # contexto, não replay


def test_wall_slide_life_validates_skill_and_changes_decision(tmp_path):
    """EVIDÊNCIA COMPORTAMENTAL EM VIDA REAL: deslizar ao longo de uma
    parede (contexto sensorial quase constante + células novas a cada
    passo) valida uma habilidade no meio da vida; o sensor passa a
    sugeri-la e o mesmo cérebro decide diferente — sem tocar nos pesos."""
    population = PopulationFactory().create(
        _long_wall_phase(), population_size=1, seed=7, experiment_id="fase-c",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=120),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    episode = population.members[0].episode
    brain = _skill_brain(episode)
    episode.attach_brain(brain, brain_id="fase-c-slide-brain")
    _place(episode, Vector2(2.5, 2.5))
    observation = episode.observe()
    action_before = episode.decide(observation)
    assert action_before[:2] == (0.0, 0.0)
    validated_tick = None
    for _ in range(60):
        if episode.status != "running":
            break
        episode.step((0.7071, 0.7071))
        if episode.learning_memory.stats()["validated"] >= 1:
            validated_tick = episode.world.tick
            break
    assert validated_tick is not None  # validou DENTRO da vida
    assert validated_tick <= 10  # 3 sucessos no mesmo contexto: rápido
    skill_values = episode.observe()[32:35]
    assert skill_values[0] == 1.0  # confiança máxima
    assert skill_values[1] > 0.0 and skill_values[2] > 0.0  # ação do deslize
    action_after = episode.decide(episode.observe())
    assert action_after[:2] != action_before[:2]
    assert episode.last_memory_decision is None


def test_random_brains_validate_skills_in_real_lives(tmp_path):
    """Sem roteiro: cérebros aleatórios em vidas reais validam habilidades
    (a sonda da fase mediu 1 validada em 30 ticks; aqui 3 vidas de 60)."""
    phase = create_single_goal_400_phase()
    total_validated = 0
    for index in range(3):
        population = PopulationFactory().create(
            phase, population_size=1, seed=7 + index, experiment_id="fase-c",
            simulation_config=SimulationConfig(seed=7 + index, max_steps_per_episode=60),
            individual_learning=True, learning_memory_dir=tmp_path / f"learning-{index}",
        )
        episode = population.members[0].episode
        for _ in range(60):
            if episode.status != "running":
                break
            episode.step(episode.decide(episode.observe()))
        total_validated += episode.learning_memory.stats()["validated"]
    assert total_validated >= 1


# -------------------------------------------------------- 3. estagnação

def test_stagnation_features_in_observation(tmp_path):
    """As 4 features entram na observação (ao final) e descrevem o tick
    anterior: tempo na célula, passos sem progresso, colisões seguidas,
    binário de progresso."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    episode = population.members[0].episode
    # O bloco de estagnação (4) NÃO é mais o final da observação: o bloco
    # de rota (12, sempre ligado desde 2026-12-11) vem depois dele.
    assert episode.observe()[-16:-12] == (0.0, 0.0, 0.0, 0.0)  # nascimento
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(5):
        episode.step((0.0, 0.0))
    features = episode.observe()[-16:-12]
    assert features[0] == 5 / 20  # ticks na célula / 20
    assert features[1] == 5 / 10  # passos sem progresso / 10
    assert features[2] == 0.0
    assert features[3] == 0.0  # sem progresso
    for _ in range(5):
        episode.step((1.0, 0.0))
    features = episode.observe()[-16:-12]
    assert features[3] == 1.0  # andando: progresso
    assert features[1] == 0.0  # passos sem progresso zerados


def test_stagnation_limit_20_validated_by_crossing_times():
    """O limite de 20 ticks é conservador contra dados reais: atravessar
    uma célula leva 10 ticks (ortogonal) e 14 (diagonal) — medido aqui
    pelo contador do sinal, não por geometria assumida."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    max_in_cell = 0
    for _ in range(30):
        episode.step((1.0, 0.0))
        max_in_cell = max(max_in_cell, episode.stagnation_signal["ticks_in_current_cell"])
        assert episode.stagnation_signal["kind"] == "moving"
    assert max_in_cell == 10  # travessia ortogonal medida
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    max_in_cell = 0
    for _ in range(40):
        episode.step((0.7071, 0.7071))
        max_in_cell = max(max_in_cell, episode.stagnation_signal["ticks_in_current_cell"])
    assert max_in_cell == 14  # travessia diagonal medida
    assert max_in_cell < 20  # o limite tem margem nos dois casos


def test_stagnation_features_do_not_carry_position():
    """As features são contadores, não coordenadas: o mesmo comportamento
    em lugares diferentes produz as mesmas features."""
    first = _runner(_open_phase())
    _place(first, Vector2(4.5, 4.5))
    second = _runner(_open_phase())
    _place(second, Vector2(2.5, 2.5))
    for _ in range(5):
        first.step((0.0, 0.0))
        second.step((0.0, 0.0))
    assert first._stagnation_features() == second._stagnation_features()


# ------------------------------------------- 4. inatividade (furo fechado)

def test_oscillation_without_net_progress_is_inactivity():
    """Furo fechado (Fase A: oscilação contava como atividade): vai-e-volta
    sem sair do lugar tem líquido ~0 em 10 ticks — o -50 dispara."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(5.5, 5.5))
    for tick in range(24):
        episode.step((1.0, 0.0) if (tick // 4) % 2 == 0 else (-1.0, 0.0))
    assert episode.stagnation_signal["kind"] == "moving_without_progress"
    assert episode._stationary_steps >= 10
    assert episode.score_tracker.score == -50
    assert any(
        event.kind == "inactivity.penalty" and event.delta == -50
        for event in episode.score_tracker.events
    )


def test_shallow_wall_slide_is_inactivity():
    """Deslizar raso (~10° da normal, líquido 0,174/10 ticks) não é
    progresso: o -50 dispara como no empurrão reto."""
    episode = _runner(_long_wall_phase())
    _place(episode, Vector2(2.5, 2.5))
    for _ in range(15):
        episode.step((0.9848, 0.1736))
    assert episode.score_tracker.score == -50
    assert episode._stationary_steps >= 10


def test_straight_wall_push_is_inactivity_unchanged():
    """Empurrar em linha reta continua dando -50 aos 10 ticks (Fase A)."""
    episode = _runner(_long_wall_phase())
    _place(episode, Vector2(2.5, 3.5))
    for _ in range(15):
        episode.step((1.0, 0.0))
    assert episode.score_tracker.score == -50
    assert episode._stationary_steps >= 10


def test_diagonal_wall_slide_is_real_travel():
    """Deslizar na diagonal (líquido 0,707/10 ticks) continua sendo viagem
    real: 30 ticks sem penalidade (sonda da Fase A, comportamento mantido).
    O furo fechado é a oscilação/jitter, não o deslize — o agente viaja
    ao longo da parede e troca de célula."""
    episode = _runner(_long_wall_phase())
    _place(episode, Vector2(2.5, 2.5))
    for _ in range(30):
        episode.step((0.7071, 0.7071))
    assert episode._stationary_steps == 0
    assert episode.score_tracker.score == 0
    assert episode.stagnation_signal["kind"] == "moving"


def test_steady_walk_is_not_inactivity():
    """Andar reto (líquido 1,0/10 ticks) nunca dispara o -50."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(30):
        episode.step((1.0, 0.0))
    assert episode._stationary_steps == 0
    assert episode.score_tracker.score == 0


def test_relevant_interaction_resets_progress_counter(monkeypatch):
    """Interação relevante no tick é progresso: zera os passos parados."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(5):
        episode.step((0.0, 0.0))
    assert episode._stationary_steps == 5

    def emit_once(world, _delta):
        world.emit_event(
            "item.collected", {"agent_id": episode.agent_id, "item_id": "key"}
        )

    monkeypatch.setattr(episode.scenario, "update", emit_once)
    episode.step((0.0, 0.0))
    assert episode._stationary_steps == 0
    assert not [
        event for event in episode.score_tracker.events
        if event.kind == "inactivity.penalty"
    ]


def test_inactivity_penalty_fires_once_until_progress_resumes():
    """O -50 é aplicado uma única vez enquanto não há progresso; não há
    cobrança duplicada do mesmo comportamento parado."""
    episode = _runner(_open_phase())
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(20):
        episode.step((0.0, 0.0))
    penalties = [
        event for event in episode.score_tracker.events
        if event.kind == "inactivity.penalty"
    ]
    assert len(penalties) == 1
    assert penalties[0].delta == -50


# ------------------------------------------------------------------ 5. D9

def test_d9_penalizes_repeated_reentry(tmp_path):
    """D9 religada: reentrar em células visitadas na janela, sem novidade
    nem informação nova, por 10 passos seguidos, cobra -1 por janela
    (REGRAS §2.3)."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=120),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    episode = population.members[0].episode
    brain = _skill_brain(episode)
    episode.attach_brain(brain, brain_id="fase-c-d9-brain")
    _place(episode, Vector2(4.5, 4.5))
    for tick in range(40):
        if episode.status != "running":
            break
        action = (1.0, 0.0) if (tick // 4) % 2 == 0 else (-1.0, 0.0)
        episode.step(action)
    penalties = [
        event for event in episode.score_tracker.events
        if event.kind == "aimless_repetition"
    ]
    assert len(penalties) >= 1
    assert all(event.delta == -1 for event in penalties)
    summary = episode.planning_summary
    assert summary is not None
    assert summary["penalties"] >= 1


def test_d9_does_not_punish_novel_exploration(tmp_path):
    """Explorar células novas não é repetição improdutiva: nenhum -1."""
    population = PopulationFactory().create(
        _open_phase(), population_size=1, seed=7,
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=120),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    episode = population.members[0].episode
    brain = _skill_brain(episode)
    episode.attach_brain(brain, brain_id="fase-c-d9-novel-brain")
    _place(episode, Vector2(4.5, 4.5))
    for _ in range(25):
        if episode.status != "running":
            break
        episode.step((1.0, 0.0))
    assert not [
        event for event in episode.score_tracker.events
        if event.kind == "aimless_repetition"
    ]


# --------------------------------------------------------------- 6. segredo

def test_learning_database_contains_no_world_coordinates(tmp_path):
    """Revisão de segredo: o banco de aprendizagem guarda só hash de
    contexto (opaco), ação em [-1, 1] e contagens — nenhuma observação,
    nenhuma coordenada, nenhuma célula. A vitória não vaza B para a memória."""
    population = PopulationFactory().create(
        _key_phase(), population_size=1, seed=7, experiment_id="fase-c",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    episode = population.members[0].episode
    _place(episode, Vector2(0.5, 0.5))
    _drive(episode, Vector2(4.5, 3.5))  # chave
    assert episode.objectives.statuses["collect-gold-key"] == ObjectiveStatus.COMPLETED
    _drive(episode, Vector2(7.5, 0.5))  # B (col 7, row 7 -> y = 0,5)
    assert episode.status == "success"
    # A célula de B nunca entra no mapa individual (módulo 04).
    assert not episode.individual_map.knows((75, 5))
    db_path = tmp_path / "learning" / f"{population.members[0].member_id}.sqlite3"
    with sqlite3.connect(db_path) as db:
        columns = {
            row[1] for row in db.execute("PRAGMA table_info(learned_skills)")
        }
        assert "observation" not in columns and "state" not in columns
        rows = db.execute(
            "SELECT context_hash, action_json FROM learned_skills"
        ).fetchall()
    assert rows  # a vida vitoriosa gerou aprendizado
    import json

    for context_hash, action_json in rows:
        assert len(context_hash) == 64  # sha256 opaco, não coordenada
        assert all(-1.0 <= value <= 1.0 for value in json.loads(action_json))


def test_map_features_do_not_reveal_goal_position():
    """As features do mapa individual são as mesmas qualquer que seja a
    posição de B: o mapa nunca registra a célula-objetivo, então B não
    influi na observação."""
    first = _runner(_open_phase())
    _place(first, Vector2(4.5, 4.5))
    # Mesma fase, B noutra posição: o mapa (e a observação) não pode mudar.
    second = _runner(_build_phase([], with_key_objective=False, goal=(0, 7)))
    _place(second, Vector2(4.5, 4.5))
    for _ in range(10):
        first.step((1.0, 0.0))
        second.step((1.0, 0.0))
    assert first._individual_map_features() == second._individual_map_features()


# -------------------------------------------- 7. integração (evolução)

def test_learning_population_runs_two_generations(tmp_path):
    """O ciclo completo funciona com aprendizagem ligada: coordenador,
    ranking (com validated_skills), reprodução — e o filho nasce com o
    canal ligado e o repositório vazio (capacidade, não conteúdo)."""
    collective = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    # Fase 400: contexto sensorial estável em espaço aberto (raios saturam)
    # — cérebros aleatórios validam habilidades em 60 ticks (medido em
    # test_random_brains_validate_skills_in_real_lives). Na fase 8×8 o
    # contexto muda a cada tick e a mesma (contexto, ação) raramente se
    # repete 3× — limitação de casamento exato, não do ciclo evolutivo.
    population = PopulationFactory().create(
        create_single_goal_400_phase(), population_size=3, seed=7, experiment_id="fase-c",
        simulation_config=SimulationConfig(seed=7, max_steps_per_episode=60),
        individual_learning=True, learning_memory_dir=tmp_path / "learning",
    )
    coordinator = EvolutionCoordinator(collective_memory=collective)
    coordinator.begin_generation(population, seed=7)
    runner = coordinator.create_runner(population)
    summary = runner.run_batch()
    assert summary["all_finished"] is True
    assert any(
        member.episode.learning_memory.stats()["validated"] >= 1
        for member in population.members
    )
    evaluation = PopulationEvaluator().evaluate(population)
    assert evaluation is not None
    cycle = coordinator.complete_generation(population, summary, seed=1)
    children = cycle.next_population
    assert children.generation == 1
    assert children.metadata["neural_interface"]["individual_learning"] is True
    for child in children.members:
        assert child.brain.config.input_size == 71  # Onda 2, D5.4: 32 + 3 + 20 + 4 + 12 rota
        assert child.brain.config.output_size == 3
        assert child.episode.learning_memory is not None
        # Fase D: o filho já NÃO nasce com o repositório vazio — nasce
        # com o conteúdo validado/refutado herdado dos pais (ver
        # test_fase_d_memoria_coletiva_heranca.py). O que continua
        # valendo é a proveniência: nada do herdado é experiência
        # pessoal do filho — nenhuma habilidade validada conta como
        # competência própria, e nenhuma linha refutada o lista como
        # contribuidor.
        assert child.episode.learning_memory.validated_skill_count(
            child.member_id
        ) == 0
        assert child.episode.learning_memory.stats()["validated"] == 0
        db_path = child.episode.learning_memory.database_path
        with sqlite3.connect(db_path) as db:
            rows = db.execute(
                "SELECT contributors_json FROM learned_skills"
            ).fetchall()
        for (contributors_json,) in rows:
            assert child.member_id not in json.loads(contributors_json)
        assert child.episode.individual_map_sensor_enabled is True
        assert child.episode.stagnation_features_enabled is True
