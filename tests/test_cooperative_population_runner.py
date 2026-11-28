"""Testes da integração cooperativa ao PopulationRunner. Não executados."""
import unittest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from tests.support import make_reference_phase


class CooperativePopulationRunnerTests(unittest.TestCase):
    def test_runner_accepts_codec_only_when_brain_shapes_match(self):
        phase = make_reference_phase()
        factory = PopulationFactory()
        base = factory.create(phase, population_size=1, seed=5)
        member = base.members[0]
        local_size = member.episode.agent.get_component(
            __import__("neural_link_game.domain.sensors", fromlist=["SensorSuite"]).SensorSuite
        ).input_size
        action_size = member.episode.agent.action_size
        codec = CooperativeDecisionCodec(
            TeamCommunicationBus(), (member.member_id,), member.member_id,
            local_size, action_size, 2,
        )
        member.episode.attach_brain(
            NeuralNetwork(NeuralNetworkConfig(
                input_size=codec.input_size, hidden_layers=(8,),
                output_size=codec.output_size,
            ), seed=7),
            brain_id=member.brain_id, generation=member.generation,
        )
        PopulationRunner(base, cooperative_codecs={member.member_id: codec})
        with self.assertRaises(ValueError):
            PopulationRunner(base, cooperative_codecs={
                member.member_id: CooperativeDecisionCodec(
                    TeamCommunicationBus(), (member.member_id,), member.member_id,
                    local_size + 1, action_size, 2,
                )
            })


if __name__ == "__main__":
    unittest.main()
