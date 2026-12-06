"""Orquestra gerações evolutivas através de fases progressivas."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Callable

from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.coordinator import EvolutionCoordinator, EvolutionCycleResult
from neural_link_game.evolution.population import Population
from neural_link_game.curriculum.progression import DifficultyChange, DifficultyScheduler
from neural_link_game.curriculum.skills import SkillDefinition, SkillLedger
from neural_link_game.curriculum.assessment import (
    PhaseReintroductionScheduler,
    ReintroductionSelection,
    RetentionDue,
    RetentionTracker,
    TransferTracker,
)
from neural_link_game.curriculum.generalization import (
    GeneralizationReport,
    OverfittingDetector,
    PhaseOutcome,
)


PhaseProvider = Callable[[float, int, int], PhaseDocument]


@dataclass(frozen=True, slots=True)
class CurriculumTrainingResult:
    final_population: Population
    generations: tuple[EvolutionCycleResult, ...]
    difficulty_changes: tuple[DifficultyChange, ...]
    phase_history: tuple[dict[str, object], ...]
    generalization_report: GeneralizationReport

    def to_dict(self) -> dict[str, object]:
        return {
            "final_population_id": self.final_population.population_id,
            "final_generation": self.final_population.generation,
            "generation_count": len(self.generations),
            "difficulty_changes": [change.to_dict() for change in self.difficulty_changes],
            "phase_history": [dict(item) for item in self.phase_history],
            "generalization": self.generalization_report.to_dict(),
        }


class CurriculumTrainingOrchestrator:
    """Liga o scheduler à evolução sem descartar os cérebros entre fases.

    O provedor recebe (dificuldade, próxima geração, seed) e deve retornar
    uma PhaseDocument compatível com a interface sensorial da população.
    Uma observação do scheduler representa uma geração: sucesso quando a
    fração de indivíduos que concluiu a fase atinge o limiar configurado.
    """

    def __init__(
        self,
        coordinator: EvolutionCoordinator,
        phase_provider: PhaseProvider,
        *,
        scheduler: DifficultyScheduler | None = None,
        generation_success_threshold: float = 0.5,
        skill_ledger: SkillLedger | None = None,
        retention_tracker: RetentionTracker | None = None,
        reintroduction_scheduler: PhaseReintroductionScheduler | None = None,
        transfer_tracker: TransferTracker | None = None,
        overfitting_detector: OverfittingDetector | None = None,
    ) -> None:
        if not callable(phase_provider):
            raise TypeError("phase_provider deve ser chamável.")
        if (
            isinstance(generation_success_threshold, bool)
            or not isinstance(generation_success_threshold, (int, float))
            or not 0.0 <= float(generation_success_threshold) <= 1.0
        ):
            raise ValueError("generation_success_threshold deve estar entre 0 e 1.")
        self.coordinator = coordinator
        self.phase_provider = phase_provider
        self.scheduler = scheduler or DifficultyScheduler()
        self.generation_success_threshold = float(generation_success_threshold)
        self.skill_ledger = skill_ledger or SkillLedger()
        self.retention_tracker = retention_tracker or RetentionTracker()
        self.reintroduction_scheduler = reintroduction_scheduler
        self.transfer_tracker = transfer_tracker or TransferTracker()
        self.overfitting_detector = overfitting_detector or OverfittingDetector()

    @staticmethod
    def _rebind_population_phase(population: Population, phase: PhaseDocument) -> None:
        """Cria episódios novos preservando identidade, linhagem e parâmetros neurais."""
        replacements: list[tuple[object, EpisodeRunner]] = []
        for member in population.members:
            old_episode = member.episode
            new_episode = EpisodeRunner(
                phase,
                old_episode.config,
                individual_id=member.member_id,
            )
            new_episode.cooperative_input_size = old_episode.cooperative_input_size
            new_episode.cooperative_output_size = old_episode.cooperative_output_size
            new_episode.attach_brain(
                member.brain.clone(),
                brain_id=member.brain_id,
                generation=member.generation,
            )
            replacements.append((member, new_episode))

        # Só troca episódios depois que todos os novos foram construídos com sucesso.
        for member, episode in replacements:
            member.episode = episode
            member.episode_recorded = False

    def _record_skill_evidence(self, population: Population) -> None:
        if not population.members:
            return
        phase = population.members[0].episode.phase
        curriculum = phase.metadata.get("curriculum", {})
        raw_definitions = curriculum.get("skills", []) if isinstance(curriculum, dict) else []
        if not isinstance(raw_definitions, list):
            raise ValueError("phase.metadata['curriculum']['skills'] deve ser uma lista.")
        definitions = tuple(SkillDefinition.from_dict(item) for item in raw_definitions)
        if not definitions:
            return
        for member in population.members:
            self.skill_ledger.record_episode(
                member_id=member.member_id,
                phase_id=phase.phase_id,
                phase_revision=phase.revision,
                generation=member.generation,
                episode_id=member.episode.episode_id,
                definitions=definitions,
                objective_statuses=member.episode.objectives.statuses,
                body_profile=member.episode.agent.body_profile.to_dict(),
            )

    def _record_retention_evidence(self, population: Population) -> None:
        if not population.members:
            return
        phase = population.members[0].episode.phase
        curriculum = phase.metadata.get("curriculum", {})
        raw_due = curriculum.get("retention_due", []) if isinstance(curriculum, dict) else []
        if not raw_due:
            return
        definitions_data = curriculum.get("skills", [])
        definitions = {
            item.skill_id: item
            for item in (SkillDefinition.from_dict(value) for value in definitions_data)
        }
        for member in population.members:
            statuses = member.episode.objectives.statuses
            for item in raw_due:
                if item.get("member_id") != member.member_id:
                    continue
                skill = definitions.get(item["skill_id"])
                if skill is None:
                    raise ValueError(
                        f"Fase de retenção não declara a habilidade {item['skill_id']!r}."
                    )
                missing = set(skill.objective_ids) - set(statuses)
                if missing:
                    raise ValueError(
                        f"Objetivos ausentes na avaliação de retenção: {sorted(missing)}."
                    )
                retained = all(
                    getattr(statuses[objective_id], "value", statuses[objective_id]) == "completed"
                    for objective_id in skill.objective_ids
                )
                due = RetentionDue(
                    member_id=member.member_id,
                    skill_id=skill.skill_id,
                    source_phase_id=item["source_phase_id"],
                    demonstrated_generation=int(item["demonstrated_generation"]),
                    due_generation=int(item["due_generation"]),
                    source_member_id=item.get("source_member_id", item["member_id"]),
                )
                self.retention_tracker.record(
                    due,
                    assessment_phase_id=phase.phase_id,
                    assessment_generation=member.generation,
                    retained=retained,
                )

    def _record_transfer_evidence(self, population: Population) -> None:
        if not population.members:
            return
        phase = population.members[0].episode.phase
        curriculum = phase.metadata.get("curriculum", {})
        source_phase_id = curriculum.get("transfer_from_phase_id") if isinstance(curriculum, dict) else None
        if not source_phase_id:
            return
        raw_definitions = curriculum.get("skills", [])
        definitions = tuple(SkillDefinition.from_dict(item) for item in raw_definitions)
        by_id = {item.skill_id: item for item in definitions}
        for member in population.members:
            for definition in by_id.values():
                self.transfer_tracker.record_from_ledger(
                    self.skill_ledger,
                    member_id=member.member_id,
                    definition=definition,
                    source_phase_id=str(source_phase_id),
                    target_phase_id=phase.phase_id,
                    generation=member.generation,
                    objective_statuses=member.episode.objectives.statuses,
                    source_member_ids=member.parent_ids,
                )

    @staticmethod
    def _is_descendant(member, ancestor_id: str, genealogy=None) -> bool:
        if member.member_id == ancestor_id:
            return True
        if ancestor_id in getattr(member, "parent_ids", ()):
            return True
        if genealogy is not None:
            try:
                return any(
                    node.member_id == ancestor_id
                    for node in genealogy.ancestors(member.member_id)
                )
            except KeyError:
                return False
        return False

    @staticmethod
    def _retention_due_metadata(
        due: tuple[RetentionDue, ...],
        selection: ReintroductionSelection,
        population: Population,
        genealogy=None,
    ) -> list[dict[str, object]]:
        """Agenda cada habilidade somente aos descendentes diretos de seu demonstrador."""
        metadata: list[dict[str, object]] = []
        seen: set[tuple[str, str, str, int]] = set()
        for item in due:
            if (
                item.source_phase_id != selection.phase_id
                or item.skill_id not in selection.skill_ids
            ):
                continue
            descendants = [
                member for member in population.members
                if CurriculumTrainingOrchestrator._is_descendant(
                    member, item.member_id, genealogy
                )
            ]
            for member in descendants:
                key = (
                    member.member_id, item.skill_id,
                    item.source_phase_id, item.demonstrated_generation,
                )
                if key in seen:
                    continue
                seen.add(key)
                metadata.append({
                    "member_id": member.member_id,
                    "source_member_id": item.member_id,
                    "skill_id": item.skill_id,
                    "source_phase_id": item.source_phase_id,
                    "demonstrated_generation": item.demonstrated_generation,
                    "due_generation": item.due_generation,
                })
        return metadata

    def run(
        self,
        initial_population: Population,
        *,
        generation_count: int,
        seed: int,
        parallel: bool = False,
        stop_on_stagnation: bool = False,
    ) -> CurriculumTrainingResult:
        if isinstance(generation_count, bool) or not isinstance(generation_count, int) or generation_count < 1:
            raise ValueError("generation_count deve ser inteiro positivo.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")

        population = initial_population
        saved_scheduler = population.metadata.get("curriculum_scheduler")
        if isinstance(saved_scheduler, dict):
            self.scheduler = DifficultyScheduler.from_dict(saved_scheduler)
        saved_skills = population.metadata.get("curriculum_skill_ledger")
        if isinstance(saved_skills, dict):
            self.skill_ledger = SkillLedger.from_dict(saved_skills)
        saved_retention = population.metadata.get("curriculum_retention_tracker")
        if isinstance(saved_retention, dict):
            self.retention_tracker = RetentionTracker.from_dict(saved_retention)
        saved_transfer = population.metadata.get("curriculum_transfer_tracker")
        if isinstance(saved_transfer, dict):
            self.transfer_tracker = TransferTracker.from_dict(saved_transfer)
        saved_reintroduction = population.metadata.get("curriculum_reintroduction")
        if self.reintroduction_scheduler is not None and isinstance(saved_reintroduction, dict):
            self.reintroduction_scheduler.restore_state(saved_reintroduction)
        generations: list[EvolutionCycleResult] = []
        changes: list[DifficultyChange] = []
        outcomes_data = population.metadata.get("curriculum_phase_outcomes", [])
        outcomes: list[PhaseOutcome] = []
        if isinstance(outcomes_data, list):
            for item in outcomes_data:
                if not isinstance(item, dict) or not isinstance(item.get("success"), bool):
                    raise ValueError("Resultado de coorte serializado inválido.")
                outcomes.append(PhaseOutcome(
                    member_id=item["member_id"],
                    phase_id=item["phase_id"],
                    cohort=item["cohort"],
                    success=item["success"],
                ))
        initial_phase = population.members[0].episode.phase
        initial_curriculum = initial_phase.metadata.get("curriculum", {})
        initial_role = (
            initial_curriculum.get("cohort")
            if isinstance(initial_curriculum, dict) else None
        )
        if initial_role is None:
            initial_role = (
                "novel"
                if isinstance(initial_curriculum, dict)
                and initial_curriculum.get("novel_evaluation_map")
                else "training"
            )
        phase_history: list[dict[str, object]] = [{
            "generation": population.generation,
            "phase_id": initial_phase.phase_id,
            "phase_revision": initial_phase.revision,
            "difficulty": self.scheduler.current,
            "role": initial_role,
        }]

        for index in range(generation_count):
            evaluated_population = population
            cycle = self.coordinator.run_generation(
                population,
                seed=seed + index,
                parallel=parallel,
            )
            generations.append(cycle)
            self._record_retention_evidence(evaluated_population)
            self._record_transfer_evidence(evaluated_population)
            self._record_skill_evidence(evaluated_population)
            phase = evaluated_population.members[0].episode.phase
            curriculum = phase.metadata.get("curriculum", {})
            cohort = curriculum.get("cohort") if isinstance(curriculum, dict) else None
            if cohort is None:
                cohort = "novel" if isinstance(curriculum, dict) and curriculum.get("novel_evaluation_map") else "training"
            for member in evaluated_population.members:
                outcomes.append(PhaseOutcome(
                    member_id=member.member_id,
                    phase_id=phase.phase_id,
                    cohort=cohort,
                    success=member.episode.status == "success",
                ))
            population = cycle.next_population
            population.metadata["curriculum_skill_ledger"] = self.skill_ledger.to_dict()
            population.metadata["curriculum_retention_tracker"] = self.retention_tracker.to_dict()
            population.metadata["curriculum_transfer_tracker"] = self.transfer_tracker.to_dict()
            population.metadata["curriculum_phase_outcomes"] = [
                {"member_id": item.member_id, "phase_id": item.phase_id,
                 "cohort": item.cohort, "success": item.success}
                for item in outcomes
            ]
            if self.reintroduction_scheduler is not None:
                population.metadata["curriculum_reintroduction"] = self.reintroduction_scheduler.to_dict()

            # A avaliação pertence à população executada, não à próxima geração.
            completed = sum(
                item.completed for item in cycle.evaluation.ranked
            )
            success_rate = completed / len(cycle.evaluation.ranked)
            change = self.scheduler.observe(
                success_rate >= self.generation_success_threshold
            )
            if change is not None:
                changes.append(change)

            population.metadata["curriculum_scheduler"] = self.scheduler.to_dict()
            population.metadata["curriculum_success_rate"] = success_rate
            population.metadata["curriculum_skill_ledger"] = self.skill_ledger.to_dict()
            population.metadata["curriculum_phase_outcomes"] = [
                {"member_id": item.member_id, "phase_id": item.phase_id,
                 "cohort": item.cohort, "success": item.success}
                for item in outcomes
            ]
            if stop_on_stagnation and cycle.stagnation.is_stagnant:
                break
            if index + 1 >= generation_count:
                break

            next_generation = population.generation
            next_phase_seed = seed + index + 1
            next_phase = None
            next_role = "training"
            if self.reintroduction_scheduler is not None:
                due = self.retention_tracker.due_from_ledger(
                    self.skill_ledger,
                    next_generation,
                )
                genealogy = getattr(self.coordinator, "genealogy", None)
                eligible_due = tuple(
                    item for item in due
                    if any(
                        self._is_descendant(member, item.member_id, genealogy)
                        for member in population.members
                    )
                )
                selections = self.reintroduction_scheduler.select_due(
                    eligible_due,
                    generation=next_generation,
                    seed=next_phase_seed,
                )
                if selections:
                    selection = selections[0]
                    next_phase = deepcopy(self.reintroduction_scheduler.phase_for(selection))
                    curriculum = next_phase.metadata.setdefault("curriculum", {})
                    curriculum["retention_due"] = self._retention_due_metadata(
                        eligible_due, selection, population, genealogy
                    )
                    next_role = "retention"
            if next_phase is None:
                next_phase = self.phase_provider(
                    self.scheduler.current,
                    next_generation,
                    next_phase_seed,
                )
            if not isinstance(next_phase, PhaseDocument):
                raise TypeError("O provedor de fases deve retornar PhaseDocument.")
            self._rebind_population_phase(population, next_phase)
            population.metadata.update({
                "phase_id": next_phase.phase_id,
                "phase_revision": next_phase.revision,
                "curriculum_scheduler": self.scheduler.to_dict(),
                "curriculum_difficulty": self.scheduler.current,
                "curriculum_skill_ledger": self.skill_ledger.to_dict(),
                "curriculum_retention_tracker": self.retention_tracker.to_dict(),
                "curriculum_transfer_tracker": self.transfer_tracker.to_dict(),
                "curriculum_phase_outcomes": [
                    {"member_id": item.member_id, "phase_id": item.phase_id,
                     "cohort": item.cohort, "success": item.success}
                    for item in outcomes
                ],
                "curriculum_reintroduction": (
                    self.reintroduction_scheduler.to_dict()
                    if self.reintroduction_scheduler is not None else None
                ),
            })
            phase_history.append({
                "generation": next_generation,
                "phase_id": next_phase.phase_id,
                "phase_revision": next_phase.revision,
                "difficulty": self.scheduler.current,
                "role": next_role,
            })

            # O checkpoint de fronteira precisa conter os novos episódios/fase.
            if self.coordinator.checkpoints is not None:
                self.coordinator.checkpoints.save(
                    f"curriculum-generation-{next_generation:04d}",
                    population,
                    genealogy=self.coordinator.genealogy,
                    stagnation=cycle.stagnation,
                    history=self.coordinator.history,
                )

        if self.coordinator.checkpoints is not None and generations:
            final_cycle = generations[-1]
            self.coordinator.checkpoints.save(
                f"curriculum-final-generation-{population.generation:04d}",
                population,
                genealogy=self.coordinator.genealogy,
                stagnation=final_cycle.stagnation,
                history=self.coordinator.history,
            )

        return CurriculumTrainingResult(
            final_population=population,
            generations=tuple(generations),
            difficulty_changes=tuple(changes),
            phase_history=tuple(phase_history),
            generalization_report=self.overfitting_detector.evaluate(outcomes),
        )
