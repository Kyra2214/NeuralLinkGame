"""Estado temporal de experimentos e escalonamento determinístico de nascimentos.

A geração temporal deste módulo não é a geração genética usada pelo breeder. Ela
marca a coorte que está viva no relógio global: enquanto houver um membro dessa
coorte vivo, seus substitutos permanecem nela; o nascimento seguinte ao seu último
membro inaugura a coorte temporal seguinte.

Cadência fixa de nascimento (REGRAS_DO_PROJETO.md §8.3, bug G5): o relógio de
cadência ``next_birth_tick`` é o tick mais cedo em que o próximo nascimento pode
ser agendado. Cada enfileiramento reserva um slot — ``scheduled =
max(earliest, next_birth_tick)`` e o relógio avança para ``scheduled +
birth_interval`` — de modo que dois nascimentos consecutivos nunca ficam a
menos de ``birth_interval`` ticks um do outro, seja a fila vazia ou cheia, e
nunca há aglomeração. O nascimento inicial ``i`` pede ``(i-1)*birth_interval``;
a reposição de uma morte no tick ``t`` pede ``t + birth_interval``.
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
        # Estados restaurados/antigos podem trazer o relógio de cadência atrás
        # da fila (ex.: next_birth_tick=0 com pendentes até o tick 20): o
        # relógio nunca pode ficar atrás do último nascimento agendado, senão
        # a próxima reposição aglomeraria com a fila existente.
        if self.pending:
            latest = max(item.scheduled_tick for item in self.pending)
            self.next_birth_tick = max(self.next_birth_tick, latest + self.birth_interval)

    def _reserve_slot(self, earliest: int) -> int:
        """Reserva o próximo slot da cadência fixa e devolve o tick agendado.

        Semântica única (G5): o nascimento acontece no primeiro tick da
        cadência que não seja anterior a ``earliest``; o relógio avança para
        o slot seguinte (``scheduled + birth_interval``). Como o relógio só
        anda para a frente, os ticks agendados são estritamente crescentes:
        dois nascimentos consecutivos ficam sempre a ``birth_interval``
        ticks, sem aglomeração, qualquer que seja o estado da fila.
        """
        scheduled = max(int(earliest), self.next_birth_tick)
        self.next_birth_tick = scheduled + self.birth_interval
        return scheduled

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
            scheduled_tick=self._reserve_slot(scheduled_tick),
            temporal_generation=0,
        ))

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
        pending_same_generation = any(
            item.temporal_generation == generation for item in self.pending
        )
        if self.live_by_generation.get(generation, 0) == 0 and not pending_same_generation:
            replacement_generation = generation + 1
            if generation not in self.completed_generations:
                self.completed_generations.append(generation)
                self.completed_generations.sort()
        scheduled = self._reserve_slot(tick + self.birth_interval)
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
        self._terminal_status_by_member: dict[str, str] = {}
        # Sincroniza nascimentos iniciais já liberados pelo scheduler antes da
        # construção do runner (ex.: scheduler pré-avançado sem restored_state):
        # cada nascimento inicial corresponde a um slot da população-protótipo,
        # na ordem. Sem isto a linhagem do membro inicial nunca é registada e
        # a sua reposição falha com "pai desconhecido" (G7) — era o caso que o
        # antigo fallback silencioso para ``members[0]`` mascarava.
        for event in self.scheduler.born:
            if event.get("parent_id") is not None:
                continue
            if event["lineage_root"] in self._parent_by_lineage:
                continue
            if not self._initial_slots:
                break
            slot = self._initial_slots.pop(0)
            slot.eliminated = False
            slot.temporal_generation = event["temporal_generation"]
            self._lineage_by_member[slot.member_id] = event["lineage_root"]
            self._generation_by_member[slot.member_id] = event["temporal_generation"]
            self._parent_by_lineage[event["lineage_root"]] = slot
        self._release_current_tick()

    def _release_current_tick(
        self, released: tuple[dict[str, Any], ...] | None = None
    ) -> tuple[dict[str, Any], ...]:
        # ``scheduler.advance`` já consome a fila e devolve os nascimentos; quem o
        # chama deve repassá-los aqui, senão eles são registrados e nunca viram membros.
        if released is None:
            released = self.scheduler.release(tick=self.scheduler.global_tick)
        for event in released:
            if event["member_id"] in self._lineage_by_member:
                # G7: o scheduler já consumiu este nascimento — descartá-lo com
                # ``continue`` faria o indivíduo sumir sem erro, log ou
                # re-enfileiramento. Erro alto, nunca perda silenciosa.
                raise ValueError(
                    f"Nascimento duplicado: {event['member_id']} já está registado "
                    f"na linhagem {event['lineage_root']}."
                )
            if event["parent_id"] is None:
                # Nascimento inicial: usa um slot da população-protótipo. O slot
                # só é consumido aqui — nunca por uma reposição (G7: o código
                # antigo fazia ``pop(0)`` antes de saber se havia pai e
                # descartava o slot em silêncio quando o pai existia).
                if not self._initial_slots:
                    raise ValueError(
                        f"Nascimento inicial {event['member_id']} sem slot "
                        "inicial disponível."
                    )
                slot = self._initial_slots.pop(0)
                slot.eliminated = False
                # G4: o nascido inicial leva a coorte do evento; a geração
                # genética continua 0 (a da factory).
                slot.temporal_generation = event["temporal_generation"]
                self._lineage_by_member[slot.member_id] = event["lineage_root"]
                self._generation_by_member[slot.member_id] = event["temporal_generation"]
                self._parent_by_lineage[event["lineage_root"]] = slot
                continue
            parent = self._parent_by_lineage.get(event["lineage_root"])
            if parent is None:
                # G7: sem pai conhecido, gerar do membro 0 seria cruzar
                # linhagens em silêncio. Erro alto, nunca pai substituto mudo.
                raise ValueError(
                    f"Pai desconhecido para a reposição {event['member_id']} "
                    f"(linhagem {event['lineage_root']})."
                )
            # G4: dois campos explícitos — a geração genética do substituto é a
            # do pai + 1 (a genealogia exige progenitor de geração anterior) e
            # a coorte temporal é a do evento. A geração genética da população
            # (``population.generation``) não avança no fluxo temporal; a
            # coorte vive em ``member.temporal_generation`` e em
            # ``population.temporal_generation`` (ver ``summary()``).
            member = self.breeder.breed_replacement(
                parent,
                member_id=event["member_id"],
                brain_id=f"{self.population.population_id}-brain-{event['member_id'].replace('.', '-')}",
                generation=parent.generation + 1,
                temporal_generation=event["temporal_generation"],
                seed=self.seed + event["birth_sequence"],
            )
            self.runner.add_member(member)
            self._lineage_by_member[member.member_id] = event["lineage_root"]
            self._generation_by_member[member.member_id] = event["temporal_generation"]
            self._parent_by_lineage[event["lineage_root"]] = member
        self.population.temporal_generation = max(
            self.population.temporal_generation, self.scheduler.temporal_generation
        )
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
        # Atingir o número de coortes concluídas não pode truncar nascimentos
        # já enfileirados. Drene a fila FIFO antes de encerrar, em qualquer modo.
        return not self.scheduler.pending

    def _observe_finished(self) -> None:
        for member in self.population.members:
            if member.status == "success" and member.member_id not in self._counted_successes:
                self._counted_successes.add(member.member_id)
                self.successful_count += 1
            if member.status in {"dead", "failure", "timeout"} and not member.eliminated:
                lineage = self._lineage_by_member[member.member_id]
                self._parent_by_lineage[lineage] = member
                # O status terminal é capturado aqui: depois de
                # ``eliminated=True``, ``member.status`` passa a "eliminated" e
                # ``episode.status`` nunca é "dead" (a morte só vive em
                # ``score_tracker.metrics.deaths``). A poda (G6) usa este
                # registro para o arquivo do membro.
                self._terminal_status_by_member[member.member_id] = member.status
                self.scheduler.record_death(
                    lineage,
                    member.member_id,
                    tick=self.scheduler.global_tick,
                    birth_generation=self._generation_by_member.get(member.member_id),
                )
                member.eliminated = True

    def _prune_terminated(self) -> tuple[dict[str, Any], ...]:
        """Poda da população os membros terminados que não são mais necessários (G6).

        Um membro terminado só é podado quando a sua linhagem já tem um sucessor
        — isto é, quando ``_parent_by_lineage`` já aponta para outro membro.
        Enquanto a reposição está pendente, o morto continua na população: ele
        é o pai de ``breed_replacement`` e a sua remoção quebraria a retomada
        de um estado salvo nesse intervalo. O histórico não se perde: cada
        membro podado vira um registro leve em ``population.archived_members``
        (identidade, linhagem, gerações, placar final e ticks de nascimento e
        morte) — o objeto pesado (episódio, cérebro, trajetória) é descartado,
        e é ele que fazia o pickle por passo crescer sem limite. Membros com
        ``status == "success"`` nunca são podados aqui: o sucesso no temporal
        não agenda reposição (G3, segurado aguardando a decisão 1), então não
        há sucessor que assuma a linhagem.
        """
        pruned: list[dict[str, Any]] = []
        for member in list(self.population.members):
            if not member.eliminated:
                continue
            lineage = self._lineage_by_member.get(member.member_id)
            if lineage is None:
                continue  # slot inicial ainda não nascido
            if self._parent_by_lineage.get(lineage) is member:
                continue  # reposição pendente: o morto ainda é o pai
            # O registro de nascimento do membro inicial usa o ID hierárquico
            # da linhagem ("1"), não o ID de fábrica do slot — a busca é por
            # member_id primeiro e, só para o inicial, pela linhagem.
            birth_record = next(
                (
                    item
                    for item in self.scheduler.born
                    if item["member_id"] == member.member_id
                ),
                None,
            )
            if birth_record is None:
                birth_record = next(
                    (
                        item
                        for item in self.scheduler.born
                        if item["lineage_root"] == lineage
                        and item["parent_id"] is None
                    ),
                    None,
                )
            birth_tick = (
                birth_record["birth_tick"] if birth_record is not None else None
            )
            death_tick = next(
                (
                    item["tick"]
                    for item in reversed(self.scheduler.deaths)
                    if item["parent_id"] == member.member_id
                ),
                self.scheduler.global_tick,
            )
            record = {
                "member_id": member.member_id,
                "lineage_root": lineage,
                "generation": member.generation,
                "temporal_generation": member.temporal_generation,
                "parent_ids": list(member.parent_ids),
                "birth_tick": birth_tick,
                "death_tick": death_tick,
                "status": self._terminal_status_by_member.get(
                    member.member_id, member.episode.status
                ),
                "score": member.episode.score_tracker.score,
            }
            self.population.archived_members.append(record)
            self.population.members.remove(member)
            codecs = getattr(self.runner, "cooperative_codecs", None)
            if codecs is not None:
                codecs.pop(member.member_id, None)
            pruned.append(record)
        return tuple(pruned)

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
        self._release_current_tick(self.scheduler.advance(1))
        self._prune_terminated()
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
            "archived_members": list(self.population.archived_members),
        }
