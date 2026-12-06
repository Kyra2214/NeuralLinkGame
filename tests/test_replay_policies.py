"""Políticas de reaproveitamento de ações da memória (conservadoras: ambiguidade → sem ação)."""

import unittest

from neural_link_game.memory.decision import EpisodicReplayPolicy, MemoryReplayPolicy


def _record(record_id, state, action, status="validated", **extra):
    return {"record_id": record_id, "status": status,
            "payload": {"state": state, "action": action}, **extra}


class MemoryReplayPolicyTests(unittest.TestCase):
    OBS = (0.0, 0.0)
    NEURAL = (0.1, 0.1)

    def _select(self, memories, distance=0.5):
        return MemoryReplayPolicy(distance).select_action(self.OBS, self.NEURAL, tuple(memories))

    def test_picks_nearest_validated_record_with_sources(self) -> None:
        result = self._select([
            _record("far", [0.4, 0.0], [1.0, 0.0]),
            _record("near", [0.1, 0.0], [1.0, 0.0], source_record_ids=["s1", "s2"]),
        ])
        self.assertEqual((result.record_id, result.action), ("near", (1.0, 0.0)))
        self.assertAlmostEqual(result.distance, 0.1)
        self.assertEqual(result.to_dict()["source_record_ids"], ["s1", "s2"])

    def test_conflicting_actions_inside_radius_yield_no_action(self) -> None:
        self.assertIsNone(self._select([
            _record("a", [0.1, 0.0], [1.0, 0.0]),
            _record("b", [0.2, 0.0], [0.0, 1.0]),
        ]))

    def test_conflict_outside_radius_is_ignored(self) -> None:
        result = self._select([
            _record("a", [0.1, 0.0], [1.0, 0.0]),
            _record("b", [5.0, 0.0], [0.0, 1.0]),
        ])
        self.assertEqual(result.record_id, "a")

    def test_invalid_records_are_skipped(self) -> None:
        bad = [
            _record("not-validated", [0.0, 0.0], [1.0, 0.0], status="pending"),
            _record("short-state", [0.0], [1.0, 0.0]),
            _record("short-action", [0.0, 0.0], [1.0]),
            _record("out-of-range", [0.0, 0.0], [1.5, 0.0]),
            _record("nan", [float("nan"), 0.0], [1.0, 0.0]),
            _record("text", ["x", 0.0], [1.0, 0.0]),
            {"record_id": "no-payload", "status": "validated", "payload": None},
        ]
        self.assertIsNone(self._select(bad))

    def test_zero_radius_requires_exact_state_and_validation(self) -> None:
        self.assertIsNotNone(self._select([_record("x", [0.0, 0.0], [1.0, 0.0])], distance=0.0))
        self.assertIsNone(self._select([_record("x", [0.01, 0.0], [1.0, 0.0])], distance=0.0))
        for bad in (-1.0, float("inf"), float("nan"), True):
            with self.assertRaises(ValueError):
                MemoryReplayPolicy(bad)


class EpisodicReplayPolicyTests(unittest.TestCase):
    OBS = (0.0, 0.0)
    NEURAL = (0.1, 0.1)

    @staticmethod
    def _episode(episode_id, steps, outcome="success"):
        return {"episode_id": episode_id, "outcome": outcome, "experience": {"steps": steps}}

    @staticmethod
    def _step(state, action, reward=1.0, context="ctx", tick=7):
        return {"context_id": context, "observation": state, "action": action,
                "reward": reward, "tick": tick}

    def _select(self, episodes, *, successful_only=True, distance=0.5, context="ctx"):
        policy = EpisodicReplayPolicy(distance, successful_episodes_only=successful_only)
        return policy.select_action(self.OBS, self.NEURAL, tuple(episodes), context_id=context)

    def test_selects_matching_step_and_builds_record_id(self) -> None:
        result = self._select([self._episode("e1", [self._step([0.1, 0.0], [1.0, 0.0])])])
        self.assertEqual((result.record_id, result.action), ("e1:tick:7", (1.0, 0.0)))

    def test_outcome_filter_can_be_disabled(self) -> None:
        failed = self._episode("e2", [self._step([0.0, 0.0], [1.0, 0.0])], outcome="failure")
        self.assertIsNone(self._select([failed]))
        self.assertEqual(self._select([failed], successful_only=False).record_id, "e2:tick:7")

    def test_negative_reward_other_context_and_bad_steps_are_skipped(self) -> None:
        steps = [
            self._step([0.0, 0.0], [1.0, 0.0], reward=-0.1),
            self._step([0.0, 0.0], [1.0, 0.0], context="other"),
            self._step([0.0, 0.0], [2.0, 0.0]),
            self._step([0.0], [1.0, 0.0]),
            "not-a-dict",
            {**self._step([0.0, 0.0], [1.0, 0.0]), "reward": "abc"},
        ]
        self.assertIsNone(self._select([self._episode("e", steps)]))
        self.assertIsNone(self._select([{"episode_id": "e", "outcome": "success", "experience": None}]))

    def test_conflicting_actions_yield_none_and_nearest_wins_otherwise(self) -> None:
        conflict = self._episode("e", [
            self._step([0.1, 0.0], [1.0, 0.0]), self._step([0.2, 0.0], [0.0, 1.0])])
        self.assertIsNone(self._select([conflict]))
        agree = self._episode("e", [
            self._step([0.3, 0.0], [1.0, 0.0], tick=1), self._step([0.1, 0.0], [1.0, 0.0], tick=2)])
        self.assertEqual(self._select([agree]).record_id, "e:tick:2")

    def test_zero_reward_is_accepted_but_missing_or_nan_reward_is_not(self) -> None:
        zero = self._step([0.0, 0.0], [1.0, 0.0], reward=0.0)
        self.assertIsNotNone(self._select([self._episode("e", [zero])]))
        missing = {k: v for k, v in self._step([0.0, 0.0], [1.0, 0.0]).items() if k != "reward"}
        self.assertIsNone(self._select([self._episode("e", [missing])]))
        nan_reward = self._step([0.0, 0.0], [1.0, 0.0], reward=float("nan"))
        self.assertIsNone(self._select([self._episode("e", [nan_reward])]))

    def test_missing_tick_defaults_to_zero_in_record_id(self) -> None:
        step = {k: v for k, v in self._step([0.0, 0.0], [1.0, 0.0]).items() if k != "tick"}
        self.assertEqual(self._select([self._episode("e", [step])]).record_id, "e:tick:0")

    def test_non_finite_state_or_action_steps_are_skipped(self) -> None:
        nan = float("nan")
        # Cada passo isolado, para não passar por acaso via conflito de ações.
        for step in (self._step([nan, 0.0], [1.0, 0.0]), self._step([0.0, 0.0], [nan, 0.0])):
            self.assertIsNone(self._select([self._episode("e", [step])], distance=1e9))

    def test_constructor_validation(self) -> None:
        with self.assertRaises(ValueError):
            EpisodicReplayPolicy(-1.0)
        with self.assertRaises(TypeError):
            EpisodicReplayPolicy(0.1, successful_episodes_only="yes")


if __name__ == "__main__":
    unittest.main()
