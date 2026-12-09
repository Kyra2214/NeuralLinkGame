import pytest

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _record(memory, *, individual="I1", generation=0, tick=200, color="green"):
    return memory.record_cell_observation(
        map_id="fire-red:map-1",
        cell_x=200,
        cell_y=0,
        attributes={"color": color, "terrain": "grass"},
        individual_id=individual,
        generation=generation,
        episode_id=f"episode-{individual}",
        tick=tick,
        confidence=0.9,
    )


def test_heir_can_read_cell_observed_by_dead_predecessor(tmp_path):
    database = tmp_path / "world.sqlite3"
    first_life = WorldKnowledgeMemory(database)
    _record(first_life, individual="I1")

    heir_memory = WorldKnowledgeMemory(database)
    cell = heir_memory.get_cell_knowledge(
        map_id="fire-red:map-1", cell_x=200, cell_y=0
    )

    assert cell is not None
    assert cell["attributes"]["color"]["value"] == "green"
    assert cell["attributes"]["color"]["individual_id"] == "I1"
    assert cell["attributes"]["color"]["generation"] == 0


def test_new_observation_updates_current_view_without_erasing_history(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _record(memory, individual="I1", color="green")
    _record(memory, individual="I2", generation=1, tick=15, color="blue")

    cell = memory.get_cell_knowledge(
        map_id="fire-red:map-1", cell_x=200, cell_y=0
    )

    assert cell["attributes"]["color"]["value"] == "blue"
    assert cell["attributes"]["color"]["individual_id"] == "I2"
    color_history = [item for item in cell["history"] if item["attribute"] == "color"]
    assert [item["value"] for item in color_history] == ["green", "blue"]
    assert color_history[0]["individual_id"] == "I1"


def test_world_knowledge_is_partitioned_by_map_and_layer(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _record(memory)
    assert memory.get_cell_knowledge(
        map_id="another-map", cell_x=200, cell_y=0
    ) is None
    assert memory.get_cell_knowledge(
        map_id="fire-red:map-1", layer_id="underground",
        cell_x=200, cell_y=0,
    ) is None


def test_get_known_cells_lists_shared_environment_knowledge(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    _record(memory)
    memory.record_cell_observation(
        map_id="fire-red:map-1", cell_x=201, cell_y=0,
        attributes={"color": "brown"}, individual_id="I2",
        generation=1, episode_id="episode-I2", tick=12,
    )
    # Módulo 26 (E3): a lista integral é só do avaliador.
    cells = memory.get_known_cells(
        map_id="fire-red:map-1", reader_id="operator",
        authorization=issue_evaluator_authorization(),
    )
    assert [(cell["cell"]["x"], cell["cell"]["y"]) for cell in cells] == [
        (200, 0), (201, 0)
    ]


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan")])
def test_invalid_confidence_is_rejected(tmp_path, confidence):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    with pytest.raises(ValueError):
        memory.record_cell_observation(
            map_id="map", cell_x=0, cell_y=0, attributes={"color": "green"},
            individual_id="I1", generation=0, episode_id="e1", tick=0,
            confidence=confidence,
        )


def test_invalid_empty_attributes_are_rejected(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    with pytest.raises(ValueError):
        memory.record_cell_observation(
            map_id="map", cell_x=0, cell_y=0, attributes={},
            individual_id="I1", generation=0, episode_id="e1", tick=0,
        )


def test_episode_runner_exposes_lineage_cell_knowledge_to_a_heritor(tmp_path):
    from neural_link_game.engine.episode import EpisodeRunner
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase
    from neural_link_game.memory.population_memory import PopulationMemoryManager

    population = PopulationMemoryManager(tmp_path / "population")
    world = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()

    predecessor_memory = population.acquire("I1")
    predecessor = EpisodeRunner(phase, individual_id="I1")
    predecessor.world_knowledge_memory = world
    predecessor.individual_memory = predecessor_memory
    predecessor.record_world_observation(
        cell_x=200,
        cell_y=0,
        attributes={"color": "green", "terrain": "grass"},
    )

    population.consolidate_and_release(
        individual_id="I1", generation=0, episode_id=predecessor.episode_id
    )
    heir_memory = population.acquire("I2")
    inherited_knowledge = population.load_inheritance(
        parent_id="I1", child_id="I2", child_memory=heir_memory
    )
    heir = EpisodeRunner(phase, individual_id="I2")
    heir.world_knowledge_memory = world
    heir.individual_memory = heir_memory
    heir.inherited_knowledge = inherited_knowledge

    inherited = heir.query_world_cell_knowledge(cell_x=200, cell_y=0)

    assert inherited is not None
    assert inherited["source"] == "ancestral"
    assert inherited["payload"]["attributes"]["color"] == "green"
    assert inherited["payload"]["attributes"]["terrain"] == "grass"
    assert inherited["evidence"][0]["individual_id"] == "I1"


def test_cell_experience_records_result_direction_and_provenance(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    memory.record_cell_observation(
        map_id="map", cell_x=100, cell_y=0,
        attributes={"terrain": "grass", "color": "green"},
        individual_id="I1", generation=0, episode_id="e1", tick=25,
        experience_delta=-2, entry_direction="north",
        experience_note="Explorou pelo lado de cima e não encontrou descoberta.",
    )

    cell = memory.get_cell_knowledge(
        map_id="map", cell_x=100, cell_y=0, include_history=True
    )

    assert len(cell["experiences"]) == 1
    experience = cell["experiences"][0]
    assert experience["experience_delta"] == -2
    assert experience["entry_direction"] == "north"
    assert experience["individual_id"] == "I1"
    assert experience["experience_note"].startswith("Explorou")
    assert len(cell["history"]) == 2


def test_cell_keeps_positive_and_negative_experience_history(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    common = {
        "map_id": "map", "cell_x": 198, "cell_y": 0,
        "attributes": {"discovery": "something-new"},
    }
    memory.record_cell_observation(
        **common, individual_id="I1", generation=0, episode_id="e1",
        tick=10, experience_delta=2, entry_direction="east",
    )
    memory.record_cell_observation(
        **common, individual_id="I2", generation=1, episode_id="e2",
        tick=30, experience_delta=-2, entry_direction="west",
    )

    cell = memory.get_cell_knowledge(
        map_id="map", cell_x=198, cell_y=0, include_history=True
    )

    assert [item["experience_delta"] for item in cell["experiences"]] == [2, -2]
    assert [item["individual_id"] for item in cell["experiences"]] == ["I1", "I2"]


def test_heir_inherits_cell_experience_but_not_its_points(tmp_path):
    from neural_link_game.engine.episode import EpisodeRunner
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase
    from neural_link_game.memory.population_memory import PopulationMemoryManager

    population = PopulationMemoryManager(tmp_path / "population")
    world = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()

    predecessor_memory = population.acquire("I1")
    predecessor = EpisodeRunner(phase, individual_id="I1")
    predecessor.world_knowledge_memory = world
    predecessor.individual_memory = predecessor_memory
    predecessor.record_world_observation(
        cell_x=100, cell_y=0, attributes={"terrain": "grass"},
        experience_delta=-2, entry_direction="north",
        experience_note="A entrada pelo norte terminou em perda de pontos.",
    )

    population.consolidate_and_release(
        individual_id="I1", generation=0, episode_id=predecessor.episode_id
    )
    heir_memory = population.acquire("I2")
    inherited_knowledge = population.load_inheritance(
        parent_id="I1", child_id="I2", child_memory=heir_memory
    )
    heir = EpisodeRunner(phase, individual_id="I2")
    heir.world_knowledge_memory = world
    heir.individual_memory = heir_memory
    heir.inherited_knowledge = inherited_knowledge

    inherited = heir.query_world_cell_knowledge(cell_x=100, cell_y=0)

    assert inherited is not None
    assert inherited["payload"]["experience_delta"] == -2
    assert inherited["payload"]["entry_direction"] == "north"
    assert "perda de pontos" in inherited["payload"]["experience_note"]
    assert inherited["evidence"][0]["individual_id"] == "I1"
    assert heir.score_tracker.score == 0


def test_schema_v1_database_migrates_without_losing_observations(tmp_path):
    import sqlite3

    database = tmp_path / "legacy-world.sqlite3"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE world_knowledge_metadata (
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        );
        INSERT INTO world_knowledge_metadata(key, value)
        VALUES ('schema_version', '1');
        CREATE TABLE cell_observations (
            observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            observation_group_id TEXT NOT NULL,
            map_id TEXT NOT NULL, layer_id TEXT NOT NULL,
            cell_x INTEGER NOT NULL, cell_y INTEGER NOT NULL,
            attribute_key TEXT NOT NULL, value_json TEXT NOT NULL,
            individual_id TEXT NOT NULL, generation INTEGER NOT NULL,
            episode_id TEXT NOT NULL, tick INTEGER NOT NULL,
            confidence REAL NOT NULL, observed_at REAL NOT NULL
        );
        INSERT INTO cell_observations(
            observation_group_id, map_id, layer_id, cell_x, cell_y,
            attribute_key, value_json, individual_id, generation,
            episode_id, tick, confidence, observed_at
        ) VALUES (
            'old-group', 'map', 'default', 12, 4, 'color', '"green"',
            'I-old', 0, 'old-episode', 8, 1.0, 1000.0
        );
        """
    )
    connection.commit()
    connection.close()

    memory = WorldKnowledgeMemory(database)
    cell = memory.get_cell_knowledge(
        map_id="map", cell_x=12, cell_y=4, include_history=True
    )

    assert cell["attributes"]["color"]["value"] == "green"
    assert cell["history"][0]["individual_id"] == "I-old"
    assert cell["history"][0]["experience_delta"] is None


def test_live_individuals_and_heirs_use_the_same_collective_conversation(tmp_path):
    from neural_link_game.engine.episode import EpisodeRunner
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase

    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    sender = EpisodeRunner(phase, individual_id="I1")
    sender.world_knowledge_memory = memory
    message_id = sender.publish_collective_message(
        "cell-experience",
        {
            "cell": {"x": 198, "y": 0},
            "result": 2,
            "discovery": "Encontrou uma passagem útil.",
            "direction": "east",
        },
    )

    living_peer = EpisodeRunner(phase, individual_id="I2")
    living_peer.world_knowledge_memory = memory
    live_messages = living_peer.read_collective_messages()
    assert len(live_messages) == 1
    assert live_messages[0]["message_id"] == message_id
    assert live_messages[0]["sender_id"] == "I1"
    assert live_messages[0]["payload"]["result"] == 2

    heir = EpisodeRunner(phase, individual_id="I3")
    heir.world_knowledge_memory = memory
    inherited_messages = heir.read_collective_messages()
    assert inherited_messages == live_messages
    assert heir.score_tracker.score == 0


def test_collective_messages_support_broadcast_and_private_recipient(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    common = {
        "map_id": "map", "sender_id": "I1", "generation": 0,
        "episode_id": "e1", "tick": 10, "message_type": "warning",
    }
    memory.publish_message(**common, payload={"notice_id": 100}, recipient_id="I2")
    memory.publish_message(**common, payload={"notice_id": 200})

    assert [m["payload"]["notice_id"] for m in memory.read_messages(
        map_id="map", reader_id="I2"
    )] == [100, 200]
    assert [m["payload"]["notice_id"] for m in memory.read_messages(
        map_id="map", reader_id="I3"
    )] == [200]


def test_collective_message_cursor_reads_only_new_messages(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    common = {
        "map_id": "map", "sender_id": "I1", "generation": 0,
        "episode_id": "e1", "tick": 10, "message_type": "report",
    }
    first = memory.publish_message(**common, payload={"n": 1})
    memory.publish_message(**common, payload={"n": 2})

    messages = memory.read_messages(
        map_id="map", reader_id="I2", after_message_id=first
    )
    assert [message["payload"]["n"] for message in messages] == [2]
