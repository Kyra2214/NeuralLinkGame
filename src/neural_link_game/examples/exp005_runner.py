"""Orquestra as cinco execuções independentes do experimento EXP-005.

Cada cenário recebe bancos de memória, logs e relatório próprios. A missão não
fornece rota; o destino só é usado pelo sistema de objetivos para verificar B.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from neural_link_game.examples.exp005_maps import create_exp005_scenarios
from neural_link_game.examples.run_a_to_b_population import main as run_population


DEFAULT_SEED = 7
DEFAULT_POPULATION_SIZE = 10
DEFAULT_MAX_GENERATIONS = 30
DEFAULT_LIFE_MAX_STEPS = 10_000
DEFAULT_MAX_POPULATION_STEPS = 5_000
DEFAULT_PENALTY_REGIME = "contextual"


def build_scenario_arguments(
    scenario: str,
    output_root: Path,
    *,
    seed: int = DEFAULT_SEED,
    population_size: int = DEFAULT_POPULATION_SIZE,
    max_generations: int = DEFAULT_MAX_GENERATIONS,
    life_max_steps: int = DEFAULT_LIFE_MAX_STEPS,
    max_population_steps: int = DEFAULT_MAX_POPULATION_STEPS,
) -> list[str]:
    """Cria argumentos isolados para um cenário, sem opções de desligar cognição."""
    scenario_root = output_root / scenario
    return [
        "--scenario", scenario,
        "--seed", str(seed),
        "--population-size", str(population_size),
        "--max-generations", str(max_generations),
        "--life-max-steps", str(life_max_steps),
        "--max-population-steps", str(max_population_steps),
        "--penalty-regime", DEFAULT_PENALTY_REGIME,
        "--experiment-id", f"exp005-{scenario}",
        "--output", str(scenario_root / "result.json"),
        "--memory-dir", str(scenario_root / "memory"),
    ]


def run_exp005(
    *,
    output_root: Path,
    seed: int = DEFAULT_SEED,
    population_size: int = DEFAULT_POPULATION_SIZE,
    max_generations: int = DEFAULT_MAX_GENERATIONS,
    life_max_steps: int = DEFAULT_LIFE_MAX_STEPS,
    max_population_steps: int = DEFAULT_MAX_POPULATION_STEPS,
) -> dict:
    """Executa todos os cenários, mesmo quando um deles não encontra B."""
    if population_size < 1 or max_generations < 1 or life_max_steps < 1 or max_population_steps < 1:
        raise ValueError("População, gerações e limites de passos devem ser positivos.")
    output_root.mkdir(parents=True, exist_ok=True)
    reports = []
    for phase in create_exp005_scenarios():
        scenario = str(phase.metadata["scenario"])
        arguments = build_scenario_arguments(
            scenario,
            output_root,
            seed=seed,
            population_size=population_size,
            max_generations=max_generations,
            life_max_steps=life_max_steps,
            max_population_steps=max_population_steps,
        )
        print(f"\\n######## EXP-005 / {scenario.upper()} ########", flush=True)
        # Retorno 1 significa que a simulação terminou sem encontrar B; não
        # impede os demais cenários independentes de serem executados.
        exit_code = run_population(arguments)
        result_path = output_root / scenario / "result.json"
        if not result_path.is_file():
            raise RuntimeError(f"O cenário {scenario} não produziu seu relatório.")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        reports.append({
            "scenario": scenario,
            "simulation_exit_code": exit_code,
            "success": result.get("winner") is not None,
            "stop_reason": result.get("stop_reason"),
            "population_steps": result.get("population_steps"),
            "lives_created": result.get("lives_created"),
            "maximum_generation_created": result.get("maximum_generation_created"),
            "generation_limit_reached": result.get("generation_limit_reached"),
            "result_file": str(result_path),
        })

    summary = {
        "experiment": "EXP-005",
        "schema_version": 1,
        "configuration": {
            "seed": seed,
            "population_size_per_scenario": population_size,
            "max_lineage_generations": max_generations,
            "max_steps_per_life": life_max_steps,
            "minimum_score": -30,
            "max_population_steps_safety_cap": max_population_steps,
            "penalty_regime": DEFAULT_PENALTY_REGIME,
            "memory_architecture": "2+X",
            "individual_map_sensor": True,
            "enriched_chat_decision": True,
            "contextual_planning": True,
            "cognitive_capabilities_all_active": True,
            "route_guidance": False,
            "stop_scenario_immediately_on_B": True,
            "scenarios_are_independent": True,
        },
        "scenario_count": len(reports),
        "success_count": sum(item["success"] for item in reports),
        "all_scenarios_found_B": all(item["success"] for item in reports),
        "scenarios": reports,
        "interpretation": (
            "Cada cenário é executado isoladamente. Atingir B encerra imediatamente "
            "aquela população. O limite de 30 é profundidade máxima de linhagem, "
            "não uma geração sincronizada em lote; ao criar essa profundidade, "
            "novos nascimentos cessam e as vidas já ativas podem terminar. "
            "O teto de rodadas globais é apenas uma proteção adicional."
        ),
    }
    summary_path = output_root / "exp005-summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "success_count": summary["success_count"],
        "scenario_count": summary["scenario_count"],
        "all_scenarios_found_B": summary["all_scenarios_found_B"],
        "summary": str(summary_path),
    }, ensure_ascii=False), flush=True)
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=Path("artifacts/exp005-five-scenarios"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--population-size", type=int, default=DEFAULT_POPULATION_SIZE)
    parser.add_argument("--max-generations", type=int, default=DEFAULT_MAX_GENERATIONS)
    parser.add_argument("--life-max-steps", type=int, default=DEFAULT_LIFE_MAX_STEPS)
    parser.add_argument("--max-population-steps", type=int, default=DEFAULT_MAX_POPULATION_STEPS)
    args = parser.parse_args(argv)
    try:
        run_exp005(
            output_root=args.output_root,
            seed=args.seed,
            population_size=args.population_size,
            max_generations=args.max_generations,
            life_max_steps=args.life_max_steps,
            max_population_steps=args.max_population_steps,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
