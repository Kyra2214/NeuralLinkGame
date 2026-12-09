"""Runner do experimento 12×12 (chave, porta, inimigos, teleporte).

Uso (a partir da raiz do repositório, com o venv de testes)::

    PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python \\
        scripts/run_key_door_teleport_12x12.py \\
        --generations 35 --population 30 --seed 7 --max-steps 550 \\
        --output-dir docs/experiments/key-door-teleport-12x12

Gerações discretas via ``EvolutionCoordinator`` (a mesma API que o
``CoreService`` usa por baixo de ``experiments.create`` /
``experiments.run_generation``), com ``CollectiveMemory`` ligada para que as
descobertas espaciais (``discovery.new``) existam e possam ser validadas
entre indivíduos.

"Vida" do experimento: ``max_steps_per_episode=550`` no ``SimulationConfig``
E ``IndividualLifePolicy(max_steps=550, minimum_score=-30)`` — o episódio
termina aos 550 ticks, ou antes por vitória, por morte (só armadilha pode
matar aqui: inimigos não dão dano) ou pelo piso de score (-30, padrão do
núcleo). A distribuição de motivos de fim é registrada por geração.

Métricas (definições; ver também docs/experiments/key-door-teleport-12x12/README.md):

* cobertura: células 12×12 distintas visitadas (da trajetória do agente),
  por geração (união dos indivíduos) e acumulada; 144 células no total.
  (O mapa individual do motor usa mini-células 10×10 por célula; o nº de
  mini-células visitadas é registrado separadamente como referência.)
* descobertas: eventos ``discovery.new`` / ``discovery.known`` do
  ``ScoreTracker`` de cada indivíduo; validadas = ``globally_validated``.
* teleporte: salto de >= 2 células 12×12 entre dois ticks consecutivos da
  trajetória (o agente anda no máximo ~1 célula por tick; só o teleporte
  salta). Registra origem e destino.
* preso (stuck): mesma célula 12×12 por >= 50 ticks consecutivos.
  "Contornou" = o trecho preso terminou antes do fim do episódio (o agente
  voltou a mudar de célula).
* inimigos: encontro = entrar no raio de detecção (5,0) de qualquer inimigo;
  "fugiu" = o encontro terminou porque o agente saiu do raio; "preso /
  perseguido" = encontro com >= 100 ticks, ou ainda em curso no fim do
  episódio com >= 50 ticks dentro do raio. Mortes por inimigo = 0 por
  desenho do motor (não há dano por contato; só armadilha emite
  ``entity.died`` para o agente — os teleportes deste mapa não são
  perigosos).
* chave/porta/B: tick da coleta (objetivo COLLECT concluído), chegada à
  porta COM a chave (célula adjacente à porta num tick >= tick da coleta),
  tick da abertura (``DoorState.is_open``), chegada em B (``status ==
  "success"``, objetivos COLLECT -> ACTIVATE -> REACH concluídos).
* morte por armadilha: o ``ScoreTracker`` registra ``entity.died`` no tick
  da morte (``death_tick``). Caso-limite do motor: o morto sai de
  ``active_members`` antes de o episódio processar a morte, então o runner
  dá os passos extras necessários (em geral 1) para o episódio terminar —
  ver ``death_processing_steps`` por indivíduo. Sem isso,
  ``complete_generation`` levanta ``RuntimeError`` (reproduzido na geração
  2, seed 7). Nenhum código do motor foi alterado; o passo extra é o
  próprio passo do motor.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from math import hypot
from pathlib import Path
from typing import Any

# Permite rodar como script (``python scripts/...``) sem PYTHONPATH=src.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from neural_link_game.core.config import SimulationConfig  # noqa: E402
from neural_link_game.domain.interactions import DoorState  # noqa: E402
from neural_link_game.domain.objectives import ObjectiveStatus  # noqa: E402
from neural_link_game.evolution.coordinator import EvolutionCoordinator  # noqa: E402
from neural_link_game.evolution.lifecycle import IndividualLifePolicy  # noqa: E402
from neural_link_game.evolution.population import PopulationFactory  # noqa: E402
from neural_link_game.evolution.selection import SelectionPolicy  # noqa: E402
from neural_link_game.examples.key_door_teleport_12x12 import (  # noqa: E402
    COLS,
    DOOR_APPROACH_CELLS,
    DOOR_ENTITY_ID,
    ENEMY_ENTITY_IDS,
    EXPERIMENT_ID,
    GENERATIONS,
    KEY_ENTITY_ID,
    MAX_STEPS_PER_EPISODE,
    POPULATION_SIZE,
    ROWS,
    SEED,
    TOTAL_CELLS,
    build_phase,
    world_to_grid_cell,
)
from neural_link_game.memory.collective_memory import CollectiveMemory  # noqa: E402

STUCK_MIN_TICKS = 50
ENCOUNTER_MIN_TICKS_TRAPPED = 100
ENCOUNTER_MIN_TICKS_TRAPPED_AT_END = 50
DETECTION_RANGE = 5.0


@dataclass
class _MemberTrack:
    """Estado amostrado por tick de um indivíduo durante uma geração."""

    door_open_tick: int | None = None
    key_tick: int | None = None
    ticks_in_enemy_range: int = 0
    min_enemy_distance: float = float("inf")
    in_range: bool = False
    encounter_start_tick: int | None = None
    encounter_enemy: str | None = None
    encounters: list[dict[str, Any]] = field(default_factory=list)


def _cells_with_ticks(member) -> list[tuple[int, tuple[int, int]]]:
    """[(tick, célula 12×12)] — tick 0 é o nascimento; demais, da trajetória."""
    episode = member.episode
    spawn = episode.spawn_position
    cells = [(0, world_to_grid_cell(spawn.x, spawn.y))]
    for index, position in enumerate(episode.trajectory):
        cells.append((index + 1, world_to_grid_cell(position.x, position.y)))
    return cells


def _longest_same_cell_run(cells: list[tuple[int, tuple[int, int]]]) -> tuple[int, int, int]:
    """(tamanho, tick_inicial, tick_final) do maior trecho na mesma célula."""
    best_len, best_start, best_end = 1, cells[0][0], cells[0][0]
    run_len, run_start = 1, cells[0][0]
    for index in range(1, len(cells)):
        if cells[index][1] == cells[index - 1][1]:
            run_len += 1
        else:
            run_len, run_start = 1, cells[index][0]
        if run_len > best_len:
            best_len, best_start, best_end = run_len, run_start, cells[index][0]
    return best_len, best_start, best_end


def _extract_individual(
    member, track: _MemberTrack, generation: int, *, death_processing_steps: int = 0
) -> dict[str, Any]:
    episode = member.episode
    cells = _cells_with_ticks(member)
    visited = {cell for _tick, cell in cells}
    run_len, _run_start, run_end = _longest_same_cell_run(cells)
    last_tick = cells[-1][0] if cells else 0
    stuck = run_len >= STUCK_MIN_TICKS
    # Teleporte: salto de >= 2 células entre dois ticks consecutivos.
    teleports: list[dict[str, Any]] = []
    for (tick_a, cell_a), (tick_b, cell_b) in zip(cells, cells[1:]):
        if max(abs(cell_b[0] - cell_a[0]), abs(cell_b[1] - cell_a[1])) >= 2:
            teleports.append({
                "tick": tick_b,
                "from": list(cell_a),
                "to": list(cell_b),
            })
    # Encontro em curso no fim do episódio.
    encounters = list(track.encounters)
    if track.in_range:
        duration = last_tick - (track.encounter_start_tick or last_tick)
        encounters.append({
            "enemy": track.encounter_enemy,
            "start_tick": track.encounter_start_tick,
            "end_tick": last_tick,
            "duration_ticks": duration,
            "fled": False,
            "ended_by": "episode_end",
        })
    fled = sum(1 for item in encounters if item["fled"])
    trapped = any(
        item["duration_ticks"] >= ENCOUNTER_MIN_TICKS_TRAPPED
        or (not item["fled"] and item["duration_ticks"] >= ENCOUNTER_MIN_TICKS_TRAPPED_AT_END)
        for item in encounters
    )
    # Chegada à porta COM a chave: célula adjacente à porta num tick >= coleta.
    reached_door_with_key = False
    reached_door_tick: int | None = None
    if track.key_tick is not None:
        for tick, cell in cells:
            if tick >= track.key_tick and cell in DOOR_APPROACH_CELLS:
                reached_door_with_key = True
                reached_door_tick = tick
                break
    discoveries_new = [
        event for event in episode.score_tracker.events if event.kind == "discovery.new"
    ]
    death_ticks = [
        event.tick for event in episode.score_tracker.events if event.kind == "entity.died"
    ]
    # Uma descoberta só vira "new" (+2) quando é inédita E validada por
    # >= 2 indivíduos no mesmo contexto — e a validação quase sempre chega
    # depois do episódio, como recompensa tardia (late_validation). Por
    # isso a extração é feita DEPOIS de complete_generation, que aplica
    # essas recompensas; extrair antes zeraria as descobertas.
    discoveries_validated = sum(
        1
        for event in discoveries_new
        if event.details.get("globally_validated") or event.details.get("late_validation")
    )
    discoveries_late = sum(
        1 for event in discoveries_new if event.details.get("late_validation")
    )
    objectives = {
        objective_id: status.value
        for objective_id, status in episode.objectives.statuses.items()
    }
    return {
        "generation": generation,
        "member_id": member.member_id,
        "brain_id": member.brain_id,
        "status": episode.status,
        "member_status": member.status,
        "reason": episode.reason,
        "score": episode.score_tracker.score,
        "final_tick": episode.world.tick,
        "visited_cells": len(visited),
        "visited_cells_list": sorted(f"{col},{row}" for col, row in visited),
        "individual_map_visited_minicells": len(episode.individual_map.visited_cell_set()),
        "discoveries_new": len(discoveries_new),
        "discoveries_new_validated": discoveries_validated,
        "discoveries_new_late": discoveries_late,
        "discoveries_known": sum(
            1 for event in episode.score_tracker.events if event.kind == "discovery.known"
        ),
        "teleports": len(teleports),
        "teleport_uses": teleports,
        "collisions": episode.score_tracker.metrics.collisions,
        "deaths": episode.score_tracker.metrics.deaths,
        "deaths_by_enemy": 0,  # por desenho do motor: inimigo não dá dano
        "death_tick": death_ticks[0] if death_ticks else None,
        "death_processing_steps": death_processing_steps,
        "stuck": stuck,
        "stuck_max_run_ticks": run_len,
        "stuck_recovered": bool(stuck and run_end < last_tick),
        "enemy_encounters": len(encounters),
        "enemy_encounters_fled": fled,
        "enemy_trapped_or_pursued": trapped,
        "enemy_ticks_in_range": track.ticks_in_enemy_range,
        "enemy_min_distance": (
            None if track.min_enemy_distance == float("inf") else round(track.min_enemy_distance, 3)
        ),
        "key_collected": track.key_tick is not None,
        "key_tick": track.key_tick,
        "reached_door_with_key": reached_door_with_key,
        "reached_door_tick": reached_door_tick,
        "door_opened": track.door_open_tick is not None,
        "door_open_tick": track.door_open_tick,
        "reached_b": episode.status == "success",
        "objectives": objectives,
    }


def _summarize_generation(
    generation: int,
    individuals: list[dict[str, Any]],
    report,
    cumulative_cells: set[tuple[int, int]],
    elapsed_seconds: float,
) -> dict[str, Any]:
    visited_union: set[tuple[int, int]] = set()
    for item in individuals:
        visited_union.update(
            tuple(int(part) for part in cell.split(",")) for cell in item["visited_cells_list"]
        )
    cumulative_cells.update(visited_union)
    reasons: dict[str, int] = {}
    for item in individuals:
        reasons[item["reason"] or item["status"]] = reasons.get(item["reason"] or item["status"], 0) + 1
    return {
        "generation": generation,
        "population_size": len(individuals),
        "coverage_cells": len(visited_union),
        "coverage_pct": round(100.0 * len(visited_union) / TOTAL_CELLS, 2),
        "cumulative_coverage_cells": len(cumulative_cells),
        "cumulative_coverage_pct": round(100.0 * len(cumulative_cells) / TOTAL_CELLS, 2),
        "discoveries_new": sum(item["discoveries_new"] for item in individuals),
        "discoveries_new_validated": sum(item["discoveries_new_validated"] for item in individuals),
        "discoveries_known": sum(item["discoveries_known"] for item in individuals),
        "teleport_individuals": sum(1 for item in individuals if item["teleports"] > 0),
        "teleport_uses": sum(item["teleports"] for item in individuals),
        "stuck_individuals": sum(1 for item in individuals if item["stuck"]),
        "stuck_recovered": sum(1 for item in individuals if item["stuck_recovered"]),
        "enemy_encounters": sum(item["enemy_encounters"] for item in individuals),
        "enemy_individuals": sum(1 for item in individuals if item["enemy_encounters"] > 0),
        "enemy_encounters_fled": sum(item["enemy_encounters_fled"] for item in individuals),
        "enemy_trapped_or_pursued_individuals": sum(
            1 for item in individuals if item["enemy_trapped_or_pursued"]
        ),
        "enemy_ticks_in_range": sum(item["enemy_ticks_in_range"] for item in individuals),
        "enemy_deaths": 0,
        "keys_collected": sum(1 for item in individuals if item["key_collected"]),
        "reached_door_with_key": sum(1 for item in individuals if item["reached_door_with_key"]),
        "doors_opened": sum(1 for item in individuals if item["door_opened"]),
        "reached_b": sum(1 for item in individuals if item["reached_b"]),
        "best_score": report.best_score,
        "worst_score": report.worst_score,
        "mean_score": round(report.mean_score, 2),
        "completion_rate": round(report.completion_rate, 4),
        "survival_rate": round(report.survival_rate, 4),
        "deaths": sum(item["deaths"] for item in individuals),
        "collisions": sum(item["collisions"] for item in individuals),
        "mean_final_tick": round(
            sum(item["final_tick"] for item in individuals) / len(individuals), 1
        ),
        "status_reasons": reasons,
        "elapsed_seconds": round(elapsed_seconds, 1),
    }


def run_experiment(
    *,
    generations: int = GENERATIONS,
    population_size: int = POPULATION_SIZE,
    seed: int = SEED,
    max_steps: int = MAX_STEPS_PER_EPISODE,
    output_dir: str | Path,
    memory_dir: str | Path | None = None,
) -> dict[str, Any]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    # A memória coletiva (SQLite) sofre amplificação de escrita pesada
    # (cada classificação de descoberta comita; ~700 MB escritos numa
    # geração parcial no disco do workspace). O padrão a mantém junto aos
    # resultados, mas para rodadas longas ela pode ir para um tmpfs
    # (--memory-dir); os resultados (JSON/JSONL) continuam no output_dir.
    memory_path = Path(memory_dir) if memory_dir is not None else output_path / "memory"
    memory_path.mkdir(parents=True, exist_ok=True)
    jsonl_path = output_path / "results-individuals.jsonl"
    json_path = output_path / "results.json"

    phase, info = build_phase()
    collective_memory = CollectiveMemory(
        memory_path / "collective.sqlite3", experiment_id=EXPERIMENT_ID
    )
    coordinator = EvolutionCoordinator(
        selection_policy=SelectionPolicy(
            survival_ratio=0.5, minimum_survivors=2, elite_count=1
        ),
        life_policy=IndividualLifePolicy(max_steps=max_steps, minimum_score=-30),
        collective_memory=collective_memory,
    )
    population = PopulationFactory().create(
        phase,
        population_size=population_size,
        seed=seed,
        experiment_id=EXPERIMENT_ID,
        simulation_config=SimulationConfig(seed=seed, max_steps_per_episode=max_steps),
    )
    detection_ranges = {
        entity.entity_id: float(entity.properties.get("detection_range", DETECTION_RANGE))
        for entity in phase.entities
        if entity.entity_type == "enemy"
    }

    results: dict[str, Any] = {
        "experiment_id": EXPERIMENT_ID,
        "phase_id": phase.phase_id,
        "parameters": {
            "generations": generations,
            "population_size": population_size,
            "seed": seed,
            "max_steps_per_episode": max_steps,
            "life_policy": {"max_steps": max_steps, "minimum_score": -30},
            "life_steps_meaning": "vida = 550 ticks/steps por episódio (teto); "
            "o episódio pode terminar antes por vitória, morte ou piso de score -30",
            "selection_policy": {
                "survival_ratio": 0.5, "minimum_survivors": 2, "elite_count": 1
            },
            "grid": {"cols": COLS, "rows": ROWS, "total_cells": TOTAL_CELLS},
            "key_id": "gold-key",
            "door_entity_id": DOOR_ENTITY_ID,
            "key_entity_id": KEY_ENTITY_ID,
            "memory_dir": str(memory_path),
            "note_memory_dir": "memória coletiva (SQLite) em tmpfs por "
            "amplificação de escrita; resultados (JSON/JSONL) no output_dir",
            "enemy_entity_ids": list(ENEMY_ENTITY_IDS),
            "stuck_min_ticks": STUCK_MIN_TICKS,
            "enemy_detection_range": DETECTION_RANGE,
        },
        "phase_info": info,
        "generations": [],
        "totals": {},
    }
    cumulative_cells: set[tuple[int, int]] = set()
    first_b_generation: int | None = None

    with jsonl_path.open("w", encoding="utf-8") as jsonl_file:
        for generation in range(generations):
            started = time.monotonic()
            gen_seed = seed + population.generation
            coordinator.begin_generation(population, seed=gen_seed)
            runner = coordinator.create_runner(population)
            # Referências estáveis por membro para a amostragem por tick.
            refs: dict[str, dict[str, Any]] = {}
            for member in population.members:
                world = member.episode.world
                refs[member.member_id] = {
                    "agent": member.episode.agent,
                    "enemies": [world.get_entity(eid) for eid in ENEMY_ENTITY_IDS],
                    "door": world.get_entity(DOOR_ENTITY_ID).components.get(DoorState),
                    "key": world.get_entity(KEY_ENTITY_ID),
                }
            tracks = {member.member_id: _MemberTrack() for member in population.members}
            steps = 0
            while population.active_members:
                running_before = {member.member_id for member in population.active_members}
                runner.step_all(parallel=False)
                steps += 1
                for member in population.members:
                    if member.member_id not in running_before:
                        continue
                    tick = member.episode.world.tick
                    track = tracks[member.member_id]
                    ref = refs[member.member_id]
                    agent_pos = ref["agent"].transform.position
                    min_distance = float("inf")
                    nearest_enemy: str | None = None
                    in_range = False
                    for enemy_id, enemy in zip(ENEMY_ENTITY_IDS, ref["enemies"]):
                        enemy_pos = enemy.transform.position
                        distance = hypot(
                            agent_pos.x - enemy_pos.x, agent_pos.y - enemy_pos.y
                        )
                        if distance < min_distance:
                            min_distance, nearest_enemy = distance, enemy_id
                        if distance <= detection_ranges[enemy_id]:
                            in_range = True
                    track.min_enemy_distance = min(track.min_enemy_distance, min_distance)
                    if in_range:
                        track.ticks_in_enemy_range += 1
                        if not track.in_range:
                            track.in_range = True
                            track.encounter_start_tick = tick
                            track.encounter_enemy = nearest_enemy
                    elif track.in_range:
                        track.encounters.append({
                            "enemy": track.encounter_enemy,
                            "start_tick": track.encounter_start_tick,
                            "end_tick": tick,
                            "duration_ticks": tick - (track.encounter_start_tick or tick),
                            "fled": True,
                            "ended_by": "left_range",
                        })
                        track.in_range = False
                        track.encounter_start_tick = None
                        track.encounter_enemy = None
                    if track.door_open_tick is None and ref["door"].is_open:
                        track.door_open_tick = tick
                    if track.key_tick is None and not ref["key"].enabled:
                        track.key_tick = tick
                if steps > max_steps + 5:  # segurança: nunca rodar além do teto
                    raise RuntimeError(f"Geração {generation}: passos além do teto ({steps})")
            # Caso-limite do motor (morte por armadilha): um indivíduo morto
            # sai de ``active_members`` (``member.status == "dead"``) no mesmo
            # passo em que o ``ScoreTracker`` registra ``entity.died`` — mas o
            # episódio só processa a morte em ``objectives.update`` no passo
            # SEGUINTE, que nunca chega porque o membro já não é "ativo".
            # Sem estes passos, ``complete_generation`` levanta RuntimeError
            # ("Todos os episódios precisam terminar antes do ranking").
            # Cada passo extra é o próprio passo do motor (observe/decide/
            # step); em geral basta 1. O tick da morte continua registrado
            # em ``death_tick`` (evento ``entity.died``); ``final_tick``
            # fica 1 passo depois. Nenhum código do motor foi alterado.
            from neural_link_game.engine.population_runner import PopulationRunner

            death_processing_steps: dict[str, int] = {}
            for member in population.members:
                extra = 0
                while member.episode.status == "running" and extra < 5:
                    observation = member.episode.observe()
                    action = member.episode.decide(observation)
                    member.episode.step(action)
                    PopulationRunner._record_finished(member)
                    extra += 1
                    steps += 1
                if member.episode.status == "running":
                    raise RuntimeError(
                        f"Geração {generation}: episódio de {member.member_id} "
                        f"não terminou após {extra} passos extras "
                        f"(status={member.episode.status}, deaths="
                        f"{member.episode.score_tracker.metrics.deaths})"
                    )
                if extra:
                    death_processing_steps[member.member_id] = extra
            summary = population.summary()
            summary["population_steps"] = steps
            summary["all_finished"] = not bool(population.active_members)
            summary["elapsed_seconds"] = time.monotonic() - started
            summary["budget_exceeded"] = False
            summary["stop_reason"] = "all_finished"
            # Extração DEPOIS de complete_generation: é ele que aplica as
            # recompensas tardias de descobertas validadas
            # (apply_pending_discovery_rewards) ao score e aos eventos do
            # ScoreTracker. Extrair antes zeraria "discoveries_new" e
            # deixaria o score inconsistente com o GenerationReport.
            cycle = coordinator.complete_generation(
                population, summary, seed=gen_seed
            )
            individuals = [
                _extract_individual(
                    member, tracks[member.member_id], generation,
                    death_processing_steps=death_processing_steps.get(member.member_id, 0),
                )
                for member in population.members
            ]
            for item in individuals:
                jsonl_file.write(json.dumps(item, ensure_ascii=False) + "\n")
            jsonl_file.flush()
            elapsed = time.monotonic() - started
            gen_summary = _summarize_generation(
                generation, individuals, cycle.report, cumulative_cells, elapsed
            )
            results["generations"].append(gen_summary)
            if first_b_generation is None and gen_summary["reached_b"] > 0:
                first_b_generation = generation
            population = cycle.next_population
            json_path.write_text(
                json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(
                f"geração {generation}: cobertura {gen_summary['coverage_cells']}/144 "
                f"({gen_summary['coverage_pct']}%) | desc {gen_summary['discoveries_new']} "
                f"(val {gen_summary['discoveries_new_validated']}) | tel "
                f"{gen_summary['teleport_uses']} | chaves {gen_summary['keys_collected']} "
                f"| portas {gen_summary['doors_opened']} | B {gen_summary['reached_b']} "
                f"| melhor {gen_summary['best_score']} | média {gen_summary['mean_score']} "
                f"| {elapsed:.0f}s",
                flush=True,
            )

    results["totals"] = {
        "generations_run": len(results["generations"]),
        "individuals_total": sum(g["population_size"] for g in results["generations"]),
        "cumulative_coverage_cells": len(cumulative_cells),
        "cumulative_coverage_pct": round(100.0 * len(cumulative_cells) / TOTAL_CELLS, 2),
        "discoveries_new": sum(g["discoveries_new"] for g in results["generations"]),
        "discoveries_new_validated": sum(
            g["discoveries_new_validated"] for g in results["generations"]
        ),
        "teleport_uses": sum(g["teleport_uses"] for g in results["generations"]),
        "keys_collected": sum(g["keys_collected"] for g in results["generations"]),
        "doors_opened": sum(g["doors_opened"] for g in results["generations"]),
        "reached_b": sum(g["reached_b"] for g in results["generations"]),
        "first_b_generation": first_b_generation,
        "enemy_deaths": 0,
    }
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=int, default=GENERATIONS)
    parser.add_argument("--population", type=int, default=POPULATION_SIZE)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS_PER_EPISODE)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--memory-dir", type=Path, default=None,
                        help="Diretório da memória coletiva (SQLite); "
                        "padrão: <output-dir>/memory.")
    args = parser.parse_args()
    run_experiment(
        generations=args.generations,
        population_size=args.population,
        seed=args.seed,
        max_steps=args.max_steps,
        output_dir=args.output_dir,
        memory_dir=args.memory_dir,
    )


if __name__ == "__main__":
    main()
