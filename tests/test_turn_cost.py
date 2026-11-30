"""Custo por tick: uma observação reaproveitada e uma leitura do chat por indivíduo (V1, V2)."""
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_simple_route_phase


def _member(seed=1):
    population = PopulationFactory().create(
        create_simple_route_phase(), population_size=1, seed=seed
    )
    return population.members[0]


def _run(member, ticks):
    episode = member.episode
    for _ in range(ticks):
        if episode.status != "running":
            break
        observation = episode.observe()
        episode.step(episode.decide(observation))
    return episode.agent.transform.position, episode.score_tracker.score, episode.world.tick


def test_step_reuses_the_observation_of_the_tick():
    episode = _member().episode
    calls = []
    original = episode._compute_observation
    episode._compute_observation = lambda: calls.append(1) or original()
    observation = episode.observe()
    episode.step(episode.decide(observation))
    # observe() + observação do próximo estado; o início do step reaproveita a primeira.
    assert len(calls) == 2


def test_reused_observation_gives_same_result_as_recomputing():
    reused = _member(seed=4)
    fresh = _member(seed=4)
    fresh.episode._observation_for_step = lambda: fresh.episode._observe(
        ingest=False, remember=False
    )
    assert _run(reused, 25) == _run(fresh, 25)


def test_cache_is_invalidated_when_individual_state_changes():
    episode = _member().episode
    episode.observe()
    assert episode._observation_cache is not None
    episode._touch_observation()
    assert episode._observation_cache is None


def test_cache_is_not_used_after_the_tick_advances():
    episode = _member().episode
    episode.observe()
    key = episode._observation_cache[0]
    episode.step(episode.decide(episode.observe()))
    assert episode._observation_key() != key


def test_chat_is_read_once_per_tick_in_continuous_mode():
    episode = _member().episode
    episode.collective_receive_mode = "continuous"
    reads = []
    episode._ingest_collective_messages = lambda: reads.append(episode.world.tick)
    for _ in range(5):
        if episode.status != "running":
            break
        observation = episode.observe()
        episode.step(episode.decide(observation))
    assert len(reads) == len(set(reads))
    assert len(reads) >= 1


def test_decide_reads_chat_when_observe_was_not_called():
    episode = _member().episode
    episode.collective_receive_mode = "continuous"
    reads = []
    episode._ingest_collective_messages = lambda: reads.append(1)
    episode.decide(episode._compute_observation())
    assert reads == [1]
