"""Executa o experimento A-B com cinco vidas ativas e renascimento contínuo.

O experimento não ensina direção ou rota. O objetivo é verificado pelo ambiente,
mas a posição de B não gera feedback nem pontuação para os indivíduos.
"""
from __future__ import annotations

import argparse
import json
import random
from math import hypot, floor
from pathlib import Path
from typing import Any

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import GoalVectorSensor, SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.behavior_archive import BehaviorArchive
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


GOAL = Vector2(300.0, 200.0)


def _make_life(
    *,
    phase,
    config: SimulationConfig,
    serial: int,
    seed: int,
    collective_memory: CollectiveMemory,
    episode_memory: EpisodeMemoryRepository,
    world_knowledge: WorldKnowledgeMemory,
    inherited_brain: NeuralNetwork | None = None,
    alpha_parent_id: str | None = None,
    generation: int = 0,
    birth_reason: str = "initial_population",
    parent_score: int | None = None,
    mutation_strength: float = 0.15,
) -> EpisodeRunner:
    individual_id = f"a-to-b-individual-{serial:06d}"
    brain_id = f"a-to-b-brain-{serial:06d}"
    episode = EpisodeRunner(phase, config, individual_id=individual_id)
    sensor_suite = episode.agent.get_component(SensorSuite)
    # O destino existe para o motor verificar a vitória, mas não entra nas observações.
    sensor_suite.sensors = tuple(
        sensor for sensor in sensor_suite.sensors
        if not isinstance(sensor, GoalVectorSensor)
    )
    sensor_size = sensor_suite.input_size
    if inherited_brain is not None:
        brain = inherited_brain.mutate(
            seed=seed + serial,
            mutation_rate=0.08,
            mutation_strength=mutation_strength,
        )
    else:
        brain = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=sensor_size,
                hidden_layers=(16, 12),
                output_size=episode.agent.action_size,
            ),
            seed=seed + serial,
        )
    episode.attach_brain(brain, brain_id=brain_id, generation=generation)
    episode.recorder.set_metadata("alpha_parent_id", alpha_parent_id)
    episode.recorder.set_metadata("lineage_inheritance", "mutated_brain" if alpha_parent_id else "new_random_lineage")
    episode.recorder.set_metadata("birth_reason", birth_reason)
    episode.recorder.set_metadata("parent_score_at_birth", parent_score)
    episode.recorder.set_metadata("mutation_strength", mutation_strength if inherited_brain is not None else 0.0)
    episode.recorder.set_metadata("generation", generation)
    episode.life_policy = IndividualLifePolicy(max_steps=1_000, minimum_score=-30)

    # Todos os indivíduos consultam os mesmos bancos persistentes.
    episode.collective_memory = collective_memory
    episode.discovery_classifier = collective_memory.classify_and_record
    # Experiências são preservadas, mas não reproduzidas como comandos: cada cérebro decide.
    episode.memory_decision_policy = None
    episode.episode_memory_repository = episode_memory
    episode.shared_episodic_memory = True
    episode.world_knowledge_memory = world_knowledge
    episode.collective_communication_enabled = True
    # O histórico episódico continua compartilhado e salvo, sem impor ações antigas.
    episode.episodic_replay_policy = None
    episode.recorder.set_metadata("experiment", "EXP-001-a-to-b-five-active")
    episode.recorder.set_metadata("life_serial", serial)
    episode.recorder.set_metadata("memory_scope", "shared_all_lives")
    episode.completion_handler = (
        lambda current=episode, generation_number=generation: episode_memory.save_episode(
            episode_id=current.episode_id,
            individual_id=current.agent_id,
            generation=generation_number,
            phase_id=current.phase.phase_id,
            phase_revision=current.phase.revision,
            result=current.result(),
        )
    )
    return episode




def main() -> int:
    parser = argparse.ArgumentParser(
        description="Cinco indivíduos tentam alcançar B; vidas renascem até a vitória."
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--population-size", type=int, default=5)
    parser.add_argument(
        "--max-population-steps",
        type=int,
        default=None,
        help="Limite externo opcional; por padrão, o experimento só termina na vitória.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/a-to-b-population-result.json"),
    )
    parser.add_argument(
        "--memory-dir",
        type=Path,
        default=Path("artifacts/a-to-b-memory"),
    )
    args = parser.parse_args()
    if args.population_size != 5:
        parser.error("Este experimento está definido para exatamente cinco indivíduos ativos.")
    if args.max_population_steps is not None and args.max_population_steps < 1:
        parser.error("--max-population-steps deve ser positivo.")

    args.memory_dir.mkdir(parents=True, exist_ok=True)
    collective_memory = CollectiveMemory(args.memory_dir / "collective.sqlite3")
    episode_memory = EpisodeMemoryRepository(args.memory_dir / "episodes.sqlite3")
    world_knowledge = WorldKnowledgeMemory(args.memory_dir / "world-knowledge.sqlite3")
    behavior_archive = BehaviorArchive(args.memory_dir / "behavior-archive.json")
    phase = create_single_goal_400_phase()
    config = SimulationConfig(
        seed=args.seed,
        fixed_delta_seconds=1.0 / 60.0,
        max_steps_per_episode=1_000,
    )

    active: list[EpisodeRunner] = []
    completed_lives: list[dict[str, Any]] = []
    lives_ended_count = 0
    next_serial = 0
    for _ in range(args.population_size):
        active.append(_make_life(
            phase=phase,
            config=config,
            serial=next_serial,
            seed=args.seed,
            collective_memory=collective_memory,
            episode_memory=episode_memory,
            world_knowledge=world_knowledge,
        ))
        next_serial += 1

    population_steps = 0
    last_discovery_round = 0
    winner: EpisodeRunner | None = None
    log_path = args.output.parent / "individual-logs.jsonl"
    individual_passages: dict[str, set[tuple[int, int]]] = {}
    event_cursors: dict[str, int] = {}
    lineage_parent_by_id: dict[str, str | None] = {item.agent_id: None for item in active}
    lineage_records: dict[str, dict[str, Any]] = {
        item.agent_id: {
            "generation": 0,
            "parent_id": None,
            "birth_reason": "initial_population",
            "inheritance": "new_random_lineage",
            "parent_score": None,
        }
        for item in active
    }
    last_report_positions: dict[str, tuple[float, float]] = {}
    last_report_passages: dict[str, set[tuple[int, int]]] = {}
    last_report_discoveries: dict[str, set[tuple[int, int]]] = {}
    individual_discoveries: dict[str, set[tuple[int, int]]] = {}
    stop_reason = "victory"
    print("EXPERIMENTO A-B | 5 INDIVÍDUOS ATIVOS")
    print("Regra única: sair de A e chegar a B.")
    print("Pontuação: +2 por célula descoberta pela primeira vez na população; célula conhecida vale 0.")
    print("Repetição: terceira entrada na mesma célula = -30; alerta coletivo.")
    print("Seleção: morte por -30 pode herdar Alfa ou representante do arquivo; recém-nascidos não entram na seleção.")
    print("A distância até B nunca altera a pontuação.")
    print("Vida: 1.000 passos ou pontuação -30. Renascimento automático em A.")
    print("Memória episódica compartilhada entre todas as vidas.")
    print("Memória espacial coletiva conectada; observações ambientais preservam origem e histórico.")
    print("Arquivo comportamental: preserva cérebros úteis por padrão de exploração, sem fornecer mapas aos agentes.")
    print("Pressão de exploração: média da distância A→último verde por ciclo de 100 passos, dividida por 2; -10 por intervalo sem nova descoberta.")
    print("Inatividade: 10 passos sem movimento e sem comando = -50.")
    print("Relatórios tabulares e logs individuais são salvos a cada 100 rodadas.")
    print("Destino oculto: sensores não recebem direção, distância ou coordenadas de B.")
    print("Comunicação coletiva ativa: experiências são compartilhadas como evidência; movimentos não são copiados.")

    try:
        while winner is None:
            if (
                args.max_population_steps is not None
                and population_steps >= args.max_population_steps
            ):
                stop_reason = "max_population_steps"
                break

            # Congela os candidatos a Alfa no início da rodada. Uma vida criada
            # durante esta rodada jamais poderá ser escolhida como pai nesta mesma rodada.
            round_alpha_candidates = tuple(sorted(
                (
                    candidate for candidate in active
                    if candidate.status == "running"
                    and isinstance(candidate.agent.brain, NeuralNetwork)
                ),
                key=lambda candidate: (
                    candidate.score_tracker.score,
                    -candidate.world.tick,
                ),
                reverse=True,
            ))

            for index, episode in enumerate(tuple(active)):
                if episode.status != "running":
                    continue
                observation = episode.observe()
                action = episode.decide(observation)
                episode.step(action)
                position = episode.agent.transform.position
                current_cell = (floor(position.x), floor(position.y))
                individual_passages.setdefault(episode.agent_id, set()).add(current_cell)
                cursor = event_cursors.get(episode.agent_id, 0)
                new_events = episode.score_tracker.events[cursor:]
                event_cursors[episode.agent_id] = len(episode.score_tracker.events)
                for score_event in new_events:
                    if score_event.kind == "discovery.new":
                        consequence = score_event.details.get("metadata", {}).get("consequence", {})
                        cell = consequence.get("cell", {})
                        if isinstance(cell.get("x"), int) and isinstance(cell.get("y"), int):
                            discovered_cell = (cell["x"], cell["y"])
                            individual_discoveries.setdefault(episode.agent_id, set()).add(discovered_cell)
                            last_discovery_round = population_steps

                if episode.status == "success":
                    winner = episode
                    break

                if episode.status != "running":
                    lives_ended_count += 1
                    final_position = episode.agent.transform.position
                    remaining = hypot(GOAL.x - final_position.x, GOAL.y - final_position.y)
                    completed_lives.append({
                        "individual_id": episode.agent_id,
                        "episode_id": episode.episode_id,
                        "life_steps": episode.world.tick,
                        "score": episode.score_tracker.score,
                        "status": episode.status,
                        "reason": episode.reason,
                        "distance_remaining": remaining,
                    })
                    with log_path.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps({
                            "event": "life_ended",
                            "population_round": population_steps,
                            "individual_id": episode.agent_id,
                            "life_steps": episode.world.tick,
                            "score": episode.score_tracker.score,
                            "status": episode.status,
                            "reason": episode.reason,
                            "lineage_parent_id": lineage_parent_by_id.get(episode.agent_id),
                        }, ensure_ascii=False) + "\n")
                    if len(completed_lives) > 100:
                        completed_lives.pop(0)
                    if (
                        isinstance(episode.agent.brain, NeuralNetwork)
                        and individual_discoveries.get(episode.agent_id)
                    ):
                        final_position = episode.agent.transform.position
                        behavior_archive.record(
                            brain=episode.agent.brain,
                            individual_id=episode.agent_id,
                            position_x=final_position.x,
                            position_y=final_position.y,
                            score=episode.score_tracker.score,
                            discoveries=len(individual_discoveries.get(episode.agent_id, set())),
                            generation=episode.generation,
                        )

                    alpha = None
                    if episode.reason == "score_floor":
                        # Usa somente indivíduos que já existiam no começo da rodada
                        # e que continuam vivos no instante do nascimento.
                        alpha = next(
                            (
                                candidate for candidate in round_alpha_candidates
                                if candidate is not episode and candidate.status == "running"
                            ),
                            None,
                        )

                    stagnant_rounds = population_steps - last_discovery_round
                    mutation_strength = 0.30 if stagnant_rounds >= 500 else 0.15
                    injection_rng = random.Random(args.seed + next_serial + population_steps)
                    force_random_lineage = stagnant_rounds >= 500 and injection_rng.random() < 0.25

                    parent_brain = alpha.agent.brain if alpha is not None else None
                    parent_id = alpha.agent_id if alpha is not None else None
                    parent_record = lineage_records.get(parent_id, {}) if parent_id else {}
                    parent_generation = int(parent_record.get("generation", 0)) if parent_id else 0
                    parent_score = alpha.score_tracker.score if alpha is not None else None

                    # O arquivo preserva padrões de deslocamento distintos, sem criar ou exibir mapas.
                    # Uma fração dos nascimentos consulta esse arquivo, sem impor rota.
                    use_archive_parent = (
                        episode.reason == "score_floor"
                        and not force_random_lineage
                        and len(behavior_archive) > 0
                        and injection_rng.random() < (0.30 if stagnant_rounds >= 500 else 0.15)
                    )
                    if use_archive_parent:
                        archived = behavior_archive.sample_parent(seed=args.seed + next_serial + population_steps)
                        if archived is not None:
                            parent_brain, archive_parent = archived
                            parent_id = archive_parent["individual_id"]
                            parent_generation = int(archive_parent["generation"])
                            parent_score = int(archive_parent["score"])
                            parent_record = lineage_records.get(parent_id, {})

                    if force_random_lineage:
                        parent_brain = None
                        parent_id = None
                        parent_generation = 0
                        parent_score = None

                    child_generation = parent_generation + 1 if parent_id else 0
                    inheritance = "mutated_brain" if parent_brain is not None else "new_random_lineage"
                    replacement = _make_life(
                        phase=phase,
                        config=config,
                        serial=next_serial,
                        seed=args.seed,
                        collective_memory=collective_memory,
                        episode_memory=episode_memory,
                        world_knowledge=world_knowledge,
                        inherited_brain=parent_brain,
                        alpha_parent_id=parent_id,
                        generation=child_generation,
                        birth_reason=episode.reason or "unknown",
                        parent_score=parent_score,
                        mutation_strength=mutation_strength,
                    )
                    lineage_parent_by_id[replacement.agent_id] = parent_id
                    lineage_records[replacement.agent_id] = {
                        "generation": child_generation,
                        "parent_id": parent_id,
                        "birth_reason": episode.reason or "unknown",
                        "inheritance": inheritance,
                        "parent_score": parent_score,
                        "mutation_strength": mutation_strength,
                    }
                    with log_path.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps({
                            "event": "birth",
                            "population_round": population_steps,
                            "individual_id": replacement.agent_id,
                            **lineage_records[replacement.agent_id],
                        }, ensure_ascii=False) + "\n")
                    next_serial += 1
                    active[index] = replacement

            population_steps += 1
            if population_steps % 100 == 0:
                steps = ", ".join(str(item.world.tick) for item in active)
                scores = ", ".join(str(item.score_tracker.score) for item in active)
                individuals = []
                for item in active:
                    position = item.agent.transform.position
                    current_position = (position.x, position.y)
                    previous_position = last_report_positions.get(item.agent_id, current_position)
                    moved_distance = hypot(
                        current_position[0] - previous_position[0],
                        current_position[1] - previous_position[1],
                    )
                    passed = individual_passages.get(item.agent_id, set())
                    discovered = individual_discoveries.get(item.agent_id, set())
                    previous_passed = last_report_passages.get(item.agent_id, set())
                    previous_discovered = last_report_discoveries.get(item.agent_id, set())
                    lineage = lineage_records.get(item.agent_id, {})
                    individuals.append({
                        "individual_id": item.agent_id,
                        "position": {"x": position.x, "y": position.y},
                        "cell": {"x": floor(position.x), "y": floor(position.y)},
                        "score": item.score_tracker.score,
                        "life_steps": item.world.tick,
                        "status": item.status,
                        "lineage_parent_id": lineage_parent_by_id.get(item.agent_id),
                        "generation": lineage.get("generation", 0),
                        "birth_reason": lineage.get("birth_reason", "unknown"),
                        "inheritance": lineage.get("inheritance", "unknown"),
                        "parent_score": lineage.get("parent_score"),
                        "mutation_strength": lineage.get("mutation_strength", 0.0),
                        "discovered_cells_total": len(discovered),
                        "discovered_cells_since_report": len(discovered - previous_discovered),
                        "passed_cells_total": len(passed),
                        "passed_cells_since_report": len(passed - previous_passed),
                        "distance_moved_since_report": moved_distance,
                        "last_green_tick": item.exploration_pressure.last_green_tick,
                        "exploration_pressure": item.exploration_pressure.to_dict(),
                        "passed_cells": sorted([list(cell) for cell in passed]),
                    })
                    last_report_positions[item.agent_id] = current_position
                    last_report_passages[item.agent_id] = set(passed)
                    last_report_discoveries[item.agent_id] = set(discovered)
                with log_path.open("a", encoding="utf-8") as stream:
                    for individual in individuals:
                        stream.write(json.dumps({
                            "population_round": population_steps,
                            **{key: individual[key] for key in ("individual_id", "lineage_parent_id", "generation", "birth_reason", "inheritance", "parent_score", "mutation_strength", "position", "score", "life_steps", "status", "discovered_cells_total", "discovered_cells_since_report", "passed_cells_total", "passed_cells_since_report", "distance_moved_since_report", "last_green_tick", "exploration_pressure")},
                            "collective_messages_received": next(item.collective_communication_stats["messages_received"] for item in active if item.agent_id == individual["individual_id"]),
                        }, ensure_ascii=False) + "\n")
                print(f"\n{'=' * 150}")
                print(
                    f"RODADA {population_steps} | vidas criadas: {next_serial} "
                    f"| encerradas: {lives_ended_count} | indivíduos ativos: {len(individuals)}"
                )
                headers = (
                    "INDIVÍDUO", "GER.", "PASSOS", "PONTOS", "POSIÇÃO",
                    "AÇÃO / EXPLORAÇÃO", "NASCIMENTO / HERANÇA",
                )
                rows = []
                for individual in individuals:
                    parent_id = individual["lineage_parent_id"]
                    if parent_id:
                        birth = f"Pai {parent_id[-6:]} | mutação σ={individual['mutation_strength']:.2f} | pai: {individual['parent_score']:+d}"
                    elif individual["birth_reason"] == "initial_population":
                        birth = "População inicial | aleatório"
                    else:
                        birth = f"Nova linhagem | {individual['birth_reason']}"
                    if individual["discovered_cells_since_report"]:
                        activity = (
                            f"+{individual['discovered_cells_since_report']} descobertas; "
                            f"{individual['passed_cells_since_report']} células novas"
                        )
                    else:
                        activity = (
                            f"0 descobertas; {individual['passed_cells_since_report']} células novas"
                        )
                    activity += f"; deslocou {individual['distance_moved_since_report']:.1f}"
                    rows.append((
                        individual["individual_id"][-6:],
                        str(individual["generation"]),
                        str(individual["life_steps"]),
                        f"{individual['score']:+d}",
                        f"({individual['position']['x']:.1f},{individual['position']['y']:.1f})",
                        activity,
                        birth,
                    ))
                widths = [
                    max(len(headers[i]), *(len(row[i]) for row in rows))
                    for i in range(len(headers))
                ]
                print(" | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))))
                print("-+-".join("-" * width for width in widths))
                for row in rows:
                    print(" | ".join(row[i].ljust(widths[i]) for i in range(len(headers))))
                print(f"{'=' * 150}\n")
    except KeyboardInterrupt:
        stop_reason = "interrupted"

    if winner is not None:
        final_position = winner.agent.transform.position
        remaining = hypot(GOAL.x - final_position.x, GOAL.y - final_position.y)
        winning_result = {
            "individual_id": winner.agent_id,
            "episode_id": winner.episode_id,
            "life_steps": winner.world.tick,
            "score": winner.score_tracker.score,
            "position": {"x": final_position.x, "y": final_position.y},
            "distance_remaining": remaining,
        }
        print(
            f"VITÓRIA: {winner.agent_id} | passos: {winner.world.tick} "
            f"| pontuação: {winner.score_tracker.score}"
        )
    else:
        winning_result = None

    summary = {
        "experiment": "EXP-001-a-to-b-five-active",
        "seed": args.seed,
        "population_size": args.population_size,
        "population_steps": population_steps,
        "lives_created": next_serial,
        "lives_ended_before_victory": lives_ended_count,
        "recent_lives": completed_lives,
        "winner": winning_result,
        "stop_reason": stop_reason,
        "logs": str(log_path),
        "memory": {
            "collective_database": str(collective_memory.database_path),
            "episodic_database": str(episode_memory.database_path),
            "world_knowledge_database": str(world_knowledge.database_path),
            "behavior_archive": str(behavior_archive.path),
            "behavior_archive_entries": len(behavior_archive),
            "persisted_episodes": len(episode_memory.search(phase_id=phase.phase_id, limit=10000)),
            "communication_active_lives": {
                "messages_sent": sum(item.collective_communication_stats["messages_sent"] for item in active),
                "messages_received": sum(item.collective_communication_stats["messages_received"] for item in active),
                "actions_reused": sum(item.collective_communication_stats["actions_reused"] for item in active),
            },
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Vidas encerradas antes da vitória: {lives_ended_count}")
    print(f"Registro: {args.output}")
    print(f"Encerramento: {stop_reason}")
    return 0 if winner is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
