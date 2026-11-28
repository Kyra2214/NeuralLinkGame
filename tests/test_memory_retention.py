"""Testes de retenção não destrutiva de memória; execução reservada à validação final."""

import unittest

from neural_link_game.memory.decision import (
    EpisodicReplayPolicy, MemoryReplayPolicy, MemoryRetentionPolicy,
)


class MemoryRetentionPolicyTests(unittest.TestCase):
    def test_collective_filter_keeps_recent_validated_high_confidence_records(self):
        records = (
            {
                "record_id": "older",
                "phase_id": "phase-a",
                "phase_revision": "1",
                "context_id": "ctx",
                "status": "validated",
                "confidence": 1.0,
                "last_seen_at": 10.0,
                "latest_generation": 7,
            },
            {
                "record_id": "newer",
                "phase_id": "phase-a",
                "phase_revision": "1",
                "context_id": "ctx",
                "status": "validated",
                "confidence": 0.95,
                "last_seen_at": 12.0,
                "latest_generation": 9,
            },
            {
                "record_id": "low-confidence",
                "phase_id": "phase-a",
                "phase_revision": "1",
                "context_id": "ctx",
                "status": "validated",
                "confidence": 0.4,
                "last_seen_at": 13.0,
                "latest_generation": 10,
            },
            {
                "record_id": "candidate",
                "phase_id": "phase-a",
                "phase_revision": "1",
                "context_id": "ctx",
                "status": "candidate",
                "confidence": 1.0,
                "last_seen_at": 14.0,
                "evidence": [{"generation": 10}],
            },
        )
        policy = MemoryRetentionPolicy(
            max_age_generations=2,
            max_records_per_context=1,
            minimum_confidence=0.8,
        )

        retained = policy.filter_collective(records, current_generation=10)

        self.assertEqual([item["record_id"] for item in retained], ["newer"])
        self.assertEqual(len(records), 4)  # filtro nunca apaga registros persistidos

    def test_episodic_filter_keeps_recent_successful_records_within_limit(self):
        episodes = tuple(
            {
                "episode_id": f"episode-{index}",
                "phase_id": "phase-a",
                "generation": generation,
                "outcome": outcome,
                "recorded_at": float(index),
            }
            for index, (generation, outcome) in enumerate(
                ((10, "success"), (9, "success"), (10, "failure"), (6, "success"))
            )
        )
        policy = MemoryRetentionPolicy(
            max_age_generations=2,
            max_records_per_context=1,
        )

        retained = policy.filter_episodes(episodes, current_generation=10)

        self.assertEqual([item["episode_id"] for item in retained], ["episode-0"])
        self.assertEqual(len(episodes), 4)

    def test_retention_policy_rejects_invalid_limits(self):
        with self.assertRaises(ValueError):
            MemoryRetentionPolicy(max_age_generations=-1)
        with self.assertRaises(ValueError):
            MemoryRetentionPolicy(max_records_per_context=0)
        with self.assertRaises(ValueError):
            MemoryRetentionPolicy(minimum_confidence=1.1)


if __name__ == "__main__":
    unittest.main()


    def test_collective_exact_duplicate_consolidation_preserves_sources(self):
        records = (
            {
                "record_id": "record-a", "phase_id": "p", "phase_revision": "1",
                "context_id": "c", "status": "validated", "confidence": 0.9,
                "last_seen_at": 10.0, "observation_count": 2,
                "payload": {"state": [0.1, 0.2], "action": [0.3]},
            },
            {
                "record_id": "record-b", "phase_id": "p", "phase_revision": "1",
                "context_id": "c", "status": "validated", "confidence": 0.8,
                "last_seen_at": 11.0, "observation_count": 3,
                "payload": {"state": [0.1, 0.2], "action": [0.3]},
            },
        )
        policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True)

        consolidated = policy.filter_collective(records, current_generation=5)

        self.assertEqual(len(consolidated), 1)
        self.assertEqual(consolidated[0]["support_count"], 2)
        self.assertEqual(consolidated[0]["observation_count"], 5)
        self.assertEqual(consolidated[0]["source_record_ids"], ["record-a", "record-b"])
        self.assertEqual(len(records), 2)
        decision = MemoryReplayPolicy(maximum_state_distance=0.0).select_action(
            (0.1, 0.2), (0.3,), consolidated
        )
        self.assertEqual(decision.source_record_ids, ("record-a", "record-b"))

    def test_episodic_exact_duplicate_consolidation_preserves_source_ids(self):
        experience = {"steps": [{"context_id": "c", "observation": [0.1], "action": [0.2]}]}
        episodes = (
            {
                "episode_id": "episode-a", "phase_id": "p", "generation": 4,
                "outcome": "success", "recorded_at": 10.0, "experience": experience,
            },
            {
                "episode_id": "episode-b", "phase_id": "p", "generation": 5,
                "outcome": "success", "recorded_at": 11.0, "experience": experience,
            },
        )
        policy = MemoryRetentionPolicy(consolidate_exact_duplicates=True)

        consolidated = policy.filter_episodes(episodes, current_generation=5)

        self.assertEqual(len(consolidated), 1)
        self.assertEqual(consolidated[0]["support_count"], 2)
        self.assertEqual(consolidated[0]["source_episode_ids"], ["episode-a", "episode-b"])
        self.assertEqual(consolidated[0]["generation"], 5)
        self.assertEqual(len(episodes), 2)
        decision = EpisodicReplayPolicy(maximum_state_distance=0.0).select_action(
            (0.1,), (0.2,), consolidated, context_id="c"
        )
        self.assertEqual(decision.source_record_ids, ("episode-a", "episode-b"))
