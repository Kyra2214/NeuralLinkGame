"""Testes da execução cooperativa em duas fases. Reservados à validação final."""
import unittest
from types import SimpleNamespace

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.engine.population_runner import PopulationRunner


class FakeEpisode:
    def __init__(self, member_id, bus, output):
        self.member_id = member_id
        self.bus = bus
        self.output = output
        self.status = "running"
        self.world = SimpleNamespace(tick=0)
        self.agent = SimpleNamespace(
            action_size=2,
            brain=SimpleNamespace(input_size=14, output_size=4),
            get_component=lambda _kind: SimpleNamespace(input_size=2),
        )
        self.seen = None
        self.codec = None
        self.score_tracker = SimpleNamespace(score=0)
        self.episode_id = member_id

    def attach_cooperative_codec(self, codec):
        self.codec = codec

    def observe(self):
        local = (0.0, 0.0)
        return (
            self.codec.encode_observation(local, tick=self.world.tick)
            if self.codec is not None else local
        )

    def decide(self, observation):
        self.seen = self.bus.read(recipient_id=self.member_id, tick=self.world.tick)
        return self.output

    def step(self, action):
        self.world.tick += 1
        self.action = action

    def result(self):
        return SimpleNamespace(
            status="success", reason=None, final_tick=self.world.tick,
            score=0, metrics={},
        )


class FakeMember:
    def __init__(self, member_id, episode):
        self.member_id = member_id
        self.episode = episode
        self.brain_id = member_id + "-brain"
        self.generation = 0
        self.history = []
        self.episode_recorded = False

    @property
    def brain(self):
        return self.episode.agent.brain


class FakePopulation:
    def __init__(self, members):
        self.members = members
        self.size = len(members)


class CooperativePopulationRunnerTests(unittest.TestCase):
    def test_messages_are_published_after_all_same_tick_decisions(self):
        bus = TeamCommunicationBus(default_ttl_ticks=2)
        episodes = [
            FakeEpisode("a", bus, (0.1, 0.2, 0.7, 0.8)),
            FakeEpisode("b", bus, (-0.1, -0.2, 0.3, 0.4)),
        ]
        members = [FakeMember("a", episodes[0]), FakeMember("b", episodes[1])]
        codecs = {
            member.member_id: CooperativeDecisionCodec(
                bus, ("a", "b"), member.member_id, 2, 2, 2,
            )
            for member in members
        }
        population = FakePopulation(members)
        population.active_members = tuple(members)
        runner = PopulationRunner(population, cooperative_codecs=codecs)
        runner.step_all(parallel=True)
        self.assertEqual(episodes[0].seen, ())
        self.assertEqual(episodes[1].seen, ())
        self.assertEqual(episodes[0].action, (0.1, 0.2))
        self.assertEqual(episodes[1].action, (-0.1, -0.2))
        self.assertEqual(len(bus.read(recipient_id="a", tick=1)), 1)
        self.assertEqual(len(bus.read(recipient_id="b", tick=1)), 1)


if __name__ == "__main__":
    unittest.main()
