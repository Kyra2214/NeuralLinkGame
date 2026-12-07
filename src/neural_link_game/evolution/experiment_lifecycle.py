"""Estado temporal de experimentos e escalonamento determinístico de nascimentos.

A geração temporal deste módulo não é a geração genética usada pelo breeder. Ela
marca a coorte que está viva no relógio global: enquanto houver um membro dessa
coorte vivo, seus substitutos permanecem nela; o nascimento seguinte ao seu último
membro inaugura a coorte temporal seguinte.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from neural_link_game.engine.population_runner import PopulationRunner
from neural_link_game.evolution.breeding import PopulationBreeder
from neural_link_game.evolution.population import Population


class DurationMode(StrEnum):
    GLOBAL_STEPS = "global_steps"
    GENERATIONS = "generations"
    UNTIL_COMPLETION = "until_completion"


@dataclass(frozen=True, slots=True)
class ExperimentDuration:
    """Configuração mutuamente exclusiva da duração global do experimento."""

    mode: DurationMode = DurationMode.GLOBAL_STEPS
    limit: int | None = 10_000
    completion_target: int | None = None

    def __post_init__(self) -> None:
        mode = self.mode if isinstance(self.mode, DurationMode) else DurationMode(self.mode)
        object.__setattr__(self, "mode", mode)
        if mode is DurationMode.UNTIL_COMPLETION:
            if self.limit is not None:
                raise ValueError("until_completion não aceita limit.")
            if self.completion_target is not None and (
                isinstance(self.completion_target, bool)
                or not isinstance(self.completion_target, int)
                or self.completion_target < 1
            ):
                raise ValueError("completion_target deve ser inteiro positivo.")
        else:
            if isinstance(self.limit, bool) or not isinstance(self.limit, int) or self.limit < 1:
                raise ValueError("limit deve ser inteiro positivo.")
            if self.completion_target is not None:
                raise ValueError("completion_target só é aceito em until_completion.")

    @classmethod
    def from_dict(cls, value: Any) -> "ExperimentDuration":
        if value is None:
            return cls()
        if not isinstance(value, dict):
            raise ValueError("duration deve ser um objeto.")
        allowed = {"mode", "limit", "completion_target"}
        unknown = sorted(set(value) - allowed)
        if unknown:
            raise ValueError(f"Campos desconhecidos em duration: {unknown}.")
        mode = DurationMode(value.get("mode", DurationMode.GLOBAL_STEPS.value))
        default_limit = None if mode is DurationMode.UNTIL_COMPLETION else 10_000
        return cls(
            mode=mode,
            limit=value.get("limit", default_limit),
            completion_target=value.get("completion_target"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode.value,
            "limit": self.limit,
            "completion_target": self.completion_target,
        }


@dataclass(frozen=True, slots=True)
class BirthRequest:
    """Nascimento solicitado por uma morte, em ordem FIFO."""

    sequence: int
    lineage_root: str
    parent_id: str
    requested_tick: int
    scheduled_tick: int
    temporal_generation: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "lineage_root": self.lineage_root,
            "parent_id": self.parent_id,
            "requested_tick": self.requested_tick,
            "scheduled_tick": self.scheduled_tick,
            "temporal_generation": self.temporal_generation,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "BirthRequest":
        return cls(
            sequence=int(value["sequence"]),
            lineage_root=str(value["lineage_root"]),
            parent_id=str(value["parent_id"]),
            requested_tick=int(value["requested_tick"]),
            scheduled_tick=int(value["scheduled_tick"]),
            temporal_generation=int(value["temporal_generation"]),
        )


@dataclass(slots=True)
class BirthScheduler:
    """Escalonador puro, sem dependência do mundo ou da rede neural."""

    population_size: int
    birth_interval: int = 5
    global_tick: int = 0
    temporal_generation: int = 0
    completed_generations: list[int] = field(default_factory=list)
    next_sequence: int = 0
    next_birth_tick: int = 0
    live_by_lineage: dict[str, int] = field(default_factory=dict)
    lineage_counters: dict[str, int] = field(default_factory=dict)
    live_by_generation: dict[int, int] = field(default_factory=dict)
    pending: list[BirthRequest] = field(default_factory=list)
    born: list[dict[str, Any]] = field(default_factory=list)
    deaths: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if isinstance(self.population_size, bool) or not isinstance(self.population_size, int) or self.population_size < 1:
            raise ValueError("population_size deve ser inteiro positivo.")
        if isinstance(self.birth_interval, bool) or not isinstance(self.birth_interval, int) or self.birth_interval < 1:
            raise ValueError("birth_interval deve ser inteiro positivo.")

    @classmethod
    def initial(cls, population_size: int, *, birth_interval: int = 5) -> "BirthScheduler":
        scheduler = cls(population_size, birth_interval=birth_interval)
        for index in range(1, population_size + 1):
            scheduler._enqueue_initial(str(index), scheduled_tick=(index - 1) * birth_interval)
        return scheduler

    def _enqueue_initial(self, lineage_root: str, *, scheduled_tick: int) -> None:
        self.next_sequence += 1
        self.lineage_counters.setdefault(lineage_root, 0)
        self.pending.append(BirthRequest(
            sequence=self.next_sequence,
            lineage_root=lineage_root,
            parent_id="",
            requested_tick=0,
            scheduled_tick=scheduled_tick,
            temporal_generation=0,
        ))
        self.next_birth_tick = max(self.next_birth_tick, scheduled_tick + self.birth_interval)

    def record_birth(self, lineage_root: str, *, tick: int) -> str:
        """Consome o próximo nascimento elegível e devolve o ID hierárquico."""
        if not self.pending or self.pending[0].scheduled_tick > tick:
            raise LookupError("Nenhum nascimento está elegível neste tick.")
        request = self.pending.pop(0)
        if request.temporal_generation > self.temporal_generation:
            self.temporal_generation = request.temporal_generation
        self.live_by_lineage[request.lineage_root] = self.live_by_lineage.get(request.lineage_root, 0) + 1
        self.live_by_generation[request.temporal_generation] = (
            self.live_by_generation.get(request.temporal_generation, 0) + 1
        )
        counter = self.lineage_counters[request.lineage_root]
        member_id = request.lineage_root if counter == 0 else f"{request.lineage_root}.{counter}"
        self.lineage_counters[request.lineage_root] = counter + 1
        self.born.append({
            "member_id": member_id,
            "lineage_root": request.lineage_root,
            "parent_id": request.parent_id or None,
            "birth_sequence": request.sequence,
            "birth_tick": tick,
            "temporal_generation": self.temporal_generation,
        })
        return member_id

    def release(self, *, tick: int | None = None) -> tuple[dict[str, Any], ...]:
        """Libera todos os nascimentos cujo tick chegou, preservando FIFO."""
        current = self.global_tick if tick is None else tick
        released = []
        while self.pending and self.pending[0].scheduled_tick <= current:
            request = self.pending[0]
            member_id = self.record_birth(request.lineage_root, tick=current)
            released.append(self.born[-1] | {"member_id": member_id})
        return tuple(released)

    def advance(self, ticks: int = 1) -> tuple[dict[str, Any], ...]:
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
            raise ValueError("ticks deve ser inteiro não negativo.")
        released: list[dict[str, Any]] = []
        for _ in range(ticks):
            self.global_tick += 1
            released.extend(self.release())
        return tuple(released)

    def record_death(
        self,
        lineage_root: str,
        parent_id: str,
        *,
        tick: int,
        birth_generation: int | None = None,
    ) -> BirthRequest:
        """Registra uma morte e agenda sua reposição sem perder eventos simultâneos."""
        if lineage_root not in self.lineage_counters:
            raise ValueError("linhagem desconhecida.")
        self.live_by_lineage[lineage_root] = max(0, self.live_by_lineage.get(lineage_root, 0) - 1)
        generation = self.temporal_generation if birth_generation is None else birth_generation
        self.live_by_generation[generation] = max(0, self.live_by_generation.get(generation, 0) - 1)
        self.deaths.append({"lineage_root": lineage_root, "parent_id": parent_id, "tick": tick})
        self.next_sequence += 1
        replacement_generation = generation
        if self.live_by_generation.get(generation, 0) == 0:
            replacement_generation = generation + 1
            # Se a última vida da coorte terminou antes de nascimentos já
            # programados, esses nascimentos pertencem à coorte seguinte. A
            # fila continua FIFO; apenas a coorte temporal é corrigida.
            self.pending = [
                BirthRequest(
                    item.sequence, item.lineage_root, item.parent_id,
                    item.requested_tick, item.scheduled_tick,
                    replacement_generation if item.temporal_generation == generation
                    else item.temporal_generation,
                )
                for item in self.pending
            ]
            if generation not in self.completed_generations:
                self.completed_generations.append(generation)
                self.completed_generations.sort()
        scheduled = (
            tick
            if not self.pending
            else max(tick, self.pending[-1].scheduled_tick) + self.birth_interval
        )
        request = BirthRequest(
            sequence=self.next_sequence,
            lineage_root=lineage_root,
            parent_id=parent_id,
            requested_tick=tick,
            scheduled_tick=scheduled,
            temporal_generation=replacement_generation,
        )
        self.pending.append(request)
        return request

    def to_dict(self) -> dict[str, Any]:
        return {
            "population_size": self.population_size,
            "birth_interval": self.birth_interval,
            "global_tick": self.global_tick,
            "temporal_generation": self.temporal_generation,
            "completed_generations": list(self.completed_generations),
            "next_sequence": self.next_sequence,
            "next_birth_tick": self.next_birth_tick,
            "live_by_lineage": dict(self.live_by_lineage),
            "lineage_counters": dict(self.lineage_counters),
            "live_by_generation": dict(self.live_by_generation),
            "pending": [item.to_dict() for item in self.pending],
            "born": list(self.born),
            "deaths": list(self.deaths),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "BirthScheduler":
        scheduler = cls(
            int(value["population_size"]),
            birth_interval=int(value.get("birth_interval", 5)),
            global_tick=int(value.get("global_tick", 0)),
            temporal_generation=int(value.get("temporal_generation", 0)),
            completed_generations=[int(item) for item in value.get("completed_generations", ())],
            next_sequence=int(value.get("next_sequence", 0)),
            next_birth_tick=int(value.get("next_birth_tick", 0)),
            live_by_lineage={str(k): int(v) for k, v in dict(value.get("live_by_lineage", {})).items()},
            lineage_counters={str(k): int(v) for k, v in dict(value.get("lineage_counters", {})).items()},
            live_by_generation={int(k): int(v) for k, v in dict(value.get("live_by_generation", {})).items()},
            pending=[BirthRequest.from_dict(item) for item in value.get("pending", ())],
            born=[dict(item) for item in value.get("born", ())],
            deaths=[dict(item) for item in value.get("deaths", ())],
        )
        return scheduler


class TemporalPopulationRunner:
    """Integra o scheduler ao runner lockstep sem recriar sobreviventes."""

    def __init__(
        self,
        population: Population,
        *,
        scheduler: BirthScheduler,
        breeder: PopulationBreeder,
        duration: ExperimentDuration,
        runner: PopulationRunner | None = None,
        seed: int = 0,
        restored_state: dict[str, Any] | None = None,
    ) -> None:
        if not population.members:
            raise ValueError("A população temporal precisa de um membro-protótipo.")
        self.population = population
        self.scheduler = scheduler
        self.breeder = breeder
        self.duration = duration
        self.runner = runner or PopulationRunner(population)
        self.seed = seed
        self._counted_successes: set[str] = set()
        self._initial_slots = [] if restored_state is not None else list(population.members)
        if restored_state is None:
            for member in self._initial_slots:
                member.eliminated = True
        self._lineage_by_member: dict[str, str] = {
            str(member_id): str(lineage)
            for member_id, lineage in (restored_state or {}).get("member_lineages", {}).items()
            if any(member.member_id == member_id for member in population.members)
        }
        self._generation_by_member: dict[str, int] = {
            str(member_id): int(generation)
            for member_id, generation in (restored_state or {}).get("member_generations", {}).items()
        }
        members_by_id = {member.member_id: member for member in population.members}
        self._parent_by_lineage: dict[str, Any] = {
            lineage: members_by_id[member_id]
            for member_id, lineage in self._lineage_by_member.items()
            if member_id in members_by_id
        }
        self.successful_count = int((restored_state or {}).get("successful_count", 0))
        self._counted_successes = {
            member.member_id for member in population.members if member.status == "success"
        }
        self.completed = bool((restored_state or {}).get("completed", False))
        self.paused = False
        self._release_current_tick()

    def _release_current_tick(self) -> tuple[dict[str, Any], ...]:
        released = self.scheduler.release(tick=self.scheduler.global_tick)
        for event in released:
            if event["member_id"] in self._lineage_by_member:
                continue
            parent = self._parent_by_lineage.get(event["lineage_root"])
            slot = self._initial_slots.pop(0) if self._initial_slots else None
            if parent is None and slot is not None:
                slot.eliminated = False
                self._lineage_by_member[slot.member_id] = event["lineage_root"]
                self._generation_by_member[slot.member_id] = event["temporal_generation"]
                self._parent_by_lineage[event["lineage_root"]] = slot
                continue
            parent = parent or self.population.members[0]
            member = self.breeder.breed_replacement(
                parent,
                member_id=event["member_id"],
                brain_id=f"{self.population.population_id}-brain-{event['member_id'].replace('.', '-')}",
                generation=self.population.generation,
                seed=self.seed + event["birth_sequence"],
            )
            if event["parent_id"] is None:
                member.parent_ids = ()
                member.history[-1]["parent_ids"] = []
            self.runner.add_member(member)
            self._lineage_by_member[member.member_id] = event["lineage_root"]
            self._generation_by_member[member.member_id] = event["temporal_generation"]
            self._parent_by_lineage[event["lineage_root"]] = member
        return released

    def _duration_reached(self) -> bool:
        if self.duration.mode is DurationMode.GLOBAL_STEPS:
            return self.scheduler.global_tick >= int(self.duration.limit)
        if self.duration.mode is DurationMode.GENERATIONS:
            return len(self.scheduler.completed_generations) >= int(self.duration.limit)
        target = self.duration.completion_target or self.scheduler.population_size
        return self.successful_count >= target

    def _should_finish(self) -> bool:
        if not self._duration_reached():
            return False
        if self.duration.mode is DurationMode.GENERATIONS:
            return True
        return not self.scheduler.pending

    def _observe_finished(self) -> None:
        for member in self.population.members:
            if member.status == "success" and member.member_id not in self._counted_successes:
                self._counted_successes.add(member.member_id)
                self.successful_count += 1
            if member.status in {"dead", "failure", "timeout"} and not member.eliminated:
                lineage = self._lineage_by_member[member.member_id]
                self._parent_by_lineage[lineage] = member
                self.scheduler.record_death(
                    lineage,
                    member.member_id,
                    tick=self.scheduler.global_tick,
                    birth_generation=self._generation_by_member.get(member.member_id),
                )
                member.eliminated = True

    def step(self, *, parallel: bool = False) -> tuple[dict[str, Any], ...]:
        if self.completed:
            return ()
        if self.paused:
            raise RuntimeError("Execução temporal pausada.")
        if self._should_finish():
            self.completed = True
            return ()
        results = self.runner.step_all(parallel=parallel) if self.population.active_members else ()
        self._observe_finished()
        self.scheduler.advance(1)
        self._release_current_tick()
        if self._should_finish():
            self.completed = True
        return results

    def run(self, *, max_ticks: int | None = None, parallel: bool = False) -> dict[str, Any]:
        ticks = 0
        while not self.completed and (max_ticks is None or ticks < max_ticks):
            self.step(parallel=parallel)
            ticks += 1
        return {
            "global_tick": self.scheduler.global_tick,
            "temporal_generation": self.scheduler.temporal_generation,
            "pending_births": len(self.scheduler.pending),
            "successful_count": self.successful_count,
            "completed": self.completed,
            "population": self.population.summary(),
        }

    def pause(self) -> dict[str, Any]:
        self.paused = True
        return self.to_dict()

    def resume(self) -> None:
        self.paused = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "duration": self.duration.to_dict(),
            "scheduler": self.scheduler.to_dict(),
            "successful_count": self.successful_count,
            "completed": self.completed,
            "paused": self.paused,
            "seed": self.seed,
            "member_lineages": dict(self._lineage_by_member),
            "member_generations": dict(self._generation_by_member),
        }
