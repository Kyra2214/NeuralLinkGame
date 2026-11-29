import pytest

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
    cells = memory.get_known_cells(map_id="fire-red:map-1")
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


def test_episode_runner_exposes_shared_cell_knowledge_to_a_heritor(tmp_path):
    from neural_link_game.engine.episode import EpisodeRunner
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase

    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    phase = create_single_goal_400_phase()
    predecessor = EpisodeRunner(phase, individual_id="I1")
    predecessor.world_knowledge_memory = memory
    predecessor.record_world_observation(
        cell_x=200,
        cell_y=0,
        attributes={"color": "green", "terrain": "grass"},
    )

    heir = EpisodeRunner(phase, individual_id="I2")
    heir.world_knowledge_memory = memory
    inherited = heir.query_world_cell_knowledge(cell_x=200, cell_y=0)

    assert inherited is not None
    assert inherited["attributes"]["color"]["value"] == "green"
    assert inherited["attributes"]["color"]["individual_id"] == "I1"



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


def test_heir_can_read_experience_but_does_not_receive_its_points(tmp_path):
    from neural_link_game.engine.episode import EpisodeRunner
    from neural_link_game.examples.reference_maps import create_single_goal_400_phase

    memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
    predecessor = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="I1"
    )
    predecessor.world_knowledge_memory = memory
    predecessor.record_world_observation(
        cell_x=100, cell_y=0, attributes={"terrain": "grass"},
        experience_delta=-2, entry_direction="north",
    )

    heir = EpisodeRunner(
        create_single_goal_400_phase(), individual_id="I2"
    )
    heir.world_knowledge_memory = memory
    inherited = heir.query_world_cell_knowledge(cell_x=100, cell_y=0)

    assert inherited["experiences"][0]["experience_delta"] == -2
    assert heir.score_tracker.score == 0
