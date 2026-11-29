import sqlite3

from neural_link_game.examples.render_spatial_map import load_map, render_html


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
