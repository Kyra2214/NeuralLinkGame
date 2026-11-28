"""Execução lockstep e em lote de indivíduos isolados."""

from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from typing import Any

from neural_link_game.core.execution_budget import ExecutionBudget

from neural_link_game.evolution.population import Population, PopulationMember


class PopulationRunner:
    """Avança episódios independentes em ordem estável ou em threads."""

    def __init__(
        self,
        population: Population,
        *,
        max_workers: int | None = None,
    ) -> None:
        if max_workers is not None and max_workers < 1:
            raise ValueError("max_workers deve ser positivo.")
        self.population = population
        self.max_workers = min(max_workers or min(population.size, 4), population.size)
        self._executor: ThreadPoolExecutor | None = None

    def step_all(self, *, parallel: bool = False) -> tuple[dict[str, Any], ...]:
        active = self.population.active_members
        if parallel and len(active) > 1:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
            results = tuple(self._executor.map(self._step_member, active))
        else:
            results = tuple(self._step_member(member) for member in active)
        return tuple(sorted(results, key=lambda item: item["member_id"]))

    def close(self) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=True, cancel_futures=False)
            self._executor = None

    def reset(self) -> None:
        for member in self.population.members:
            member.episode.reset()
            member.episode_recorded = False

    def run_batch(
        self,
        *,
        parallel: bool = False,
        max_population_steps: int | None = None,
        budget: ExecutionBudget | None = None,
    ) -> dict[str, Any]:
        if max_population_steps is not None and (
            isinstance(max_population_steps, bool)
            or not isinstance(max_population_steps, int)
            or max_population_steps < 1
        ):
            raise ValueError("max_population_steps deve ser inteiro positivo.")
        if budget is not None and not isinstance(budget, ExecutionBudget):
            raise TypeError("budget deve ser ExecutionBudget.")
        step_limit = (
            min(max_population_steps, budget.max_population_steps)
            if max_population_steps is not None and budget is not None
            and budget.max_population_steps is not None
            else max_population_steps if max_population_steps is not None
            else budget.max_population_steps if budget is not None else None
        )
        started = monotonic()
        population_steps = 0
        stop_reason = "all_finished"
        try:
            while self.population.active_members:
                if step_limit is not None and population_steps >= step_limit:
                    stop_reason = "max_population_steps"
                    break
                if (
                    budget is not None
                    and budget.max_wall_seconds is not None
                    and monotonic() - started >= budget.max_wall_seconds
                ):
                    stop_reason = "max_wall_seconds"
                    break
                self.step_all(parallel=parallel)
                population_steps += 1
        finally:
            self.close()

        summary = self.population.summary()
        summary["population_steps"] = population_steps
        summary["all_finished"] = not bool(self.population.active_members)
        summary["elapsed_seconds"] = monotonic() - started
        summary["stop_reason"] = "all_finished" if summary["all_finished"] else stop_reason
        return summary

    @staticmethod
    def _step_member(member: PopulationMember) -> dict[str, Any]:
        episode = member.episode
        if episode.status == "running":
            observation = episode.observe()
            action = episode.decide(observation)
            episode.step(action)
            if episode.status != "running" and not member.episode_recorded:
                result = episode.result()
                member.history.append(
                    {
                        "episode_id": episode.episode_id,
                        "status": result.status,
                        "reason": result.reason,
                        "final_tick": result.final_tick,
                        "score": result.score,
                        "metrics": result.metrics,
                        "brain_id": member.brain_id,
                        "generation": member.generation,
                    }
                )
                member.episode_recorded = True
        return {
            "member_id": member.member_id,
            "status": episode.status,
            "tick": episode.world.tick,
            "score": episode.score_tracker.score,
        }
