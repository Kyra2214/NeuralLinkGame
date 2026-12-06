from neural_link_game.evolution.exploration import ExplorationPressureTracker


def _run_to(tracker, start, end):
    for tick in range(start, end + 1):
        tracker.advance(tick=tick)


def test_each_100_step_cycle_records_last_green_distance_not_turn_end():
    tracker = ExplorationPressureTracker()
    _run_to(tracker, 1, 88)
    tracker.record_green(tick=89, cell=(89, 200), distance_from_origin=89)
    _run_to(tracker, 89, 100)
    assert tracker.samples == [89]

    _run_to(tracker, 101, 119)
    tracker.record_green(tick=120, cell=(120, 200), distance_from_origin=120)
    tracker.record_green(tick=130, cell=(130, 200), distance_from_origin=130)
    _run_to(tracker, 130, 200)
    assert tracker.samples == [89, 130]
    assert tracker.threshold == 55


def test_pressure_interval_is_half_the_mean_of_cycle_green_distances():
    tracker = ExplorationPressureTracker()
    tracker.record_green(tick=89, cell=(100, 200), distance_from_origin=100)
    _run_to(tracker, 1, 100)
    tracker.record_green(tick=189, cell=(120, 200), distance_from_origin=120)
    _run_to(tracker, 101, 200)
    tracker.record_green(tick=289, cell=(130, 200), distance_from_origin=130)
    _run_to(tracker, 201, 300)
    assert tracker.samples == [100.0, 120.0, 130.0]
    assert tracker.threshold == 58


def test_new_green_resets_unproductive_exploration_counter():
    tracker = ExplorationPressureTracker()
    tracker.record_green(tick=10, cell=(1, 1), distance_from_origin=100)
    _run_to(tracker, 1, 30)
    tracker.record_green(tick=31, cell=(2, 1), distance_from_origin=120)
    assert tracker.steps_since_green == 0
    assert tracker.penalties_applied == 0

def test_no_own_discovery_first_penalty_occurs_at_step_150():
    tracker = ExplorationPressureTracker()

    for tick in range(1, 150):
        assert tracker.advance(tick=tick) == ()

    assert tracker.advance(tick=150) == (-10,)
    assert tracker.advance(tick=151) == ()
    assert tracker.steps_since_green == 51


def test_no_own_discovery_penalty_repeats_every_50_steps():
    tracker = ExplorationPressureTracker()

    assert tracker.advance(tick=150) == (-10,)
    assert tracker.advance(tick=199) == ()
    assert tracker.advance(tick=200) == (-10,)
    assert tracker.advance(tick=250) == (-10,)


def test_own_green_discovery_resets_pressure_clock():
    tracker = ExplorationPressureTracker()

    assert tracker.advance(tick=150) == (-10,)
    tracker.record_green(
        tick=151,
        cell=(151, 200),
        distance_from_origin=151,
    )
    assert tracker.advance(tick=200) == ()
    assert tracker.steps_since_green == 49
    # A amostra do ciclo 200 atualiza o intervalo para round(151 / 2) = 76.
    assert tracker.advance(tick=226) == ()
    assert tracker.advance(tick=227) == (-10,)

def test_single_discovered_route_uses_its_distance_halved_without_extra_averaging():
    tracker = ExplorationPressureTracker()
    tracker.record_green(
        tick=40,
        cell=(120, 200),
        distance_from_origin=120,
    )

    # Uma única rota: a média de um único valor é o próprio valor.
    assert tracker.threshold == 60
    assert tracker.samples == []


def test_any_new_global_discovery_resets_pressure_without_spatial_data():
    tracker = ExplorationPressureTracker()
    assert tracker.advance(tick=150) == (-10,)

    tracker.record_discovery(tick=151)

    assert tracker.last_discovery_tick == 151
    assert tracker.last_green_tick is None
    assert tracker.steps_since_green == 0
    assert tracker.penalties_applied == 0
    assert tracker.advance(tick=200) == ()

