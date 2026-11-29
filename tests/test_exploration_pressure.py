from neural_link_game.evolution.exploration import ExplorationPressureTracker


def test_exploration_pressure_uses_exact_green_tick_samples_and_half_mean():
    tracker = ExplorationPressureTracker()
    tracker.record_green(tick=89, cell=(10, 20))
    for tick in range(1, 101):
        tracker.advance(tick=tick)
    assert tracker.samples == [89]

    tracker.record_green(tick=120, cell=(12, 20))
    for tick in range(101, 201):
        tracker.advance(tick=tick)
    tracker.record_green(tick=130, cell=(13, 20))
    for tick in range(201, 301):
        tracker.advance(tick=tick)

    assert tracker.samples == [89, 120, 130]
    assert tracker.threshold == 57


def test_exploration_penalty_repeats_each_half_average_interval():
    tracker = ExplorationPressureTracker()
    tracker.record_green(tick=10, cell=(1, 1))
    for tick in range(1, 101):
        penalties = tracker.advance(tick=tick)
    assert tracker.threshold == 5
    assert tracker.penalties_applied > 0
    assert all(value == -10 for value in penalties)


def test_new_green_resets_unproductive_exploration_counter():
    tracker = ExplorationPressureTracker()
    tracker.record_green(tick=10, cell=(1, 1))
    for tick in range(1, 20):
        tracker.advance(tick=tick)
    tracker.record_green(tick=20, cell=(2, 1))
    assert tracker.steps_since_green == 0
    assert tracker.penalties_applied == 0
