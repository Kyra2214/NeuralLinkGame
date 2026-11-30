"""Testes do overlay coletivo somente leitura (D4)."""
import sqlite3

from neural_link_game.memory.semantic_memory import SemanticMemory

OBSERVATION = (0.1, 0.2, 0.3)


def test_overlay_changes_query_but_not_database(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    key = memory.signature(OBSERVATION)
    before = memory.query(OBSERVATION)
    assert before["evidence_count"] == 0
    memory.add_collective_overlay(key, count=3, reward_sum=6.0, positive_count=3, negative_count=0)
    after = memory.query(OBSERVATION)
    assert after["evidence_count"] == 3 and after["mean_reward"] == 2.0
    assert after["confidence"] > before["confidence"]
    with sqlite3.connect(tmp_path / "s.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM semantic_contexts").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM semantic_evidence").fetchone()[0] == 0


def test_baseline_loader_splits_outcomes(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    key = memory.signature(OBSERVATION)
    loaded = memory.load_collective_baseline([
        {"context_signature": key, "outcome": "positive", "count": 2, "reward_sum": 4.0},
        {"context_signature": key, "outcome": "negative", "count": 1, "reward_sum": -1.0},
        {"context_signature": "", "outcome": "positive", "count": 9, "reward_sum": 9.0},
    ])
    assert loaded == 3
    summary = memory.query(OBSERVATION)
    assert summary["evidence_count"] == 3
    assert summary["positive_rate"] == (2 - 1) / 3


def test_overlay_accumulates_and_invalidates_cache(tmp_path):
    memory = SemanticMemory(tmp_path / "s.sqlite3")
    key = memory.signature(OBSERVATION)
    memory.query(OBSERVATION)
    memory.add_collective_overlay(key, count=1, reward_sum=1.0, positive_count=1, negative_count=0)
    memory.add_collective_overlay(key, count=1, reward_sum=1.0, positive_count=1, negative_count=0)
    assert memory.query(OBSERVATION)["evidence_count"] == 2
