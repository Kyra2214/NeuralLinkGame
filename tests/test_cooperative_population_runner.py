"""Testes da execução cooperativa em duas fases. Reservados à validação final."""
import unittest
from types import SimpleNamespace

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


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

    def test_replayed_action_tick_publishes_nothing_and_next_tick_resumes(self):
        # Ramo de replay de _step_cooperative (auditoria §2.6): quando decide()
        # devolve só a ação física (2 valores), o tick não publica payload e
        # o tick seguinte — com saídas neurais completas — retoma a publicação.
        # Cobertura ao nível do runner: com cérebros conformes da fábrica o
        # decide() só devolve 2 valores quando extra_output_size > 0,
        # combinação que o decide() atual não suporta (ver
        # test_cooperative_codec_guard.py); aqui o fake isola o ramo.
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
        # Tick 1: "a" tem a ação replayada (só a ação física, sem payload).
        episodes[0].output = (0.1, 0.2)
        runner.step_all()
        self.assertEqual(episodes[0].action, (0.1, 0.2))
        self.assertEqual(len(bus.read(recipient_id="b", tick=1)), 0)
        self.assertEqual(len(bus.read(recipient_id="a", tick=1)), 1)
        seen_a = {msg.sequence for msg in bus.read(recipient_id="a", tick=1)}
        seen_b = {msg.sequence for msg in bus.read(recipient_id="b", tick=1)}
        # Tick 2: "a" volta a decidir com o cérebro — a publicação retoma.
        # TTL 2 mantém as mensagens do tick 1 visíveis: só contam as novas.
        episodes[0].output = (0.1, 0.2, 0.7, 0.8)
        runner.step_all()
        new_b = {
            msg.sequence for msg in bus.read(recipient_id="b", tick=2)
        } - seen_b
        new_a = {
            msg.sequence for msg in bus.read(recipient_id="a", tick=2)
        } - seen_a
        self.assertEqual(len(new_b), 1)
        self.assertEqual(len(new_a), 1)

    def test_real_episodes_with_route_on_exchange_messages(self):
        # Falso negativo da auditoria §2.5: os fakes acima têm
        # brain.input_size == codec.input_size e nenhum bloco extra — um
        # episódio real tem sempre 12 extras (rota). Este teste usa episódios
        # reais da fábrica: cérebro 47 + codec 35, rota ligada.
        phase = create_single_goal_400_phase()
        population = PopulationFactory().create(
            phase,
            population_size=2,
            seed=11,
            simulation_config=SimulationConfig(seed=11, max_steps_per_episode=400),
            cooperative_message_payload_size=2,
            cooperative_max_messages=1,
        )
        bus = TeamCommunicationBus(default_ttl_ticks=1)
        member_ids = tuple(member.member_id for member in population.members)
        codecs = {
            member.member_id: CooperativeDecisionCodec(
                bus, member_ids, member.member_id,
                member.episode.agent.get_component(SensorSuite).input_size,
                member.episode.agent.action_size, 2, 1,
            )
            for member in population.members
        }
        for member in population.members:
            self.assertEqual(member.brain.input_size, 47)
            self.assertEqual(member.episode.extra_input_size, 12)
            self.assertEqual(codecs[member.member_id].input_size, 35)
        runner = PopulationRunner(population, cooperative_codecs=codecs)
        try:
            runner.step_all()
            self.assertEqual(len(bus.read(recipient_id=member_ids[0], tick=1)), 1)
            self.assertEqual(len(bus.read(recipient_id=member_ids[1], tick=1)), 1)
            seen = {
                member_id: {
                    msg.sequence
                    for msg in bus.read(recipient_id=member_id, tick=1)
                }
                for member_id in member_ids
            }
            runner.step_all()
            tick = population.members[0].episode.world.tick
            self.assertEqual(tick, 2)
            # TTL 1 mantém as mensagens do tick 1 visíveis no tick 2: só
            # contam as sequências novas.
            for member_id in member_ids:
                new = {
                    msg.sequence
                    for msg in bus.read(recipient_id=member_id, tick=2)
                } - seen[member_id]
                self.assertEqual(len(new), 1)
        finally:
            runner.close()


if __name__ == "__main__":
    unittest.main()
