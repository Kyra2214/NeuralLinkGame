from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.lab.evolution_benchmark import _random_baseline, run_learning_benchmark


def test_multi_seed_benchmark_compares_evolution_with_random_control():
    report = run_learning_benchmark(
        seeds=(3, 7),
        generations=3,
        population_size=3,
        max_steps=12,
    )

    assert report["schema_version"] == 1
    assert report["benchmark"] == "multi_seed_evolution_vs_random"
    assert report["configuration"]["seeds"] == [3, 7]
    assert report["configuration"]["trajectory_injected"] is False
    assert report["aggregate"]["seed_count"] == 2
    assert report["aggregate"]["generation_observations"] == 6
    assert len(report["seeds"]) == 2

    for seed_report in report["seeds"]:
        assert len(seed_report["evolution"]["generations"]) == 3
        assert seed_report["evolution"]["trend"]["verdict"] in {
            "improving", "worsening", "inconclusive", "insufficient_data"
        }
        diversity = seed_report["evolution_history"]["diversity"]
        assert len(diversity) == 3
        assert all(value >= 0.0 for value in diversity)
        baseline = seed_report["random_baseline"]
        assert baseline["population_size"] == 3
        assert baseline["life_policy"] == {"max_steps": 1000, "minimum_score": -30}
        assert 0.0 <= baseline["success_rate"] <= 1.0
        assert 0.0 <= baseline["mean_progress"] <= 1.0
        assert len(baseline["individuals"]) == 3


def test_multi_seed_benchmark_rejects_duplicate_seeds():
    import pytest

    with pytest.raises(ValueError, match="duplicatas"):
        run_learning_benchmark(
            seeds=(5, 5),
            generations=3,
            population_size=2,
            max_steps=5,
        )



def test_random_baseline_uses_the_same_life_policy_as_neural_population():
    policy = IndividualLifePolicy(max_steps=1, minimum_score=-10**9)
    report = _random_baseline(
        seed=13,
        population_size=2,
        max_steps=12,
        life_policy=policy,
    )

    assert report["life_policy"] == {"max_steps": 1, "minimum_score": -10**9}
    assert all(individual["steps"] == 1 for individual in report["individuals"])
