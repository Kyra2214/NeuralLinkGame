"""Integração ponta a ponta dos sensores de memória com a observação neural."""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.sensors import LearnedSkillSensor, SemanticMemorySensor
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.neural.network import NeuralNetwork, NeuralNetworkConfig


def _runner_with_memory_sensors(tmp_path):
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())
    suite = runner.agent.get_component(__import__(
        "neural_link_game.domain.sensors", fromlist=["SensorSuite"]
    ).SensorSuite)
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
    runner, base_sensors, semantic, skills = _runner_with_memory_sensors(tmp_path)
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
