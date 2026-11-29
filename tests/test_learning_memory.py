from neural_link_game.memory.learning_memory import LearningMemoryRepository


def test_validated_skill_is_available_in_matching_context(tmp_path):
    memory = LearningMemoryRepository(tmp_path / "learned-skills.sqlite3")
    observation = (0.1, 0.2, -0.3)
    action = (0.0, 1.0)

    assert memory.record_outcome(
        observation=observation, action=action, reward=1.0,
        individual_id="agent-1", consequences=("objective.completed",),
    ) is False
    assert memory.query(observation) == ()

    memory.record_outcome(
        observation=observation, action=action, reward=1.0,
        individual_id="agent-2", consequences=("objective.completed",),
    )
    became_valid = memory.record_outcome(
        observation=observation, action=action, reward=1.0,
        individual_id="agent-3", consequences=("objective.completed",),
    )

    assert became_valid is True
    skills = memory.query(observation)
    assert len(skills) == 1
    assert skills[0]["action"] == [0.0, 1.0]
    assert skills[0]["successes"] == 3
    assert skills[0]["confidence"] == 1.0
    assert set(skills[0]["contributors"]) == {"agent-1", "agent-2", "agent-3"}


def test_isolated_failure_does_not_create_a_permanent_memory(tmp_path):
    memory = LearningMemoryRepository(tmp_path / "learned-skills.sqlite3")

    stored = memory.record_outcome(
        observation=(0.1, 0.2), action=(1.0, 0.0), reward=-1.0,
        individual_id="agent-failed", consequences=("collision.resolved",),
    )

    assert stored is False
    assert memory.stats() == {"validated": 0, "candidate": 0, "refuted": 0}
    assert memory.query((0.1, 0.2)) == ()


def test_repeated_failures_refute_an_existing_pattern(tmp_path):
    memory = LearningMemoryRepository(tmp_path / "learned-skills.sqlite3")
    observation = (0.4, 0.5)
    action = (0.0, 1.0)

    for number in range(3):
        memory.record_outcome(
            observation=observation, action=action, reward=1.0,
            individual_id=f"success-{number}", consequences=("discovery.new",),
        )

    assert len(memory.query(observation)) == 1

    for number in range(3):
        memory.record_outcome(
            observation=observation, action=action, reward=-1.0,
            individual_id=f"failure-{number}", consequences=("collision.resolved",),
        )

    assert memory.query(observation) == ()
    assert memory.stats()["refuted"] == 1


def test_zero_reward_without_consequence_is_not_saved(tmp_path):
    memory = LearningMemoryRepository(tmp_path / "learned-skills.sqlite3")

    assert memory.record_outcome(
        observation=(0.0, 0.0), action=(0.5, -0.5), reward=0.0,
        individual_id="agent-id",
    ) is False
    assert memory.stats() == {"validated": 0, "candidate": 0, "refuted": 0}


def test_different_contexts_do_not_share_skills(tmp_path):
    memory = LearningMemoryRepository(tmp_path / "learned-skills.sqlite3")
    observation = (0.1, 0.2)
    action = (0.0, 1.0)

    for number in range(3):
        memory.record_outcome(
            observation=observation, action=action, reward=1.0,
            individual_id=f"agent-{number}", consequences=("discovery.new",),
        )

    assert memory.query((0.1, 0.2))
    assert memory.query((0.9, 0.8)) == ()
