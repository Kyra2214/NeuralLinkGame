"""Testes dos auxiliares de `examples/run_a_to_b_population.py` (antes do `main`)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from neural_link_game.core.config import SimulationConfig  # noqa: F401  (garante import do pacote)
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.evolution.brain_upgrade import expand_brain
from neural_link_game.examples.run_a_to_b_population import (
    _aggregate_publication_reports,
    _apply_pending_discovery_rewards,
    _expand_brain_inputs,
    _lineage_sender_ids,
)
from neural_link_game.memory.collective_memory import CollectiveMemory


# ---------------------------------------------------------------- _expand_brain_inputs
def _brain(inputs=3, outputs=2, seed=5):
    return NeuralNetwork(
        NeuralNetworkConfig(input_size=inputs, hidden_layers=(4,), output_size=outputs), seed=seed
    )


def test_expand_inputs_adds_zero_weights_and_preserves_existing_parameters():
    brain = _brain()
    grown = _expand_brain_inputs(brain, 6, allow_legacy_interface=True)
    assert grown.input_size == 6 and grown.output_size == 2
    for old, new in zip(brain.weights[0], grown.weights[0]):
        assert new[:3] == old and new[3:] == [0.0, 0.0, 0.0]
    assert grown.weights[1] == brain.weights[1]
    assert grown.biases == brain.biases


def test_expand_inputs_leaves_the_original_brain_untouched():
    brain = _brain()
    before = ([[list(n) for n in layer] for layer in brain.weights], [list(b) for b in brain.biases])
    _expand_brain_inputs(brain, 8, target_output_size=4, seed=9, allow_legacy_interface=True)
    assert brain.input_size == 3 and brain.output_size == 2
    assert ([[list(n) for n in layer] for layer in brain.weights], [list(b) for b in brain.biases]) == before


def test_expand_outputs_is_deterministic_by_seed_and_keeps_old_outputs():
    brain = _brain()
    a = _expand_brain_inputs(brain, 3, target_output_size=4, seed=11, allow_legacy_interface=True)
    b = _expand_brain_inputs(brain, 3, target_output_size=4, seed=11, allow_legacy_interface=True)
    c = _expand_brain_inputs(brain, 3, target_output_size=4, seed=12, allow_legacy_interface=True)
    assert a.output_size == 4 and a.weights == b.weights
    assert a.weights[-1][:2] == brain.weights[-1]
    assert a.weights[-1][2:] != c.weights[-1][2:]
    assert a.biases[-1][2:] == [0.0, 0.0]


def test_expand_matches_the_underlying_function_and_forwards_arguments():
    brain = _brain()
    direct = expand_brain(brain, 5, target_output_size=3, seed=7, allow_legacy_interface=True)
    wrapped = _expand_brain_inputs(brain, 5, target_output_size=3, seed=7, allow_legacy_interface=True)
    assert wrapped.weights == direct.weights and wrapped.biases == direct.biases
    assert (wrapped.input_size, wrapped.output_size) == (5, 3)


def test_expand_default_seed_is_zero():
    brain = _brain()
    assert (
        _expand_brain_inputs(brain, 3, target_output_size=3, allow_legacy_interface=True).weights
        == expand_brain(brain, 3, target_output_size=3, seed=0, allow_legacy_interface=True).weights
    )


def test_expand_same_size_keeps_decision_identical():
    brain = _brain()
    same = _expand_brain_inputs(brain, 3, allow_legacy_interface=True)
    sample = [0.3, -0.2, 0.9]
    assert list(same.forward(sample)) == list(brain.forward(sample))


def test_expand_rejects_smaller_dimensions():
    brain = _brain()
    with pytest.raises(ValueError):
        _expand_brain_inputs(brain, 2, allow_legacy_interface=True)
    with pytest.raises(ValueError):
        _expand_brain_inputs(brain, 3, target_output_size=1, allow_legacy_interface=True)


# --------------------------------------------------------- _aggregate_publication_reports
def _life(stats=None, pending=0):
    return SimpleNamespace(
        collective_publication_stats=dict(stats or {}),
        _pending_collective_publications=[object()] * pending,
    )


def test_aggregate_empty_population_has_only_derived_fields():
    assert _aggregate_publication_reports([]) == {
        "pending": 0, "publish_rate": 0.0, "mean_wait_ticks": 0.0,
    }


def test_aggregate_sums_counters_and_takes_max_of_queue_length():
    lives = [
        _life({"queued": 3, "published": 2, "withheld": 1, "max_queue_length": 4, "wait_ticks_total": 30}, 1),
        _life({"queued": 5, "published": 1, "withheld": 3, "max_queue_length": 9, "wait_ticks_total": 10}, 2),
        _life({"queued": 1, "published": 0, "withheld": 0, "max_queue_length": 2, "wait_ticks_total": 0}, 0),
    ]
    totals = _aggregate_publication_reports(lives)
    assert totals["queued"] == 9
    assert totals["published"] == 3 and totals["withheld"] == 4
    assert totals["max_queue_length"] == 9
    assert totals["wait_ticks_total"] == 40
    assert totals["pending"] == 3


def test_aggregate_rates_use_published_plus_withheld_as_denominator():
    totals = _aggregate_publication_reports([
        _life({"published": 3, "withheld": 1, "wait_ticks_total": 20}),
        _life({"published": 0, "withheld": 4, "wait_ticks_total": 60}),
    ])
    assert totals["publish_rate"] == pytest.approx(3 / 8)
    assert totals["mean_wait_ticks"] == pytest.approx(80 / 8)


def test_aggregate_without_decisions_reports_zero_rates_even_with_queue():
    totals = _aggregate_publication_reports([
        _life({"queued": 6, "published": 0, "withheld": 0, "wait_ticks_total": 50}, 6)
    ])
    assert totals["publish_rate"] == 0.0 and totals["mean_wait_ticks"] == 0.0
    assert totals["pending"] == 6 and totals["queued"] == 6


def test_aggregate_single_life_all_published_rate_is_one():
    totals = _aggregate_publication_reports([_life({"published": 5, "withheld": 0})])
    assert totals["publish_rate"] == 1.0


def test_aggregate_does_not_mutate_the_life_statistics():
    life = _life({"queued": 2, "published": 1, "max_queue_length": 3})
    _aggregate_publication_reports([life, life])
    assert life.collective_publication_stats == {"queued": 2, "published": 1, "max_queue_length": 3}


def test_aggregate_counts_pending_even_when_stats_are_empty():
    assert _aggregate_publication_reports([_life({}, 2), _life({}, 3)])["pending"] == 5


def test_aggregate_with_real_episode_stat_keys_is_json_serialisable():
    keys = {"queued": 1, "published": 1, "withheld": 0, "expired": 0,
            "overflow_dropped": 0, "max_queue_length": 1, "wait_ticks_total": 4}
    totals = _aggregate_publication_reports([_life(keys), _life(keys)])
    assert json.loads(json.dumps(totals)) == totals
    assert totals["expired"] == 0 and totals["overflow_dropped"] == 0


# ------------------------------------------------------------------ _lineage_sender_ids
def test_lineage_orders_parent_first_then_ancestors():
    assert _lineage_sender_ids("c", {"c": "b", "b": "a", "a": None}) == ("c", "b", "a")


def test_lineage_stops_on_cycles_without_repeating_ids():
    assert _lineage_sender_ids("a", {"a": "b", "b": "a"}) == ("a", "b")
    assert _lineage_sender_ids("a", {"a": "a"}) == ("a",)


def test_lineage_includes_unknown_parent_and_stops():
    assert _lineage_sender_ids("x", {}) == ("x",)
    assert _lineage_sender_ids("x", {"y": "z"}) == ("x",)


def test_lineage_returns_a_tuple_and_ignores_unrelated_entries():
    chain = _lineage_sender_ids("p", {"p": None, "other": "p"})
    assert chain == ("p",) and isinstance(chain, tuple)


# --------------------------------------------------- _apply_pending_discovery_rewards
def _claim(memory, name, author, author_episode, context="sector-a", tick=10):
    """Cria uma recompensa pendente (autor + confirmação independente).

    Fase B (2026-12-09): a descoberta usa o tipo "item-collected" (+2 na
    tabela oficial). O nome sintético anterior ("route-1") não tem valor
    oficial e, pela regra 10, não gera claim — estes testes verificam o
    mecanismo de aplicação, não o valor.
    """
    discovery_id = f"item-collected:phase-a:1:{name}"

    def report(individual, episode, at):
        return memory.classify_and_record(
            discovery_id, phase_id="phase-a", phase_revision=1, individual_id=individual,
            generation=0, episode_id=episode, tick=at, context_id=context,
            metadata={
                "state": {"sensor": [0.1, 0.2], "sample": at},
                "action": {"move": [0.0, 1.0]},
                "consequence": {"event": name},
            },
            validated=True,
        )
    report(author, author_episode, tick)
    report(f"{author}-confirmer", f"{author_episode}-confirmer", tick + 2)


def _memory(tmp_path):
    return CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)


def _active(episode_id, individual_id):
    return SimpleNamespace(episode_id=episode_id, score_tracker=ScoreTracker(individual_id))


def test_no_pending_rewards_returns_empty_and_creates_no_log(tmp_path):
    log = tmp_path / "rewards.jsonl"
    assert _apply_pending_discovery_rewards(_memory(tmp_path), [], [], log) == ()
    assert not log.exists()


def test_reward_goes_to_the_active_author_and_is_logged_and_marked(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a", tick=10)
    reward = memory.pending_rewards()[0]
    author = _active("life-a", "agent-a")
    bystander = _active("life-b", "agent-b")
    log = tmp_path / "rewards.jsonl"

    applied = _apply_pending_discovery_rewards(memory, [bystander, author], [], log)

    assert applied == (reward["record_id"],)
    assert author.score_tracker.score == reward["amount"] == 2
    assert bystander.score_tracker.score == 0
    event = author.score_tracker.events[-1]
    assert event.details == {"record_id": reward["record_id"], "late_validation": True}
    assert event.tick == 10 and event.delta == 2
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    # Módulo 26 (E2): o log não preserva a ligação com a descoberta.
    assert lines == [{
        "event": "late_discovery_reward", "record_id": reward["record_id"],
        "individual_id": "agent-a", "episode_id": "life-a", "tick": 10, "delta": 2,
    }]
    assert memory.pending_rewards() == ()


def test_reward_for_a_finished_life_updates_the_summary(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    record_id = memory.pending_rewards()[0]["record_id"]
    other = {"episode_id": "life-z", "score": 7}
    finished = {"episode_id": "life-a", "score": 40}
    log = tmp_path / "rewards.jsonl"

    applied = _apply_pending_discovery_rewards(memory, [], [other, finished], log)

    assert applied == (record_id,)
    assert finished["score"] == 42
    assert finished["late_rewards"] == [{"record_id": record_id, "delta": 2, "tick": 10}]
    assert other == {"episode_id": "life-z", "score": 7}
    assert len(log.read_text(encoding="utf-8").splitlines()) == 1
    assert memory.pending_rewards() == ()


def test_finished_life_without_score_starts_from_zero(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    finished = {"episode_id": "life-a"}
    _apply_pending_discovery_rewards(memory, [], [finished], tmp_path / "r.jsonl")
    assert finished["score"] == 2


def test_finished_life_is_not_credited_twice_for_the_same_record(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    record_id = memory.pending_rewards()[0]["record_id"]
    finished = {
        "episode_id": "life-a", "score": 10,
        "late_rewards": [{"record_id": record_id, "delta": 2, "tick": 10}],
    }
    log = tmp_path / "rewards.jsonl"
    applied = _apply_pending_discovery_rewards(memory, [], [finished], log)
    assert applied == (record_id,)
    assert finished["score"] == 10 and len(finished["late_rewards"]) == 1
    assert len(log.read_text(encoding="utf-8").splitlines()) == 1
    assert memory.pending_rewards() == ()


def test_finished_life_ignores_non_dict_entries_in_late_rewards(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    finished = {"episode_id": "life-a", "score": 1, "late_rewards": ["lixo", 3]}
    _apply_pending_discovery_rewards(memory, [], [finished], tmp_path / "r.jsonl")
    assert finished["score"] == 3 and len(finished["late_rewards"]) == 3


def test_active_life_that_already_has_the_event_is_not_credited_again(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    reward = memory.pending_rewards()[0]
    author = _active("life-a", "agent-a")
    author.score_tracker.apply_late_discovery_reward(
        record_id=reward["record_id"], tick=reward["tick"], delta=reward["amount"]
    )
    log = tmp_path / "rewards.jsonl"
    applied = _apply_pending_discovery_rewards(memory, [author], [], log)
    assert applied == (reward["record_id"],)
    assert author.score_tracker.score == 2 and len(author.score_tracker.events) == 1
    assert memory.pending_rewards() == ()


def test_reward_with_unknown_episode_is_logged_and_marked_without_any_score_change(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-gone")
    record_id = memory.pending_rewards()[0]["record_id"]
    survivor = _active("life-b", "agent-b")
    finished = {"episode_id": "life-c", "score": 5}
    log = tmp_path / "rewards.jsonl"
    applied = _apply_pending_discovery_rewards(memory, [survivor], [finished], log)
    assert applied == (record_id,)
    assert survivor.score_tracker.score == 0 and finished == {"episode_id": "life-c", "score": 5}
    entry = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    assert entry["episode_id"] == "life-gone" and entry["record_id"] == record_id
    assert memory.pending_rewards() == ()


def test_several_rewards_are_applied_in_creation_order_and_log_is_appended(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a", context="sector-a", tick=10)
    _claim(memory, "route-2", "agent-b", "life-b", context="sector-b", tick=20)
    expected = tuple(r["record_id"] for r in memory.pending_rewards())
    a, b = _active("life-a", "agent-a"), _active("life-b", "agent-b")
    log = tmp_path / "rewards.jsonl"
    log.write_text('{"event": "previous"}\n', encoding="utf-8")

    applied = _apply_pending_discovery_rewards(memory, [a, b], [], log)

    assert applied == expected and len(applied) == 2
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert lines[0] == {"event": "previous"}
    assert [line["record_id"] for line in lines[1:]] == list(expected)
    assert a.score_tracker.score == 2 and b.score_tracker.score == 2


def test_second_call_applies_nothing_new(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    author = _active("life-a", "agent-a")
    log = tmp_path / "rewards.jsonl"
    assert len(_apply_pending_discovery_rewards(memory, [author], [], log)) == 1
    assert _apply_pending_discovery_rewards(memory, [author], [], log) == ()
    assert author.score_tracker.score == 2 and len(log.read_text(encoding="utf-8").splitlines()) == 1


def test_active_life_takes_precedence_over_a_summary_with_the_same_episode_id(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "route-1", "agent-a", "life-a")
    author = _active("life-a", "agent-a")
    finished = {"episode_id": "life-a", "score": 9}
    _apply_pending_discovery_rewards(memory, [author], [finished], tmp_path / "r.jsonl")
    assert author.score_tracker.score == 2 and finished == {"episode_id": "life-a", "score": 9}


def test_log_keeps_non_ascii_characters_unescaped(tmp_path):
    memory = _memory(tmp_path)
    _claim(memory, "rota-ç", "agente-á", "vida-ã")
    log = tmp_path / "rewards.jsonl"
    _apply_pending_discovery_rewards(memory, [], [{"episode_id": "vida-ã", "score": 0}], log)
    text = log.read_text(encoding="utf-8")
    assert "agente-á" in text and "vida-ã" in text and "\\u" not in text
