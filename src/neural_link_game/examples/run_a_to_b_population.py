"""Executa o experimento A-B com cinco vidas ativas e renascimento contínuo.

O experimento não ensina direção ou rota. O objetivo é verificado pelo ambiente,
mas a posição de B não gera feedback nem pontuação para os indivíduos.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import replace
from math import hypot, floor
from pathlib import Path
from typing import Any, Sequence

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.sensors import (
    GoalVectorSensor, LearnedSkillSensor, ProximitySensor, RaySensor, SemanticMemorySensor, CollectiveSemanticSensor, SensorSuite,
)
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.spatial_grid import world_to_cell
from neural_link_game.evolution.behavior_archive import BehaviorArchive
from neural_link_game.evolution.curiosity import CuriosityArchive
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.mutation import MutationConfig, ParameterMutation
from neural_link_game.evolution.topology import EvolvableTopologyMutator, TopologyMutationConfig
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.scenario_maps import create_scenarios
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.memory.world_knowledge import (
    DEFAULT_MESSAGE_TTL_ROUNDS, WorldKnowledgeMemory,
)
from neural_link_game.memory.semantic_knowledge import SemanticKnowledgeMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.evolution.brain_upgrade import expand_brain
from neural_link_game.memory.population_memory import PopulationMemoryManager


GOAL = Vector2(300.0, 200.0)
DEFAULT_ID_BY_ARCHITECTURE = {"legacy": "a-to-b-legacy", "2+x": "a-to-b-2plusx"}
SEMANTIC_FEATURE_COUNT = SemanticMemory.FEATURE_COUNT


def _expand_brain_inputs(
    brain: NeuralNetwork, target_size: int, *, target_output_size: int | None = None,
    seed: int = 0,
) -> NeuralNetwork:
    """Amplia entradas/saídas preservando os parâmetros herdados existentes."""
    return expand_brain(
        brain, target_size, target_output_size=target_output_size, seed=seed
    )


def _archive_collective_chat(
    deposit: CollectiveExperienceDeposit, world_knowledge: WorldKnowledgeMemory, map_id: str
) -> int:
    """Arquiva no depósito durável tudo o que o chat tem e ainda não foi arquivado (idempotente)."""
    after = deposit.last_archived_id(map_id)
    return deposit.archive(
        map_id, world_knowledge.read_all_messages(map_id=map_id, after_message_id=after)
    )


def _lineage_sender_ids(
    parent_id: str | None, parent_by_id: dict[str, str | None]
) -> tuple[str, ...]:
    """Pai e ancestrais: suas experiências já chegam por herança e não entram como linha de base."""
    chain: list[str] = []
    current = parent_id
    while current is not None and current not in chain:
        chain.append(current)
        current = parent_by_id.get(current)
    return tuple(chain)


def _life_configuration_metadata(episode: EpisodeRunner) -> dict[str, Any]:
    """Expõe a configuração efetiva usada por uma vida nos registros individuais."""
    return {
        "penalty_regime": episode.penalty_regime,
        "contextual_planning_enabled": episode.contextual_planning_enabled,
    }


def _score_audit_report(episode: EpisodeRunner) -> dict[str, Any]:
    """Expõe a trilha completa e reconciliável de cada alteração de pontuação."""
    events: list[dict[str, Any]] = []
    by_kind: dict[str, dict[str, int]] = {}
    running_total = 0
    positive_total = 0
    negative_total = 0
    for event in episode.score_tracker.events:
        running_total += event.delta
        if event.delta > 0:
            positive_total += event.delta
        elif event.delta < 0:
            negative_total += event.delta
        aggregate = by_kind.setdefault(
            event.kind, {"count": 0, "total": 0, "positive": 0, "negative": 0}
        )
        aggregate["count"] += 1
        aggregate["total"] += event.delta
        if event.delta > 0:
            aggregate["positive"] += event.delta
        elif event.delta < 0:
            aggregate["negative"] += event.delta
        events.append({
            "tick": event.tick,
            "kind": event.kind,
            "delta": event.delta,
            "score_after_event": running_total,
            "details": dict(event.details),
        })
    final_score = episode.score_tracker.score
    return {
        "individual_id": episode.agent_id,
        "event_count": len(events),
        "positive_points": positive_total,
        "negative_points": negative_total,
        "score_reconstructed_from_events": running_total,
        "final_score": final_score,
        "unattributed_delta": final_score - running_total,
        "by_kind": by_kind,
        "events": events,
    }


def _make_life(
    *,
    phase,
    config: SimulationConfig,
    serial: int,
    seed: int,
    collective_memory: CollectiveMemory,
    world_knowledge: WorldKnowledgeMemory,
    semantic_memory: SemanticMemory,
    learning_memory: LearningMemoryRepository,
    semantic_knowledge: SemanticKnowledgeMemory,
    inherited_brain: NeuralNetwork | None = None,
    alpha_parent_id: str | None = None,
    generation: int = 0,
    birth_reason: str = "initial_population",
    parent_score: int | None = None,
    mutation_strength: float = 0.15,
    population_memory: PopulationMemoryManager | None = None,
    parent_memory_id: str | None = None,
    parent_memory_generation: int = 0,
    experiment_id: str | None = None,
    penalty_regime: str = "legacy",
    parent_memory_episode_id: str = "live-inheritance-snapshot",
    individual_map_sensor: bool = True,
    enriched_chat_decision: bool = True,
    contextual_planning: bool = True,
    experience_deposit: CollectiveExperienceDeposit | None = None,
    lineage_sender_ids: tuple[str, ...] = (),
    life_max_steps: int = 400,
) -> EpisodeRunner:
    individual_id = f"a-to-b-individual-{serial:06d}"
    brain_id = f"a-to-b-brain-{serial:06d}"
    individual_memory = None
    inherited_knowledge = ()
    if population_memory is not None:
        individual_memory = population_memory.acquire(individual_id)
        inherited_knowledge = population_memory.load_inheritance(
            parent_id=parent_memory_id, child_id=individual_id,
            child_memory=individual_memory,
            parent_generation=parent_memory_generation,
            parent_episode_id=parent_memory_episode_id,
        )
        semantic_memory = SemanticMemory(
            individual_memory.database_path, inherited_records=inherited_knowledge
        )
        learning_memory = LearningMemoryRepository(
            individual_memory.database_path, inherited_records=inherited_knowledge
        )
        semantic_knowledge = SemanticKnowledgeMemory(
            individual_memory.database_path,
            table_name="interpreted_semantic_evidence",
            inherited_records=inherited_knowledge,
        )
    episode = EpisodeRunner(phase, config, individual_id=individual_id)
    episode.spatial_chat_decision_enabled = population_memory is not None
    episode.individual_map_sensor_enabled = individual_map_sensor
    episode.spatial_chat_enriched_enabled = enriched_chat_decision and population_memory is not None
    episode.contextual_planning_enabled = contextual_planning
    sensor_suite = episode.agent.get_component(SensorSuite)
    # O destino existe para o motor verificar a vitória, mas não entra nas observações.
    sanitized_sensors = []
    for sensor in sensor_suite.sensors:
        if isinstance(sensor, GoalVectorSensor):
            continue
        if isinstance(sensor, RaySensor):
            ignored = tuple(sorted(set(sensor.ignored_entity_types) | {"goal"}))
            sensor = replace(sensor, ignored_entity_types=ignored)
        if isinstance(sensor, ProximitySensor) and "goal" in sensor.target_types:
            remaining_targets = tuple(
                target for target in sensor.target_types if target != "goal"
            )
            if not remaining_targets:
                continue
            sensor = replace(sensor, target_types=remaining_targets)
        sanitized_sensors.append(sensor)
    base_sensors = tuple(sanitized_sensors)
    sensor_size = sum(sensor.descriptor.output_size for sensor in base_sensors)
    sensor_suite.sensors = base_sensors + (
        SemanticMemorySensor(semantic_memory, base_sensors),
        LearnedSkillSensor(learning_memory, base_sensors),
        CollectiveSemanticSensor(semantic_knowledge),
    )
    neural_input_size = sensor_suite.input_size + episode.extra_input_size
    neural_output_size = episode.agent.action_size + episode.extra_output_size
    topology_operation = None
    mutated_parameters = 0
    if inherited_brain is not None:
        compatible_parent = _expand_brain_inputs(
            inherited_brain, neural_input_size,
            target_output_size=neural_output_size, seed=seed + serial,
        )
        parameter_result = ParameterMutation(
            MutationConfig(
                parameter_probability=0.08,
                gaussian_sigma=max(0.01, mutation_strength),
                ensure_at_least_one=True,
            )
        ).mutate(compatible_parent, seed=seed + serial)
        mutated_parameters = parameter_result.mutated_parameters
        topology_rng = random.Random(seed + serial + 1_000_003)
        if topology_rng.random() < 0.10:
            topology_result = EvolvableTopologyMutator(
                TopologyMutationConfig(
                    add_neuron_probability=0.08,
                    remove_neuron_probability=0.02,
                    prune_connection_probability=0.02,
                    regrow_connection_probability=0.03,
                    maximum_neurons_per_layer=48,
                )
            ).mutate(parameter_result.network, seed=seed + serial + 1_000_004)
            brain = topology_result.network
            topology_operation = topology_result.operation
        else:
            brain = parameter_result.network
    else:
        brain = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=neural_input_size,
                hidden_layers=(16, 12),
                output_size=neural_output_size,
            ),
            seed=seed + serial,
        )
    episode.attach_brain(brain, brain_id=brain_id, generation=generation)
    episode.recorder.set_metadata("alpha_parent_id", alpha_parent_id)
    episode.recorder.set_metadata("lineage_inheritance", "mutated_brain" if alpha_parent_id else "new_random_lineage")
    episode.recorder.set_metadata("birth_reason", birth_reason)
    episode.recorder.set_metadata("parent_score_at_birth", parent_score)
    episode.recorder.set_metadata("mutation_strength", mutation_strength if inherited_brain is not None else 0.0)
    episode.recorder.set_metadata("topology_mutation", topology_operation)
    episode.recorder.set_metadata("mutated_parameters", mutated_parameters)
    episode.recorder.set_metadata("semantic_memory_features", [
        "context_confidence", "mean_context_reward", "context_positive_rate"
    ])
    episode.recorder.set_metadata("collective_semantic_features", [
        "knowledge_presence", "success_rate", "failure_rate", "evidence_confidence"
    ])
    episode.recorder.set_metadata("generation", generation)
    episode.recorder.set_metadata("individual_map_sensor", individual_map_sensor)
    episode.recorder.set_metadata(
        "enriched_chat_decision",
        episode.spatial_chat_enriched_enabled,
    )
    episode.recorder.set_metadata("contextual_planning_enabled", contextual_planning)
    episode.recorder.set_metadata("penalty_regime", penalty_regime)
    episode.semantic_memory = semantic_memory
    episode.learning_memory = learning_memory
    episode.semantic_knowledge_memory = semantic_knowledge
    episode.individual_memory = individual_memory
    episode.population_memory = population_memory
    episode.inherited_knowledge = inherited_knowledge
    episode.recorder.set_metadata("inherited_knowledge_records", len(inherited_knowledge))
    episode.semantic_memory_base_size = sensor_size
    episode.genetic_metadata = {
        "topology_mutation": topology_operation,
        "mutated_parameters": mutated_parameters,
        "hidden_layers": list(brain.config.hidden_layers),
    }
    episode.life_policy = IndividualLifePolicy(max_steps=life_max_steps, minimum_score=-30)
    episode.recorder.set_metadata("life_max_steps", life_max_steps)
    episode.penalty_regime = penalty_regime

    # Todos os indivíduos consultam os mesmos bancos persistentes.
    episode.collective_memory = collective_memory
    episode.discovery_classifier = collective_memory.classify_and_record
    # Experiências são preservadas, mas não reproduzidas como comandos: cada cérebro decide.
    episode.memory_decision_policy = None
    episode.world_knowledge_memory = world_knowledge
    episode.spatial_map_id = f"{phase.phase_id}:revision:{phase.revision}:grid:10"
    spawn_cell = world_to_cell(episode.spawn_position.x, episode.spawn_position.y)
    # O ponto de nascimento é conhecido pelo próprio indivíduo, mas não concede recompensa de descoberta.
    episode._record_spatial_visit(spawn_cell, spawn_cell)
    if population_memory is not None:
        birth_map_id = f"{phase.phase_id}:revision:{phase.revision}:grid:10"
        if experience_deposit is not None:
            # Arquivar antes de posicionar o cursor: nada do que já foi dito se perde e o chat
            # em andamento não é relido; a linha de base vem do depósito, sem a própria linhagem.
            _archive_collective_chat(experience_deposit, world_knowledge, birth_map_id)
            episode.collective_baseline = experience_deposit.baseline(
                birth_map_id, exclude_senders=lineage_sender_ids
            )
            episode.collective_excluded_senders = lineage_sender_ids
            # Overlay somente leitura: o recém-nascido enxerga o que a população já viveu.
            semantic_memory.load_collective_baseline(episode.collective_baseline["contexts"])
        # Snapshot do catálogo geral somente no nascimento. Vidas ativas recebem
        # novas descobertas pelo chat, nunca por atualização automática deste catálogo.
        birth_world_facts = world_knowledge.read_world_facts(map_id=birth_map_id)
        episode.seed_collective_world_knowledge(birth_world_facts)
        # Materializa o snapshot como evidência semântica local do recém-nascido.
        # IDs negativos distinguem fatos do catálogo dos IDs do chat.
        for fact in episode.collective_world_knowledge:
            semantic_knowledge.interpret({
                "message_id": -int(fact["fact_id"]),
                "sender_id": fact["individual_id"],
                "generation": int(fact["generation"]),
                "episode_id": fact["episode_id"],
                "tick": int(fact["tick"]),
                "message_type": "world-fact",
                "payload": {
                    "fact_id": fact["fact_id"],
                    "fact_key": fact["fact_key"],
                    "category": fact["category"],
                    "payload": fact["payload"],
                    "status": fact["status"],
                    "confidence": fact["confidence"],
                },
            })
        episode.recorder.set_metadata(
            "collective_world_knowledge_count", len(episode.collective_world_knowledge)
        )
        episode._collective_message_cursor = world_knowledge.latest_message_id(map_id=birth_map_id)
    # No modo 2+X, o chat só é consultado no fechamento de cada ciclo global de 100 rodadas.
    # 2+X: publica durante a vida e recebe em lote no fechamento do ciclo; legacy: publica e recebe a cada decisão.
    episode.collective_publish_enabled = True
    # O chat vive poucas rodadas (TTL do WorldKnowledgeMemory): ler só no fechamento do ciclo
    # perderia tudo. No 2+X a evidência recebida segue como sobreposição somente leitura.
    episode.collective_receive_mode = "continuous"
    episode.collective_evidence_overlay = population_memory is not None
    # O experimento persiste apenas conhecimento consolidado, nunca trajetórias completas.
    episode.episodic_replay_policy = None
    episode.recorder.set_metadata(
        "experiment",
        experiment_id if experiment_id is not None else (
            DEFAULT_ID_BY_ARCHITECTURE["2+x"] if population_memory is not None
            else DEFAULT_ID_BY_ARCHITECTURE["legacy"]
        ),
    )
    episode.recorder.set_metadata("life_serial", serial)
    episode.recorder.set_metadata("memory_scope", "consolidated_learning_only")
    return episode




def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experimento A-B com população evolutiva e capacidades cognitivas completas sempre ativas."
    )
    parser.add_argument("--seed", type=int, default=None, help="Semente (padrão: 7).")
    parser.add_argument("--population-size", type=int, default=None, help="Indivíduos ativos (padrão: 5).")
    parser.add_argument(
        "--scenario",
        choices=tuple(item.metadata["scenario"] for item in create_scenarios()),
        default=None,
        help="Cenário disponível no catálogo de mapas; omitido usa o mapa A-B legado.",
    )
    parser.add_argument("--life-max-steps", type=int, default=400, help="Limite de passos por vida.")
    parser.add_argument("--max-generations", type=int, default=None, help="Limite de profundidade geracional da linhagem; ao criar essa geração, a população deixa de reproduzir e as vidas ativas terminam.")
    parser.add_argument(
        "--max-population-steps",
        type=int,
        default=None,
        help="Limite de rodadas globais da população (padrão: 5.000).",
    )
    parser.add_argument(
        "--penalty-regime", choices=("legacy", "contextual"), default=None,
        help="legacy (padrão) preserva -30 de repetição, -50 de inatividade e pressão de exploração; contextual os desliga.",
    )
    parser.add_argument(
        "--experiment-id",
        default=None,
        help="Identificador do experimento gravado em metadados, resumo e diretórios padrão.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
    )
    parser.add_argument(
        "--memory-dir",
        type=Path,
        default=None,
    )
    args = parser.parse_args(argv)
    if args.seed is None:
        args.seed = 7
    # O executor A→B usa sempre a arquitetura completa de memória populacional 2+X.
    args.memory_architecture = "2+x"
    args.individual_map_sensor = True
    args.enriched_chat_decision = True
    args.contextual_planning = True
    if args.population_size is None:
        args.population_size = 5
    if args.max_population_steps is None:
        args.max_population_steps = 5_000
    if args.penalty_regime is None:
        args.penalty_regime = "legacy"
    if args.life_max_steps < 1:
        parser.error("--life-max-steps deve ser positivo.")
    if args.max_generations is not None and args.max_generations < 1:
        parser.error("--max-generations deve ser positivo.")
    if args.experiment_id is None:
        args.experiment_id = DEFAULT_ID_BY_ARCHITECTURE[args.memory_architecture]
    experiment_id = args.experiment_id
    if args.population_size < 1:
        parser.error("--population-size deve ser positivo.")
    if args.memory_architecture == "legacy" and args.population_size != 5:
        parser.error("A arquitetura legacy está definida para exatamente cinco indivíduos ativos.")
    default_root = f"artifacts/{args.experiment_id.lower()}"
    if args.output is None:
        args.output = Path(default_root) / "result.json"
    if args.memory_dir is None:
        args.memory_dir = Path(default_root) / "memory"
    if args.max_population_steps is not None and args.max_population_steps < 1:
        parser.error("--max-population-steps deve ser positivo.")

    log_path = args.output.parent / "individual-logs.jsonl"
    if args.output.exists():
        parser.error(f"Arquivo de resultado já existe; não será sobrescrito: {args.output}")
    if log_path.exists():
        parser.error(f"Log já existe; não será sobrescrito: {log_path}")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.touch()
    if args.memory_dir.exists() and any(args.memory_dir.iterdir()):
        parser.error(f"Diretório de memória não está vazio; não será reutilizado: {args.memory_dir}")
    args.memory_dir.mkdir(parents=True, exist_ok=True)
    population_memory = (
        PopulationMemoryManager(args.memory_dir)
        if args.memory_architecture == "2+x" else None
    )
    if population_memory is not None:
        # A memória coletiva tem transações concorrentes dos workers; mantê-la
        # em arquivo próprio evita competir com as transações de herança da
        # PopulationMemoryManager no mesmo SQLite.
        collective_memory = CollectiveMemory(args.memory_dir / "collective.sqlite3")
        # A memória espacial mantém transações por rodada. Ela não pode
        # compartilhar o SQLite de herança: a consolidação de indivíduos precisa
        # conseguir escrever no heritage.sqlite3 enquanto o mundo registra
        # observações. O chat continua isolado no banco próprio do PopulationMemory.
        world_knowledge = WorldKnowledgeMemory(
            args.memory_dir / "world-knowledge.sqlite3",
            chat_database_path=population_memory.chat_path,
        )
        semantic_memory = None
        learning_memory = None
        semantic_knowledge = None
    else:
        collective_memory = CollectiveMemory(args.memory_dir / "collective.sqlite3")
        world_knowledge = WorldKnowledgeMemory(args.memory_dir / "world-knowledge.sqlite3")
        semantic_memory = SemanticMemory(args.memory_dir / "semantic-memory.sqlite3")
        learning_memory = LearningMemoryRepository(args.memory_dir / "learned-skills.sqlite3")
        semantic_knowledge = SemanticKnowledgeMemory(args.memory_dir / "semantic-knowledge.sqlite3")
    experience_deposit = (
        CollectiveExperienceDeposit(population_memory.root / "experience-deposit.sqlite3")
        if population_memory is not None else None
    )
    # Ciclo de vida do chat: a mensagem dura TTL rodadas e é arquivada antes de ser apagada.
    world_knowledge.configure_message_lifecycle(
        ttl_rounds=DEFAULT_MESSAGE_TTL_ROUNDS,
        archiver=(
            (lambda map_id, messages: experience_deposit.archive(map_id, messages))
            if experience_deposit is not None else None
        ),
    )
    behavior_archive = BehaviorArchive(args.memory_dir / "behavior-archive.json")
    curiosity_archive = CuriosityArchive(args.memory_dir / "curiosity-archive.json")
    if args.scenario is None:
        phase = create_single_goal_400_phase()
    else:
        phase = next(item for item in create_scenarios() if item.metadata.get("scenario") == args.scenario)
    goal_entity = next(entity for entity in phase.entities if entity.entity_type == "goal")
    goal = goal_entity.transform.position
    config = SimulationConfig(
        seed=args.seed,
        fixed_delta_seconds=1.0 / 60.0,
        max_steps_per_episode=args.life_max_steps,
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
            world_knowledge=world_knowledge,
            semantic_memory=semantic_memory,
            learning_memory=learning_memory,
            semantic_knowledge=semantic_knowledge,
            population_memory=population_memory,
            experiment_id=experiment_id,
            penalty_regime=args.penalty_regime,
            individual_map_sensor=args.individual_map_sensor,
            enriched_chat_decision=args.enriched_chat_decision,
            contextual_planning=args.contextual_planning,
            experience_deposit=experience_deposit,
            life_max_steps=args.life_max_steps,
        ))
        next_serial += 1

    population_steps = 0
    last_discovery_round = 0
    winner: EpisodeRunner | None = None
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
    curiosity_scores: dict[str, float] = {}
    curiosity_novel_states: dict[str, int] = {}
    curiosity_novel_transitions: dict[str, int] = {}
    stop_reason = "victory"
    generation_limit_reached = False
    maximum_generation_created = 0
    print(
        f"EXPERIMENTO A-B | {args.population_size} INDIVÍDUOS ATIVOS | "
        f"{args.max_population_steps} RODADAS GLOBAIS | MEMÓRIA {args.memory_architecture}"
    )
    print(f"Experimento: {experiment_id}")
    print("Regra única: sair de A e chegar a B.")
    print("Pontuação: +2 por célula descoberta pela primeira vez na população; célula conhecida vale 0.")
    contextual = args.penalty_regime == "contextual"
    print(f"Regime de penalidades: {args.penalty_regime}.")
    if contextual:
        print("Repetição: sem -30 por célula; repetição improdutiva comprovada (D9) = -1 a cada 10 consecutivas.")
    else:
        print("Repetição: terceira entrada na mesma célula = -30; alerta coletivo.")
    print("Seleção: morte por -30 pode herdar Alfa ou representante do arquivo; recém-nascidos não entram na seleção.")
    print("A distância até B nunca altera a pontuação.")
    print(f"Vida: até {args.life_max_steps} passos ou pontuação -30. Renascimento automático em A.")
    if args.max_generations is not None:
        print(f"Limite de linhagem: geração {args.max_generations}; ao criá-la, cessam os nascimentos.")
    print("Memória episódica privada por indivíduo; arquivo completo reservado ao observatório.")
    print("Memória espacial coletiva conectada; observações ambientais preservam origem e histórico.")
    print("Memória semântica: consolida resultados por contexto sensorial e alimenta três entradas do cérebro.")
    print("Interpretação coletiva: normaliza entidades, relações, tentativas e consequências; quatro sinais alimentam o cérebro.")
    print("Curiosidade: novidade de estados e transições, compartilhada pela população e sem coordenadas.")
    print("Topologia evolutiva: neurônios e conexões podem surgir, desaparecer, ser podados ou reativados.")
    print("Arquivo comportamental: preserva cérebros úteis por padrão de exploração, sem fornecer mapas aos agentes.")
    if contextual:
        print("Pressão de exploração e penalidade de inatividade (-50) desligadas neste regime.")
    else:
        print("Pressão de exploração: média da distância A→último verde por ciclo de 100 passos, dividida por 2; -10 por intervalo sem nova descoberta.")
        print("Inatividade: 10 passos sem movimento e sem comando = -50.")
    print("Relatórios tabulares e logs individuais são salvos a cada 100 rodadas.")
    print("Destino oculto: sensores não recebem direção, distância ou coordenadas de B.")
    print("Mapa: reconstruído somente a partir de células realmente alcançadas; herdeiros recebem o mapa da linhagem.")
    print("Chat espacial: descobertas recebidas ficam pendentes; cada indivíduo pode incorporar ou ignorar.")
    print("Observatório: mapa global completo; indivíduos consultam somente herança, descobertas próprias e chat aceito.")

    round_scope = None
    try:
        while winner is None and any(item.status == "running" for item in active):
            if (
                args.max_population_steps is not None
                and population_steps >= args.max_population_steps
            ):
                stop_reason = "max_population_steps"
                break

            # Uma rodada = uma volta do laço: grava numa transação e expira o chat (TTL).
            if round_scope is not None:
                round_scope.__exit__(None, None, None)
            round_scope = world_knowledge.round()
            round_scope.__enter__()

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
                    curiosity_scores.get(candidate.agent_id, 0.0),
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
                if episode.experience.steps:
                    transition = episode.experience.steps[-1]
                    base_size = episode.semantic_memory_base_size or len(transition.observation)
                    novelty = curiosity_archive.observe_transition(
                        observation=transition.observation[:base_size],
                        action=transition.action,
                        next_observation=transition.next_observation[:base_size],
                    )
                    curiosity_scores[episode.agent_id] = (
                        curiosity_scores.get(episode.agent_id, 0.0) + novelty.intrinsic_reward
                    )
                    if novelty.new_state:
                        curiosity_novel_states[episode.agent_id] = curiosity_novel_states.get(episode.agent_id, 0) + 1
                    if novelty.new_transition:
                        curiosity_novel_transitions[episode.agent_id] = curiosity_novel_transitions.get(episode.agent_id, 0) + 1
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
                    stop_reason = "victory"
                    break

                if episode.status != "running":
                    lives_ended_count += 1
                    final_position = episode.agent.transform.position
                    remaining = hypot(goal.x - final_position.x, goal.y - final_position.y)
                    completed_lives.append({
                        "individual_id": episode.agent_id,
                        "episode_id": episode.episode_id,
                        "life_steps": episode.world.tick,
                        "score": episode.score_tracker.score,
                        "score_audit": _score_audit_report(episode),
                        "status": episode.status,
                        "reason": episode.reason,
                        "distance_remaining": remaining,
                        **_life_configuration_metadata(episode),
                        "planning": episode.planning_summary,
                        "diagnostics": episode.individual_diagnostics(),
                    })
                    with log_path.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps({
                            "event": "life_ended",
                            "population_round": population_steps,
                            "individual_id": episode.agent_id,
                            "life_steps": episode.world.tick,
                            "score": episode.score_tracker.score,
                            "score_audit": _score_audit_report(episode),
                            "status": episode.status,
                            "reason": episode.reason,
                            "lineage_parent_id": lineage_parent_by_id.get(episode.agent_id),
                            **_life_configuration_metadata(episode),
                            "planning": episode.planning_summary,
                            "diagnostics": episode.individual_diagnostics(),
                        }, ensure_ascii=False) + "\n")
                    if len(completed_lives) > 100:
                        completed_lives.pop(0)
                    if (
                        isinstance(episode.agent.brain, NeuralNetwork)
                        and (
                            individual_discoveries.get(episode.agent_id)
                            or curiosity_scores.get(episode.agent_id, 0.0) > 0.0
                        )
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
                            curiosity_score=curiosity_scores.get(episode.agent_id, 0.0),
                        )

                    if generation_limit_reached:
                        if population_memory is not None:
                            population_memory.consolidate_and_release(
                                individual_id=episode.agent_id,
                                generation=episode.generation,
                                episode_id=episode.episode_id,
                            )
                        continue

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
                    if population_memory is not None:
                        population_memory.consolidate_and_release(
                            individual_id=episode.agent_id,
                            generation=episode.generation,
                            episode_id=episode.episode_id,
                        )

                    replacement = _make_life(
                        phase=phase,
                        config=config,
                        serial=next_serial,
                        seed=args.seed,
                        collective_memory=collective_memory,
                        world_knowledge=world_knowledge,
                        semantic_memory=semantic_memory,
                        learning_memory=learning_memory,
                        semantic_knowledge=semantic_knowledge,
                        population_memory=population_memory,
                        parent_memory_id=parent_id,
                        parent_memory_generation=alpha.generation if alpha is not None and alpha.agent_id == parent_id else parent_generation,
                        parent_memory_episode_id=alpha.episode_id if alpha is not None and alpha.agent_id == parent_id else "live-inheritance-snapshot",
                        inherited_brain=parent_brain,
                        alpha_parent_id=parent_id,
                        generation=child_generation,
                        birth_reason=episode.reason or "unknown",
                        parent_score=parent_score,
                        mutation_strength=mutation_strength,
                        experiment_id=experiment_id,
                        penalty_regime=args.penalty_regime,
                        individual_map_sensor=args.individual_map_sensor,
                        enriched_chat_decision=args.enriched_chat_decision,
                        contextual_planning=args.contextual_planning,
                        experience_deposit=experience_deposit,
                        lineage_sender_ids=_lineage_sender_ids(parent_id, lineage_parent_by_id),
                        life_max_steps=args.life_max_steps,
                    )
                    maximum_generation_created = max(maximum_generation_created, child_generation)
                    if args.max_generations is not None and child_generation >= args.max_generations:
                        generation_limit_reached = True
                        stop_reason = "generation_limit_reached_no_more_births"
                    lineage_parent_by_id[replacement.agent_id] = parent_id
                    lineage_records[replacement.agent_id] = {
                        "generation": child_generation,
                        "parent_id": parent_id,
                        "birth_reason": episode.reason or "unknown",
                        "inheritance": inheritance,
                        "parent_score": parent_score,
                        "mutation_strength": mutation_strength,
                        **replacement.genetic_metadata,
                    }
                    with log_path.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps({
                            "event": "birth",
                            "population_round": population_steps,
                            "individual_id": replacement.agent_id,
                            **lineage_records[replacement.agent_id],
                        }, ensure_ascii=False) + "\n")
                    next_serial += 1
                    curiosity_scores[replacement.agent_id] = 0.0
                    curiosity_novel_states[replacement.agent_id] = 0
                    curiosity_novel_transitions[replacement.agent_id] = 0
                    active[index] = replacement

            population_steps += 1
            if population_steps % 100 == 0:
                # O chat já expira sozinho por rodada (arquivando antes de apagar); aqui só
                # se garante que nada fique sem arquivo no relatório periódico.
                if experience_deposit is not None:
                    _archive_collective_chat(
                        experience_deposit, world_knowledge,
                        f"{phase.phase_id}:revision:{phase.revision}:grid:10",
                    )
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
                        "topology_mutation": lineage.get("topology_mutation"),
                        "mutated_parameters": lineage.get("mutated_parameters", 0),
                        "hidden_layers": lineage.get("hidden_layers", list(item.agent.brain.config.hidden_layers)),
                        "curiosity_score": curiosity_scores.get(item.agent_id, 0.0),
                        "novel_states": curiosity_novel_states.get(item.agent_id, 0),
                        "novel_transitions": curiosity_novel_transitions.get(item.agent_id, 0),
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
                curiosity_archive.flush()
                print(f"\n{'=' * 150}")
                print(
                    f"RODADA {population_steps} | vidas criadas: {next_serial} "
                    f"| encerradas: {lives_ended_count} | indivíduos ativos: {len(individuals)}"
                )
                headers = (
                    "INDIVÍDUO", "GER.", "PASSOS", "PONTOS", "CURIOSIDADE", "POSIÇÃO",
                    "AÇÃO / EXPLORAÇÃO", "NASCIMENTO / HERANÇA",
                )
                rows = []
                for individual in individuals:
                    parent_id = individual["lineage_parent_id"]
                    if parent_id:
                        topology = individual.get("topology_mutation") or "sem alteração"
                        birth = f"Pai {parent_id[-6:]} | σ={individual['mutation_strength']:.2f} | topologia: {topology}"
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
                        f"{individual['curiosity_score']:.1f}",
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
    finally:
        if round_scope is not None:
            round_scope.__exit__(*sys.exc_info())

    curiosity_archive.flush()
    if winner is not None and population_memory is not None:
        population_memory.consolidate_and_release(
            individual_id=winner.agent_id,
            generation=winner.generation,
            episode_id=winner.episode_id,
        )
    if winner is not None:
        final_position = winner.agent.transform.position
        remaining = hypot(goal.x - final_position.x, goal.y - final_position.y)
        winning_result = {
            "individual_id": winner.agent_id,
            "episode_id": winner.episode_id,
            "life_steps": winner.world.tick,
            "score": winner.score_tracker.score,
            "score_audit": _score_audit_report(winner),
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
        "experiment": experiment_id,
        "penalty_regime": args.penalty_regime,
        "individual_map_sensor": args.individual_map_sensor,
        "enriched_chat_decision": args.enriched_chat_decision,
        "contextual_planning": args.contextual_planning,
        "memory_architecture": args.memory_architecture,
        "seed": args.seed,
        "population_size": args.population_size,
        "max_population_steps": args.max_population_steps,
        "life_max_steps": args.life_max_steps,
        "minimum_score": -30,
        "max_generations": args.max_generations,
        "maximum_generation_created": maximum_generation_created,
        "generation_limit_reached": generation_limit_reached,
        "scenario": args.scenario or "legacy_reference_map",
        "world": {"width": phase.world_width, "height": phase.world_height,
                  "start": [next(e for e in phase.entities if e.entity_type == "start").transform.position.x,
                            next(e for e in phase.entities if e.entity_type == "start").transform.position.y],
                  "goal": [goal.x, goal.y]}, 
        "population_steps": population_steps,
        "lives_created": next_serial,
        "lives_ended_before_victory": lives_ended_count,
        "recent_lives": completed_lives,
        "active_score_audits": {
            item.agent_id: _score_audit_report(item)
            for item in active if item.status == "running"
        },
        "winner": winning_result,
        "stop_reason": stop_reason,
        "logs": str(log_path),
        "memory": ({
            "architecture": "2+x",
            "heritage_database": str(population_memory.heritage_path),
            "chat_database": str(population_memory.chat_path),
            "individual_database_count": population_memory.database_count - 2,
            "active_individual_databases": {
                item.agent_id: str(population_memory._active[item.agent_id].database_path)
                for item in active if item.agent_id in population_memory._active
            },
            "behavior_archive": str(behavior_archive.path),
            "behavior_archive_entries": len(behavior_archive),
            "curiosity": curiosity_archive.stats(),
            "communication_active_lives": {
                "messages_sent": sum(item.collective_communication_stats["messages_sent"] for item in active),
                "messages_received": sum(item.collective_communication_stats["messages_received"] for item in active),
                "actions_reused": sum(item.collective_communication_stats["actions_reused"] for item in active),
            },
        } if population_memory is not None else {
            "architecture": "legacy",
            "collective_database": str(collective_memory.database_path),
            "world_knowledge_database": str(world_knowledge.database_path),
            "behavior_archive": str(behavior_archive.path),
            "behavior_archive_entries": len(behavior_archive),
            "curiosity": curiosity_archive.stats(),
            "semantic": semantic_memory.stats(),
            "learned_skills": learning_memory.stats(),
            "interpreted_semantic_knowledge": semantic_knowledge.stats(),
            "communication_active_lives": {
                "messages_sent": sum(item.collective_communication_stats["messages_sent"] for item in active),
                "messages_received": sum(item.collective_communication_stats["messages_received"] for item in active),
                "actions_reused": sum(item.collective_communication_stats["actions_reused"] for item in active),
            },
        }),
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
