"""Geração ao vivo: avança a população por rodadas (ticks) e descreve cada quadro para a interface.

Diferente de ``EvolutionCoordinator.run_generation`` (que roda tudo de uma vez), aqui a
interface pede ``advance(n)`` e recebe, a cada chamada:

- a posição, o estado e a pontuação de cada indivíduo;
- o trecho percorrido nessa chamada (para desenhar a trilha);
- as linhas do chat, **somente com informação relevante** (descobertas inéditas, itens,
  portas, alertas, chegada, morte, fim de vida e de geração).

Quando o último indivíduo termina, a geração é finalizada (avaliação, seleção,
reprodução, checkpoint) e o resultado do ciclo acompanha o quadro.

O módulo não importa código de interface.
"""

from __future__ import annotations

from collections import deque
from contextlib import nullcontext
import base64
import pickle
from time import monotonic
from typing import Any

from neural_link_game.engine.events import (
    AccessClass,
    WorldEvent,
    issue_evaluator_authorization,
)
from neural_link_game.core.hard_memory_limit import apply_hard_memory_limit, release_hard_memory_limit
from neural_link_game.core.memory_usage import process_resident_memory_bytes
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.rectangle_movement import DifferentialDriveMovement
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.evolution.coordinator import EvolutionCoordinator, EvolutionCycleResult
from neural_link_game.evolution.population import Population, PopulationMember
from neural_link_game.evolution.experiment_lifecycle import (
    BirthScheduler, ExperimentDuration, TemporalPopulationRunner,
)
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.lifecycle_state_repository import LifecycleStateRepository

CHAT_BUFFER = 300
FRAME_CHAT_LIMIT = 60
FULL_TRAIL_LIMIT = 1500
# Mensagens de descoberta de células são agregadas: aviso na 1ª, na 5ª e a cada 10.
_CELL_MILESTONES = frozenset({1, 5})

_FAILURE_TEXT = {
    "score_floor": "pontuação mínima atingida; vida encerrada",
    "objective_or_agent_failure": "falhou no objetivo",
}


def label_for(index: int) -> str:
    return f"#{index + 1}"


def wire_chat(population: Population, memory: WorldKnowledgeMemory) -> str:
    """Liga o canal de chat coletivo aos indivíduos da geração; devolve o ``map_id``."""
    phase = population.members[0].episode.phase
    map_id = f"{phase.phase_id}:revision:{phase.revision}"
    cursor = memory.latest_message_id(map_id=map_id)
    for member in population.members:
        episode = member.episode
        episode.world_knowledge_memory = memory
        episode.spatial_map_id = map_id
        episode.collective_publish_enabled = True
        # Com a decisão por chat ligada o indivíduo precisa receber as ofertas para decidir;
        # sem ela o chat só alimenta a tela (recebimento desligado).
        episode.collective_receive_mode = (
            "continuous" if episode.spatial_chat_decision_enabled else "off"
        )
        episode._collective_message_cursor = cursor
        # O ponto de nascimento já é conhecido do indivíduo; não rende descoberta.
        spawn = episode.spawn_position
        cell = (int(spawn.x // 1), int(spawn.y // 1))
        episode._record_spatial_visit(cell, cell)
    return map_id


class LiveRun:
    """Uma geração em andamento, avançada rodada a rodada."""

    def __init__(
        self,
        coordinator: EvolutionCoordinator,
        population: Population,
        memory: WorldKnowledgeMemory,
        *,
        seed: int,
    ) -> None:
        self.coordinator = coordinator
        self.population = population
        self.seed = seed
        self.generation = population.generation
        # Papel de avaliador (módulo 23): o LiveRun é o operador ao vivo —
        # emite a sua própria capability para os coletores por membro
        # (assinatura {PUBLIC, INDIVIDUAL, RESTRICTED}).
        self._evaluator_authorization = issue_evaluator_authorization()
        self.ticks = 0
        self.finished = False
        self.cycle: EvolutionCycleResult | None = None
        self._started = 0.0
        self._peak_observed_memory_bytes: int | None = None
        self._hard_memory_handle = None
        self._seq = 0
        self._chat: deque[dict[str, Any]] = deque(maxlen=CHAT_BUFFER)
        self._pending: list[tuple[str, WorldEvent]] = []
        self._handlers: list[tuple[Any, Any]] = []
        self._labels = {
            member.member_id: label_for(index) for index, member in enumerate(population.members)
        }
        self._new_cells = {member.member_id: 0 for member in population.members}
        self._last_status = {member.member_id: member.status for member in population.members}
        self._interactions = 0
        self.memory = memory
        self.map_id = ""
        self._chat_cursor = 0

        coordinator.begin_generation(population, seed=seed)
        try:
            self.map_id = wire_chat(population, memory)
            self._chat_cursor = memory.latest_message_id(map_id=self.map_id)
            self._attach_collectors()
            budget = coordinator.execution_budget
            if budget is not None and budget.hard_memory_limit_bytes is not None:
                self._hard_memory_handle = apply_hard_memory_limit(budget.hard_memory_limit_bytes)
            self.runner = coordinator.create_runner(population)
            self._started = monotonic()
        except Exception as exc:
            coordinator.fail_generation(population, exc)
            self._detach_collectors()
            self._release_hard_memory_limit()
            raise
        self._say(
            None, "sistema",
            f"Geração {self.generation} começou com {population.size} indivíduo(s).",
        )

    # ------------------------------------------------------------------ eventos
    def _attach_collectors(self) -> None:
        for member in self.population.members:
            member_id = member.member_id

            def collect(event: WorldEvent, member_id: str = member_id) -> None:
                self._pending.append((member_id, event))

            bus = member.episode.world.events
            # Visão do operador: digere discovery.* (INDIVIDUAL) e
            # entity.died (RESTRICTED) do próprio membro. Eventos
            # MISSION_SECRET (objetivos, goal.reached, phase.won) e DEBUG
            # não são digeridos e não são recebidos.
            # Módulo 23: a assinatura acima de PUBLIC exige a capability
            # do avaliador — o LiveRun é o operador e a emite na construção.
            # Módulo 27 (C-1): o coletor declara o seu membro — só
            # recebe o conteúdo INDIVIDUAL desse membro, mesmo que um dia
            # o mesmo handler seja assinado noutro bus.
            bus.subscribe("*", collect, allowed_access={
                AccessClass.PUBLIC, AccessClass.INDIVIDUAL, AccessClass.RESTRICTED,
            }, authorization=self._evaluator_authorization,
                recipient_id=member_id)
            self._handlers.append((bus, collect))

    def _detach_collectors(self) -> None:
        for bus, handler in self._handlers:
            bus.unsubscribe("*", handler)
        self._handlers.clear()

    # ------------------------------------------------------------------ chat
    def _say(self, member_id: str | None, kind: str, text: str, *, tick: int | None = None) -> dict[str, Any]:
        self._seq += 1
        line = {
            "seq": self._seq,
            "tick": self.ticks if tick is None else tick,
            "who": self._labels.get(member_id, "sistema") if member_id else "sistema",
            "member_id": member_id,
            "kind": kind,
            "text": text,
        }
        self._chat.append(line)
        return line

    def _digest_events(self) -> list[dict[str, Any]]:
        lines: list[dict[str, Any]] = []
        pending, self._pending = self._pending, []
        for member_id, event in pending:
            payload = event.payload
            if payload.get("individual_id") not in (None, member_id) and event.name.startswith("discovery."):
                continue
            if event.name == "discovery.new" and payload.get("individual_id") == member_id:
                discovery_id = str(payload.get("discovery_id", ""))
                # Módulo 21: o bus carrega a identidade espacial como
                # referência opaca ("cell-discovery:<digest>") — o tipo
                # vem no campo explícito "discovery_kind" (com fallback
                # ao particionamento do id, para eventos legados).
                kind = str(payload.get("discovery_kind") or "") or discovery_id.partition(":")[0]
                _, _, rest = discovery_id.partition(":")
                if kind == "spatial-cell":
                    count = self._new_cells[member_id] = self._new_cells[member_id] + 1
                    if count in _CELL_MILESTONES or count % 10 == 0:
                        lines.append(self._say(
                            member_id, "descoberta",
                            f"{count} célula(s) inédita(s) mapeada(s) por mim; avisei a todos.",
                            tick=event.tick,
                        ))
                    continue
                target = rest.rsplit(":", 1)[-1] if rest else discovery_id
                text = {
                    "item-collected": f"Peguei o item “{target}”. Ninguém tinha feito isso antes.",
                    "door-opened": f"Abri a porta “{target}”. Descoberta inédita.",
                    "entity-activated": f"Ativei “{target}”. Descoberta inédita.",
                    "objective-completion": f"Objetivo “{target}” cumprido pela primeira vez.",
                    "phase-solution": "Encontrei a solução da fase!",
                }.get(kind)
                if text is not None:
                    self._interactions += 1
                    lines.append(self._say(member_id, "descoberta", text, tick=event.tick))
            elif event.name == "entity.died" and payload.get("entity_id") == member_id:
                lines.append(self._say(member_id, "morte", "Morri.", tick=event.tick))
        return lines

    def _digest_status(self) -> list[dict[str, Any]]:
        lines: list[dict[str, Any]] = []
        for member in self.population.members:
            member_id = member.member_id
            status = member.status
            if status == self._last_status[member_id]:
                continue
            self._last_status[member_id] = status
            episode = member.episode
            score = episode.score_tracker.score
            tick = episode.world.tick
            if status == "success":
                text = f"Cheguei ao destino em {tick} rodadas (pontuação {score})."
                lines.append(self._say(member_id, "chegada", text, tick=tick))
            elif status == "timeout":
                lines.append(self._say(
                    member_id, "fim", f"Tempo esgotado após {tick} rodadas (pontuação {score}).", tick=tick,
                ))
            elif status in {"failure", "dead"}:
                reason = _FAILURE_TEXT.get(episode.reason or "", "vida encerrada")
                lines.append(self._say(
                    member_id, "fim", f"Fora da corrida: {reason} (pontuação {score}).", tick=tick,
                ))
        return lines

    def _digest_chat_messages(self) -> list[dict[str, Any]]:
        """Alertas que os indivíduos publicam no canal coletivo (só os que mudam o comportamento)."""
        lines: list[dict[str, Any]] = []
        # Módulo 24: o digest do operador lê como "operator" — só o que
        # é transmitido PUBLIC (os alertas do canal coletivo). Mensagens
        # INDIVIDUAL alheias e linhas legadas não chegam aqui.
        messages = self.memory.read_all_messages(
            map_id=self.map_id, reader_id="operator",
            after_message_id=self._chat_cursor, limit=500,
        )
        for message in messages:
            self._chat_cursor = max(self._chat_cursor, int(message["message_id"]))
            sender = message["sender_id"]
            if sender not in self._labels:
                continue
            payload = message["payload"]
            kind = message["message_type"]
            if kind == "repeated-cell-warning":
                cell_ref = str(payload.get("cell_ref") or "referência indisponível")
                lines.append(self._say(
                    sender, "alerta",
                    f"Alerta a todos: repetição na célula identificada por {cell_ref[:8]}; "
                    f"{payload.get('penalty')} pts. Evitem insistir no mesmo local.",
                    tick=int(message["tick"]),
                ))
            elif kind == "inactivity-warning":
                lines.append(self._say(
                    sender, "alerta",
                    f"Alerta a todos: parado {payload.get('stationary_steps')} rodadas; "
                    f"{payload.get('penalty')} pts. Fiquem em movimento.",
                    tick=int(message["tick"]),
                ))
        return lines

    # ------------------------------------------------------------------ avanço
    def _round_scope(self):
        round_scope = getattr(self.memory, "round", None)
        return round_scope() if callable(round_scope) else nullcontext()

    def advance(self, steps: int) -> dict[str, Any]:
        if self.finished:
            raise RuntimeError("A geração ao vivo já terminou.")
        trails: dict[str, list[list[float]]] = {}
        new_lines: list[dict[str, Any]] = []
        advanced = 0
        if self.ticks == 0:
            # Primeiro quadro: o trecho começa no ponto de partida de cada indivíduo.
            for member in self.population.members:
                start = member.episode.trajectory[0]
                trails[member.member_id] = [[round(start.x, 3), round(start.y, 3)]]
            new_lines.extend(list(self._chat))
        try:
            for _ in range(steps):
                self._check_execution_budget()
                active = self.population.active_members
                if not active:
                    break
                # Uma transação por rodada: passos dos indivíduos e leitura do chat juntos.
                with self._round_scope():
                    self.runner.step_all()
                    self.ticks += 1
                    advanced += 1
                    for member in active:
                        position = member.episode.agent.transform.position
                        trails.setdefault(member.member_id, []).append(
                            [round(position.x, 3), round(position.y, 3)]
                        )
                    new_lines.extend(self._digest_events())
                    new_lines.extend(self._digest_status())
                    new_lines.extend(self._digest_chat_messages())
                self._check_execution_budget()
            if not self.population.active_members:
                self._finish(new_lines)
        except MemoryError as exc:
            self.coordinator.fail_generation(self.population, exc)
            self.abort()
            raise TimeoutError("Limite rígido de memória atingido durante a geração ao vivo.") from exc
        except Exception as exc:
            self.coordinator.fail_generation(self.population, exc)
            self.abort()
            raise
        return self._frame(trails=trails, chat=new_lines, advanced=advanced, full=False)

    def _check_execution_budget(self) -> None:
        budget = self.coordinator.execution_budget
        if budget is None:
            return
        has_active_members = bool(self.population.active_members)
        if has_active_members and budget.max_population_steps is not None and self.ticks >= budget.max_population_steps:
            raise TimeoutError("Limite max_population_steps atingido antes do fim da geração.")
        if has_active_members and budget.max_wall_seconds is not None and monotonic() - self._started >= budget.max_wall_seconds:
            raise TimeoutError("Limite max_wall_seconds atingido antes do fim da geração.")
        if budget.max_memory_bytes is not None:
            memory_bytes = process_resident_memory_bytes()
            if memory_bytes is None:
                raise RuntimeError("Medição de memória do processo indisponível neste aparelho.")
            self._peak_observed_memory_bytes = max(self._peak_observed_memory_bytes or 0, memory_bytes)
            if memory_bytes > budget.max_memory_bytes:
                raise TimeoutError("Limite max_memory_bytes excedido antes do fim da geração.")

    def _release_hard_memory_limit(self) -> None:
        if self._hard_memory_handle is not None:
            release_hard_memory_limit(self._hard_memory_handle)
            self._hard_memory_handle = None

    def _finish(self, new_lines: list[dict[str, Any]]) -> None:
        hard_memory_limit = (
            {
                "mechanism": self._hard_memory_handle.mechanism,
                "limit_bytes": self._hard_memory_handle.limit_bytes,
            }
            if self._hard_memory_handle is not None else None
        )
        self._release_hard_memory_limit()
        summary = self.population.summary()
        summary.update({
            "population_steps": self.ticks,
            "all_finished": True,
            "elapsed_seconds": monotonic() - self._started,
            "peak_observed_memory_bytes": self._peak_observed_memory_bytes,
            "hard_memory_limit": hard_memory_limit,
            "budget_exceeded": False,
            "stop_reason": "all_finished",
        })
        self._detach_collectors()
        self.runner.close()
        self.cycle = self.coordinator.complete_generation(
            self.population, summary, seed=self.seed
        )
        report = self.cycle.report
        arrived = sum(member.status == "success" for member in self.population.members)
        new_lines.append(self._say(
            None, "sistema",
            f"Geração {self.generation} concluída: {arrived}/{self.population.size} chegaram; "
            f"melhor pontuação {report.best_score:.0f}. Próxima geração pronta.",
        ))
        self.finished = True

    def abort(self) -> None:
        self._detach_collectors()
        try:
            self.runner.close()
        except Exception:  # fechamento de melhor esforço
            pass
        self._release_hard_memory_limit()
        self.finished = True

    # ------------------------------------------------------------------ descrição
    def snapshot(self) -> dict[str, Any]:
        """Quadro completo (trilhas inteiras e chat recente) para retomar a tela."""
        trails: dict[str, list[list[float]]] = {}
        for member in self.population.members:
            points = member.episode.trajectory[-FULL_TRAIL_LIMIT:]
            trails[member.member_id] = [[round(p.x, 3), round(p.y, 3)] for p in points]
        return self._frame(
            trails=trails, chat=list(self._chat)[-FRAME_CHAT_LIMIT:], advanced=0, full=True
        )

    def _member_view(self, index: int, member: PopulationMember) -> dict[str, Any]:
        position = member.episode.agent.transform.position
        episode = member.episode
        directional = episode.agent.components.try_get(DirectionalMovement)
        differential = episode.agent.components.try_get(DifferentialDriveMovement)
        movement_speed = (
            directional.max_speed if directional is not None
            else differential.max_wheel_speed if differential is not None
            else None
        )
        physics_body = episode.agent.components.try_get(PhysicsBody)
        agent_contacts = tuple(
            contact for contact in episode.physics.last_contacts
            if contact.entity_a == episode.agent_id or contact.entity_b == episode.agent_id
        )
        last_action = episode.last_action
        last_displacement = episode.last_displacement
        action_magnitude = (
            sum(value * value for value in last_action) ** 0.5
            if last_action is not None else None
        )
        displacement_magnitude = (
            sum(value * value for value in last_displacement) ** 0.5
            if last_displacement is not None else None
        )
        stationary_cause = "not_observed"
        if displacement_magnitude is not None:
            if displacement_magnitude > 1e-6:
                stationary_cause = "moving"
            elif action_magnitude is not None and action_magnitude <= 1e-8:
                stationary_cause = "zero_action"
            elif agent_contacts:
                stationary_cause = "collision_blocked"
            else:
                stationary_cause = "no_displacement"
        return {
            "id": member.member_id,
            "label": label_for(index),
            "x": round(position.x, 3),
            "y": round(position.y, 3),
            "status": member.status,
            "score": episode.score_tracker.score,
            "known_cells": len(episode.individual_map),
            "steps": episode.world.tick,
            "movement_mode": (
                "directional" if directional is not None
                else "differential" if differential is not None
                else None
            ),
            "effective_movement_speed": (
                round(movement_speed, 6) if movement_speed is not None else None
            ),
            "velocity": (
                [round(physics_body.velocity.x, 6), round(physics_body.velocity.y, 6)]
                if physics_body is not None else None
            ),
            "collision_contacts": [
                {
                    "other_entity_id": (
                        contact.entity_b if contact.entity_a == episode.agent_id
                        else contact.entity_a
                    ),
                    "cause": contact.cause,
                    "penetration": round(contact.penetration, 6),
                }
                for contact in agent_contacts
            ],
            "movement_blocked_by_contact": (
                action_magnitude is not None
                and action_magnitude > 1e-8
                and displacement_magnitude is not None
                and displacement_magnitude <= 1e-6
                and bool(agent_contacts)
            ),
            "stationary_cause": stationary_cause,
            "inactivity_penalty_applied": episode._stationary_penalty_applied,
            "penalty_regime": episode._penalty_regime,
            "life_policy": (
                {
                    "max_steps": episode.life_policy.max_steps,
                    "minimum_score": episode.life_policy.minimum_score,
                }
                if episode.life_policy is not None else None
            ),
            "episode_reason": episode.reason,
            "observation_norm": (
                round(episode.last_observation_norm, 6)
                if episode.last_observation_norm is not None else None
            ),
            "neural_action": (
                list(episode.last_neural_action)
                if episode.last_neural_action is not None else None
            ),
            "memory_action_source": (
                episode.last_memory_decision.get("source")
                if episode.last_memory_decision is not None else None
            ),
            "memory_action_record_id": (
                episode.last_memory_decision.get("record_id")
                if episode.last_memory_decision is not None else None
            ),
            "last_action": list(episode.last_action) if episode.last_action is not None else None,
            "last_action_magnitude": (
                round(action_magnitude, 6) if action_magnitude is not None else None
            ),
            "last_displacement": (
                [round(value, 6) for value in episode.last_displacement]
                if episode.last_displacement is not None else None
            ),
            "stationary_steps": episode._stationary_steps,
        }

    def _frame(
        self, *, trails: dict[str, list[list[float]]], chat: list[dict[str, Any]],
        advanced: int, full: bool,
    ) -> dict[str, Any]:
        members = [self._member_view(i, m) for i, m in enumerate(self.population.members)]
        return {
            "generation": self.generation,
            "tick": self.ticks,
            "advanced": advanced,
            "full": full,
            "generation_finished": self.finished,
            "members": members,
            "trails": trails,
            "chat": chat[-FRAME_CHAT_LIMIT:],
            "totals": {
                "new_cells": sum(self._new_cells.values()),
                "interactions": self._interactions,
                "active": len(self.population.active_members),
            },
            "storage": self._storage_stats(),
        }

    def _storage_stats(self) -> dict[str, Any] | None:
        stats = getattr(self.memory, "stats", None)
        return stats() if callable(stats) else None


class TemporalLiveRun(LiveRun):
    """Execução ao vivo com relógio global e nascimentos escalonados."""

    def __init__(
        self,
        coordinator: EvolutionCoordinator,
        population: Population,
        memory: WorldKnowledgeMemory,
        *,
        seed: int,
        duration: ExperimentDuration,
        state_path: str | None = None,
        # G5: cadência fixa de nascimento (REGRAS_DO_PROJETO.md §8.3).
        # Só vale para um scheduler novo; na retomada, o scheduler salvo
        # (que já carrega o birth_interval) tem precedência.
        birth_interval: int = 5,
    ) -> None:
        self.coordinator = coordinator
        self.population = population
        self.seed = seed
        self.birth_interval = birth_interval
        self.generation = population.generation
        self.ticks = 0
        self.finished = False
        self.cycle = None
        self.memory = memory
        # Papel de avaliador (módulo 23): como o __init__ não chama
        # super(), a capability é emitida aqui também (ver LiveRun).
        self._evaluator_authorization = issue_evaluator_authorization()
        self.state_repository = LifecycleStateRepository(state_path) if state_path is not None else None
        self._chat = deque(maxlen=CHAT_BUFFER)
        self._labels = {member.member_id: label_for(i) for i, member in enumerate(population.members)}
        self._new_cells = {member.member_id: 0 for member in population.members}
        self._interactions = 0
        self._started = monotonic()
        saved_state = self.state_repository.load() if self.state_repository is not None else None
        # Um snapshot lifecycle já representa uma geração em andamento. Marcar o
        # checkpoint como já emitido evita que a preparação de runtime tente salvar
        # a população parcial como se fosse o início da geração.
        if saved_state is not None and saved_state.get("population_pickle"):
            coordinator._checkpointed_generation = population.generation
        coordinator.begin_generation(population, seed=seed)
        wire_chat(population, memory)
        self.runner = coordinator.create_runner(population)
        scheduler = BirthScheduler.from_dict(saved_state["scheduler"]) if saved_state and "scheduler" in saved_state else BirthScheduler.initial(population.size, birth_interval=birth_interval)
        self.lifecycle = TemporalPopulationRunner(
            population,
            scheduler=scheduler,
            breeder=coordinator.breeder,
            duration=duration,
            runner=self.runner,
            seed=seed,
            restored_state=saved_state,
        )
        self._persist_lifecycle()

    def _persist_lifecycle(self) -> None:
        if self.state_repository is not None:
            state = self.lifecycle.to_dict()
            runtime_fields = (
                "discovery_classifier", "discovery_validation_checker",
                "collective_memory", "world_knowledge_memory",
            )
            detached: list[tuple[Any, str, Any]] = []
            try:
                for member in self.population.members:
                    episode = member.episode
                    for field_name in runtime_fields:
                        value = getattr(episode, field_name, None)
                        detached.append((episode, field_name, value))
                        setattr(episode, field_name, None)
                snapshot = pickle.dumps(self.population, protocol=pickle.HIGHEST_PROTOCOL)
            finally:
                for episode, field_name, value in detached:
                    setattr(episode, field_name, value)
            state["population_pickle"] = base64.b64encode(
                snapshot
            ).decode("ascii")
            self.state_repository.save(state)

    def advance(self, steps: int) -> dict[str, Any]:
        if self.finished:
            raise RuntimeError("A execução temporal já terminou.")
        trails: dict[str, list[list[float]]] = {}
        advanced = 0
        for _ in range(steps):
            before = {m.member_id: len(m.episode.trajectory) for m in self.population.members}
            self.lifecycle.step()
            self._persist_lifecycle()
            advanced += 1
            self.ticks = self.lifecycle.scheduler.global_tick
            for member in self.population.members:
                points = member.episode.trajectory[before.get(member.member_id, 0):]
                trails[member.member_id] = [[round(p.x, 3), round(p.y, 3)] for p in points]
            if self.lifecycle.completed:
                self.finished = True
                break
        return self._frame(trails=trails, chat=[], advanced=advanced, full=False)

    def snapshot(self) -> dict[str, Any]:
        trails = {
            member.member_id: [[round(p.x, 3), round(p.y, 3)] for p in member.episode.trajectory[-FULL_TRAIL_LIMIT:]]
            for member in self.population.members
        }
        return self._frame(trails=trails, chat=[], advanced=0, full=True)

    def abort(self) -> None:
        self.lifecycle.pause()
        self._persist_lifecycle()
        self.runner.close()
        self.finished = True
