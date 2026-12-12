"""Executa o experimento A-B com dez vidas ativas por padrão e renascimento contínuo.

O experimento não ensina direção ou rota. O objetivo é verificado pelo ambiente,
mas a posição de B não gera feedback nem pontuação para os indivíduos.
"""
from __future__ import annotations

import argparse
import json
import os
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
from neural_link_game.persistence.experiment_artifacts import (
    resolve_durable_directory,
)


GOAL = Vector2(300.0, 200.0)
DEFAULT_EXPERIMENT_ID = "a-to-b-2plusx"


def _normalize_experiment_id(value: str) -> str:
    """Return a filesystem-safe, canonical experiment identifier."""
    if (
        not value
        or not value.isascii()
        or any(not (character.isalnum() or character in "_-") for character in value)
    ):
        raise ValueError(
            "--experiment-id deve conter apenas letras ASCII, números, '_' ou '-'."
        )
    return value.lower()
def _memory_dir_has_data(directory: Path) -> bool:
    return directory.exists() and any(
        entry.name != ".run.lock" for entry in directory.iterdir()
    )


def _acquire_memory_dir_lock(directory: Path, experiment_id: str):
    """Lock the experiment memory directory across processes until the run ends."""
    lock_path = directory / ".run.lock"
    handle = lock_path.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, OSError) as exc:
        handle.close()
        raise RuntimeError(
            f"Diretório de memória já está em uso por outra execução: {directory}"
        ) from exc
    except ImportError as exc:
        handle.close()
        raise RuntimeError(
            "Esta plataforma não oferece lock interprocesso para o diretório de memória."
        ) from exc
    handle.seek(0)
    handle.truncate()
    handle.write(f"pid={os.getpid()} experiment_id={experiment_id}\n".encode("utf-8"))
    handle.flush()
    return handle

SEMANTIC_FEATURE_COUNT = SemanticMemory.FEATURE_COUNT


def _expand_brain_inputs(
    brain: NeuralNetwork, target_size: int, *, target_output_size: int | None = None,
    seed: int = 0, source_interface=None, target_interface=None,
    allow_legacy_interface: bool = False, stamp_interface=None,
) -> NeuralNetwork:
    """Amplia entradas/saídas preservando os parâmetros herdados existentes."""
    return expand_brain(
        brain, target_size, target_output_size=target_output_size, seed=seed,
        source_interface=source_interface, target_interface=target_interface,
        allow_legacy_interface=allow_legacy_interface,
        stamp_interface=stamp_interface,
    )


def _archive_collective_chat(
    deposit: CollectiveExperienceDeposit, world_knowledge: WorldKnowledgeMemory, map_id: str
) -> int:
    """Arquiva no depósito durável tudo o que o chat tem e ainda não foi arquivado (idempotente)."""
    after = deposit.last_archived_id(map_id)
    # Módulo 24: o arquivador durável é um dos dois chamadores
    # legítimos da variante interna sem filtro (o outro é
    # _expire_messages) — o arquivo precisa das linhas dirigidas.
    return deposit.archive(
        map_id,
        world_knowledge._read_all_messages_unfiltered(
            map_id=map_id, after_message_id=after
        ),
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


def _aggregate_publication_reports(active: list[EpisodeRunner]) -> dict[str, Any]:
    """Soma as métricas da fila de partilha voluntária das vidas ativas."""
    totals: dict[str, float] = {}
    for item in active:
        for key, value in item.collective_publication_stats.items():
            if key == "max_queue_length":
                totals[key] = max(totals.get(key, 0), value)
            else:
                totals[key] = totals.get(key, 0) + value
    decided = totals.get("published", 0) + totals.get("withheld", 0)
    totals["pending"] = sum(len(item._pending_collective_publications) for item in active)
    totals["publish_rate"] = totals.get("published", 0) / decided if decided else 0.0
    totals["mean_wait_ticks"] = totals.get("wait_ticks_total", 0) / decided if decided else 0.0
    return totals


def _life_configuration_metadata(episode: EpisodeRunner) -> dict[str, Any]:
    """Expõe a configuração efetiva usada por uma vida nos registros individuais."""
    return {
        "penalty_regime": episode.penalty_regime,
        "contextual_planning_enabled": episode.contextual_planning_enabled,
        "collective_publish_decision_enabled": episode.collective_publish_decision_enabled,
    }


def _cell_from_discovery_id(discovery_id: str) -> tuple[int, int] | None:
    """Extrai a célula de um discovery_id "spatial-cell:{x}:{y}".

    Módulo 06 (2026-12-08): o score não guarda mais o "metadata" completo
    da descoberta (módulo 06 projeta só campos de contabilidade), então a
    célula — que é a identidade da descoberta espacial — é lida do próprio
    identificador, não do conteúdo. IDs de outro formato devolvem None.

    Módulo 21: o identificador espacial só existe assim nos REGISTROS de
    memória (lado do operador/avaliador). O bus carrega a identidade como
    referência opaca ("cell-discovery:<digest>"), então esta função NÃO
    pode mais ser usada para extrair células de eventos de score — o
    exemplo lê as células visitadas no mapa individual do episódio.
    """
    kind, sep, rest = str(discovery_id).partition(":")
    if kind != "spatial-cell" or not sep:
        return None
    try:
        x_text, y_text = rest.split(":")
        return int(x_text), int(y_text)
    except ValueError:
        return None


def _apply_pending_discovery_rewards(
    collective_memory: CollectiveMemory,
    active: list[EpisodeRunner],
    completed_lives: list[dict[str, Any]],
    log_path: Path,
) -> tuple[str, ...]:
    """Aplica validações tardias ao autor original, mesmo se sua vida já terminou."""
    active_by_episode = {episode.episode_id: episode for episode in active}
    completed_by_episode = {
        str(item.get("episode_id")): item for item in completed_lives
    }
    applied_records: list[str] = []
    for reward in collective_memory.pending_rewards():
        record_id = str(reward["record_id"])
        episode_id = str(reward["episode_id"])
        tick = int(reward["tick"])
        amount = int(reward["amount"])
        episode = active_by_episode.get(episode_id)
        if episode is not None:
            applied = episode.score_tracker.apply_late_discovery_reward(
                record_id=record_id, tick=tick, delta=amount
            )
        else:
            life = completed_by_episode.get(episode_id)
            if life is not None:
                late_rewards = life.setdefault("late_rewards", [])
                if not any(
                    isinstance(item, dict) and item.get("record_id") == record_id
                    for item in late_rewards
                ):
                    life["score"] = int(life.get("score", 0)) + amount
                    late_rewards.append(
                        {"record_id": record_id, "delta": amount, "tick": tick}
                    )
            # O log append-only preserva o ajuste mesmo se o resumo limitado já descartou a vida.
            applied = True
        if applied:
            # O log append-only registra só a contabilidade da recompensa
            # (record_id/episódio/tick/valor). A célula da descoberta é
            # coordenada privilegiada do avaliador e não pode ser persistida
            # aqui: o log não é entrega ao cérebro, mas é um artefato que
            # sobrevive ao episódio e poderia realimentar gerações futuras.
            # O discovery_id também não viaja (módulo 26, E2): o log não
            # pode preservar a ligação legível entre o +100 e a descoberta
            # de fase que o claim já não carrega.
            with log_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({
                    "event": "late_discovery_reward",
                    "record_id": record_id,
                    "individual_id": reward["individual_id"],
                    "episode_id": episode_id,
                    "tick": tick,
                    "delta": amount,
                }, ensure_ascii=False) + "\n")
            collective_memory.mark_reward_applied(record_id)
            applied_records.append(record_id)
    return tuple(applied_records)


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
    population_memory: PopulationMemoryManager,
    parent_memory_id: str | None = None,
    parent_memory_generation: int = 0,
    experiment_id: str | None = None,
    penalty_regime: str = "contextual",
    parent_memory_episode_id: str = "live-inheritance-snapshot",
    individual_map_sensor: bool = True,
    enriched_chat_decision: bool = True,
    contextual_planning: bool = True,
    experience_deposit: CollectiveExperienceDeposit | None = None,
    lineage_sender_ids: tuple[str, ...] = (),
) -> EpisodeRunner:
    individual_id = f"a-to-b-individual-{serial:06d}"
    brain_id = f"a-to-b-brain-{serial:06d}"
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
    episode.spatial_chat_decision_enabled = True
    # Na arquitetura 2+X, cada indivíduo ganha uma saída neural própria para
    # compartilhar ou reter a experiência pendente.
    episode.collective_publish_enabled = True
    episode.collective_publish_decision_enabled = True
    episode.individual_map_sensor_enabled = individual_map_sensor
    episode.spatial_chat_enriched_enabled = enriched_chat_decision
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
    legacy_expansion = False
    if inherited_brain is not None:
        # A interface de destino é a deste episódio (sensores já sanitizados
        # + blocos extras); a de origem é a do cérebro herdado, quando ele a
        # carrega. Um cérebro sem interface é legado (Grupo C, Opção A1,
        # REGRAS §10.1): NÃO se fabrica uma interface de origem — a expansão
        # legada preserva a forma (os pesos antigos ficam nas primeiras
        # entradas, as novas entram com peso zero) e carimba a interface de
        # destino no cérebro expandido, para o anexo o aceitar como
        # identificado. Semântica declarada como arbitrária: os pesos antigos
        # passam a pesar self_state (4) + 1º raio, seja lá o que pesavam
        # antes; a proveniência regista-se em `legacy_expansion`.
        target_interface = episode.observation_interface()
        inherited_interface = getattr(inherited_brain, "interface", None)
        if inherited_interface is None:
            legacy_expansion = True
            compatible_parent = _expand_brain_inputs(
                inherited_brain, neural_input_size,
                target_output_size=neural_output_size, seed=seed + serial,
                allow_legacy_interface=True,
                stamp_interface=target_interface,
            )
        else:
            compatible_parent = _expand_brain_inputs(
                inherited_brain, neural_input_size,
                target_output_size=neural_output_size, seed=seed + serial,
                source_interface=inherited_interface,
                target_interface=target_interface,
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
            interface=episode.observation_interface(),
        )
    # O cérebro chega aqui com a interface de destino já carimbada:
    # expansão a carimba, mutação de parâmetros e topológica a preservam
    # (clone/_build), e o cérebro novo a recebe na construção.
    episode.attach_brain(brain, brain_id=brain_id, generation=generation)
    episode.recorder.set_metadata("alpha_parent_id", alpha_parent_id)
    episode.recorder.set_metadata("lineage_inheritance", "mutated_brain" if alpha_parent_id else "new_random_lineage")
    episode.recorder.set_metadata("legacy_expansion", legacy_expansion)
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
    episode.life_policy = IndividualLifePolicy(max_steps=400, minimum_score=-30)
    episode.penalty_regime = penalty_regime

    # Todos os indivíduos consultam os mesmos bancos persistentes.
    episode.collective_memory = collective_memory
    episode.discovery_classifier = collective_memory.classify_and_record
    episode.discovery_validation_checker = collective_memory.is_validated
    # Experiências são preservadas, mas não reproduzidas como comandos: cada cérebro decide.
    episode.memory_decision_policy = None
    episode.world_knowledge_memory = world_knowledge
    episode.spatial_map_id = f"{phase.phase_id}:revision:{phase.revision}:grid:10"
    spawn_cell = world_to_cell(episode.spawn_position.x, episode.spawn_position.y)
    # O ponto de nascimento é conhecido pelo próprio indivíduo, mas não concede recompensa de descoberta.
    episode._record_spatial_visit(spawn_cell, spawn_cell)
    birth_map_id = f"{phase.phase_id}:revision:{phase.revision}:grid:10"
    if experience_deposit is not None:
        # Arquivar antes de posicionar o cursor: nada do que já foi dito se perde e o chat
        # em andamento não é relido; a linha de base vem do depósito, sem a própria linhagem.
        _archive_collective_chat(experience_deposit, world_knowledge, birth_map_id)
        episode.collective_baseline = experience_deposit.baseline(
            birth_map_id, exclude_senders=lineage_sender_ids, include_contexts=False
        )
        episode.collective_excluded_senders = lineage_sender_ids
        # Overlay somente leitura: o recém-nascido enxerga o que a população já viveu,
        # consultado por contexto e congelado no cursor do nascimento (sem copiar o catálogo).
        birth_cursor = episode.collective_baseline["as_of"]
        semantic_memory.set_collective_baseline_provider(
            lambda signature: experience_deposit.baseline_context(
                birth_map_id, signature, as_of=birth_cursor,
                exclude_senders=lineage_sender_ids,
            )
        )
    episode._collective_message_cursor = world_knowledge.latest_message_id(map_id=birth_map_id)
    # O indivíduo publica e consulta o chat continuamente; o TTL curto limita a retenção.
    # Evidências coletivas entram como sobreposição somente leitura, nunca como comando.
    episode.collective_receive_mode = "continuous"
    episode.collective_evidence_overlay = True
    # O experimento persiste apenas conhecimento consolidado, nunca trajetórias completas.
    episode.episodic_replay_policy = None
    episode.recorder.set_metadata(
        "experiment",
        experiment_id if experiment_id is not None
        else DEFAULT_EXPERIMENT_ID,
    )
    episode.recorder.set_metadata("life_serial", serial)
    episode.recorder.set_metadata("memory_scope", "consolidated_learning_only")
    return episode




def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Experimento A-B com população evolutiva, vidas de 400 passos e capacidades cognitivas completas sempre ativas."
    )
    parser.add_argument("--seed", type=int, default=None, help="Semente (padrão: 7).")
    parser.add_argument("--population-size", type=int, default=None, help="Indivíduos ativos (padrão: 10).")
    parser.add_argument(
        "--max-population-steps",
        type=int,
        default=None,
        help="Limite de rodadas globais da população (padrão: 5.000).",
    )
    parser.add_argument(
        "--penalty-regime", choices=("legacy", "contextual"), default=None,
        help="contextual (padrão) mantém -30 suspenso e habilita planejamento D9; ambos os regimes aplicam -50/pressão.",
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
    parser.add_argument(
        "--allow-ephemeral-memory-dir",
        action="store_true",
        help="Aceita explicitamente um diretório de memória em tmpfs/ramfs. "
        "Sem este flag, um --memory-dir efémero é recusado (Fase F): foi "
        "assim que o SQLite da memória coletiva e o run.log do experimento "
        "12x12 se perderam.",
    )
    args = parser.parse_args(argv)
    if args.seed is None:
        args.seed = 7
    # O executor A→B usa sempre a arquitetura completa de memória populacional 2+X.
    args.individual_map_sensor = True
    args.enriched_chat_decision = True
    args.contextual_planning = True
    if args.population_size is None:
        args.population_size = 10
    if args.max_population_steps is None:
        args.max_population_steps = 5_000
    if args.penalty_regime is None:
        args.penalty_regime = "contextual"
    if args.experiment_id is None:
        args.experiment_id = DEFAULT_EXPERIMENT_ID
    try:
        experiment_path_id = _normalize_experiment_id(args.experiment_id)
    except ValueError as exc:
        parser.error(str(exc))
    # Preserva o identificador informado nos metadados; somente o componente
    # de caminho é normalizado para evitar colisões por diferença de caixa.
    experiment_id = args.experiment_id
    if args.population_size < 1:
        parser.error("--population-size deve ser positivo.")
    default_root = f"artifacts/{experiment_path_id}"
    if args.output is None:
        args.output = Path(default_root) / "result.json"
    if args.memory_dir is None:
        args.memory_dir = Path(default_root) / "memory"
    if args.max_population_steps is not None and args.max_population_steps < 1:
        parser.error("--max-population-steps deve ser positivo.")
    # Fase F: o diretório de memória tem de ser durável. O default já é
    # (``artifacts/<experimento>/memory``); um --memory-dir em /tmp é
    # recusado, a menos que o operador declare que aceita a perda. Só
    # valida aqui (sem criar): os erros de uso acima continuam a ser
    # reportados primeiro e uma execução recusada não deixa dados — o
    # diretório é criado mais abaixo, depois de todas as recusas.
    try:
        args.memory_dir = resolve_durable_directory(
            args.memory_dir,
            allow_ephemeral=args.allow_ephemeral_memory_dir,
            create=False,
        )
        resolve_durable_directory(
            args.output.parent,
            allow_ephemeral=args.allow_ephemeral_memory_dir,
            create=False,
        )
    except Exception as exc:
        parser.error(str(exc))

    log_path = args.output.parent / "individual-logs.jsonl"
    if args.output.exists():
        parser.error(f"Arquivo de resultado já existe; não será sobrescrito: {args.output}")
    if log_path.exists():
        parser.error(f"Log já existe; não será sobrescrito: {log_path}")
    if _memory_dir_has_data(args.memory_dir):
        parser.error(f"Diretório de memória não está vazio; não será reutilizado: {args.memory_dir}")
    args.memory_dir.mkdir(parents=True, exist_ok=True)
    try:
        memory_lock = _acquire_memory_dir_lock(args.memory_dir, experiment_id)
    except RuntimeError as exc:
        parser.error(str(exc))
    if _memory_dir_has_data(args.memory_dir):
        memory_lock.close()
        parser.error(f"Diretório de memória não está vazio; não será reutilizado: {args.memory_dir}")
    # Só depois de todas as recusas: uma execução recusada não deixa dados de experimento.
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.touch()
    population_memory = PopulationMemoryManager(args.memory_dir, experiment_id=experiment_id)
    # O catálogo de descobertas é local ao experimento: isolá-lo da herança
    # evita contenção entre gravações paralelas do chat/observações e validação.
    collective_memory = CollectiveMemory(
        args.memory_dir / "collective.sqlite3", experiment_id=experiment_id
    )
    world_knowledge = WorldKnowledgeMemory(
        args.memory_dir / "world-knowledge.sqlite3",
        chat_database_path=population_memory.chat_path,
        experiment_id=experiment_id,
    )
    semantic_memory = None
    learning_memory = None
    semantic_knowledge = None
    experience_deposit = CollectiveExperienceDeposit(
        args.memory_dir / "collective.sqlite3", experiment_id=experiment_id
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
    phase = create_single_goal_400_phase()
    config = SimulationConfig(
        seed=args.seed,
        fixed_delta_seconds=1.0 / 60.0,
        max_steps_per_episode=400,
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
        ))
        next_serial += 1

    population_steps = 0
    last_discovery_round = 0
    winner: EpisodeRunner | None = None
    individual_passages: dict[str, set[tuple[int, int]]] = {}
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
    print(
        f"EXPERIMENTO A-B | {args.population_size} INDIVÍDUOS ATIVOS | "
        f"{args.max_population_steps} RODADAS GLOBAIS | MEMÓRIA 2+x"
    )
    print(f"Experimento: {experiment_id}")
    print("Regra única: sair de A e chegar a B.")
    print("Pontuação: +2 por célula descoberta pela primeira vez na população; célula conhecida vale 0.")
    contextual = args.penalty_regime == "contextual"
    print(f"Regime de penalidades: {args.penalty_regime}.")
    if contextual:
        print("Repetição: sem -30 por célula; repetição improdutiva comprovada (D9) = -1 a cada 10 consecutivas.")
    else:
        print("Repetição: sem -30 por célula; repetição improdutiva comprovada (D9) = -1 a cada 10 consecutivas.")
    print("Seleção: morte por -30 pode herdar Alfa ou representante do arquivo; recém-nascidos não entram na seleção.")
    print("A distância até B nunca altera a pontuação.")
    print("Vida: 400 passos ou pontuação -30. Renascimento automático em A.")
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
        while winner is None:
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
                # Módulo 21: as células descobertas são lidas no mapa
                # individual do episódio (lado do operador/avaliador) —
                # não mais extraídas do discovery_id do evento de score:
                # o bus carrega a identidade espacial como referência
                # opaca ("cell-discovery:<digest>"). O conjunto cresce
                # quando o indivíduo entra numa célula nova nesta vida;
                # a rodada da última descoberta é a da última expansão.
                visited = set(episode.individual_map.visited_cell_set())
                previous_discovered = individual_discoveries.get(episode.agent_id, set())
                if visited - previous_discovered:
                    last_discovery_round = population_steps
                individual_discoveries[episode.agent_id] = visited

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
                    )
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

            late_reward_records = _apply_pending_discovery_rewards(
                collective_memory, active, completed_lives, log_path
            )
            if late_reward_records:
                # A promoção pode chegar depois da morte do autor. O registro
                # canônico da recompensa já traz a célula; a aplicação é o
                # marco seguro para não manter a população em estagnação.
                last_discovery_round = population_steps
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
    if winner is not None:
        population_memory.consolidate_and_release(
            individual_id=winner.agent_id,
            generation=winner.generation,
            episode_id=winner.episode_id,
        )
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
        "experiment": experiment_id,
        "penalty_regime": args.penalty_regime,
        "individual_map_sensor": args.individual_map_sensor,
        "enriched_chat_decision": args.enriched_chat_decision,
        "contextual_planning": args.contextual_planning,
        "memory_architecture": "2+x",
        "seed": args.seed,
        "population_size": args.population_size,
        "max_population_steps": args.max_population_steps,
        "life_max_steps": 400,
        "minimum_score": -30,
        "world": {"width": 400, "height": 400, "start": [0, 200], "goal": [300, 200]},
        "population_steps": population_steps,
        "lives_created": next_serial,
        "lives_ended_before_victory": lives_ended_count,
        "recent_lives": completed_lives,
        "winner": winning_result,
        "stop_reason": stop_reason,
        "logs": str(log_path),
        "memory": {
            "architecture": "2+x",
            "heritage_database": str(population_memory.heritage_path),
            "world_knowledge_database": str(world_knowledge.database_path),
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
            "publication_queue_active_lives": _aggregate_publication_reports(active),
            # Fase F: fecho durável da memória coletiva — checkpoint do
            # WAL (sem ele, o .sqlite3 sozinho está incompleto), contagens
            # por tabela e versão incremental do conhecimento, para que o
            # pacote do experimento seja verificável depois da rodada.
            "collective": {
                "path": str(args.memory_dir / "collective.sqlite3"),
                "knowledge_version": collective_memory.knowledge_version,
                "table_counts": collective_memory.table_counts(),
                "database_size_bytes": collective_memory.database_size_bytes(),
                "wal_checkpoint": collective_memory.checkpoint(),
                "stats": collective_memory.stats(),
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
    collective_memory.close()
    memory_lock.close()
    return 0 if winner is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
