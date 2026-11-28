"""Testes da broad phase física. Reservados para validação final."""
import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.world import World


class PhysicsBroadphaseTests(unittest.TestCase):
    def test_sweep_and_prune_skips_distant_pairs_but_keeps_contacts(self):
        world = World()
        first = ModularIndividual.create_circle(
            "first", transform=Transform2D(position=Vector2(0.0, 0.0)), collider_radius=0.5
        )
        touching = ModularIndividual.create_circle(
            "touching", transform=Transform2D(position=Vector2(0.8, 0.0)), collider_radius=0.5
        )
        world.add_entity(first)
        world.add_entity(touching)
        for index in range(30):
            entity = ModularIndividual.create_circle(
                f"far-{index}",
                transform=Transform2D(position=Vector2(100.0 + index * 4.0, 100.0)),
                collider_radius=0.5,
            )
            world.add_entity(entity)
        physics = PhysicsSystem()
        physics.update(world, 0.0)
        self.assertTrue(any(contact.cause == "circle_circle" for contact in physics.last_contacts))
        self.assertLess(physics.last_candidate_pairs, physics.last_possible_pairs)
        self.assertEqual(physics.last_possible_pairs, 496)


if __name__ == "__main__":
    unittest.main()
