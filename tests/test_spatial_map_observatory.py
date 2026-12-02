import json
import sqlite3

from neural_link_game.examples.render_spatial_map import (
    load_life_history, load_map, render_html,
)


def _database(path):
    connection = sqlite3.connect(path)
    connection.execute("""
        CREATE TABLE cell_observations (
            observation_id INTEGER PRIMARY KEY,
            observation_group_id TEXT NOT NULL,
            map_id TEXT NOT NULL,
            layer_id TEXT NOT NULL,
            cell_x INTEGER NOT NULL,
            cell_y INTEGER NOT NULL,
            attribute_key TEXT NOT NULL,
            value_json TEXT NOT NULL,
            individual_id TEXT NOT NULL,
            generation INTEGER NOT NULL,
            episode_id TEXT NOT NULL,
            tick INTEGER NOT NULL,
            confidence REAL NOT NULL,
            experience_delta INTEGER,
            entry_direction TEXT,
            experience_note TEXT,
            observed_at REAL NOT NULL
        )
    """)
    rows = [
        (1, "g1", "phase:1", "default", 0, 2, "observed", "true", "000001", 0, "ep1", 0, 1.0, None, None, "spawn", 1.0),
        (2, "g2", "phase:1", "default", 1, 2, "observed", "true", "000001", 0, "ep1", 1, 1.0, None, "1:0", "walk", 2.0),
        (3, "g3", "phase:1", "default", 1, 2, "observed", "true", "000002", 1, "ep2", 0, 1.0, None, None, "inherited route reached", 3.0),
    ]
    connection.executemany(
        "INSERT INTO cell_observations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    connection.commit()
    connection.close()


def test_load_map_deduplicates_global_cells_and_keeps_life_paths(tmp_path):
    database = tmp_path / "heritage.sqlite3"
    _database(database)

    map_id, cells, paths_and_positions = load_map(database, None)

    assert map_id == "phase:1"
    assert len(cells) == 2
    repeated = next(cell for cell in cells if (cell["x"], cell["y"]) == (1, 2))
    assert repeated["visits"] == 2
    assert set(repeated["individuals"]) == {"000001", "000002"}
    paths = paths_and_positions[:-1]
    positions = paths_and_positions[-1]["_positions"]
    assert len(paths) == 2
    assert len(positions) == 2
    assert {item["individual_id"] for item in positions} == {"000001", "000002"}


def test_render_html_is_standalone_and_does_not_expose_goal_coordinates(tmp_path):
    database = tmp_path / "heritage.sqlite3"
    _database(database)
    map_id, cells, paths_and_positions = load_map(database, None)

    html = render_html(map_id, cells, paths_and_positions, 400, 400)

    assert "<canvas id=\"map\">" in html
    assert "trajetórias registradas" in html
    assert "phase:1" in html
    assert "external" not in html.lower()


def _episode_database(path):
    connection = sqlite3.connect(path)
    connection.execute("""
        CREATE TABLE individual_episodes (
            episode_id TEXT PRIMARY KEY,
            individual_id TEXT NOT NULL,
            generation INTEGER NOT NULL,
            phase_id TEXT NOT NULL,
            phase_revision TEXT NOT NULL,
            outcome TEXT NOT NULL,
            score INTEGER NOT NULL,
            final_tick INTEGER NOT NULL,
            metrics_json TEXT NOT NULL,
            experience_json TEXT NOT NULL,
            record_json TEXT NOT NULL,
            initial_state_json TEXT NOT NULL,
            final_state_json TEXT NOT NULL,
            recorded_at REAL NOT NULL
        )
    """)
    record = {
        "kind": "episode_record",
        "schema_version": 1,
        "payload": {
            "metadata": {"individual_id": "agent-1", "generation": 3},
            "events": [{"sequence": 1, "tick": 2, "name": "door.opened", "payload": {"door_id": "d1"}}],
            "observations": [{"tick": 1, "individual_id": "agent-1", "values": [0.1, 0.2]}],
            "actions": [{"tick": 1, "individual_id": "agent-1", "values": [0.0, 1.0]}],
            "network_traces": [{"tick": 1, "individual_id": "agent-1", "trace": {"outputs": [0.0, 1.0]}}],
            "outcome": "completed",
            "final_tick": 2,
            "individual_state": {"initial": {"x": 0}, "final": {"x": 2}},
        },
    }
    connection.execute(
        """INSERT INTO individual_episodes VALUES (
            ?,?,?,?,?,?,?,?,?,?,?,?,?,?
        )""",
        (
            "episode-1", "agent-1", 3, "phase:1", "1", "completed", 12, 2,
            json.dumps({"steps": 2}), json.dumps({"items": []}),
            json.dumps(record), json.dumps({"x": 0}), json.dumps({"x": 2}), 1.0,
        ),
    )
    connection.commit()
    connection.close()


def test_load_life_history_reads_complete_persisted_record_read_only(tmp_path):
    database = tmp_path / "episodes.sqlite3"
    _episode_database(database)

    lives = load_life_history(database)

    assert len(lives) == 1
    life = lives[0]
    assert life["individual_id"] == "agent-1"
    assert life["generation"] == 3
    assert life["events"][0]["name"] == "door.opened"
    assert life["observations"][0]["values"] == [0.1, 0.2]
    assert life["actions"][0]["values"] == [0.0, 1.0]
    assert life["network_traces"][0]["trace"]["outputs"] == [0.0, 1.0]
    assert life["individual_state"]["final"] == {"x": 2}


def test_observatory_renders_filterable_life_timeline_without_changing_map(tmp_path):
    heritage = tmp_path / "heritage.sqlite3"
    episodes = tmp_path / "episodes.sqlite3"
    _database(heritage)
    _episode_database(episodes)
    map_id, cells, paths = load_map(heritage, None)
    lives = load_life_history(episodes)

    html = render_html(map_id, cells, paths, 400, 400, lives=lives)

    assert "Histórico integral das vidas" in html
    assert 'id="lifeIndividual"' in html
    assert 'id="lifeGeneration"' in html
    assert 'id="lifeEpisode"' in html
    assert "door.opened" in html
    assert "Observação" in html
    assert "Ação" in html
    assert "Estados inicial e final" in html
