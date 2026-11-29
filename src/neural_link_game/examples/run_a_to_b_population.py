"""Executa o experimento A-B com cinco vidas ativas e renascimento contínuo.

O experimento não ensina direção ou rota. O objetivo é verificado pelo ambiente,
mas a posição de B não gera feedback nem pontuação para os indivíduos.
"""
from __future__ import annotations

import argparse
import json
from math import hypot, floor
from pathlib import Path
from typing import Any

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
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
) -> EpisodeRunner:
    individual_id = f"a-to-b-individual-{serial:06d}"
    brain_id = f"a-to-b-brain-{serial:06d}"
    episode = EpisodeRunner(phase, config, individual_id=individual_id)
    sensor_size = episode.agent.get_component(SensorSuite).input_size
    if inherited_brain is not None:
        brain = inherited_brain.clone()
    else:
        brain = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=sensor_size,
                hidden_layers=(16, 12),
                output_size=episode.agent.action_size,
            ),
            seed=seed + serial,
        )
    episode.attach_brain(brain, brain_id=brain_id, generation=serial)
    episode.recorder.set_metadata("alpha_parent_id", alpha_parent_id)
    episode.recorder.set_metadata("lineage_inheritance", "exact_brain_clone" if alpha_parent_id else "new_random_lineage")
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
        lambda current=episode, serial_number=serial: episode_memory.save_episode(
            episode_id=current.episode_id,
            individual_id=current.agent_id,
            generation=serial_number,
            phase_id=current.phase.phase_id,
            phase_revision=current.phase.revision,
            result=current.result(),
        )
    )
    return episode




def _write_svg_map(
    path: Path,
    *,
    passed_cells: set[tuple[int, int]],
    green_cells: set[tuple[int, int]],
    positions: list[dict[str, Any]],
    show_objective_markers: bool,
) -> None:
    """Renderiza mapa diagnóstico; nunca é conectado aos sensores dos agentes."""
    elements = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="800" viewBox="0 0 400 400">']
    elements.append('<rect width="400" height="400" fill="#101820"/>')
    for x, y in passed_cells:
        elements.append(f'<rect x="{x}" y="{y}" width="1" height="1" fill="#d64545" opacity="0.75"/>')
    for x, y in green_cells:
        elements.append(f'<rect x="{x}" y="{y}" width="1" height="1" fill="#269b55"/>')
    if show_objective_markers:
        elements.append('<circle cx="0" cy="200" r="3" fill="#2878d0"/>')
        elements.append('<circle cx="300" cy="200" r="3" fill="#2878d0"/>')
        elements.append('<text x="5" y="195" fill="#ffffff" font-size="6">A</text>')
        elements.append('<text x="305" y="195" fill="#ffffff" font-size="6">B</text>')
    for item in positions:
        x, y = item["position"]["x"], item["position"]["y"]
        label = item["individual_id"].replace("&", "&amp;").replace("<", "&lt;")
        elements.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="2.5" fill="#f4d35e" stroke="#111111" stroke-width="0.5"/>')
        elements.append(f'<text x="{x + 3:.3f}" y="{y - 3:.3f}" fill="#ffffff" font-size="5">{label}</text>')
    elements.append("</svg>")
    path.write_text("\n".join(elements), encoding="utf-8")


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
    winner: EpisodeRunner | None = None
    map_dir = args.output.parent / "maps"
    map_dir.mkdir(parents=True, exist_ok=True)
    timeline_path = map_dir / "timeline.jsonl"
    log_path = args.output.parent / "individual-logs.jsonl"
    visited_cells: set[tuple[int, int]] = set()
    green_cells: set[tuple[int, int]] = set()
    individual_passages: dict[str, set[tuple[int, int]]] = {}
    event_cursors: dict[str, int] = {}
    lineage_parent_by_id: dict[str, str | None] = {item.agent_id: None for item in active}
    stop_reason = "victory"
    print("EXPERIMENTO A-B | 5 INDIVÍDUOS ATIVOS")
    print("Regra única: sair de A e chegar a B.")
    print("Pontuação: +2 por célula descoberta pela primeira vez na população; célula conhecida vale 0.")
    print("Repetição: terceira entrada na mesma célula = -30; alerta coletivo.")
    print("Seleção: morte por -30 herda o cérebro do melhor sobrevivente da rodada; recém-nascidos não entram na seleção.")
    print("A distância até B nunca altera a pontuação.")
    print("Vida: 1.000 passos ou pontuação -30. Renascimento automático em A.")
    print("Memória episódica compartilhada entre todas as vidas.")
    print("Memória espacial coletiva conectada; observações ambientais preservam origem e histórico.")
    print("Pressão de exploração: média da distância A→último verde por ciclo de 100 passos, dividida por 2; -10 por intervalo sem nova descoberta.")
    print("Inatividade: 10 passos sem movimento e sem comando = -50.")
    print("Mapa: A/B azuis apenas no mapa do observador; descobertas verdes; passagens vermelhas.")
    print("Logs individuais e mapas são salvos a cada 100 rodadas.")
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
                visited_cells.add(current_cell)
                individual_passages.setdefault(episode.agent_id, set()).add(current_cell)
                cursor = event_cursors.get(episode.agent_id, 0)
                new_events = episode.score_tracker.events[cursor:]
                event_cursors[episode.agent_id] = len(episode.score_tracker.events)
                for score_event in new_events:
                    if score_event.kind == "discovery.new":
                        consequence = score_event.details.get("metadata", {}).get("consequence", {})
                        cell = consequence.get("cell", {})
                        if isinstance(cell.get("x"), int) and isinstance(cell.get("y"), int):
                            green_cells.add((cell["x"], cell["y"]))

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
                    replacement = _make_life(
                        phase=phase,
                        config=config,
                        serial=next_serial,
                        seed=args.seed,
                        collective_memory=collective_memory,
                        episode_memory=episode_memory,
                        world_knowledge=world_knowledge,
                        inherited_brain=alpha.agent.brain if alpha is not None else None,
                        alpha_parent_id=alpha.agent_id if alpha is not None else None,
                    )
                    lineage_parent_by_id[replacement.agent_id] = alpha.agent_id if alpha is not None else None
                    next_serial += 1
                    active[index] = replacement

            population_steps += 1
            if population_steps % 100 == 0:
                steps = ", ".join(str(item.world.tick) for item in active)
                scores = ", ".join(str(item.score_tracker.score) for item in active)
                individuals = [{
                    "individual_id": item.agent_id,
                    "position": {"x": item.agent.transform.position.x, "y": item.agent.transform.position.y},
                    "cell": {"x": floor(item.agent.transform.position.x), "y": floor(item.agent.transform.position.y)},
                    "score": item.score_tracker.score,
                    "life_steps": item.world.tick,
                    "status": item.status,
                    "lineage_parent_id": lineage_parent_by_id.get(item.agent_id),
                    "last_green_tick": item.exploration_pressure.last_green_tick,
                    "exploration_pressure": item.exploration_pressure.to_dict(),
                    "passed_cells": sorted([list(cell) for cell in individual_passages.get(item.agent_id, set())]),
                } for item in active]
                snapshot = {
                    "population_round": population_steps,
                    "lives_created": next_serial,
                    "individuals": individuals,
                    "observer_map": {
                        "start_A": {"x": 0, "y": 200, "color": "blue"},
                        "goal_B": {"x": 300, "y": 200, "color": "blue"},
                        "green_discoveries": sorted([list(cell) for cell in green_cells]),
                        "red_passages": sorted([list(cell) for cell in visited_cells]),
                    },
                    "individual_maps": {
                        individual_id: {
                            "passed_cells": sorted([list(cell) for cell in cells])
                        } for individual_id, cells in individual_passages.items()
                    },
                }
                with timeline_path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(snapshot, ensure_ascii=False) + "\n")
                (map_dir / "latest-observer-map.json").write_text(
                    json.dumps(snapshot["observer_map"], ensure_ascii=False, indent=2), encoding="utf-8"
                )
                (map_dir / "latest-individual-maps.json").write_text(
                    json.dumps(snapshot["individual_maps"], ensure_ascii=False, indent=2), encoding="utf-8"
                )
                _write_svg_map(
                    map_dir / "latest-observer-map.svg",
                    passed_cells=visited_cells,
                    green_cells=green_cells,
                    positions=individuals,
                    show_objective_markers=True,
                )
                individual_svg_dir = map_dir / "individuals"
                individual_svg_dir.mkdir(parents=True, exist_ok=True)
                for individual_id, cells in individual_passages.items():
                    current = next((item for item in individuals if item["individual_id"] == individual_id), None)
                    _write_svg_map(
                        individual_svg_dir / f"{individual_id}.svg",
                        passed_cells=cells,
                        green_cells=set(),
                        positions=[current] if current is not None else [],
                        show_objective_markers=False,
                    )
                with log_path.open("a", encoding="utf-8") as stream:
                    for individual in individuals:
                        stream.write(json.dumps({
                            "population_round": population_steps,
                            **{key: individual[key] for key in ("individual_id", "lineage_parent_id", "position", "score", "life_steps", "status", "last_green_tick", "exploration_pressure")},
                            "collective_messages_received": next(item.collective_communication_stats["messages_received"] for item in active if item.agent_id == individual["individual_id"]),
                        }, ensure_ascii=False) + "\n")
                positions = ", ".join(
                    f"{item['individual_id']}@({item['position']['x']:.1f},{item['position']['y']:.1f})"
                    for item in individuals
                )
                print(
                    f"Rodada {population_steps} | vidas criadas: {next_serial} "
                    f"| passos das vidas: [{steps}] | pontuações: [{scores}] "
                    f"| posições: {positions}"
                )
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
        "maps": {"timeline": str(timeline_path), "observer_latest": str(map_dir / "latest-observer-map.json"), "individual_latest": str(map_dir / "latest-individual-maps.json"), "observer_svg": str(map_dir / "latest-observer-map.svg"), "individual_svg_dir": str(map_dir / "individuals"), "logs": str(log_path)},
        "memory": {
            "collective_database": str(collective_memory.database_path),
            "episodic_database": str(episode_memory.database_path),
            "world_knowledge_database": str(world_knowledge.database_path),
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
