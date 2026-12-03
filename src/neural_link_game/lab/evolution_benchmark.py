"""Benchmark multi-seed de evolução contra um controle aleatório reproduzível.

O benchmark mede resultados; não injeta trajetórias nem ações nos indivíduos neurais.
O controle aleatório recebe a mesma observação pública e o mesmo limite de passos.
"""
from __future__ import annotations

import argparse
import json
from math import hypot
from pathlib import Path
import tempfile
from typing import Iterable

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.controllers import RandomController
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.lab.learning_analysis import analyze_experiment, goal_position
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService
from neural_link_game.evolution.lifecycle import IndividualLifePolicy


def _mean(values: Iterable[float]) -> float:
    items = tuple(values)
    return sum(items) / len(items) if items else 0.0


def _random_baseline(
    seed: int, population_size: int, max_steps: int,
    life_policy: IndividualLifePolicy,
) -> dict:
    phase = create_simple_route_phase()
    goal = goal_position(phase)
    results = []
    for index in range(population_size):
        runner = EpisodeRunner(
            phase,
            SimulationConfig(seed=seed + index, max_steps_per_episode=max_steps),
            individual_id=f"random-{seed}-{index}",
        )
        # O controle recebe exatamente a mesma regra de encerramento da população neural.
        runner.life_policy = life_policy
        result = runner.run(RandomController(seed=seed * 10_000 + index))
        distances = (
            [hypot(point.x - goal[0], point.y - goal[1]) for point in result.trajectory]
            if goal is not None else []
        )
        initial = distances[0] if distances else 0.0
        progress = (
            max(0.0, min(1.0, 1.0 - min(distances) / initial))
            if initial > 0 else 0.0
        )
        results.append({
            "status": result.status,
            "score": result.score,
            "steps": result.final_tick,
            "progress": progress,
        })
    return {
        "population_size": population_size,
        "life_policy": {
            "max_steps": life_policy.max_steps,
            "minimum_score": life_policy.minimum_score,
        },
        "success_rate": sum(item["status"] == "success" for item in results) / len(results),
        "mean_score": _mean(item["score"] for item in results),
        "mean_progress": _mean(item["progress"] for item in results),
        "individuals": results,
    }


def run_learning_benchmark(
    *,
    seeds: Iterable[int] = (11, 23, 37),
    generations: int = 6,
    population_size: int = 8,
    max_steps: int = 160,
) -> dict:
    """Executa evolução e baseline aleatório em seeds independentes."""
    resolved_seeds = tuple(seeds)
    if not resolved_seeds or any(isinstance(seed, bool) or not isinstance(seed, int) for seed in resolved_seeds):
        raise ValueError("seeds deve conter ao menos um inteiro.")
    if len(set(resolved_seeds)) != len(resolved_seeds):
        raise ValueError("seeds não pode conter duplicatas.")
    if generations < 3 or population_size < 2 or max_steps < 1:
        raise ValueError("Use generations >= 3, population_size >= 2 e max_steps >= 1.")

    phase = create_simple_route_phase()
    goal = goal_position(phase)
    # CoreService usa esta política por padrão; declarar e compartilhar evita
    # comparar indivíduos neurais encerrados por score_floor com controles sem piso.
    life_policy = IndividualLifePolicy()
    seed_reports = []
    with tempfile.TemporaryDirectory(prefix="nlg-learning-benchmark-") as folder:
        for seed in resolved_seeds:
            root = Path(folder) / f"seed-{seed}"
            service = CoreService(root)
            FilePhaseRepository(root).save(phase)
            experiment_id = f"benchmark-{seed}"
            created = service.handle("experiments.create", {
                "experiment_id": experiment_id,
                "phase_id": phase.phase_id,
                "name": f"Benchmark multi-seed {seed}",
                "population_size": population_size,
                "seed": seed,
                "max_steps_per_episode": max_steps,
                "life_policy": {
                    "max_steps": life_policy.max_steps,
                    "minimum_score": life_policy.minimum_score,
                },
            })
            if not created["ok"]:
                raise RuntimeError(f"Não foi possível criar experimento {seed}: {created['error']}")
            for _ in range(generations):
                advanced = service.handle("experiments.run_generation", {
                    "experiment_id": experiment_id,
                })
                if not advanced["ok"]:
                    raise RuntimeError(f"Falha na geração do seed {seed}: {advanced['error']}")
            analyzed = service.handle("experiments.learning", {"experiment_id": experiment_id})
            if not analyzed["ok"]:
                raise RuntimeError(f"Falha na análise do seed {seed}: {analyzed['error']}")
            learning = analyzed["result"]
            history = service.handle("experiments.history", {"experiment_id": experiment_id})
            if not history["ok"]:
                raise RuntimeError(f"Falha ao ler histórico do seed {seed}: {history['error']}")
            seed_reports.append({
                "seed": seed,
                "evolution": learning,
                "evolution_history": history["result"],
                "random_baseline": _random_baseline(
                    seed, population_size, max_steps, life_policy
                ),
            })
            service.handle("experiments.finish", {"experiment_id": experiment_id})

    generation_rows = [
        row
        for report in seed_reports
        for row in report["evolution"].get("generations", [])
    ]
    baseline_rows = [report["random_baseline"] for report in seed_reports]
    diversity_rows = [
        value
        for report in seed_reports
        for value in report["evolution_history"].get("diversity", [])
    ]
    first_generation = [
        rows[0] for rows in (
            report["evolution"].get("generations", []) for report in seed_reports
        ) if rows
    ]
    return {
        "schema_version": 1,
        "benchmark": "multi_seed_evolution_vs_random",
        "configuration": {
            "seeds": list(resolved_seeds),
            "generations": generations,
            "population_size": population_size,
            "max_steps_per_episode": max_steps,
            "life_policy": {
                "max_steps": life_policy.max_steps,
                "minimum_score": life_policy.minimum_score,
            },
            "phase_id": phase.phase_id,
            "goal": list(goal) if goal is not None else None,
            "selection_strategy_injected": False,
            "trajectory_injected": False,
        },
        "aggregate": {
            "seed_count": len(seed_reports),
            "generation_observations": len(generation_rows),
            "mean_genetic_diversity": _mean(diversity_rows),
            "mean_random_success_rate": _mean(row["success_rate"] for row in baseline_rows),
            "mean_random_progress": _mean(row["mean_progress"] for row in baseline_rows),
            "mean_initial_neural_success_rate": _mean(
                row.get("success_rate", 0.0) for row in first_generation
            ),
            "mean_initial_neural_progress": _mean(
                row.get("mean_progress", 0.0) or 0.0 for row in first_generation
            ),
            "per_seed_learning_verdicts": [
                report["evolution"].get("trend", {}).get("verdict", "unavailable")
                for report in seed_reports
            ],
        },
        "interpretation": (
            "Resultados descritivos. Comparar a tendência entre gerações com o controle "
            "aleatório; este relatório, isoladamente, não prova causalidade nem generalização."
        ),
        "seeds": seed_reports,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="11,23,37")
    parser.add_argument("--generations", type=int, default=6)
    parser.add_argument("--population-size", type=int, default=8)
    parser.add_argument("--max-steps", type=int, default=160)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        seeds = tuple(int(value.strip()) for value in args.seeds.split(",") if value.strip())
        report = run_learning_benchmark(
            seeds=seeds,
            generations=args.generations,
            population_size=args.population_size,
            max_steps=args.max_steps,
        )
    except (TypeError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["aggregate"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
