"""Orquestra execução, avaliação, seleção, reprodução e checkpoints."""

from dataclasses import dataclass
from typing import Any, Callable

from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.cooperation.team import SharedObjectiveBoard, TeamCommunicationBus
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.evolution.topology import EvolvableTopologyMutator, TopologyMutationConfig
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.decision import EpisodicReplayPolicy, MemoryRetentionPolicy
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.evaluation import (
    PopulationEvaluation,
    PopulationEvaluator,
    PopulationDiversity,
    measure_population_diversity,
)
from neural_link_game.evolution.genealogy import GenealogyGraph
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.diversity import DiversityPolicy, DiversityPreserver
from neural_link_game.evolution.mutation import MutationConfig, ParameterMutation
from neural_link_game.evolution.population import Population
from neural_link_game.evolution.reporting import EvolutionHistory, GenerationReport
from neural_link_game.evolution.selection import SelectionPolicy, SelectionResult, SelectionOperator
from neural_link_game.evolution.stagnation import StagnationState, StagnationTracker
from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)
from neural_link_game.persistence.run_recovery import RunRecoveryJournal
from neural_link_game.lab.repository import ExperimentRepository


@dataclass(frozen=True, slots=True)
class EvolutionCycleResult:
    completed_population_id: str
    evaluation: PopulationEvaluation
    diversity: PopulationDiversity
    selection: SelectionResult
    report: GenerationReport
    stagnation: StagnationState
    next_population: Population
    execution_summary: dict[str, Any]


@dataclass(slots=True)
class _EpisodePersistenceHandler:
    """Callback serializável usado também por snapshots de sessões ao vivo."""

    repository: EpisodeMemoryRepository
    episode: Any
    episode_id: str
    individual_id: str
    generation: int
    phase_id: str
    phase_revision: str | int

    def __call__(self) -> None:
        self.repository.save_episode(
            episode_id=self.episode_id,
            individual_id=self.individual_id,
            generation=self.generation,
            phase_id=self.phase_id,
            phase_revision=self.phase_revision,
            result=self.episode.result(),
        )


class EvolutionCoordinator:
    def __init__(
        self,
        *,
        selection_policy: SelectionPolicy | None = None,
        checkpoint_repository: FileGenerationCheckpointRepository | None = None,
        stagnation_patience: int = 10,
        collective_memory: CollectiveMemory | None = None,
        # Fase 1 (chat dos vivos): memória de conhecimento do mundo
        # (``WorldKnowledgeMemory``) compartilhada pela população — o chat
        # semântico durante a vida. Sem ela, ``world_knowledge_memory``
        # continua ``None`` nos episódios e nenhuma mensagem é publicada
        # nem ingerida durante a vida. É ligada em ``begin_generation``
        # para todos os membros, inclusive os nascidos por reprodução.
        world_knowledge_memory: Any | None = None,
        episode_memory_repository: EpisodeMemoryRepository | None = None,
        diversity_policy: DiversityPolicy | None = None,
        memory_replay_enabled: bool = True,
        memory_replay_maximum_state_distance: float = 0.0,
        memory_context_resolver: Callable[..., str | None] | None = None,
        memory_retention_policy: MemoryRetentionPolicy | None = None,
        experiment_repository: ExperimentRepository | None = None,
        experiment_id: str | None = None,
        recovery_journal: RunRecoveryJournal | None = None,
        execution_budget: ExecutionBudget | None = None,
        cooperative_bus: TeamCommunicationBus | None = None,
        cooperative_message_payload_size: int = 0,
        cooperative_max_messages: int = 4,
        topology_mutation_config: TopologyMutationConfig | None = None,
        shared_objective_board: SharedObjectiveBoard | None = None,
        cooperative_role_vocabulary: tuple[str, ...] = (),
        life_policy: IndividualLifePolicy | None = None,
        # Fase B (2026-12-09): o padrão oficial é o ranking estável
        # missão-primeiro. O modo "score" (legado) continua disponível
        # para auditoria/compatibilidade, explicitamente.
        ranking_mode: str = "stable",
    ) -> None:
        if life_policy is not None and not isinstance(life_policy, IndividualLifePolicy):
            raise TypeError("life_policy deve ser IndividualLifePolicy.")
        # Política de vida do núcleo (piso de pontuação e limite de passos por vida),
        # aplicada a todo indivíduo de cada geração em begin_generation.
        self.life_policy = life_policy
        self.evaluator = PopulationEvaluator(ranking_mode=ranking_mode)
        self.selection = SelectionOperator(selection_policy)
        self.breeder = PopulationBreeder(
            selection_policy=selection_policy,
            diversity_policy=diversity_policy,
            topology_mutation_config=topology_mutation_config,
        )
        self.checkpoints = checkpoint_repository
        if (experiment_repository is None) != (experiment_id is None):
            raise ValueError("experiment_repository e experiment_id devem ser fornecidos juntos.")
        if experiment_id is not None and (
            episode_memory_repository is None
            or episode_memory_repository.experiment_id != experiment_id
        ):
            raise ValueError(
                "Experimento gerenciado exige EpisodeMemoryRepository vinculado ao mesmo experiment_id."
            )
        self.experiment_repository = experiment_repository
        self.experiment_id = experiment_id
        self.recovery_journal = recovery_journal
        self.execution_budget = execution_budget
        if (
            isinstance(cooperative_message_payload_size, bool)
            or not isinstance(cooperative_message_payload_size, int)
            or cooperative_message_payload_size < 0
        ):
            raise ValueError("cooperative_message_payload_size deve ser não negativo.")
        if cooperative_message_payload_size and cooperative_bus is None:
            raise ValueError("Cooperação neural exige cooperative_bus.")
        if isinstance(cooperative_max_messages, bool) or not isinstance(cooperative_max_messages, int) or cooperative_max_messages < 1:
            raise ValueError("cooperative_max_messages deve ser positivo.")
        self.cooperative_bus = cooperative_bus
        self.cooperative_message_payload_size = cooperative_message_payload_size
        self.cooperative_max_messages = cooperative_max_messages
        self.topology_mutation_config = topology_mutation_config
        self.shared_objective_board = shared_objective_board
        if len(cooperative_role_vocabulary) != len(set(cooperative_role_vocabulary)) or any(
            not role.strip() for role in cooperative_role_vocabulary
        ):
            raise ValueError("cooperative_role_vocabulary inválido.")
        self.cooperative_role_vocabulary = tuple(cooperative_role_vocabulary)
        self.collective_memory = collective_memory
        self.world_knowledge_memory = world_knowledge_memory
        if not isinstance(memory_replay_enabled, bool):
            raise TypeError("memory_replay_enabled deve ser booleano.")
        self.memory_replay_enabled = memory_replay_enabled
        self.memory_replay_maximum_state_distance = memory_replay_maximum_state_distance
        # A memória coletiva fornece fatos e evidências, nunca ações para reproduzir.
        # memory_replay_enabled continua controlando somente o replay episódico privado.
        # Fase C: o replay coletivo continua desligado por desenho — ele
        # SUBSTITUI a ação neural por uma ação gravada, e a missão exige
        # que a memória seja CONTEXTO, não substituição. O canal
        # conhecimento→decisão da Fase C é sensorial (mapa individual,
        # habilidade validada, estagnação) e é ligado na criação da
        # população (PopulationFactory, individual_learning=True), não aqui.
        self.memory_decision_policy = None
        self.memory_context_resolver = memory_context_resolver
        if memory_retention_policy is not None and not isinstance(
            memory_retention_policy, MemoryRetentionPolicy
        ):
            raise TypeError("memory_retention_policy deve ser MemoryRetentionPolicy.")
        self.memory_retention_policy = memory_retention_policy
        self.episode_memory = episode_memory_repository
        self.stagnation = StagnationTracker(patience=stagnation_patience)
        self.history = EvolutionHistory()
        self.genealogy = GenealogyGraph()
        self._checkpointed_generation: int | None = None
        # Fase B: record_ids dos claims órfãos baixados sem pagamento na
        # última chamada a ``apply_pending_discovery_rewards`` (diagnóstico;
        # o detalhe auditável vive em
        # ``CollectiveMemory.orphaned_rewards()``).
        self.last_orphaned_rewards: tuple[str, ...] = ()

    def start_experiment(
        self,
        repository: ExperimentRepository,
        experiment_id: str,
        name: str,
        initial_population: Population,
        *,
        notes: str = "",
    ) -> dict[str, Any]:
        from neural_link_game.lab.metadata import ExperimentMetadataBuilder

        if (
            self.episode_memory is None
            or self.episode_memory.experiment_id != experiment_id
        ):
            raise ValueError(
                "Experimento gerenciado exige EpisodeMemoryRepository vinculado ao experiment_id iniciado."
            )
        metadata = ExperimentMetadataBuilder.build(
            initial_population,
            self,
            name=name,
            notes=notes,
        )
        repository.create_experiment(
            experiment_id,
            name=name,
            metadata=metadata,
        )
        self.experiment_repository = repository
        self.experiment_id = experiment_id
        return metadata

    def finish_experiment(self, *, status: str = "completed") -> None:
        if self.experiment_repository is None or self.experiment_id is None:
            raise RuntimeError("Nenhum experimento está conectado ao coordenador.")
        self.experiment_repository.finish_experiment(
            self.experiment_id,
            status=status,
        )

    def apply_pending_discovery_rewards(
        self,
        population: Population,
    ) -> tuple[str, ...]:
        """Aplica recompensas tardias aos autores e aos registros episódicos.

        Fase B — claims órfãos: um claim cujo primeiro observador não
        existe na população atual (validação entre gerações) e que não
        pode ser creditado ao registro episódico (sem
        ``episode_memory`` ou sem linha para o episódio) NÃO fica
        pendente para sempre: é baixado como órfão, com auditoria em
        ``CollectiveMemory.orphaned_rewards()``. O conhecimento validado
        permanece na memória coletiva; só o pagamento individual caduca.
        A recompensa pertence ao primeiro descobridor — pagar o valor a
        outro indivíduo/linhagem seria atribuir-lhe um feito alheio.
        Como o ranking oficial (``stable``) não usa o score, a recompensa
        tardia também não distorce mais o ranking, paga ou não.
        """
        if self.collective_memory is None:
            self.last_orphaned_rewards = ()
            return ()
        members = {member.member_id: member for member in population.members}
        applied_records: list[str] = []
        orphaned_records: list[str] = []
        for reward in self.collective_memory.pending_rewards():
            record_id = reward["record_id"]
            individual_id = reward["individual_id"]
            episode_id = reward["episode_id"]
            tick = int(reward["tick"])
            amount = int(reward["amount"])
            member = members.get(individual_id)
            applied = False
            if member is not None:
                for history_item in member.history:
                    if history_item.get("episode_id") == episode_id:
                        late_rewards = history_item.setdefault("late_rewards", [])
                        if not any(
                            isinstance(item, dict) and item.get("record_id") == record_id
                            for item in late_rewards
                        ):
                            history_item["score"] = int(history_item.get("score", 0)) + amount
                            late_rewards.append(
                                {"record_id": record_id, "delta": amount, "tick": tick}
                            )
                        applied = True
                        break
                if member.episode.episode_id == episode_id:
                    applied = member.episode.score_tracker.apply_late_discovery_reward(
                        record_id=record_id,
                        tick=tick,
                        delta=amount,
                    ) or applied
            if self.episode_memory is not None:
                applied = self.episode_memory.apply_discovery_reward(
                    episode_id=episode_id,
                    record_id=record_id,
                    delta=amount,
                    tick=tick,
                ) or applied
            if applied:
                # Fase F: a marcação é loteada no fim do ciclo (uma só
                # transação para todos os claims aplicados) em vez de uma
                # conexão/commit por claim. O crédito já feito é
                # idempotente (histórico, ScoreTracker e memória episódica
                # deduzem por record_id), por isso um erro a meio do ciclo
                # deixa os claims pendentes para a próxima tentativa sem
                # duplo crédito.
                applied_records.append(record_id)
            else:
                resolved = self.collective_memory.resolve_orphaned_reward(
                    record_id,
                    individual_id=individual_id,
                    episode_id=episode_id,
                    amount=amount,
                    reason="author-not-in-population",
                )
                if resolved:
                    orphaned_records.append(record_id)
        if applied_records:
            self.collective_memory.mark_rewards_applied(applied_records)
        self.last_orphaned_rewards = tuple(orphaned_records)
        return tuple(applied_records)

    def run_generation(
        self,
        population: Population,
        *,
        seed: int,
        parallel: bool = False,
        checkpoint_id: str | None = None,
    ) -> EvolutionCycleResult:
        """Executa a geração inteira de uma vez (preparar → rodar em lote → finalizar)."""
        self.begin_generation(population, seed=seed, checkpoint_id=checkpoint_id)
        try:
            runner = self.create_runner(population)
            execution_summary = runner.run_batch(
                parallel=parallel,
                budget=self.execution_budget,
            )
            if not execution_summary["all_finished"] or execution_summary.get("budget_exceeded", False):
                raise TimeoutError(
                    "Limite de execução atingido antes do fim da geração; "
                    "a geração parcial não será avaliada nem reproduzida."
                )
        except Exception as exc:
            self.fail_generation(population, exc)
            raise
        return self.complete_generation(
            population, execution_summary, seed=seed, checkpoint_id=checkpoint_id
        )

    def begin_generation(
        self,
        population: Population,
        *,
        seed: int,
        checkpoint_id: str | None = None,
    ) -> None:
        """Prepara a geração: valida limites, grava checkpoint de entrada, abre o diário e liga a memória.

        Pode ser seguida de ``run_generation``-like manual: ``create_runner``, passos
        (``PopulationRunner.step_all``) e ``complete_generation``.
        """
        if self.execution_budget is not None:
            if (
                self.execution_budget.max_population_size is not None
                and population.size > self.execution_budget.max_population_size
            ):
                raise ValueError("População excede max_population_size do orçamento.")
            if self.execution_budget.max_entities_per_world is not None:
                limit = self.execution_budget.max_entities_per_world
                oversized = [
                    member.member_id for member in population.members
                    if len(member.episode.world.entities) > limit
                ]
                if oversized:
                    raise ValueError(
                        "Episódios excedem max_entities_per_world: " + ", ".join(oversized)
                    )
        if self.cooperative_bus is not None:
            self.cooperative_bus.clear()
        if self.shared_objective_board is not None:
            for member in population.members:
                member.episode.objectives.attach_shared_board(
                    self.shared_objective_board, member_id=member.member_id
                )
                member.episode.shared_objective_board = self.shared_objective_board
            self.shared_objective_board.reset()
            population.metadata["shared_objectives"] = list(
                self.shared_objective_board.objectives
            )
        else:
            attached_boards = {
                id(member.episode.shared_objective_board)
                for member in population.members
                if member.episode.shared_objective_board is not None
            }
            if len(attached_boards) > 1:
                raise ValueError("População contém quadros compartilhados diferentes.")
            if attached_boards:
                board = next(
                    member.episode.shared_objective_board
                    for member in population.members
                    if member.episode.shared_objective_board is not None
                )
                self.shared_objective_board = board
                self.shared_objective_board.reset()
                population.metadata["shared_objectives"] = list(board.objectives)
        if self.checkpoints is not None:
            population.metadata["evolution_settings"] = {
                "selection_policy": {
                    "survival_ratio": self.selection.policy.survival_ratio,
                    "minimum_survivors": self.selection.policy.minimum_survivors,
                    "elite_count": self.selection.policy.elite_count,
                },
                "mutation_config": {
                    "parameter_probability": self.breeder.mutation.config.parameter_probability,
                    "gaussian_sigma": self.breeder.mutation.config.gaussian_sigma,
                    "ensure_at_least_one": self.breeder.mutation.config.ensure_at_least_one,
                },
                "diversity_policy": {
                    "parent_pool_size": self.breeder.diversity.policy.parent_pool_size,
                },
                "ranking_mode": self.evaluator.ranking_mode,
                "stagnation_patience": self.stagnation.patience,
                "stagnation_minimum_improvement": self.stagnation.minimum_improvement,
                "memory_replay_enabled": self.memory_replay_enabled,
                "memory_replay_maximum_state_distance": self.memory_replay_maximum_state_distance,
                "topology_mutation": (
                    {
                        "add_neuron_probability": self.topology_mutation_config.add_neuron_probability,
                        "remove_neuron_probability": self.topology_mutation_config.remove_neuron_probability,
                        "prune_connection_probability": self.topology_mutation_config.prune_connection_probability,
                        "regrow_connection_probability": self.topology_mutation_config.regrow_connection_probability,
                        "maximum_neurons_per_layer": self.topology_mutation_config.maximum_neurons_per_layer,
                    }
                    if self.topology_mutation_config is not None else None
                ),
            }
            self.genealogy.add_population(population)
            if self._checkpointed_generation != population.generation:
                previous_stagnation = (
                    self.history.stagnation_states[-1]
                    if self.history.stagnation_states
                    else None
                )
                self.checkpoints.save(
                    f"generation-{population.generation:04d}",
                    population,
                    genealogy=self.genealogy,
                    stagnation=previous_stagnation,
                    history=self.history,
                )
                self._checkpointed_generation = population.generation
        if self.recovery_journal is not None and self.checkpoints is not None:
            active_checkpoint = f"generation-{population.generation:04d}"
            next_checkpoint = checkpoint_id or f"generation-{population.generation + 1:04d}"
            self.recovery_journal.begin_generation(
                population.generation, active_checkpoint, next_checkpoint
            )
        knowledge_version = (
            self.collective_memory.knowledge_version
            if self.collective_memory is not None else "no-collective-memory"
        )
        for member in population.members:
            member.episode.recorder.set_metadata("knowledge_version", knowledge_version)
            member.episode.recorder.set_metadata("experiment_seed", seed)
            if self.life_policy is not None:
                member.episode.life_policy = self.life_policy
                member.episode.recorder.set_metadata("life_policy", {
                    "max_steps": self.life_policy.max_steps,
                    "minimum_score": self.life_policy.minimum_score,
                })
            member.episode.recorder.set_metadata("population_id", population.population_id)
            if self.collective_memory is not None:
                member.episode.discovery_classifier = self.collective_memory.classify_and_record
                member.episode.discovery_validation_checker = self.collective_memory.is_validated
                member.episode.collective_memory = self.collective_memory
            if self.world_knowledge_memory is not None:
                # Fase 1 (chat dos vivos): liga o chat semântico durante a
                # vida em todos os membros — sem isto, _ingest_collective_messages
                # retorna de imediato e os vivos nunca aprendem uns com os outros.
                member.episode.world_knowledge_memory = self.world_knowledge_memory
                member.episode.collective_communication_enabled = True
            member.episode.memory_decision_policy = None
            member.episode.memory_context_resolver = self.memory_context_resolver
            member.episode.memory_retention_policy = self.memory_retention_policy
            if self.episode_memory is not None:
                member.episode.episode_memory_repository = self.episode_memory
                member.episode.episodic_replay_policy = (
                    EpisodicReplayPolicy(self.memory_replay_maximum_state_distance)
                    if self.memory_replay_enabled
                    else None
                )
                member.episode.completion_handler = _EpisodePersistenceHandler(
                    repository=self.episode_memory,
                    episode=member.episode,
                    episode_id=member.episode.episode_id,
                    individual_id=member.member_id,
                    generation=member.generation,
                    phase_id=member.episode.phase.phase_id,
                    phase_revision=member.episode.phase.revision,
                )

    def create_runner(self, population: Population) -> PopulationRunner:
        return PopulationRunner(
            population,
            max_workers=(
                self.execution_budget.max_workers
                if self.execution_budget is not None else None
            ),
            cooperative_codecs=self._build_cooperative_codecs(population),
        )

    def fail_generation(self, population: Population, exc: BaseException) -> None:
        if self.recovery_journal is not None:
            self.recovery_journal.record_failure(population.generation, exc)

    def complete_generation(
        self,
        population: Population,
        execution_summary: dict[str, Any],
        *,
        seed: int,
        checkpoint_id: str | None = None,
    ) -> EvolutionCycleResult:
        """Avalia, seleciona, reproduz e persiste uma geração cujos episódios já terminaram."""
        self.apply_pending_discovery_rewards(population)
        evaluation = self.evaluator.evaluate(population)
        diversity = measure_population_diversity(population)
        stagnation_state = self.stagnation.observe(evaluation)
        selection_result = self.selection.select(population, evaluation)
        report = GenerationReport.create(
            population,
            evaluation,
            diversity,
            selection_result,
        )

        self.genealogy.add_population(population)
        self.history.add(report, stagnation_state)
        next_population = self.breeder.breed(
            population,
            evaluation,
            seed=seed,
        )
        self.genealogy.add_population(next_population)
        next_population.metadata["evolution_settings"] = {
            "selection_policy": {
                "survival_ratio": self.selection.policy.survival_ratio,
                "minimum_survivors": self.selection.policy.minimum_survivors,
                "elite_count": self.selection.policy.elite_count,
            },
            "mutation_config": {
                "parameter_probability": self.breeder.mutation.config.parameter_probability,
                "gaussian_sigma": self.breeder.mutation.config.gaussian_sigma,
                "ensure_at_least_one": self.breeder.mutation.config.ensure_at_least_one,
            },
            "diversity_policy": {
                "parent_pool_size": self.breeder.diversity.policy.parent_pool_size,
            },
            "stagnation_patience": self.stagnation.patience,
            "stagnation_minimum_improvement": self.stagnation.minimum_improvement,
            "memory_replay_enabled": self.memory_replay_enabled,
            "memory_replay_maximum_state_distance": self.memory_replay_maximum_state_distance,
            "memory_retention_policy": (
                {
                    "max_age_generations": self.memory_retention_policy.max_age_generations,
                    "max_records_per_context": self.memory_retention_policy.max_records_per_context,
                    "minimum_confidence": self.memory_retention_policy.minimum_confidence,
                    "validated_only": self.memory_retention_policy.validated_only,
                    "successful_episodes_only": self.memory_retention_policy.successful_episodes_only,
                    "consolidate_exact_duplicates": self.memory_retention_policy.consolidate_exact_duplicates,
                }
                if self.memory_retention_policy is not None else None
            ),
            "execution_budget": (
                {
                    "max_population_steps": self.execution_budget.max_population_steps,
                    "max_wall_seconds": self.execution_budget.max_wall_seconds,
                    "max_workers": self.execution_budget.max_workers,
                    "max_population_size": self.execution_budget.max_population_size,
                    "max_entities_per_world": self.execution_budget.max_entities_per_world,
                    "max_memory_bytes": self.execution_budget.max_memory_bytes,
                    "hard_memory_limit_bytes": self.execution_budget.hard_memory_limit_bytes,
                }
                if self.execution_budget is not None else None
            ),
        }

        if self.experiment_repository is not None and self.experiment_id is not None:
            self.experiment_repository.record_generation(
                self.experiment_id,
                population=population,
                evaluation=evaluation,
                report=report,
                selection=selection_result,
                diversity=diversity,
                next_population=next_population,
                collective_memory=self.collective_memory,
            )

        if self.checkpoints is not None:
            identifier = checkpoint_id or f"generation-{next_population.generation:04d}"
            self.checkpoints.save(
                identifier,
                next_population,
                evaluation=evaluation,
                selection=selection_result,
                diversity=diversity,
                genealogy=self.genealogy,
                stagnation=stagnation_state,
                history=self.history,
            )
            self._checkpointed_generation = next_population.generation
        if self.recovery_journal is not None and self.checkpoints is not None:
            next_checkpoint = checkpoint_id or f"generation-{next_population.generation:04d}"
            self.recovery_journal.complete_generation(population.generation, next_checkpoint)

        return EvolutionCycleResult(
            completed_population_id=population.population_id,
            evaluation=evaluation,
            diversity=diversity,
            selection=selection_result,
            report=report,
            stagnation=stagnation_state,
            next_population=next_population,
            execution_summary=execution_summary,
        )

    def restore_interrupted_run(self, phase: PhaseDocument) -> Population:
        """Retoma a última fronteira íntegra após encerramento inesperado."""
        if self.recovery_journal is None:
            raise RuntimeError("Nenhum diário de recuperação foi configurado.")
        state = self.recovery_journal.read()
        checkpoint_id = self.recovery_journal.interrupted_checkpoint()
        if checkpoint_id is None:
            raise RuntimeError("O diário não contém uma geração interrompida.")
        active_generation = state.get("active_generation")
        pending_next = state.get("pending_next_checkpoint_id")
        if (
            isinstance(active_generation, int)
            and isinstance(pending_next, str)
            and self.checkpoints is not None
        ):
            candidates = {
                item["checkpoint_id"]: item
                for item in self.checkpoints.list_checkpoints(
                    phase_id=phase.phase_id, phase_revision=phase.revision
                )
            }
            saved_next = candidates.get(pending_next)
            if (
                saved_next is not None
                and saved_next.get("valid")
                and saved_next.get("generation") == active_generation + 1
            ):
                checkpoint_id = pending_next
                self.recovery_journal.reconcile_completed_checkpoint(
                    active_generation + 1, checkpoint_id
                )
        population = self.restore_checkpoint(checkpoint_id, phase)
        return population

    def _build_cooperative_codecs(
        self, population: Population
    ) -> dict[str, CooperativeDecisionCodec]:
        if self.cooperative_message_payload_size == 0 and not self.cooperative_role_vocabulary:
            return {}
        if self.cooperative_message_payload_size and self.cooperative_bus is None:
            raise ValueError("Comunicação cooperativa exige cooperative_bus.")
        member_ids = tuple(member.member_id for member in population.members)
        interface = population.metadata.get("cooperative_interface")
        if not isinstance(interface, dict):
            raise ValueError("População não foi criada com interface neural cooperativa.")
        if (
            int(interface.get("message_payload_size", -1)) != self.cooperative_message_payload_size
            or int(interface.get("max_messages", -1)) != (
                self.cooperative_max_messages if self.cooperative_message_payload_size else 0
            )
            or tuple(interface.get("role_vocabulary", ())) != self.cooperative_role_vocabulary
        ):
            raise ValueError("Dimensões cooperativas da população não correspondem ao coordenador.")
        codecs = {}
        for member in population.members:
            codecs[member.member_id] = CooperativeDecisionCodec(
                self.cooperative_bus,
                member_ids,
                member.member_id,
                member.episode.agent.get_component(SensorSuite).input_size,
                member.episode.agent.action_size,
                self.cooperative_message_payload_size,
                (
                    self.cooperative_max_messages
                    if self.cooperative_message_payload_size else 0
                ),
                role_id=member.role_id,
                role_vocabulary=self.cooperative_role_vocabulary,
            )
        return codecs

    def restore_checkpoint(self, checkpoint_id: str, phase: PhaseDocument) -> Population:
        if self.checkpoints is None:
            raise RuntimeError("Nenhum repositório de checkpoints foi configurado.")
        population, document = self.checkpoints.load(checkpoint_id, phase)
        self._checkpointed_generation = population.generation
        shared_objectives = population.metadata.get("shared_objectives")
        if shared_objectives is not None:
            if self.shared_objective_board is None:
                raise RuntimeError("Checkpoint com objetivos compartilhados exige SharedObjectiveBoard.")
            if tuple(shared_objectives) != self.shared_objective_board.objectives:
                raise ValueError("Quadro compartilhado difere do checkpoint.")
            for member in population.members:
                member.episode.objectives.attach_shared_board(
                    self.shared_objective_board, member_id=member.member_id
                )
                member.episode.shared_objective_board = self.shared_objective_board
        elif self.shared_objective_board is not None:
            raise ValueError("Checkpoint não contém configuração de objetivos compartilhados.")
        cooperative = population.metadata.get("cooperative_interface")
        if cooperative:
            if self.cooperative_message_payload_size and self.cooperative_bus is None:
                raise RuntimeError("Checkpoint cooperativo exige cooperative_bus para retomar.")
            if (
                int(cooperative.get("message_payload_size", -1)) != self.cooperative_message_payload_size
                or int(cooperative.get("max_messages", -1)) != (
                    self.cooperative_max_messages if self.cooperative_message_payload_size else 0
                )
                or tuple(cooperative.get("role_vocabulary", ())) != self.cooperative_role_vocabulary
            ):
                raise ValueError("Configuração cooperativa difere do checkpoint.")
        elif self.cooperative_message_payload_size or self.cooperative_role_vocabulary:
            raise ValueError("Checkpoint não possui interface cooperativa configurada.")
        settings = population.metadata.get("evolution_settings", {})
        selection_data = settings.get("selection_policy")
        if selection_data is not None:
            policy = SelectionPolicy(**selection_data)
            self.selection = SelectionOperator(policy)
            self.breeder.selection = SelectionOperator(policy)
        mutation_data = settings.get("mutation_config")
        if mutation_data is not None:
            self.breeder.mutation = ParameterMutation(MutationConfig(**mutation_data))
        diversity_data = settings.get("diversity_policy")
        if diversity_data is not None:
            self.breeder.diversity = DiversityPreserver(DiversityPolicy(**diversity_data))
        if "ranking_mode" in settings:
            self.evaluator = PopulationEvaluator(ranking_mode=str(settings["ranking_mode"]))
        if "stagnation_patience" in settings:
            self.stagnation.patience = int(settings["stagnation_patience"])
        if "stagnation_minimum_improvement" in settings:
            self.stagnation.minimum_improvement = float(
                settings["stagnation_minimum_improvement"]
            )
        if "memory_replay_enabled" in settings:
            self.memory_replay_enabled = bool(settings["memory_replay_enabled"])
        if "memory_replay_maximum_state_distance" in settings:
            self.memory_replay_maximum_state_distance = float(
                settings["memory_replay_maximum_state_distance"]
            )
        if "memory_retention_policy" in settings and self.memory_retention_policy is None:
            retention_data = settings["memory_retention_policy"]
            self.memory_retention_policy = (
                MemoryRetentionPolicy(**retention_data)
                if isinstance(retention_data, dict) else None
            )
        if "execution_budget" in settings and self.execution_budget is None:
            budget_data = settings["execution_budget"]
            self.execution_budget = (
                ExecutionBudget(**budget_data)
                if isinstance(budget_data, dict) else None
            )
        if "topology_mutation" in settings:
            topology_settings = settings["topology_mutation"]
            if topology_settings is None:
                self.topology_mutation_config = None
                self.breeder.topology_mutation_config = None
                self.breeder.topology_mutator = None
            else:
                self.topology_mutation_config = TopologyMutationConfig(**topology_settings)
                self.breeder.topology_mutation_config = self.topology_mutation_config
                self.breeder.topology_mutator = EvolvableTopologyMutator(
                    self.topology_mutation_config
                )
        # A memória coletiva fornece fatos e evidências, nunca ações para reproduzir.
        # memory_replay_enabled continua controlando somente o replay episódico privado.
        # (Fase C: o replay coletivo continua desligado por desenho; o canal
        # conhecimento→decisão é sensorial e vive na população, não aqui.)
        self.memory_decision_policy = None
        genealogy_data = document.get("genealogy")
        if genealogy_data is not None:
            self.genealogy = GenealogyGraph.from_dict(genealogy_data)
        history_data = document.get("history")
        if history_data is not None:
            self.history = EvolutionHistory.from_dict(history_data)
        stagnation_data = document.get("stagnation")
        if stagnation_data is not None:
            self.stagnation.restore(StagnationState.from_dict(stagnation_data))
        return population

    def run_generations(
        self,
        initial_population: Population,
        *,
        generation_count: int,
        seed: int,
        parallel: bool = False,
        stop_on_stagnation: bool = False,
    ) -> tuple[Population, tuple[EvolutionCycleResult, ...]]:
        if isinstance(generation_count, bool) or not isinstance(generation_count, int) or generation_count < 1:
            raise ValueError("generation_count deve ser inteiro positivo.")
        population = initial_population
        results: list[EvolutionCycleResult] = []
        for index in range(generation_count):
            cycle = self.run_generation(
                population,
                seed=seed + index,
                parallel=parallel,
            )
            results.append(cycle)
            population = cycle.next_population
            if stop_on_stagnation and cycle.stagnation.is_stagnant:
                break
        return population, tuple(results)
