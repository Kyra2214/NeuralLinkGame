"""Execução lockstep e em lote de indivíduos isolados."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from time import monotonic
from typing import Any

from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.core.hard_memory_limit import (
    apply_hard_memory_limit,
    release_hard_memory_limit,
)
from neural_link_game.core.memory_usage import process_resident_memory_bytes
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.domain.sensors import SensorSuite

from neural_link_game.evolution.population import Population, PopulationMember


class PopulationRunner:
    """Avança episódios independentes em ordem estável ou em threads."""

    def __init__(
        self,
        population: Population,
        *,
        max_workers: int | None = None,
        cooperative_codecs: dict[str, CooperativeDecisionCodec] | None = None,
    ) -> None:
        if max_workers is not None and max_workers < 1:
            raise ValueError("max_workers deve ser positivo.")
        self.population = population
        self.cooperative_codecs = dict(cooperative_codecs or {})
        members_by_id = {member.member_id: member for member in population.members}
        for member_id, codec in self.cooperative_codecs.items():
            if member_id not in members_by_id or codec.member_id != member_id:
                raise ValueError("Codec cooperativo não corresponde a um membro da população.")
            member = members_by_id[member_id]
            if codec.local_input_size != member.episode.agent.get_component(SensorSuite).input_size:
                raise ValueError("Codec cooperativo espera dimensão sensorial local diferente.")
            if codec.action_size != member.episode.agent.action_size:
                raise ValueError("Codec cooperativo espera dimensão de ação incompatível.")
            self._check_cooperative_dimensions(member, codec)
            member.episode.attach_cooperative_codec(codec)
        self.max_workers = min(max_workers or min(population.size, 4), population.size)
        self._executor: ThreadPoolExecutor | None = None

    @staticmethod
    def _check_cooperative_dimensions(
        member: PopulationMember, codec: CooperativeDecisionCodec
    ) -> None:
        """Valida o cérebro contra a entrada/saída completa do episódio.

        ``codec.input_size`` é a largura do vetor intermédio que sai do
        codec (sensores + slots cooperativos); o cérebro recebe esse vetor
        com os blocos extras anexados depois (rota, sempre ligada, e
        demais blocos — ver ``EpisodeRunner.extra_input_size``). A guarda
        antiga comparava as duas larguras como se fossem a mesma coisa e
        recusava qualquer cérebro real desde que a rota ficou sempre
        ligada (diferença exata de ``ROUTE_FEATURE_COUNT`` = 12).
        """
        extra_inputs = getattr(member.episode, "extra_input_size", 0) or 0
        extra_outputs = getattr(member.episode, "extra_output_size", 0) or 0
        expected_input = codec.input_size + extra_inputs
        expected_output = codec.output_size + extra_outputs
        brain_input = getattr(member.brain, "input_size", expected_input)
        if brain_input != expected_input:
            raise ValueError(
                "Rede neural não foi configurada para input_size cooperativo: "
                f"cérebro tem {brain_input} entradas, mas a entrada completa exige "
                f"{expected_input} (codec {codec.input_size} + extras {extra_inputs})."
            )
        brain_output = getattr(member.brain, "output_size", expected_output)
        if brain_output != expected_output:
            raise ValueError(
                "Rede neural não foi configurada para output_size cooperativo: "
                f"cérebro tem {brain_output} saídas, mas a saída completa exige "
                f"{expected_output} (codec {codec.output_size} + extras {extra_outputs})."
            )

    def _round_memories(self) -> tuple[Any, ...]:
        """Memórias compartilhadas que agrupam as gravações da rodada numa transação.

        Fase F: a memória coletiva entra aqui — antes, só a memória do
        mundo (``world_knowledge_memory``) era agrupada, e a docstring já
        prometia a coletiva. Cada memória distinta aparece uma vez; sem
        ``round()`` (objeto que não o implementa) é ignorada.
        """
        memories: dict[int, Any] = {}
        for member in self.population.members:
            for attribute in ("world_knowledge_memory", "collective_memory"):
                memory = getattr(member.episode, attribute, None)
                if memory is not None and callable(getattr(memory, "round", None)):
                    memories[id(memory)] = memory
        return tuple(memories.values())

    def add_member(
        self,
        member: PopulationMember,
        *,
        cooperative_codec: CooperativeDecisionCodec | None = None,
    ) -> None:
        """Insere um nascimento temporal no runner sem recriar os sobreviventes."""
        if any(existing.member_id == member.member_id for existing in self.population.members):
            raise ValueError("Não é possível inserir membro com member_id duplicado.")
        if any(existing.brain_id == member.brain_id for existing in self.population.members):
            raise ValueError("Não é possível inserir membro com brain_id duplicado.")
        if cooperative_codec is not None:
            if cooperative_codec.member_id != member.member_id:
                raise ValueError("Codec cooperativo não corresponde ao novo membro.")
            if cooperative_codec.local_input_size != member.episode.agent.get_component(SensorSuite).input_size:
                raise ValueError("Codec cooperativo espera dimensão sensorial local diferente.")
            if cooperative_codec.action_size != member.episode.agent.action_size:
                raise ValueError("Codec cooperativo espera dimensão de ação incompatível.")
            self._check_cooperative_dimensions(member, cooperative_codec)
            member.episode.attach_cooperative_codec(cooperative_codec)
            self.cooperative_codecs[member.member_id] = cooperative_codec
        self.population.members.append(member)
        self.max_workers = min(self.max_workers or 1, max(1, self.population.size))

    def step_all(self, *, parallel: bool = False) -> tuple[dict[str, Any], ...]:
        """Avança uma rodada; as gravações na memória coletiva viram uma transação só."""
        memories = self._round_memories()
        if not memories:
            return self._step_all(parallel=parallel)
        with ExitStack() as stack:
            for memory in memories:
                stack.enter_context(memory.round())
            return self._step_all(parallel=parallel)

    def _step_all(self, *, parallel: bool = False) -> tuple[dict[str, Any], ...]:
        active = self.population.active_members
        shared_boards = {
            id(board): board
            for member in self.population.members
            if (board := getattr(member.episode, "shared_objective_board", None)) is not None
        }
        if len(shared_boards) > 1:
            raise ValueError("População contém quadros compartilhados diferentes.")
        if self.cooperative_codecs or shared_boards:
            # Todas as observações são capturadas antes de publicar mensagens do tick.
            # Isso impede que a ordem de iteração/thread altere quem recebe informação.
            return self._step_cooperative(active)
        if parallel and len(active) > 1:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
            results = tuple(self._executor.map(
                lambda member: self._step_member(
                    member, self.cooperative_codecs.get(member.member_id)
                ),
                active,
            ))
        else:
            results = tuple(
                self._step_member(member, self.cooperative_codecs.get(member.member_id))
                for member in active
            )
        return tuple(sorted(results, key=lambda item: item["member_id"]))

    def close(self) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=True, cancel_futures=False)
            self._executor = None

    def reset(self) -> None:
        boards = {
            id(board): board
            for member in self.population.members
            if (board := getattr(member.episode, "shared_objective_board", None)) is not None
        }
        if len(boards) > 1:
            raise ValueError("População contém quadros de objetivos compartilhados diferentes.")
        for board in boards.values():
            board.reset()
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
        peak_memory_bytes: int | None = None
        hard_handle = None
        if budget is not None and budget.hard_memory_limit_bytes is not None:
            hard_handle = apply_hard_memory_limit(budget.hard_memory_limit_bytes)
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
                if budget is not None and budget.max_memory_bytes is not None:
                    memory_bytes = process_resident_memory_bytes()
                    if memory_bytes is None:
                        raise RuntimeError("Medição de memória do processo indisponível neste aparelho.")
                    peak_memory_bytes = max(peak_memory_bytes or 0, memory_bytes)
                    if memory_bytes > budget.max_memory_bytes:
                        stop_reason = "max_memory_bytes"
                        break
                try:
                    self.step_all(parallel=parallel)
                except MemoryError:
                    if hard_handle is None:
                        raise
                    stop_reason = "hard_memory_limit"
                    break
                population_steps += 1
                if budget is not None and budget.max_memory_bytes is not None:
                    memory_bytes = process_resident_memory_bytes()
                    if memory_bytes is None:
                        raise RuntimeError("Medição de memória do processo indisponível neste aparelho.")
                    peak_memory_bytes = max(peak_memory_bytes or 0, memory_bytes)
                    if memory_bytes > budget.max_memory_bytes:
                        stop_reason = "max_memory_bytes"
                        break
        finally:
            try:
                self.close()
            finally:
                if hard_handle is not None:
                    release_hard_memory_limit(hard_handle)

        summary = self.population.summary()
        summary["population_steps"] = population_steps
        summary["all_finished"] = not bool(self.population.active_members)
        summary["elapsed_seconds"] = monotonic() - started
        summary["peak_observed_memory_bytes"] = peak_memory_bytes
        summary["hard_memory_limit"] = (
            {"mechanism": hard_handle.mechanism, "limit_bytes": hard_handle.limit_bytes}
            if hard_handle is not None else None
        )
        summary["budget_exceeded"] = stop_reason != "all_finished"
        summary["stop_reason"] = stop_reason
        return summary

    def _step_cooperative(
        self, active: tuple[PopulationMember, ...]
    ) -> tuple[dict[str, Any], ...]:
        staged = []
        for member in sorted(active, key=lambda item: item.member_id):
            episode = member.episode
            codec = self.cooperative_codecs.get(member.member_id)
            if codec is None:
                observation = episode.observe()
                action = episode.decide(observation)
                staged.append((member, action, None, None))
                continue
            episode.attach_cooperative_codec(codec)
            observation = episode.observe()
            outputs = episode.decide(observation)
            if len(outputs) == codec.output_size:
                action = tuple(outputs[:codec.action_size])
                staged.append((member, action, codec, outputs))
            elif len(outputs) == codec.action_size:
                # Replay episódico/coletivo pode substituir apenas a ação física.
                staged.append((member, tuple(outputs), codec, None))
            else:
                raise ValueError("Saída neural incompatível com codec cooperativo.")

        # Publica somente depois de todas as observações/decisões do mesmo tick.
        for member, _action, codec, outputs in staged:
            if codec is not None and outputs is not None:
                codec.publish_outputs(outputs, tick=member.episode.world.tick + 1)

        boards = {
            id(board): board
            for member in active
            if (board := getattr(member.episode, "shared_objective_board", None)) is not None
        }
        board = next(iter(boards.values())) if boards else None
        active_ticks = {member.episode.world.tick for member, *_ in staged}
        if len(active_ticks) > 1:
            raise RuntimeError("Episódios cooperativos estão em ticks diferentes.")
        next_tick = (next(iter(active_ticks)) + 1) if active_ticks else 0
        if board is not None:
            board.begin_tick(next_tick)

        results = []
        try:
            for member, action, _codec, _outputs in staged:
                episode = member.episode
                episode.step(action)
                self._record_finished(member)
                results.append({
                    "member_id": member.member_id,
                    "status": episode.status,
                    "tick": episode.world.tick,
                    "score": episode.score_tracker.score,
                })
        except Exception:
            if board is not None:
                board.abort_tick(next_tick)
            raise
        if board is not None:
            board.end_tick(next_tick)
        return tuple(results)

    @staticmethod
    def _record_finished(member: PopulationMember) -> None:
        episode = member.episode
        if episode.status != "running" and not member.episode_recorded:
            result = episode.result()
            member.history.append({
                "episode_id": episode.episode_id,
                "status": result.status,
                "reason": result.reason,
                "final_tick": result.final_tick,
                "score": result.score,
                "metrics": result.metrics,
                "brain_id": member.brain_id,
                "generation": member.generation,
            })
            member.episode_recorded = True

    @staticmethod
    def _step_member(
        member: PopulationMember,
        cooperative_codec: CooperativeDecisionCodec | None = None,
    ) -> dict[str, Any]:
        episode = member.episode
        if episode.status == "running":
            observation = episode.observe()
            if cooperative_codec is None:
                action = episode.decide(observation)
            else:
                encoded = cooperative_codec.encode_observation(
                    observation, tick=episode.world.tick
                )
                outputs = episode.decide(encoded)
                if len(outputs) == cooperative_codec.output_size:
                    action = cooperative_codec.publish_outputs(
                        outputs, tick=episode.world.tick + 1
                    )
                elif len(outputs) == cooperative_codec.action_size:
                    # Replay de memória pode substituir apenas a ação física.
                    action = outputs
                else:
                    raise ValueError("Saída neural incompatível com codec cooperativo.")
            episode.step(action)
            PopulationRunner._record_finished(member)
        return {
            "member_id": member.member_id,
            "status": episode.status,
            "tick": episode.world.tick,
            "score": episode.score_tracker.score,
        }
