"""Integração ponta a ponta dos sensores de memória com a observação neural."""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import (
    LearnedSkillSensor,
    SemanticMemorySensor,
    SensorSuite,
)
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.semantic_memory import SemanticMemory


def _runner_with_memory_sensors(tmp_path):
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())
    suite = runner.agent.get_component(SensorSuite)
    base_sensors = tuple(suite.sensors)
    semantic = SemanticMemory(tmp_path / "semantic.sqlite3")
    skills = LearningMemoryRepository(tmp_path / "skills.sqlite3")
    suite.sensors = base_sensors + (
        SemanticMemorySensor(semantic, base_sensors),
        LearnedSkillSensor(skills, base_sensors),
    )
    return runner, base_sensors, semantic, skills


def test_semantic_and_validated_skill_memory_reach_the_neural_observation(tmp_path):
    runner, base_sensors, semantic, skills = _runner_with_memory_sensors(tmp_path)
    base_context = tuple(
        value
        for sensor in base_sensors
        for value in sensor.read(runner.world, runner.agent_id)
    )
    semantic.record_outcome(
        observation=base_context,
        reward=5.0,
        individual_id="predecessor",
        generation=0,
        episode_id="predecessor-life",
        tick=1,
    )
    action = (0.25, -0.5)
    for number in range(3):
        skills.record_outcome(
            observation=base_context,
            action=action,
            reward=1.0,
            individual_id=f"predecessor-{number}",
            consequences=("discovery.new",),
        )

    observation = runner.observe()
    base_size = len(base_context)
    semantic_values = observation[base_size:base_size + 3]
    skill_values = observation[base_size + 3:base_size + 6]

    assert semantic_values[0] > 0.0
    assert semantic_values[1] == 0.5
    assert semantic_values[2] == 1.0
    assert skill_values == (1.0, 0.25, -0.5)
    assert len(observation) == len(base_context) + 6


def test_memory_context_is_not_used_as_a_prescribed_action(tmp_path):
    runner, base_sensors, _semantic, skills = _runner_with_memory_sensors(tmp_path)
    base_context = tuple(
        value
        for sensor in base_sensors
        for value in sensor.read(runner.world, runner.agent_id)
    )
    prescribed = (0.0, 1.0)
    for number in range(3):
        skills.record_outcome(
            observation=base_context,
            action=prescribed,
            reward=1.0,
            individual_id=f"predecessor-{number}",
            consequences=("objective.completed",),
        )

    observation = runner.observe()
    network = NeuralNetwork(
        NeuralNetworkConfig(
            input_size=len(observation),
            hidden_layers=(8,),
            output_size=runner.agent.action_size,
        ),
        seed=17,
    )
    runner.attach_brain(network, brain_id="memory-sensor-integration")
    neural_action = runner.decide(observation)

    assert len(neural_action) == runner.agent.action_size
    assert tuple(neural_action) != prescribed
    assert runner.last_memory_decision is None



def test_parent_knowledge_is_inherited_retrieved_by_context_and_reaches_child_brain(
    tmp_path,
):
    manager = PopulationMemoryManager(tmp_path / "population")
    try:
        parent_id = "parent-generation-0"
        parent_memory = manager.acquire(parent_id)
        parent_semantic = SemanticMemory(parent_memory.database_path)
        parent_skills = LearningMemoryRepository(parent_memory.database_path)

        parent_runner = EpisodeRunner(
            create_single_goal_400_phase(), SimulationConfig()
        )
        parent_suite = parent_runner.agent.get_component(SensorSuite)
        parent_sensors = tuple(parent_suite.sensors)
        parent_context = tuple(
            value
            for sensor in parent_sensors
            for value in sensor.read(parent_runner.world, parent_runner.agent_id)
        )
        parent_semantic.record_outcome(
            observation=parent_context,
            reward=4.0,
            individual_id=parent_id,
            generation=0,
            episode_id="parent-discovery",
            tick=12,
        )
        inherited_action = (0.25, -0.5)
        for _ in range(3):
            parent_skills.record_outcome(
                observation=parent_context,
                action=inherited_action,
                reward=1.0,
                individual_id=parent_id,
                consequences=("discovery.new",),
            )

        manager.consolidate_and_release(
            individual_id=parent_id,
            generation=0,
            episode_id="parent-discovery",
        )

        child_id = "child-generation-1"
        child_memory = manager.acquire(child_id)
        inherited = manager.load_inheritance(
            parent_id=parent_id,
            child_id=child_id,
            child_memory=child_memory,
            parent_generation=1,
            parent_episode_id="child-life",
        )
        assert {record.kind for record in inherited} >= {
            "semantic-context",
            "learned-skill",
        }

        child_semantic = SemanticMemory(
            child_memory.database_path, inherited_records=inherited
        )
        child_skills = LearningMemoryRepository(
            child_memory.database_path, inherited_records=inherited
        )
        child_runner = EpisodeRunner(
            create_single_goal_400_phase(), SimulationConfig(),
            individual_id=child_id,
        )
        child_suite = child_runner.agent.get_component(SensorSuite)
        child_base_sensors = tuple(child_suite.sensors)
        child_context = tuple(
            value
            for sensor in child_base_sensors
            for value in sensor.read(child_runner.world, child_runner.agent_id)
        )
        assert child_context == parent_context

        child_suite.sensors = child_base_sensors + (
            SemanticMemorySensor(child_semantic, child_base_sensors),
            LearnedSkillSensor(child_skills, child_base_sensors),
        )
        child_observation = child_runner.observe()
        base_size = len(child_context)
        semantic_values = child_observation[base_size:base_size + 3]
        skill_values = child_observation[base_size + 3:base_size + 6]

        assert semantic_values[0] > 0.0
        assert semantic_values[1] == 0.4
        assert semantic_values[2] == 1.0
        assert skill_values == (1.0, *inherited_action)

        network = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=len(child_observation),
                hidden_layers=(8,),
                output_size=child_runner.agent.action_size,
            ),
            seed=29,
        )
        child_runner.attach_brain(network, brain_id="inherited-memory-child")
        action = child_runner.decide(child_observation)
        assert len(action) == child_runner.agent.action_size
        assert tuple(action) != inherited_action
        assert child_runner.last_memory_decision is None
        manager.consolidate_and_release(
            individual_id=child_id,
            generation=1,
            episode_id="child-life",
        )
    finally:
        manager.close()
