"""Matriz de experimentos controlados para comparar variantes evolutivas."""
from dataclasses import dataclass, fields, field
from math import isfinite
import json
import random
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Callable

from neural_link_game.core.config import SimulationConfig
from neural_link_game.cooperation.team import TeamCommunicationBus
from neural_link_game.cooperation.roles import RoleSpecializationEvaluator
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.observation import ObservationMask
from neural_link_game.domain.sensors import SensorSuite
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.evolution.topology import TopologyMutationConfig
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.decision import MemoryReplayPolicy, MemoryRetentionPolicy
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository


@dataclass(frozen=True, slots=True)
class ResearchVariant:
    variant_id: str
    label: str
    topology_mutation: TopologyMutationConfig | None = None
    cooperative_message_payload_size: int = 0
    cooperative_max_messages: int = 4
    limitations: tuple[str, ...] = ()
    role_vocabulary: tuple[str, ...] = ()
    role_assignments: tuple[str, ...] = ()
    observation_mask: ObservationMask | None = None
    memory_replay_enabled: bool = False
    memory_replay_maximum_state_distance: float = 0.0
    memory_max_age_generations: int | None = None
    memory_max_records_per_context: int = 100
    memory_minimum_confidence: float = 0.0
    memory_consolidate_exact_duplicates: bool = False
    role_assignment_randomized: bool = False

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", self.variant_id):
            raise ValueError("variant_id inválido.")
        if not self.label.strip():
            raise ValueError("label obrigatório.")
        if (
            isinstance(self.cooperative_message_payload_size, bool)
            or not isinstance(self.cooperative_message_payload_size, int)
            or self.cooperative_message_payload_size < 0
        ):
            raise ValueError("cooperative_message_payload_size inválido.")
        if (
            isinstance(self.cooperative_max_messages, bool)
            or not isinstance(self.cooperative_max_messages, int)
            or self.cooperative_max_messages < 1
        ):
            raise ValueError("cooperative_max_messages inválido.")
        if not isinstance(self.role_assignment_randomized, bool):
            raise TypeError("role_assignment_randomized deve ser booleano.")
        if self.role_assignment_randomized and not self.role_vocabulary:
            raise ValueError("Randomização de papéis exige role_vocabulary.")
        if len(self.role_vocabulary) != len(set(self.role_vocabulary)):
            raise ValueError("role_vocabulary contém duplicatas.")
        if any(not role.strip() for role in self.role_vocabulary):
            raise ValueError("role_vocabulary contém papel vazio.")
        if self.role_vocabulary:
            if not self.role_assignments or any(
                role not in self.role_vocabulary for role in self.role_assignments
            ):
                raise ValueError("role_assignments incompatível com role_vocabulary.")
        elif self.role_assignments:
            raise ValueError("role_assignments exige role_vocabulary.")
        MemoryReplayPolicy(self.memory_replay_maximum_state_distance)
        MemoryRetentionPolicy(
            max_age_generations=self.memory_max_age_generations,
            max_records_per_context=self.memory_max_records_per_context,
            minimum_confidence=self.memory_minimum_confidence,
            consolidate_exact_duplicates=self.memory_consolidate_exact_duplicates,
        )


@dataclass(frozen=True, slots=True)
class ResearchProtocol:
    protocol_id: str
    seeds: tuple[int, ...]
    population_size: int
    generation_count: int
    variants: tuple[ResearchVariant, ...]
    baseline_variant_id: str
    hidden_layers: tuple[int, ...] = (16, 12)

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", self.protocol_id):
            raise ValueError("protocol_id inválido.")
        if not self.seeds or any(isinstance(seed, bool) or not isinstance(seed, int) for seed in self.seeds):
            raise ValueError("O protocolo exige seeds inteiros.")
        if len(self.seeds) != len(set(self.seeds)):
            raise ValueError("Seeds duplicados.")
        if self.population_size < 2 or self.generation_count < 1:
            raise ValueError("População deve ter ao menos 2 membros e uma geração.")
        identifiers = [variant.variant_id for variant in self.variants]
        if not identifiers or len(identifiers) != len(set(identifiers)):
            raise ValueError("Variantes devem ser não vazias e únicas.")
        if self.baseline_variant_id not in identifiers:
            raise ValueError("baseline_variant_id não existe no protocolo.")
        for variant in self.variants:
            if variant.role_vocabulary and len(variant.role_assignments) != self.population_size:
                raise ValueError(
                    f"A variante {variant.variant_id} precisa atribuir um papel a cada membro."
                )
        if not self.hidden_layers or any(size < 1 for size in self.hidden_layers):
            raise ValueError("hidden_layers deve conter tamanhos positivos.")


    def validate_role_intervention(
        self, control_variant_id: str, treatment_variant_id: str
    ) -> dict[str, Any]:
        variants = {item.variant_id: item for item in self.variants}
        if control_variant_id not in variants or treatment_variant_id not in variants:
            raise ValueError("Contraste causal referencia variante inexistente.")
        control = variants[control_variant_id]
        treatment = variants[treatment_variant_id]
        if control.variant_id == treatment.variant_id:
            raise ValueError("Controle e tratamento precisam ser variantes distintas.")
        if control.role_vocabulary or control.role_assignments:
            raise ValueError("A variante de controle não pode receber papéis.")
        if not treatment.role_assignment_randomized or not treatment.role_vocabulary:
            raise ValueError("Tratamento exige atribuição de papéis randomizada por seed.")
        if len(treatment.role_assignments) != self.population_size:
            raise ValueError("Tratamento deve atribuir um papel a cada indivíduo.")
        counts = [treatment.role_assignments.count(role) for role in treatment.role_vocabulary]
        if counts and max(counts) - min(counts) > 1:
            raise ValueError("A atribuição de papéis deve ser balanceada entre os indivíduos.")

        ignored = {
            "variant_id", "label", "role_vocabulary", "role_assignments",
            "role_assignment_randomized",
        }
        differences = [
            field.name for field in fields(ResearchVariant)
            if field.name not in ignored
            and getattr(control, field.name) != getattr(treatment, field.name)
        ]
        if differences:
            raise ValueError(
                "Contraste de papéis altera outras variáveis além da intervenção: "
                + ", ".join(differences)
            )
        return {
            "control_variant_id": control_variant_id,
            "treatment_variant_id": treatment_variant_id,
            "paired_seeds": list(self.seeds),
            "population_size": self.population_size,
            "generation_count": self.generation_count,
            "role_vocabulary": list(treatment.role_vocabulary),
            "assignment": "balanced deterministic shuffle per seed",
            "other_variant_settings_equal": True,
            "causal_result_available": False,
        }


@dataclass(frozen=True, slots=True)
class ResearchRunRecord:
    variant_id: str
    seed: int
    generation_records: tuple[dict[str, Any], ...]
    final_success_rate: float
    final_mean_score: float
    final_best_score: int
    topology_signatures: tuple[tuple[int, ...], ...]
    negative_result: bool
    limitations: tuple[str, ...]
    role_assignment: tuple[str, ...] | None = None
    role_assignment_randomized: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant_id": self.variant_id, "seed": self.seed,
            "generation_records": list(self.generation_records),
            "final_success_rate": self.final_success_rate,
            "final_mean_score": self.final_mean_score,
            "final_best_score": self.final_best_score,
            "topology_signatures": [list(item) for item in self.topology_signatures],
            "negative_result": self.negative_result,
            "limitations": list(self.limitations),
            "role_assignment": list(self.role_assignment) if self.role_assignment is not None else None,
            "role_assignment_randomized": self.role_assignment_randomized,
        }


@dataclass(frozen=True, slots=True)
class ResearchMatrixResult:
    protocol_id: str
    phase_id: str
    phase_revision: int
    baseline_variant_id: str
    runs: tuple[ResearchRunRecord, ...]
    comparisons: dict[str, dict[str, Any]]
    causal_role_contrasts: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "neural_link_game_research_matrix",
            "schema_version": 1,
            "protocol_id": self.protocol_id,
            "phase_id": self.phase_id,
            "phase_revision": self.phase_revision,
            "baseline_variant_id": self.baseline_variant_id,
            "runs": [item.to_dict() for item in self.runs],
            "comparisons": self.comparisons,
            "causal_role_contrasts": list(self.causal_role_contrasts),
            "statistical_analysis": {
                "method": "paired sign-flip permutation with percentile bootstrap confidence interval",
                "confidence_level": 0.95,
                "alpha": 0.05,
                "multiple_comparison_correction": "none",
                "interpretation": "exploratory; statistical significance does not establish causality",
            },
            "execution_policy": "same seeds, phase, population size and generation count; sequential deterministic runner",
            "validation_status": "not_validated",
        }

    def write_json(self, destination: str | Path) -> Path:
        target = Path(destination).expanduser().resolve()
        if target.exists():
            raise FileExistsError(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True,
                             indent=2, allow_nan=False) + "\n"
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n", dir=target.parent,
                prefix=f".{target.name}.", suffix=".tmp", delete=False,
            ) as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
                temporary = Path(handle.name)
            if target.exists():
                raise FileExistsError(target)
            os.replace(temporary, target)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return target


class ResearchMatrixRunner:
    """Executa variantes com condições equivalentes; nunca roda automaticamente."""

    def run(
        self,
        phase: PhaseDocument,
        protocol: ResearchProtocol,
        *,
        parallel: bool = False,
        episode_memory_factory: Callable[[str, int], EpisodeMemoryRepository] | None = None,
        collective_memory_factory: Callable[[str, int], CollectiveMemory] | None = None,
    ) -> ResearchMatrixResult:
        if parallel:
            raise ValueError(
                "A matriz controlada exige execução sequencial para manter equivalência e reprodutibilidade."
            )
        causal_role_contrasts = tuple(
            protocol.validate_role_intervention(
                protocol.baseline_variant_id, variant.variant_id
            )
            for variant in protocol.variants
            if variant.role_assignment_randomized
        )
        records: list[ResearchRunRecord] = []
        for variant in protocol.variants:
            for seed in protocol.seeds:
                bus = (
                    TeamCommunicationBus(
                        capacity=max(256, protocol.population_size * 64),
                        default_ttl_ticks=1,
                    )
                    if variant.cooperative_message_payload_size else None
                )
                role_assignments = variant.role_assignments
                if variant.role_assignment_randomized:
                    role_assignments = self._randomize_role_assignments(role_assignments, seed)
                population = PopulationFactory().create(
                    phase,
                    population_size=protocol.population_size,
                    seed=seed,
                    simulation_config=SimulationConfig(seed=seed),
                    cooperative_message_payload_size=variant.cooperative_message_payload_size,
                    cooperative_max_messages=variant.cooperative_max_messages,
                    cooperative_role_vocabulary=variant.role_vocabulary,
                    cooperative_role_ids=role_assignments,
                )
                self._apply_observation_mask(population, variant.observation_mask)
                if protocol.hidden_layers != (16, 12):
                    for index, member in enumerate(population.members):
                        previous = member.brain.config
                        brain = NeuralNetwork(
                            NeuralNetworkConfig(
                                input_size=previous.input_size,
                                hidden_layers=protocol.hidden_layers,
                                output_size=previous.output_size,
                                hidden_activation=previous.hidden_activation,
                                output_activation=previous.output_activation,
                            ),
                            seed=seed + index,
                            # Mesmas entradas/saídas do cérebro anterior: a
                            # interface é herdada, só a topologia oculta muda.
                            interface=getattr(member.brain, "interface", None),
                        )
                        member.episode.attach_brain(
                            brain, brain_id=member.brain_id, generation=member.generation
                        )
                if variant.memory_replay_enabled and (
                    episode_memory_factory is None and collective_memory_factory is None
                ):
                    raise ValueError(
                        "Variante com memória exige episode_memory_factory ou collective_memory_factory."
                    )
                episode_memory = (
                    episode_memory_factory(variant.variant_id, seed)
                    if variant.memory_replay_enabled and episode_memory_factory is not None
                    else None
                )
                collective_memory = (
                    collective_memory_factory(variant.variant_id, seed)
                    if variant.memory_replay_enabled and collective_memory_factory is not None
                    else None
                )
                coordinator = EvolutionCoordinator(
                    topology_mutation_config=variant.topology_mutation,
                    cooperative_bus=bus,
                    cooperative_message_payload_size=variant.cooperative_message_payload_size,
                    cooperative_max_messages=variant.cooperative_max_messages,
                    cooperative_role_vocabulary=variant.role_vocabulary,
                    collective_memory=collective_memory,
                    episode_memory_repository=episode_memory,
                    memory_replay_enabled=variant.memory_replay_enabled,
                    memory_replay_maximum_state_distance=variant.memory_replay_maximum_state_distance,
                    memory_retention_policy=(
                        MemoryRetentionPolicy(
                            max_age_generations=variant.memory_max_age_generations,
                            max_records_per_context=variant.memory_max_records_per_context,
                            minimum_confidence=variant.memory_minimum_confidence,
                            consolidate_exact_duplicates=variant.memory_consolidate_exact_duplicates,
                        ) if variant.memory_replay_enabled else None
                    ),
                )
                generation_records = []
                evaluated_population = population
                for generation_index in range(protocol.generation_count):
                    cycle = coordinator.run_generation(
                        population,
                        seed=seed + generation_index,
                        parallel=False,
                    )
                    evaluated_population = population
                    generation_records.append({
                        "generation": population.generation,
                        "mean_score": cycle.evaluation.mean_score,
                        "best_score": cycle.evaluation.best.score,
                        "success_count": sum(item.completed for item in cycle.evaluation.ranked),
                        "population_size": len(cycle.evaluation.ranked),
                        "diversity": cycle.diversity.to_dict(),
                        "execution": dict(cycle.execution_summary),
                        "topology_signatures": sorted({
                            tuple(member.brain.config.hidden_layers)
                            for member in population.members
                        }),
                        "role_performance": RoleSpecializationEvaluator().evaluate(
                            population
                        ).to_dict(),
                        "observation_mask": (
                            variant.observation_mask.to_dict()
                            if variant.observation_mask is not None else None
                        ),
                        "memory_replay_enabled": variant.memory_replay_enabled,
                        "memory_replay_maximum_state_distance": variant.memory_replay_maximum_state_distance,
                        "memory_retention_policy": {
                            "max_age_generations": variant.memory_max_age_generations,
                            "max_records_per_context": variant.memory_max_records_per_context,
                            "minimum_confidence": variant.memory_minimum_confidence,
                            "validated_only": True,
                            "successful_episodes_only": True,
                            "consolidate_exact_duplicates": variant.memory_consolidate_exact_duplicates,
                            "deletes_persisted_records": False,
                        },
                    })
                    population = cycle.next_population
                    self._apply_observation_mask(population, variant.observation_mask)
                ranked = coordinator.evaluator.evaluate(evaluated_population)
                success_rate = sum(item.completed for item in ranked.ranked) / len(ranked.ranked)
                signatures = tuple(sorted({
                    tuple(member.brain.config.hidden_layers)
                    for member in evaluated_population.members
                }))
                records.append(ResearchRunRecord(
                    variant.variant_id,
                    seed,
                    tuple(generation_records),
                    success_rate,
                    ranked.mean_score,
                    ranked.best.score,
                    signatures,
                    success_rate == 0.0,
                    variant.limitations,
                    role_assignments if variant.role_vocabulary else None,
                    variant.role_assignment_randomized,
                ))
        comparisons = self._compare(protocol, records)
        return ResearchMatrixResult(
            protocol.protocol_id, phase.phase_id, phase.revision,
            protocol.baseline_variant_id, tuple(records), comparisons,
            causal_role_contrasts,
        )

    @staticmethod
    def _randomize_role_assignments(
        assignments: tuple[str, ...], seed: int
    ) -> tuple[str, ...]:
        shuffled = list(assignments)
        random.Random(seed ^ 0x9E3779B9).shuffle(shuffled)
        return tuple(shuffled)

    @staticmethod
    def _apply_observation_mask(population, mask: ObservationMask | None) -> None:
        if mask is None:
            return
        for member in population.members:
            local_size = member.episode.agent.get_component(SensorSuite).input_size
            if local_size != mask.input_size:
                raise ValueError(
                    f"Máscara espera {mask.input_size} sensores, mas {member.member_id} fornece {local_size}."
                )
            member.episode.observation_mask = mask

    @staticmethod
    def _compare(
        protocol: ResearchProtocol,
        records: list[ResearchRunRecord],
    ) -> dict[str, dict[str, Any]]:
        grouped: dict[str, list[ResearchRunRecord]] = {
            variant.variant_id: [item for item in records if item.variant_id == variant.variant_id]
            for variant in protocol.variants
        }
        baseline = grouped[protocol.baseline_variant_id]
        baseline_success = sum(item.final_success_rate for item in baseline) / len(baseline)
        baseline_score = sum(item.final_mean_score for item in baseline) / len(baseline)
        comparisons: dict[str, dict[str, Any]] = {}
        baseline_by_seed = {item.seed: item for item in baseline}
        for variant_id, runs in grouped.items():
            mean_success = sum(item.final_success_rate for item in runs) / len(runs)
            mean_score = sum(item.final_mean_score for item in runs) / len(runs)
            paired = [
                (item, baseline_by_seed[item.seed])
                for item in runs if item.seed in baseline_by_seed
            ]
            success_differences = [
                item.final_success_rate - base.final_success_rate
                for item, base in sorted(paired, key=lambda pair: pair[0].seed)
            ]
            score_differences = [
                item.final_mean_score - base.final_mean_score
                for item, base in sorted(paired, key=lambda pair: pair[0].seed)
            ]
            stable_seed = sum((index + 1) * ord(char) for index, char in enumerate(variant_id))
            comparisons[variant_id] = {
                "runs": len(runs),
                "mean_success_rate": mean_success,
                "mean_score": mean_score,
                "success_rate_delta_vs_baseline": mean_success - baseline_success,
                "mean_score_delta_vs_baseline": mean_score - baseline_score,
                "all_runs_negative": all(item.negative_result for item in runs),
                "baseline": variant_id == protocol.baseline_variant_id,
                "paired_seed_count": len(paired),
                "paired_statistics_vs_baseline": {
                    "success_rate": ResearchMatrixRunner._paired_statistics(
                        success_differences, stable_seed + 17
                    ),
                    "mean_score": ResearchMatrixRunner._paired_statistics(
                        score_differences, stable_seed + 31
                    ),
                },
            }
        return comparisons

    @staticmethod
    def _paired_statistics(differences: list[float], seed: int) -> dict[str, Any]:
        """Intervalo bootstrap e teste de permutação pareado por inversão de sinais."""
        count = len(differences)
        if count < 2:
            return {
                "n": count,
                "mean_delta": (sum(differences) / count) if count else None,
                "confidence_interval_95": None,
                "p_value_two_sided": None,
                "method": "insufficient_paired_seeds",
                "status": "insufficient_samples",
            }

        mean_delta = sum(differences) / count
        rng = random.Random(seed)
        bootstrap_means = []
        for _ in range(5000):
            sample = [differences[rng.randrange(count)] for _ in range(count)]
            bootstrap_means.append(sum(sample) / count)
        bootstrap_means.sort()
        lower = bootstrap_means[int(0.025 * (len(bootstrap_means) - 1))]
        upper = bootstrap_means[int(0.975 * (len(bootstrap_means) - 1))]

        observed = abs(mean_delta)
        if count <= 16:
            total = 1 << count
            extreme = 0
            for mask in range(total):
                signed_total = sum(
                    value if mask & (1 << index) else -value
                    for index, value in enumerate(differences)
                )
                if abs(signed_total / count) >= observed - 1e-12:
                    extreme += 1
            p_value = extreme / total
            method = "exact_paired_sign_flip"
        else:
            permutations = 10_000
            extreme = 0
            for _ in range(permutations):
                signed_total = sum(
                    value if rng.getrandbits(1) else -value
                    for value in differences
                )
                if abs(signed_total / count) >= observed - 1e-12:
                    extreme += 1
            p_value = (extreme + 1) / (permutations + 1)
            method = "monte_carlo_paired_sign_flip"

        significant = p_value < 0.05
        return {
            "n": count,
            "mean_delta": mean_delta,
            "confidence_interval_95": [lower, upper],
            "p_value_two_sided": p_value,
            "method": method,
            "status": "statistically_significant_at_0.05" if significant else "not_significant_at_0.05",
        }
