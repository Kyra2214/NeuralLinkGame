"""Habilidades antigas em fase combinada (roadmap Fase 17, verificação final).

Um agente roteirizado (sem rede neural) percorre a fase composta de
referência. O teste comprova que cada habilidade declarada continua
demonstrável quando combinada, e que a execução é determinística. Não prova
aprendizagem: apenas que o runtime permite cada habilidade na fase combinada.
"""

import json
import math
import unittest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.curriculum.skills import SkillDefinition
from neural_link_game.domain.interactions import Carryable, CarrySlot
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_compound_interaction_phase

ROUTE = [(4.0, 2.0), (8.0, 2.0), (10.0, 2.0), (11.5, 2.0), (8.0, 8.0), (13.0, 6.0), (18.0, 10.0)]


def _run_scripted() -> EpisodeRunner:
    runner = EpisodeRunner(
        create_compound_interaction_phase(),
        SimulationConfig(seed=1, fixed_delta_seconds=0.1, max_steps_per_episode=3000),
    )
    index = 0
    while runner.status == "running":
        position = runner.agent.transform.position
        dx, dy = ROUTE[index][0] - position.x, ROUTE[index][1] - position.y
        distance = math.hypot(dx, dy)
        if distance < 0.4 and index < len(ROUTE) - 1:
            index += 1
            continue
        runner.step((dx / distance, dy / distance))
    return runner


class CombinedPhaseSkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.runner = _run_scripted()

    def test_scripted_agent_completes_combined_phase(self) -> None:
        self.assertEqual(self.runner.status, "success")
        self.assertEqual(self.runner.objectives.phase_state, "won")

    def test_every_declared_skill_is_demonstrated(self) -> None:
        completed = {
            objective_id
            for objective_id, status in self.runner.objectives.statuses.items()
            if status.name == "COMPLETED"
        }
        skills = [
            SkillDefinition.from_dict(item)
            for item in self.runner.phase.metadata["curriculum"]["skills"]
        ]
        self.assertEqual(
            {skill.skill_id for skill in skills},
            {"key-and-door", "enemy-neutralization", "object-transport", "compound-planning"},
        )
        for skill in skills:
            self.assertTrue(set(skill.objective_ids) <= completed, skill.skill_id)

    def test_transport_releases_crate_at_destination(self) -> None:
        slot = self.runner.agent.components.get(CarrySlot)
        self.assertIsNone(slot.carried_entity_id)
        crate = self.runner.world.get_entity("supply-crate")
        self.assertIsNone(crate.components.get(Carryable).holder_entity_id)

    def test_run_is_deterministic(self) -> None:
        other = _run_scripted()
        self.assertEqual(other.world.tick, self.runner.world.tick)
        first = json.loads(self.runner.result().record_json)["payload"]["trajectory"]
        second = json.loads(other.result().record_json)["payload"]["trajectory"]
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
