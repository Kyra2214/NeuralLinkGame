"""Testes de retenção não destrutiva de memória; execução reservada à validação final."""

import unittest

from neural_link_game.memory.decision import MemoryRetentionPolicy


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
                "evidence": [{"generation": 7}],
            },
            {
                "record_id": "newer",
                "phase_id": "phase-a",
                "phase_revision": "1",
                "context_id": "ctx",
                "status": "validated",
                "confidence": 0.95,
                "last_seen_at": 12.0,
                "evidence": [{"generation": 9}],
            },
            {
                "record_id": "low-confidence",
                "phase_id": "phase-a",
                "phase_revision": "1",
                "context_id": "ctx",
                "status": "validated",
                "confidence": 0.4,
                "last_seen_at": 13.0,
                "evidence": [{"generation": 10}],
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
