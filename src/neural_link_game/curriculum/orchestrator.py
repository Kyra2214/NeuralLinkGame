"""Orquestra gerações evolutivas através de fases progressivas."""

from dataclasses import dataclass
from typing import Callable

from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.evolution.coordinator import EvolutionCoordinator, EvolutionCycleResult
from neural_link_game.evolution.population import Population
from neural_link_game.curriculum.progression import DifficultyChange, DifficultyScheduler
from neural_link_game.curriculum.skills import SkillDefinition, SkillLedger


PhaseProvider = Callable[[float, int, int], PhaseDocument]


@dataclass(frozen=True, slots=True)
class CurriculumTrainingResult:
    final_population: Population
    generations: tuple[EvolutionCycleResult, ...]
    difficulty_changes: tuple[DifficultyChange, ...]
    phase_history: tuple[dict[str, object], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "final_population_id": self.final_population.population_id,
            "final_generation": self.final_population.generation,
            "generation_count": len(self.generations),
            "difficulty_changes": [change.to_dict() for change in self.difficulty_changes],
            "phase_history": [dict(item) for item in self.phase_history],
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
            )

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
        generations: list[EvolutionCycleResult] = []
        changes: list[DifficultyChange] = []
        phase_history: list[dict[str, object]] = [{
            "generation": population.generation,
            "phase_id": population.members[0].episode.phase.phase_id,
            "phase_revision": population.members[0].episode.phase.revision,
            "difficulty": self.scheduler.current,
            "role": "training",
        }]

        for index in range(generation_count):
            evaluated_population = population
            cycle = self.coordinator.run_generation(
                population,
                seed=seed + index,
                parallel=parallel,
            )
            generations.append(cycle)
            self._record_skill_evidence(evaluated_population)
            population = cycle.next_population
            population.metadata["curriculum_skill_ledger"] = self.skill_ledger.to_dict()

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
            if stop_on_stagnation and cycle.stagnation.is_stagnant:
                break
            if index + 1 >= generation_count:
                break

            next_generation = population.generation
            next_phase_seed = seed + index + 1
            next_phase = self.phase_provider(
                self.scheduler.current,
                next_generation,
                next_phase_seed,
            )
            if not isinstance(next_phase, PhaseDocument):
                raise TypeError("phase_provider deve retornar PhaseDocument.")
            self._rebind_population_phase(population, next_phase)
            population.metadata.update({
                "phase_id": next_phase.phase_id,
                "phase_revision": next_phase.revision,
                "curriculum_scheduler": self.scheduler.to_dict(),
                "curriculum_difficulty": self.scheduler.current,
            })
            phase_history.append({
                "generation": next_generation,
                "phase_id": next_phase.phase_id,
                "phase_revision": next_phase.revision,
                "difficulty": self.scheduler.current,
                "role": "training",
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

        return CurriculumTrainingResult(
            final_population=population,
            generations=tuple(generations),
            difficulty_changes=tuple(changes),
            phase_history=tuple(phase_history),
        )
