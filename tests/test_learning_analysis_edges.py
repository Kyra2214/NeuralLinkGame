"""Indicadores de aprendizado: ramos de borda, limiares do veredito e leitura de repositório."""

from types import SimpleNamespace

import pytest

from neural_link_game.lab import learning_analysis as la

GOAL = (10.0, 0.0)


def _life(member_id, path=((0.5, 0.5),), *, score=0, status="timeout", reason="step_limit",
          parents=(), steps=None, **extra):
    data = {
        "member_id": member_id, "parent_ids": list(parents), "status": status, "reason": reason,
        "score": score, "metrics": {"steps": len(path) if steps is None else steps},
        "trajectory": [{"x": x, "y": y} for x, y in path],
    }
    data.update(extra)
    return data


def _gen(number, lives):
    return {"generation": number, "individuals": lives}


def _series(name, values):
    """Gerações sintéticas já agregadas, só com uma métrica."""
    return [{name: value} for value in values]


# --- _cells_from_trajectory ----------------------------------------------

def test_cells_ignore_consecutive_points_in_the_same_cell():
    points = [{"x": 0.1, "y": 0.1}, {"x": 0.9, "y": 0.9}, {"x": 1.1, "y": 0.2}]
    assert la._cells_from_trajectory(points) == (2, 2)


def test_cells_use_floor_for_negative_coordinates():
    # -0.5 e 0.5 caem em células diferentes (-1 e 0); truncar daria a mesma célula.
    assert la._cells_from_trajectory([{"x": -0.5, "y": 0.0}, {"x": 0.5, "y": 0.0}]) == (2, 2)


def test_cells_of_empty_trajectory_are_zero():
    assert la._cells_from_trajectory([]) == (0, 0)


def test_revisiting_a_cell_counts_entries_but_not_distinct_cells():
    path = [{"x": 0.5, "y": 0.5}, {"x": 1.5, "y": 0.5}, {"x": 0.5, "y": 0.5}]
    assert la._cells_from_trajectory(path) == (2, 3)


# --- _progress -----------------------------------------------------------

def test_progress_is_none_without_goal_or_trajectory():
    assert la._progress([{"x": 0, "y": 0}], None) is None
    assert la._progress([], GOAL) is None


def test_progress_is_one_when_starting_on_the_goal():
    assert la._progress([{"x": 10.0, "y": 0.0}], GOAL) == 1.0


def test_progress_is_zero_when_never_closer_than_the_start():
    path = [{"x": 0.0, "y": 0.0}, {"x": -5.0, "y": 0.0}]
    assert la._progress(path, GOAL) == 0.0


def test_progress_uses_the_best_approach_not_the_final_position():
    path = [{"x": 0.0, "y": 0.0}, {"x": 5.0, "y": 0.0}, {"x": 0.0, "y": 0.0}]
    assert la._progress(path, GOAL) == pytest.approx(0.5)


def test_progress_is_clamped_at_one_when_goal_is_reached():
    assert la._progress([{"x": 0.0, "y": 0.0}, {"x": 10.0, "y": 0.0}], GOAL) == 1.0


# --- _ended_by -----------------------------------------------------------

@pytest.mark.parametrize("status, reason, expected", [
    ("success", None, "goal"),
    ("success", "score_floor", "goal"),
    ("failure", "score_floor", "score_floor"),
    ("timeout", None, "step_limit"),
    ("failure", "step_limit", "step_limit"),
    ("failure", "trap", "trap"),
    ("failure", None, "failure"),
    ("", None, "unknown"),
])
def test_ended_by_branches(status, reason, expected):
    assert la._ended_by(status, reason) == expected


# --- life_indicators -----------------------------------------------------

def test_life_with_minimal_document_uses_safe_defaults():
    life = la.life_indicators({"member_id": 7})
    assert life.member_id == "7"
    assert life.parent_ids == () and life.score == 0 and life.steps == 0
    assert (life.distinct_cells, life.cell_entries, life.repeated_entries) == (0, 0, 0)
    assert life.repeat_rate == 0.0 and life.exploration_efficiency == 0.0
    assert life.progress is None and life.loss_total is None and life.losses_by_kind == {}
    assert life.ended_by == "unknown"


def test_non_dict_diagnostics_means_losses_are_unknown_not_zero():
    life = la.life_indicators(_life("a", diagnostics="ruim"))
    assert life.loss_total is None


def test_empty_diagnostics_dict_means_zero_loss():
    life = la.life_indicators(_life("a", diagnostics={}))
    assert life.loss_total == 0 and life.losses_by_kind == {}


def test_diagnostics_losses_origins_and_communication_are_read():
    life = la.life_indicators(_life(
        "a",
        diagnostics={
            "penalties_by_kind": {"trap": {"total": -30}, "idle": {"total": -4}},
            "known_cells_by_origin": {"memory": 5, "chat": 2},
        },
        collective_communication={"messages_received": 3, "actions_reused": 1},
    ))
    assert life.losses_by_kind == {"trap": -30, "idle": -4}
    assert life.loss_total == -34
    assert (life.inherited_cells, life.chat_cells) == (5, 2)
    assert (life.messages_received, life.actions_reused) == (3, 1)


def test_steps_come_from_metrics_and_none_counts_as_zero():
    data = _life("a", steps=None)
    data["metrics"] = {"steps": None}
    assert la.life_indicators(data).steps == 0
    data["metrics"] = {}
    assert la.life_indicators(data).steps == 0


def test_to_dict_has_all_fields_and_copies_mutable_values():
    life = la.life_indicators(_life("a", parents=("p", "q"), diagnostics={
        "penalties_by_kind": {"trap": {"total": -1}}}))
    data = life.to_dict()
    assert data["parent_ids"] == ["p", "q"]
    assert set(data) == set(la.LifeIndicators.__slots__)
    data["losses_by_kind"]["novo"] = 1
    assert "novo" not in life.losses_by_kind


# --- _mean ---------------------------------------------------------------

def test_mean_ignores_none_and_returns_none_when_empty():
    assert la._mean([1, None, 3]) == 2.0
    assert la._mean([None, None]) is None
    assert la._mean([]) is None


# --- generation_indicators -----------------------------------------------

def test_empty_generation_has_none_aggregates_and_zero_rates():
    result = la.generation_indicators({"generation": 4, "individuals": []})
    assert result["generation"] == 4 and result["population_size"] == 0
    assert result["mean_score"] is None and result["best_score"] is None
    assert result["worst_score"] is None and result["mean_progress"] is None
    assert result["success_rate"] == result["floor_rate"] == result["step_limit_rate"] == 0.0
    assert result["lives"] == []


def test_generation_without_individuals_key_is_empty():
    assert la.generation_indicators({"generation": 0})["population_size"] == 0


def test_generation_rates_scores_and_progress():
    document = _gen(2, [
        _life("a", [(0.0, 0.0), (10.0, 0.0)], score=10, status="success", reason="goal"),
        _life("b", [(0.0, 0.0), (5.0, 0.0)], score=-30, status="failure", reason="score_floor"),
        _life("c", [(0.0, 0.0)], score=0),
        _life("d", [(0.0, 0.0)], score=4),
    ])
    result = la.generation_indicators(document, GOAL)
    assert result["population_size"] == 4
    assert (result["best_score"], result["worst_score"]) == (10, -30)
    assert result["mean_score"] == pytest.approx(-4.0)
    assert result["success_rate"] == 0.25 and result["floor_rate"] == 0.25
    assert result["step_limit_rate"] == 0.5
    assert result["best_progress"] == 1.0
    assert result["mean_progress"] == pytest.approx((1.0 + 0.5 + 0.0 + 0.0) / 4)
    assert [life["member_id"] for life in result["lives"]] == ["a", "b", "c", "d"]


def test_generation_without_goal_has_no_progress_but_keeps_other_metrics():
    result = la.generation_indicators(_gen(0, [_life("a", score=3)]))
    assert result["mean_progress"] is None and result["best_progress"] is None
    assert result["mean_score"] == 3.0


def test_generation_loss_mean_ignores_lives_without_diagnostics():
    document = _gen(0, [
        _life("a", diagnostics={"penalties_by_kind": {"x": {"total": -10}}}),
        _life("b"),
    ])
    assert la.generation_indicators(document)["mean_loss"] == -10.0


def test_generation_sums_knowledge_channels():
    document = _gen(0, [
        _life("a", diagnostics={"known_cells_by_origin": {"memory": 2, "chat": 1}},
              collective_communication={"messages_received": 4, "actions_reused": 1}),
        _life("b", diagnostics={"known_cells_by_origin": {"memory": 3}},
              collective_communication={"messages_received": 1}),
    ])
    result = la.generation_indicators(document)
    assert (result["inherited_cells"], result["chat_cells"]) == (5, 1)
    assert (result["messages_received"], result["actions_reused"]) == (5, 1)


# --- offspring_vs_parents ------------------------------------------------

def _agg(number, lives):
    return la.generation_indicators(_gen(number, lives), GOAL)


def test_offspring_without_known_parents_gives_none():
    previous = _agg(0, [_life("p", score=1)])
    current = _agg(1, [_life("c1", parents=()), _life("c2", parents=("fantasma",))])
    assert la.offspring_vs_parents(previous, current) is None


def test_offspring_is_compared_with_the_mean_of_known_parents_only():
    previous = _agg(0, [
        _life("p1", [(0.0, 0.0), (5.0, 0.0)], score=10),
        _life("p2", [(0.0, 0.0), (2.0, 0.0), (3.0, 0.0)], score=0),
    ])
    current = _agg(1, [
        _life("c1", [(0.0, 0.0), (10.0, 0.0)], score=20, parents=("p1", "p2", "fantasma")),
        _life("c2", [(0.0, 0.0)], score=2, parents=("p2",)),
        _life("orfao", score=99, parents=()),
    ])
    result = la.offspring_vs_parents(previous, current)
    assert result["generation"] == 1 and result["children_compared"] == 2
    # c1: 20 - mean(10, 0) = 15 ; c2: 2 - 0 = 2
    assert result["mean_score_delta"] == pytest.approx(8.5)
    assert result["share_scoring_above_parents"] == 1.0
    assert result["mean_distinct_cells_delta"] is not None


def test_offspring_share_counts_only_strictly_better_children():
    previous = _agg(0, [_life("p", score=5)])
    current = _agg(1, [_life("a", score=5, parents=("p",)), _life("b", score=6, parents=("p",)),
                       _life("c", score=1, parents=("p",))])
    result = la.offspring_vs_parents(previous, current)
    assert result["share_scoring_above_parents"] == pytest.approx(1 / 3)


def test_offspring_progress_delta_is_none_without_progress_data():
    previous = la.generation_indicators(_gen(0, [_life("p", score=1)]))
    current = la.generation_indicators(_gen(1, [_life("c", score=2, parents=("p",))]))
    assert la.offspring_vs_parents(previous, current)["mean_progress_delta"] is None


# --- _window_change ------------------------------------------------------

def test_window_change_needs_three_values_ignoring_none():
    assert la._window_change([1.0, 2.0]) is None
    assert la._window_change([1.0, None, 2.0, None]) is None
    assert la._window_change([]) is None


def test_window_change_compares_first_and_last_third():
    change = la._window_change([1.0, 1.0, 5.0, 5.0, 9.0, 9.0])
    assert change["early"] == 1.0 and change["late"] == 9.0
    assert change["delta"] == 8.0 and change["relative"] == pytest.approx(8.0 / 9.0)


def test_window_change_with_all_zero_has_zero_relative():
    change = la._window_change([0.0, 0.0, 0.0])
    assert change["delta"] == 0.0 and change["relative"] == 0.0


def test_window_change_span_is_at_least_one():
    change = la._window_change([2.0, 4.0, 6.0])
    assert (change["early"], change["late"]) == (2.0, 6.0)


# --- learning_trend ------------------------------------------------------

def test_trend_with_too_few_generations_reports_the_minimum():
    trend = la.learning_trend(_series("mean_score", [1, 2]))
    assert trend["verdict"] == "insufficient_data"
    assert trend["generations_analyzed"] == 2 and trend["minimum_generations"] == 3
    assert trend["metrics"] == {} and trend["caveat"] == la.CAVEAT


def test_trend_with_no_generations_is_insufficient():
    assert la.learning_trend([])["verdict"] == "insufficient_data"


def test_change_below_tolerance_is_unchanged():
    # relativo = 0.04 < 0.05
    generations = _series("mean_score", [100.0, 100.0, 104.0])
    entry = la.learning_trend(generations)["metrics"]["mean_score"]
    assert entry["direction"] == "unchanged"


def test_change_at_tolerance_counts():
    generations = _series("mean_score", [95.0, 95.0, 100.0])
    # relativo = 5/100 = 0.05, exatamente na tolerância
    assert la.learning_trend(generations)["metrics"]["mean_score"]["direction"] == "improved"


def test_lower_is_better_metrics_flip_direction():
    down = la.learning_trend(_series("floor_rate", [0.8, 0.5, 0.1]))["metrics"]["floor_rate"]
    up = la.learning_trend(_series("floor_rate", [0.1, 0.5, 0.8]))["metrics"]["floor_rate"]
    assert down["direction"] == "improved" and up["direction"] == "worsened"


def test_unknown_metrics_and_metrics_with_missing_values_are_skipped():
    trend = la.learning_trend(_series("desconhecida", [1, 2, 3]))
    assert trend["metrics"] == {}
    sparse = la.learning_trend(_series("mean_score", [1.0, None, None, 5.0]))
    assert "mean_score" not in sparse["metrics"]


def _multi(improving, worsening):
    """Série de 3 gerações em que `improving` métricas sobem e `worsening` pioram."""
    names = [n for n, higher in la.HIGHER_IS_BETTER.items() if higher]
    rows = [{}, {}, {}]
    for index, name in enumerate(names[:improving + worsening]):
        values = (1.0, 2.0, 3.0) if index < improving else (3.0, 2.0, 1.0)
        for row, value in zip(rows, values):
            row[name] = value
    return rows


@pytest.mark.parametrize("improving, worsening, verdict", [
    (2, 0, "improving"),
    (3, 1, "improving"),
    (1, 0, "inconclusive"),
    (2, 1, "inconclusive"),
    (0, 0, "inconclusive"),
    (0, 2, "worsening"),
    (1, 3, "worsening"),
    (1, 2, "inconclusive"),
])
def test_verdict_needs_a_balance_of_two(improving, worsening, verdict):
    trend = la.learning_trend(_multi(improving, worsening))
    assert trend["verdict"] == verdict
    assert trend["improved_metrics"] == improving and trend["worsened_metrics"] == worsening


# --- analyze_generations -------------------------------------------------

def test_analysis_orders_generations_and_drops_lives_from_summary():
    documents = [_gen(2, [_life("c", parents=("b",))]), _gen(0, [_life("a")]),
                 _gen(1, [_life("b", parents=("a",))])]
    result = la.analyze_generations(documents)
    assert [item["generation"] for item in result["generations"]] == [0, 1, 2]
    assert all("lives" not in item for item in result["generations"])
    assert sorted(result["lives"]) == [0, 1, 2]
    assert result["lives"][1][0]["member_id"] == "b"
    assert [c["generation"] for c in result["offspring_vs_parents"]] == [1, 2]
    assert result["goal_known"] is False


def test_analysis_of_no_documents():
    result = la.analyze_generations([], GOAL)
    assert result["goal_known"] is True and result["generations"] == [] and result["lives"] == {}
    assert result["offspring_vs_parents"] == []
    assert result["trend"]["verdict"] == "insufficient_data"
    assert result["knowledge_channels"] == {
        "inherited_cells": 0, "chat_cells": 0, "messages_received": 0,
        "actions_reused": 0, "active": False}


def test_knowledge_channels_are_summed_and_flag_activity():
    documents = [
        _gen(0, [_life("a", collective_communication={"messages_received": 2})]),
        _gen(1, [_life("b", diagnostics={"known_cells_by_origin": {"chat": 3}})]),
    ]
    channels = la.analyze_generations(documents)["knowledge_channels"]
    assert channels == {"inherited_cells": 0, "chat_cells": 3, "messages_received": 2,
                        "actions_reused": 0, "active": True}


def test_generation_without_parent_link_is_skipped_in_comparisons():
    documents = [_gen(0, [_life("a")]), _gen(1, [_life("b")]), _gen(2, [_life("c", parents=("b",))])]
    comparisons = la.analyze_generations(documents)["offspring_vs_parents"]
    assert [c["generation"] for c in comparisons] == [2]


# --- analyze_experiment --------------------------------------------------

class _Repo:
    def __init__(self, manifest, documents):
        self.manifest, self.documents, self.reads = manifest, documents, []

    def read_manifest(self, experiment_id):
        self.reads.append(("manifest", experiment_id))
        return self.manifest

    def read_generation(self, experiment_id, generation):
        self.reads.append(("generation", experiment_id, generation))
        return self.documents[generation]


def test_analyze_experiment_reads_manifest_then_each_generation():
    repo = _Repo({"generations": [1, 0]}, {0: _gen(0, [_life("a")]), 1: _gen(1, [_life("b")])})
    result = la.analyze_experiment(repo, "xp", GOAL)
    assert result["experiment_id"] == "xp"
    assert [item["generation"] for item in result["generations"]] == [0, 1]
    assert repo.reads == [("manifest", "xp"), ("generation", "xp", 1), ("generation", "xp", 0)]


def test_analyze_experiment_without_generations_is_empty_and_insufficient():
    repo = _Repo({}, {})
    result = la.analyze_experiment(repo, "xp")
    assert result["generations"] == [] and result["trend"]["verdict"] == "insufficient_data"
    assert repo.reads == [("manifest", "xp")]


# --- goal_position -------------------------------------------------------

def _phase(objectives, entities):
    return SimpleNamespace(objectives=SimpleNamespace(objectives=objectives), entities=entities)


def _entity(entity_id, x, y):
    return SimpleNamespace(entity_id=entity_id, transform=SimpleNamespace(
        position=SimpleNamespace(x=x, y=y)))


def _objective(kind, target):
    return SimpleNamespace(kind=kind, target_entity_id=target)


def test_goal_position_accepts_enum_like_and_plain_kinds():
    entity = _entity("b", 3, 4)
    plain = _phase([_objective("reach", "b")], [entity])
    enum_like = _phase([_objective(SimpleNamespace(value="reach"), "b")], [entity])
    assert la.goal_position(plain) == (3.0, 4.0)
    assert la.goal_position(enum_like) == (3.0, 4.0)


def test_goal_position_skips_non_reach_and_targetless_objectives():
    phase = _phase([_objective("collect", "a"), _objective("reach", ""), _objective("reach", None),
                    _objective("reach", "b")], [_entity("a", 1, 1), _entity("b", 7, 8)])
    assert la.goal_position(phase) == (7.0, 8.0)


def test_goal_position_is_none_without_reach_or_target_entity():
    assert la.goal_position(_phase([], [])) is None
    assert la.goal_position(_phase([_objective("reach", "x")], [_entity("b", 1, 1)])) is None
    assert la.goal_position(_phase([_objective("collect", "b")], [_entity("b", 1, 1)])) is None


def test_goal_position_uses_the_first_reach_objective_with_a_found_entity():
    phase = _phase([_objective("reach", "sumiu"), _objective("reach", "b")], [_entity("b", 2, 2)])
    assert la.goal_position(phase) == (2.0, 2.0)
