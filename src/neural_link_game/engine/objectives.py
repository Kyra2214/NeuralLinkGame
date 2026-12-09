"""Execução de objetivos e sessão manual sem população neural."""

from math import hypot, isfinite
from typing import Any

from neural_link_game.core.coordinates import Vector2
from neural_link_game.domain.body import CircleVisual
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.interactions import Carryable, Collectible, DoorState, Inventory
from neural_link_game.domain.objectives import (
    ObjectiveDefinition,
    ObjectiveGraph,
    ObjectiveKind,
    ObjectiveStatus,
)
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.scenario_components import ScenarioState, ScenarioStateComponent
from neural_link_game.domain.zones import CircularZone
from neural_link_game.cooperation.team import SharedObjectiveBoard
from neural_link_game.engine.carry import CarrySystem
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.engine.spatial_grid import world_to_grid_cell
from neural_link_game.engine.events import AccessClass, EvaluatorAuthorization
from neural_link_game.engine.world import World


# Autorização do avaliador de objetivos (módulo 17): o ObjectiveSystem
# DECIDE o sucesso da missão — falha a fase em ``entity.died``,
# avalia AVOID em ``collision.resolved`` (conteúdo MISSION_SECRET pelo
# vetor ``"normal"``) e casa condições de evento de qualquer nome
# (inclusive ``goal.reached``, declarado MISSION_SECRET). É função do
# avaliador, não entrada do indivíduo: a decisão sai como estado da
# fase (``"won"``/``"failed"``) e escore, nunca como conteúdo de
# evento. Autorização completa declarada em cada ponto de leitura —
# o mesmo padrão do runner (``episode.py``) e do recorder (módulo 16).
_EVALUATOR_ACCESS = frozenset(AccessClass)


# Tolerância numérica do toque (Fase A, forense 12×12 módulo 04): a física
# separa agente e item até exatamente ``r1 + r2`` em float64, e o resíduo
# (±2 ULP — ex.: 0.7000000000000002 para 0,5 + 0,2) decidia a coleta pela
# direção de aproximação (ortogonal falhava 2.000/2.000; diagonal 45°
# coletava). 1e-9 cobre o erro de arredondamento com folga (~5.000×) e
# continua ordens de magnitude abaixo de qualquer distância de jogo
# (passo 0,1/tick, parede >= 1,0 unidade): não permite coleta através de
# obstáculo, fora do alcance real, através de parede nem de objeto
# inacessível — só absorve o ruído float64 do limite exato.
_TOUCH_EPSILON = 1e-9


class ObjectiveSystem:
    def __init__(
        self, graph: ObjectiveGraph, agent_entity_id: str, *,
        shared_objective_board: SharedObjectiveBoard | None = None,
        member_id: str | None = None,
        claim_lease_ticks: int = 60,
        authorization: EvaluatorAuthorization | None = None,
    ) -> None:
        if not agent_entity_id:
            raise ValueError("agent_entity_id não pode ser vazio.")
        self.graph = graph
        self.agent_entity_id = agent_entity_id
        self.shared_objective_board = shared_objective_board
        self.member_id = member_id or agent_entity_id
        # Capability do avaliador (módulo 23): sem ela, o sistema não
        # assina MISSION_SECRET (``objective.*``/``phase.won``) nem lê
        # eventos inteiros acima de PUBLIC — o runner a entrega na
        # construção; construído sem ela, o sistema só publica
        # PUBLIC/INDIVIDUAL/RESTRICTED e lê visões redigidas.
        self._authorization = authorization
        if isinstance(claim_lease_ticks, bool) or not isinstance(claim_lease_ticks, int) or claim_lease_ticks < 1:
            raise ValueError("claim_lease_ticks deve ser inteiro positivo.")
        self.claim_lease_ticks = claim_lease_ticks
        if shared_objective_board is not None:
            objective_ids = {item.objective_id for item in graph.objectives}
            if not objective_ids.issubset(set(shared_objective_board.objectives)):
                raise ValueError("Quadro compartilhado não contém todos os objetivos da fase.")
        self.statuses = {
            objective.objective_id: ObjectiveStatus.PENDING
            for objective in graph.objectives
        }
        self.elapsed: dict[str, float] = {
            objective.objective_id: 0.0
            for objective in graph.objectives
        }
        self.phase_state = "running"
        self.total_elapsed = 0.0

    def update(self, world: World, delta_seconds: float) -> None:
        if self.phase_state != "running":
            return
        if not isfinite(delta_seconds) or delta_seconds < 0:
            raise ValueError("delta_seconds deve ser finito e não negativo.")
        self.total_elapsed += delta_seconds

        if any(
            event.name == "entity.died"
            and event.payload.get("entity_id") == self.agent_entity_id
            for event in world.recent_events_for(_EVALUATOR_ACCESS, authorization=self._authorization)
        ):
            self._fail(world, "agent_died")
            return

        try:
            agent = world.get_entity(self.agent_entity_id)
        except KeyError:
            self._fail(world, "agent_missing")
            return
        if not agent.enabled:
            self._fail(world, "agent_disabled")
            return

        by_id = {item.objective_id: item for item in self.graph.objectives}
        for objective in self.graph.objectives:
            objective_id = objective.objective_id
            status = self.statuses[objective_id]
            if self.shared_objective_board is not None and self.shared_objective_board.is_completed(objective_id):
                self.statuses[objective_id] = ObjectiveStatus.COMPLETED
                continue
            if status in {ObjectiveStatus.COMPLETED, ObjectiveStatus.FAILED}:
                continue
            if not all(
                self.statuses.get(required) == ObjectiveStatus.COMPLETED
                or (
                    self.shared_objective_board is not None
                    and self.shared_objective_board.is_completed(required)
                )
                for required in objective.prerequisites
            ):
                continue

            if self.shared_objective_board is not None:
                claimed = self.shared_objective_board.claim(
                    objective_id, self.member_id, tick=world.tick,
                    lease_ticks=self.claim_lease_ticks,
                )
                if not claimed:
                    continue
            if status == ObjectiveStatus.PENDING:
                if not self._conditions_match(world, agent, objective.preconditions, objective.precondition_mode):
                    if self.shared_objective_board is not None:
                        self.shared_objective_board.release(objective_id, self.member_id)
                    continue
                self.statuses[objective_id] = ObjectiveStatus.ACTIVE
                world.emit_event(
                    "objective.started",
                    {"objective_id": objective.objective_id, "agent_id": self.agent_entity_id},
                    access_class=AccessClass.MISSION_SECRET,
                    authorization=self._authorization,
                )

            result = self._evaluate_objective(world, agent, objective, delta_seconds)
            if result is False:
                if self.shared_objective_board is not None:
                    self.statuses[objective_id] = ObjectiveStatus.PENDING
                    self.shared_objective_board.release(objective_id, self.member_id)
                    world.emit_event(
                        "objective.attempt_failed",
                        {"objective_id": objective_id, "agent_id": self.agent_entity_id},
                        access_class=AccessClass.MISSION_SECRET,
                        authorization=self._authorization,
                    )
                else:
                    self.statuses[objective_id] = ObjectiveStatus.FAILED
                    world.emit_event(
                        "objective.failed",
                        {"objective_id": objective_id, "agent_id": self.agent_entity_id},
                        access_class=AccessClass.MISSION_SECRET,
                        authorization=self._authorization,
                    )
            elif result is True and self._conditions_match(
                world, agent, objective.postconditions, objective.postcondition_mode
            ):
                if (
                    self.shared_objective_board is None
                    or self.shared_objective_board.complete(
                        objective_id, self.member_id, tick=world.tick
                    )
                ):
                    self.statuses[objective_id] = ObjectiveStatus.COMPLETED
                    world.emit_event(
                        "objective.completed",
                        {"objective_id": objective_id, "agent_id": self.agent_entity_id},
                        access_class=AccessClass.MISSION_SECRET,
                        authorization=self._authorization,
                    )
                elif self.shared_objective_board.is_completed(objective_id):
                    self.statuses[objective_id] = ObjectiveStatus.COMPLETED
                else:
                    self.statuses[objective_id] = ObjectiveStatus.PENDING

        if self._graph_completed():
            self.phase_state = "won"
            world.emit_event(
                "phase.won",
                {"agent_id": self.agent_entity_id, "elapsed_seconds": self.total_elapsed},
                access_class=AccessClass.MISSION_SECRET,
                authorization=self._authorization,
            )
        elif self._graph_impossible():
            self._fail(world, "objectives_unreachable")

    def finalize_pending_death(self, world: World) -> bool:
        """Finaliza no mesmo tick uma morte do agente emitida neste tick.

        Fase A (forense 12×12, módulo 06 §3.8 — corrida de 1 tick): o
        ``entity.died`` é emitido pelo cenário durante ``scenario.update``
        e só fica visível em ``world.recent_events`` após ``finish_step``
        — ou seja, DEPOIS de ``update`` já ter rodado no tick. Sem esta
        finalização, o episódio fica ``"running"`` para sempre: o membro
        sai de ``active_members`` no mesmo tick (``metrics.deaths > 0``),
        nenhum tick N+1 acontece pelo fluxo oficial e ``complete_generation``
        levanta ``RuntimeError``. O chamador (``EpisodeRunner.step`` /
        ``ManualPhaseSession.step``) invoca isto logo após ``finish_step``.

        A morte é processada uma única vez: depois de ``_fail``,
        ``phase_state`` deixa de ser ``"running"`` e chamadas seguintes
        são não-op. Se a fase já foi vencida no mesmo tick (vitória
        decidida por ``update`` antes da morte ficar visível), a vitória
        é preservada e nada é finalizado aqui.
        """
        if self.phase_state != "running":
            return False
        if any(
            event.name == "entity.died"
            and event.payload.get("entity_id") == self.agent_entity_id
            for event in world.recent_events_for(_EVALUATOR_ACCESS, authorization=self._authorization)
        ):
            self._fail(world, "agent_died")
            return True
        return False

    def attach_shared_board(
        self, board: SharedObjectiveBoard, *, member_id: str | None = None
    ) -> None:
        objective_ids = {item.objective_id for item in self.graph.objectives}
        if not objective_ids.issubset(set(board.objectives)):
            raise ValueError("Quadro compartilhado não contém todos os objetivos da fase.")
        if member_id is not None and not member_id.strip():
            raise ValueError("member_id não pode ser vazio.")
        self.shared_objective_board = board
        if member_id is not None:
            self.member_id = member_id

    def reset(self, world: World | None = None) -> None:
        self.statuses = {
            objective.objective_id: ObjectiveStatus.PENDING
            for objective in self.graph.objectives
        }
        self.elapsed = {objective.objective_id: 0.0 for objective in self.graph.objectives}
        self.phase_state = "running"
        self.total_elapsed = 0.0
        if world is not None:
            world.emit_event(
                "phase.restarted", {"agent_id": self.agent_entity_id},
                access_class=AccessClass.MISSION_SECRET,
                authorization=self._authorization,
            )

    def inspect(self) -> dict[str, Any]:
        return {
            "phase_state": self.phase_state,
            "elapsed_seconds": self.total_elapsed,
            "objectives": {
                objective_id: {
                    "status": status.value,
                    "elapsed_seconds": self.elapsed[objective_id],
                }
                for objective_id, status in self.statuses.items()
            },
        }

    def _evaluate_objective(
        self,
        world: World,
        agent,
        objective: ObjectiveDefinition,
        delta_seconds: float,
    ) -> bool | None:
        kind = objective.kind
        if kind == ObjectiveKind.REACH:
            target = self._get_entity(world, objective.target_entity_id)
            if target is None:
                return False
            return True if self._within_reach(world, agent, objective, target) else None
        if kind == ObjectiveKind.COLLECT:
            target = self._get_entity(world, objective.target_entity_id)
            if target is None:
                return False
            collectible = target.components.try_get(Collectible)
            if collectible is None:
                return False
            if collectible.collected:
                return True
            if self._entities_touch(agent, target):
                collectible.collected = True
                inventory = agent.components.try_get(Inventory)
                if inventory is not None:
                    inventory.add(collectible.item_id)
                target.enabled = False
                world.emit_event(
                    "item.collected",
                    {"agent_id": agent.entity_id, "item_id": target.entity_id, "key_id": collectible.item_id},
                    access_class=AccessClass.MISSION_SECRET,
                    authorization=self._authorization,
                )
                return True
            return None
        if kind == ObjectiveKind.ACTIVATE:
            target = self._get_entity(world, objective.target_entity_id)
            if target is None:
                return False
            door = target.components.try_get(DoorState)
            state = target.components.try_get(ScenarioStateComponent)
            activated = (
                (door is not None and door.is_open)
                or (state is not None and state.state == ScenarioState.COMPLETED)
            )
            return True if activated else None
        if kind == ObjectiveKind.SURVIVE:
            self.elapsed[objective.objective_id] += delta_seconds
            # None = ainda em andamento; False significaria falha e encerraria o objetivo de imediato.
            return True if self.elapsed[objective.objective_id] >= objective.duration_seconds else None
        if kind == ObjectiveKind.ELIMINATE:
            target = self._get_entity(world, objective.target_entity_id)
            if target is None:
                return False
            state = target.components.try_get(ScenarioStateComponent)
            defeated = not target.enabled or (
                state is not None and state.state == ScenarioState.DEFEATED
            )
            return True if defeated else None
        if kind == ObjectiveKind.AVOID:
            target_id = objective.target_entity_id
            for event in world.recent_events_for(_EVALUATOR_ACCESS, authorization=self._authorization):
                involved = {
                    event.payload.get("entity_a"),
                    event.payload.get("entity_b"),
                }
                if (
                    event.name == "collision.resolved"
                    and self.agent_entity_id in involved
                    and target_id in involved
                ):
                    return False
            self.elapsed[objective.objective_id] += delta_seconds
            return True if self.elapsed[objective.objective_id] >= objective.duration_seconds else None
        if kind == ObjectiveKind.TRANSPORT:
            item = self._get_entity(world, objective.target_entity_id)
            destination = self._get_entity(world, objective.destination_entity_id)
            if item is None or destination is None:
                return False
            if not self._within_target(world, item, destination.entity_id):
                return None
            carryable = item.components.try_get(Carryable)
            if carryable is not None and carryable.holder_entity_id == agent.entity_id:
                CarrySystem().drop(world, agent.entity_id)
                # Entregue: evita que a coleta automática pegue o item de volta no tick seguinte.
                carryable.auto_pickup = False
            return True
        return False

    def _conditions_match(self, world, agent, conditions, mode: str) -> bool:
        if not conditions:
            return True
        results = [self._condition_match(world, agent, condition) for condition in conditions]
        return any(results) if mode == "any" else all(results)

    def _condition_match(self, world, agent, condition) -> bool:
        condition_type = condition.condition_type
        if condition_type == "proximity":
            target = self._get_entity(world, condition.target_entity_id)
            if target is None:
                return False
            offset = target.transform.position - agent.transform.position
            # Mesma classe de defeito da coleta (Fase A): o limite exato
            # em float64 decidia pela direção de aproximação.
            return hypot(offset.x, offset.y) <= float(condition.radius) + _TOUCH_EPSILON
        if condition_type == "event":
            return any(
                event.name == condition.event_name
                and (
                    condition.target_entity_id is None
                    or event.payload.get("entity_id") == condition.target_entity_id
                )
                for event in world.recent_events_for(_EVALUATOR_ACCESS, authorization=self._authorization)
            )
        if condition_type == "entity_state":
            target = self._get_entity(world, condition.target_entity_id)
            state = target.components.try_get(ScenarioStateComponent) if target else None
            return state is not None and state.state.value == condition.expected_state
        if condition_type == "item_collected":
            target = self._get_entity(world, condition.target_entity_id)
            collectible = target.components.try_get(Collectible) if target else None
            return collectible is not None and collectible.collected
        if condition_type == "door_open":
            target = self._get_entity(world, condition.target_entity_id)
            door = target.components.try_get(DoorState) if target else None
            return door is not None and door.is_open
        if condition_type == "elapsed_time":
            return self.total_elapsed >= float(condition.duration_seconds or 0)
        if condition_type == "collision":
            return any(
                event.name == "collision.resolved"
                and agent.entity_id in {event.payload.get("entity_a"), event.payload.get("entity_b")}
                for event in world.recent_events_for(_EVALUATOR_ACCESS, authorization=self._authorization)
            )
        if condition_type == "entity_dead":
            target = self._get_entity(world, condition.target_entity_id)
            state = target.components.try_get(ScenarioStateComponent) if target else None
            return target is not None and (
                not target.enabled or (state is not None and state.state == ScenarioState.DEFEATED)
            )
        return False

    def _within_reach(self, world: World, entity, objective: ObjectiveDefinition, target) -> bool:
        """Satisfação de um objetivo REACH, conforme ``objective.reach_mode``.

        Fase E (decisão P2-3, REGRAS §3.3 — "concluir é entrar efetivamente
        em B, não aproximar-se dele"): o modo ``"cell"`` exige o centro do
        agente dentro da célula semântica 1×1 do alvo — a mesma célula que
        o episódio usa para B_FOUND — de modo que vencer implica ter
        entrado na célula de B e a vitória deixa de colidir com a métrica
        de cobertura. O modo ``"radius"`` (padrão) preserva a semântica
        legada: centro dentro de raio_do_alvo + raio_do_agente.
        """
        if objective.reach_mode == "cell":
            target_cell = world_to_grid_cell(
                target.transform.position.x, target.transform.position.y
            )
            entity_cell = world_to_grid_cell(
                entity.transform.position.x, entity.transform.position.y
            )
            return entity_cell == target_cell
        return self._within_target(world, entity, target.entity_id)

    def _within_target(self, world: World, entity, target_id: str | None) -> bool:
        target = self._get_entity(world, target_id)
        if target is None:
            return False
        target_radius = 0.5
        zone = target.components.try_get(CircularZone)
        collider = target.components.try_get(CircleCollider)
        if zone is not None:
            target_radius = zone.radius * max(
                abs(target.transform.scale.x),
                abs(target.transform.scale.y),
            )
        elif collider is not None:
            target_radius = collider.world_radius(target.transform)
        else:
            visual = target.components.try_get(CircleVisual)
            if visual is not None:
                target_radius = visual.world_radius(target.transform)
        offset = target.transform.position - entity.transform.position
        entity_collider = entity.components.try_get(CircleCollider)
        entity_radius = entity_collider.world_radius(entity.transform) if entity_collider else 0.0
        # Fase E: mesma tolerância 1e-9 da coleta (Fase A) no limite exato.
        return hypot(offset.x, offset.y) <= target_radius + entity_radius + _TOUCH_EPSILON

    @staticmethod
    def _entities_touch(first, second) -> bool:
        first_collider = first.components.try_get(CircleCollider)
        second_collider = second.components.try_get(CircleCollider)
        first_radius = first_collider.world_radius(first.transform) if first_collider else 0.35
        second_radius = second_collider.world_radius(second.transform) if second_collider else 0.35
        offset = second.transform.position - first.transform.position
        return hypot(offset.x, offset.y) <= first_radius + second_radius + _TOUCH_EPSILON

    @staticmethod
    def _get_entity(world: World, entity_id: str | None):
        if not entity_id:
            return None
        try:
            # O objetivo é função do avaliador (módulo 20): o alvo pode
            # ser a própria entidade de objetivo — a leitura declara a
            # autorização completa, como as leituras de eventos.
            return world.get_entity_for(entity_id, _EVALUATOR_ACCESS)
        except KeyError:
            return None

    def _graph_completed(self) -> bool:
        grouped_ids = {
            objective_id
            for group in self.graph.groups
            for objective_id in group.objective_ids
        }
        units: list[bool] = []
        for group in self.graph.groups:
            states = [
                self.statuses[item_id] == ObjectiveStatus.COMPLETED
                for item_id in group.objective_ids
            ]
            units.append(all(states) if group.mode == "all" else any(states))
        for objective_id, status in self.statuses.items():
            if objective_id not in grouped_ids:
                units.append(status == ObjectiveStatus.COMPLETED)
        if not units:
            return False
        return all(units) if self.graph.completion_mode == "all" else any(units)


    def _graph_impossible(self) -> bool:
        grouped_ids = {
            objective_id
            for group in self.graph.groups
            for objective_id in group.objective_ids
        }
        units: list[bool] = []
        for group in self.graph.groups:
            states = [self.statuses[item_id] for item_id in group.objective_ids]
            impossible = (
                any(status == ObjectiveStatus.FAILED for status in states)
                if group.mode == "all"
                else all(status == ObjectiveStatus.FAILED for status in states)
            )
            units.append(impossible)
        for objective_id, status in self.statuses.items():
            if objective_id not in grouped_ids:
                units.append(status == ObjectiveStatus.FAILED)
        if not units:
            return False
        return any(units) if self.graph.completion_mode == "all" else all(units)

    def _fail(self, world: World, cause: str) -> None:
        if self.shared_objective_board is not None:
            self.shared_objective_board.release_owner(self.member_id)
        self.phase_state = "failed"
        world.emit_event(
            "phase.failed",
            {"agent_id": self.agent_entity_id, "cause": cause},
            access_class=AccessClass.MISSION_SECRET,
            authorization=self._authorization,
        )


class ManualPhaseSession:
    """Permite testar lógica/objetivos com movimento manual, sem população neural."""

    def __init__(
        self,
        world: World,
        agent_entity_id: str,
        objectives: ObjectiveSystem,
        *,
        fixed_delta_seconds: float = 1.0 / 60.0,
        scenario_system: ScenarioSystem | None = None,
        physics_system: PhysicsSystem | None = None,
        authorization: EvaluatorAuthorization | None = None,
    ) -> None:
        self.world = world
        self.agent_entity_id = agent_entity_id
        self.objectives = objectives
        self.fixed_delta_seconds = fixed_delta_seconds
        self.scenario_system = scenario_system or ScenarioSystem()
        self.physics_system = physics_system
        # Módulo 29 (C4): a sessão manual é do avaliador — o snapshot
        # inicial é integral (o restart repõe o mundo inteiro, incluindo
        # B) e vem de snapshot_for com a capability do chamador. Sem
        # ela, a construção recusa (o snapshot padrão, redigido, não é
        # restaurável).
        self._initial_snapshot = world.snapshot_for(authorization)

    def move_agent(self, position: Vector2) -> None:
        agent = self.world.get_entity(self.agent_entity_id)
        agent.transform = type(agent.transform)(
            position=position,
            rotation_radians=agent.transform.rotation_radians,
            scale=agent.transform.scale,
        )

    def step(self, count: int = 1) -> None:
        if count < 0:
            raise ValueError("count não pode ser negativo.")
        for _ in range(count):
            self.world.begin_step()
            self.scenario_system.update(self.world, self.fixed_delta_seconds)
            if self.physics_system is not None:
                self.physics_system.update(self.world, self.fixed_delta_seconds)
            self.objectives.update(self.world, self.fixed_delta_seconds)
            self.world.finish_step()
            # Fase A: mesma corrida de 1 tick do EpisodeRunner — a morte
            # emitida neste tick só fica visível após finish_step.
            self.objectives.finalize_pending_death(self.world)

    def restart(self) -> None:
        self.world.restore(self._initial_snapshot)
        if self.physics_system is not None:
            self.physics_system.reset()
        self.objectives.reset(self.world)
