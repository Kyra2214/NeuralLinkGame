"""Relógio de passo fixo, controle do runner e operações básicas do mundo."""

import unittest

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.clock import SimulationClock
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.engine.runner import RunnerState, SimulationRunner
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.world import World


def _entity(entity_id, x=0.0, y=0.0):
    return WorldEntity(entity_id=entity_id, entity_type="prop",
                       transform=Transform2D(position=Vector2(x, y)))


class ClockTests(unittest.TestCase):
    def test_accumulates_and_steps_in_fixed_increments(self) -> None:
        # 0,125 s é exato em binário: evita deriva do acumulador em ponto flutuante.
        clock = SimulationClock(0.125)
        deltas: list[float] = []
        self.assertEqual(clock.advance(0.3125, deltas.append), 2)
        self.assertEqual(deltas, [0.125, 0.125])
        self.assertEqual(clock.accumulated_seconds, 0.0625)
        self.assertEqual(clock.interpolation_alpha, 0.5)
        self.assertEqual(clock.advance(0.0625, deltas.append), 1)

    def test_step_cap_per_frame_keeps_remaining_time(self) -> None:
        clock = SimulationClock(0.125, max_steps_per_frame=3)
        self.assertEqual(clock.advance(1.0, lambda _d: None), 3)
        self.assertEqual(clock.accumulated_seconds, 0.625)
        self.assertEqual(clock.interpolation_alpha, 1.0)

    def test_reset_clears_accumulator(self) -> None:
        clock = SimulationClock(0.1)
        clock.advance(0.05, lambda _d: None)
        clock.reset()
        self.assertEqual(clock.accumulated_seconds, 0.0)

    def test_invalid_arguments_are_rejected(self) -> None:
        for bad in (0.0, -1.0, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                SimulationClock(bad)
        with self.assertRaises(ValueError):
            SimulationClock(0.1, max_steps_per_frame=0)
        clock = SimulationClock(0.1)
        for bad in (-0.1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                clock.advance(bad, lambda _d: None)


class RunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World()
        self.world.add_entity(_entity("a"))
        self.calls: list[float] = []
        self.runner = SimulationRunner(self.world, 0.125, update=lambda _w, d: self.calls.append(d))

    def test_frames_do_nothing_until_started(self) -> None:
        self.assertEqual(self.runner.state, RunnerState.READY)
        self.assertEqual(self.runner.advance_frame(1.0), 0)
        self.assertEqual(self.calls, [])

    def test_pause_resume_and_single_step(self) -> None:
        self.runner.start()
        self.assertEqual(self.runner.advance_frame(0.375), 3)
        with self.assertRaises(RuntimeError):
            self.runner.step_once()
        self.runner.pause()
        self.assertEqual(self.runner.advance_frame(0.375), 0)
        tick = self.world.tick
        self.runner.step_once()
        self.assertEqual(self.world.tick, tick + 1)
        self.runner.resume()
        self.assertEqual(self.runner.state, RunnerState.RUNNING)

    def test_stop_clears_accumulator_and_resume_restarts(self) -> None:
        self.runner.start()
        self.runner.advance_frame(0.0625)
        self.runner.stop()
        self.assertEqual(self.runner.state, RunnerState.STOPPED)
        self.assertEqual(self.runner.clock.accumulated_seconds, 0.0)
        self.runner.resume()
        self.assertEqual(self.runner.state, RunnerState.RUNNING)

    def test_advance_ticks_validates_and_runs_budget(self) -> None:
        self.runner.start()
        for bad in (-1, 1.5, True, "3"):
            with self.assertRaises(ValueError):
                self.runner.advance_ticks(bad)
        self.assertEqual(self.runner.advance_ticks(0), 0)
        self.assertEqual(self.runner.advance_ticks(4), 4)
        self.assertEqual(len(self.calls), 4)

    def test_reset_restores_initial_world(self) -> None:
        self.runner.start()
        self.world.set_transform("a", Transform2D(position=Vector2(9.0, 9.0)))
        self.runner.advance_ticks(5)
        self.runner.reset()
        self.assertEqual(self.runner.state, RunnerState.READY)
        self.assertEqual(self.world.tick, 0)
        self.assertEqual(self.world.get_transform("a").position, Vector2(0.0, 0.0))


class WorldTests(unittest.TestCase):
    def test_remove_entity_returns_it_and_rejects_unknown(self) -> None:
        world = World()
        world.add_entity(_entity("a"))
        removed = world.remove_entity("a")
        self.assertEqual(removed.entity_id, "a")
        with self.assertRaises(KeyError):
            world.get_entity("a")
        with self.assertRaises(KeyError):
            world.remove_entity("a")

    def test_duplicate_id_is_rejected(self) -> None:
        world = World()
        world.add_entity(_entity("a"))
        with self.assertRaises(ValueError):
            world.add_entity(_entity("a"))

    def test_set_transform_emits_event(self) -> None:
        world = World()
        world.add_entity(_entity("a"))
        world.set_transform("a", Transform2D(position=Vector2(2.0, 3.0)))
        self.assertEqual(world.get_transform("a").position, Vector2(2.0, 3.0))
        events = world.step()
        self.assertIn("entity.transformed", [event.name for event in events])

    def test_snapshot_is_independent_and_restore_rewinds(self) -> None:
        world = World()
        world.add_entity(_entity("a", 1.0, 1.0))
        world.step()
        # Módulo 29 (C4): o snapshot restaurável vem de snapshot_for.
        snapshot = world.snapshot_for(issue_evaluator_authorization())
        world.set_transform("a", Transform2D(position=Vector2(8.0, 8.0)))
        world.add_entity(_entity("b"))
        world.step()
        world.restore(snapshot)
        self.assertEqual(world.tick, snapshot.tick)
        self.assertEqual(world.get_transform("a").position, Vector2(1.0, 1.0))
        with self.assertRaises(KeyError):
            world.get_entity("b")
        self.assertEqual(world.recent_events, ())


if __name__ == "__main__":
    unittest.main()
