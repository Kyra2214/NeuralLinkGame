"""Planejamento individual integrado ao episódio (decisão D8 do plano de consolidação).

O cérebro declara uma intenção por uma saída neural ``plan_mode``. O rumo da
ação define a célula-alvo e o estado do alvo (conhecido ou desconhecido) é
sempre consultado no mapa individual da própria vida. Este módulo não lê o
mapa global, a memória coletiva central nem o objetivo oculto do ambiente.

Combina ``ContextualPlanning`` (janela de 10 passos, replanejamento livre) com
``RepetitionTracker`` (D9) e devolve, por passo, a avaliação e o ``-1`` quando
há dez repetições comprovadas consecutivas.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import hypot
from typing import Any

from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.engine.spatial_grid import MINI_GRID_SUBDIVISIONS
from neural_link_game.evolution.planning import (
    ContextualPlanning,
    PlanEvaluation,
    PlanIntent,
    TargetKnowledge,
)
from neural_link_game.evolution.repetition import (
    RepetitionTracker,
    build_action_assessment,
)

Cell = tuple[int, int]

PLAN_MODE_EXPLORE = "explore"
PLAN_MODE_FREE = "free"
PLAN_MODE_FOLLOW_KNOWN = "follow_known"
PLAN_MODES = (PLAN_MODE_EXPLORE, PLAN_MODE_FREE, PLAN_MODE_FOLLOW_KNOWN)

# Distância (em células) do alvo na direção da ação declarada.
TARGET_LOOKAHEAD = 3
# Abaixo disso o vetor de ação conta como "sem comando de movimento".
MOVEMENT_COMMAND_THRESHOLD = 0.05
# Eventos do mundo que contam como informação nova produzida pelo indivíduo.
_AGENT_ID_EVENTS = {"item.collected": "agent_id"}
_ACTOR_EVENTS = {"door.opened": "actor_entity_id", "entity.activated": "actor_entity_id"}


def decode_plan_mode(value: float) -> str:
    """Converte a saída ``tanh`` em [-1, 1] em um dos três modos.

    [-1, -1/3): explorar; [-1/3, 1/3]: livre; (1/3, 1]: seguir caminho
    conhecido/verificar.
    """
    value = float(value)
    if value != value:
        raise ValueError("plan_mode não pode ser NaN.")
    if value < -1.0 / 3.0:
        return PLAN_MODE_EXPLORE
    if value > 1.0 / 3.0:
        return PLAN_MODE_FOLLOW_KNOWN
    return PLAN_MODE_FREE


def has_movement_command(action: tuple[float, ...]) -> bool:
    return hypot(*action) > MOVEMENT_COMMAND_THRESHOLD


def target_cell(cell: Cell, action: tuple[float, ...]) -> Cell | None:
    """Célula-alvo na direção da ação; ``None`` sem comando de movimento."""
    if not has_movement_command(action):
        return None
    norm = hypot(*action)
    return (
        cell[0] + round(TARGET_LOOKAHEAD * action[0] / norm),
        cell[1] + round(TARGET_LOOKAHEAD * action[1] / norm),
    )


def produced_information(events: Any, agent_id: str) -> bool:
    """Item coletado, porta aberta ou entidade ativada pelo próprio indivíduo."""
    for event in events:
        key = _AGENT_ID_EVENTS.get(event.name) or _ACTOR_EVENTS.get(event.name)
        if key is not None and event.payload.get(key) == agent_id:
            return True
    return False


def _distance(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


@dataclass(slots=True)
class _Target:
    cell: Cell | None = None


class IndividualPlanner:
    """Planejamento e repetição de uma vida, alimentados só pelo mapa individual."""

    def __init__(self, start_cell: Cell, *, penalty: int = -1) -> None:
        self.planning = ContextualPlanning(penalty_per_unproductive_window=penalty)
        self.tracker = RepetitionTracker(start_cell)
        self._target = _Target()
        self._mode: str | None = None
        self._plans_by_mode: Counter[str] = Counter()
        self._reasons: Counter[str] = Counter()
        self._penalty_ticks: list[int] = []
        self._replans = 0

    @property
    def mode(self) -> str | None:
        return self._mode

    @property
    def target(self) -> Cell | None:
        return self._target.cell

    def is_ready_for(self, tick_before: int) -> bool:
        """Há plano vigente cuja próxima ação é a do passo ``tick_before + 1``."""
        plan = self.planning.current_plan
        return (
            plan is not None
            and not self.planning.needs_plan
            and plan.declared_at_step + self.planning.actions_in_plan == tick_before
        )

    def declare(
        self,
        *,
        tick_before: int,
        cell: Cell,
        action: tuple[float, ...],
        mode: str,
        individual_map: IndividualSpatialMap,
        route_waypoint: Cell | None = None,
    ) -> bool:
        """Declara um plano se for preciso; devolve se um novo plano foi declarado.

        Replanejar é livre: novo plano quando a janela acabou, o modo mudou ou
        o alvo foi alcançado. Fora disso, mantém o plano vigente.

        ``route_waypoint`` é a célula semântica do próximo waypoint da rota
        PRÓPRIA do agente (``route_planning``): em modo seguir-conhecido,
        o alvo do plano passa a ser ele — o centro da célula, em
        minicélulas — em vez dos 3 passos à frente na direção da ação.
        Sem rota, vale o alvo heurístico de antes.
        """
        if mode not in PLAN_MODES:
            raise ValueError(f"modo de plano inválido: {mode!r}.")
        keep = (
            self.is_ready_for(tick_before)
            and mode == self._mode
            and self._target.cell != cell
        )
        if keep:
            return False
        if route_waypoint is not None:
            target = (
                route_waypoint[0] * MINI_GRID_SUBDIVISIONS + MINI_GRID_SUBDIVISIONS // 2,
                route_waypoint[1] * MINI_GRID_SUBDIVISIONS + MINI_GRID_SUBDIVISIONS // 2,
            )
        else:
            target = target_cell(cell, action) if mode != PLAN_MODE_FREE else None
        if target is None:
            intent = PlanIntent(purpose=mode, declared_at_step=tick_before)
        else:
            known = individual_map.knows(target)
            evidence = (
                (f"individual-map:cell:{target[0]}:{target[1]}",)
                if known and mode == PLAN_MODE_FOLLOW_KNOWN
                else ()
            )
            intent = PlanIntent(
                purpose=mode,
                declared_at_step=tick_before,
                target_ref=f"cell:{target[0]}:{target[1]}",
                target_knowledge=TargetKnowledge.KNOWN if known else TargetKnowledge.UNKNOWN,
                evidence_refs=evidence,
            )
        if self.planning.current_plan is not None:
            self._replans += 1
        self.planning.declare_plan(intent)
        self._target.cell = target
        self._mode = mode
        self._plans_by_mode[mode] += 1
        return True

    def assess(
        self,
        *,
        tick: int,
        cell_before: Cell,
        cell_after: Cell,
        action: tuple[float, ...],
        novel_for_individual: bool,
        produced_new_information: bool,
        individual_map: IndividualSpatialMap,
    ) -> PlanEvaluation:
        """Avalia o passo ``tick`` com o conhecimento do momento."""
        plan = self.planning.current_plan
        assert plan is not None
        target = self._target.cell
        closer = (
            target is not None
            and cell_after != cell_before
            and _distance(cell_after, target) < _distance(cell_before, target)
        )
        coherent_known = (
            closer
            and plan.target_knowledge == TargetKnowledge.KNOWN
            and plan.has_known_basis
        )
        verdict = self.tracker.observe(
            cell_after,
            movement_command=has_movement_command(action),
            novel_for_individual=novel_for_individual,
            produced_new_information=produced_new_information,
            coherent_with_known_plan=coherent_known,
        )
        current_knowledge = None
        if target is not None:
            current_knowledge = (
                TargetKnowledge.KNOWN if individual_map.knows(target) else TargetKnowledge.UNKNOWN
            )
        result = self.planning.assess(
            build_action_assessment(
                tick=tick,
                verdict=verdict,
                plan_consistent=closer,
                current_target_knowledge=current_knowledge,
            )
        )
        self._reasons[result.reason] += 1
        if result.penalty_delta:
            self._penalty_ticks.append(tick)
        return result

    def summary(self) -> dict[str, Any]:
        """Resumo para o registro de fim de vida (sem coordenadas ocultas)."""
        return {
            "plans_declared": self.planning.plan_id,
            "replans": self._replans,
            "plans_by_mode": dict(self._plans_by_mode),
            "assessments_by_reason": dict(self._reasons),
            "penalties": self.planning.total_penalties,
            "penalty_ticks": list(self._penalty_ticks),
            "penalty_per_window": self.planning.penalty_per_unproductive_window,
            "unproductive_streak_at_end": self.planning.unproductive_streak,
        }
