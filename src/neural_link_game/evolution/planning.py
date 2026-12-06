"""Planejamento contextual em janelas curtas, independente do ambiente.

Este módulo não escolhe ações nem conhece o objetivo oculto do ambiente. O
controlador fornece intenções e evidências que o próprio indivíduo conhece.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


PLAN_HORIZON = 10


class TargetKnowledge(str, Enum):
    """Estado do destino segundo o conhecimento disponível ao indivíduo."""

    UNKNOWN = "unknown"
    KNOWN = "known"
    UNSPECIFIED = "unspecified"


@dataclass(frozen=True, slots=True)
class PlanIntent:
    """Intenção declarada pelo indivíduo para até dez ações.

    evidence_refs deve conter somente referências de conhecimento acessíveis
    ao indivíduo. Um destino desconhecido pode ser explorado sem evidência
    prévia. Um destino conhecido exige uma justificativa observável/aprendida
    para que o deslocamento seja considerado contextualizado.
    """

    purpose: str
    declared_at_step: int
    target_ref: str | None = None
    target_knowledge: TargetKnowledge = TargetKnowledge.UNSPECIFIED
    evidence_refs: tuple[str, ...] = ()
    horizon: int = PLAN_HORIZON

    def __post_init__(self) -> None:
        if not isinstance(self.purpose, str) or not self.purpose.strip():
            raise ValueError("purpose deve descrever uma intenção não vazia.")
        if isinstance(self.declared_at_step, bool) or not isinstance(self.declared_at_step, int) or self.declared_at_step < 0:
            raise ValueError("declared_at_step deve ser inteiro não negativo.")
        if not isinstance(self.target_knowledge, TargetKnowledge):
            raise TypeError("target_knowledge deve ser TargetKnowledge.")
        if self.target_ref is not None and (
            not isinstance(self.target_ref, str) or not self.target_ref.strip()
        ):
            raise ValueError("target_ref deve ser texto não vazio ou None.")
        if self.target_knowledge != TargetKnowledge.UNSPECIFIED and self.target_ref is None:
            raise ValueError("destino conhecido/desconhecido exige target_ref.")
        if not isinstance(self.evidence_refs, tuple) or any(
            not isinstance(ref, str) or not ref.strip() for ref in self.evidence_refs
        ):
            raise ValueError("evidence_refs deve ser uma tupla de referências válidas.")
        if len(set(self.evidence_refs)) != len(self.evidence_refs):
            raise ValueError("evidence_refs não pode conter duplicatas.")
        if isinstance(self.horizon, bool) or not isinstance(self.horizon, int) or not 1 <= self.horizon <= PLAN_HORIZON:
            raise ValueError(f"horizon deve estar entre 1 e {PLAN_HORIZON} turnos.")

    @property
    def has_known_basis(self) -> bool:
        return bool(self.evidence_refs)


@dataclass(frozen=True, slots=True)
class ActionAssessment:
    """Evidências contextuais de uma ação, calculadas sem consultar objetivo oculto."""

    tick: int
    consistent_with_plan: bool = False
    entered_unknown_area: bool = False
    produced_new_information: bool = False
    served_known_need: bool = False
    responded_to_observed_threat: bool = False
    repeated_known_unproductive_behavior: bool = False
    current_target_knowledge: TargetKnowledge | None = None

    def __post_init__(self) -> None:
        if isinstance(self.tick, bool) or not isinstance(self.tick, int) or self.tick < 1:
            raise ValueError("tick deve ser inteiro positivo.")
        for name in (
            "consistent_with_plan",
            "entered_unknown_area",
            "produced_new_information",
            "served_known_need",
            "responded_to_observed_threat",
            "repeated_known_unproductive_behavior",
        ):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} deve ser booleano.")
        if self.current_target_knowledge is not None and not isinstance(
            self.current_target_knowledge, TargetKnowledge
        ):
            raise TypeError("current_target_knowledge deve ser TargetKnowledge ou None.")


@dataclass(frozen=True, slots=True)
class PlanEvaluation:
    tick: int
    plan_id: int
    purposeful: bool
    reason: str
    unproductive_streak: int
    penalty_delta: int
    plan_expired: bool
    repeated_known_unproductive_behavior: bool = False


@dataclass(slots=True)
class ContextualPlanning:
    """Gerencia intenções, replanejamento livre e penalidade por repetição sem propósito.

    A penalidade só é elegível quando o avaliador ambiental confirma repetição
    de comportamento conhecido e improdutivo (decisão D9, ver
    ``evolution/repetition.py``). Falta de descoberta, por si só, nunca é
    suficiente. A penalidade padrão é -1 após dez ações consecutivas
    comprovadamente repetitivas; o valor pode ser configurado pelo experimento.

    Regras de sequência (D9):

    - ação com propósito zera a sequência;
    - ação neutra ou obstruída (sem prova de repetição) também zera, de modo
      que são exigidas dez repetições comprovadas *consecutivas*;
    - explorar destino desconhecido só conta como propósito se a ação não for
      laço (``repeated_known_unproductive_behavior`` falso).
    """

    penalty_per_unproductive_window: int = -1
    penalty_window: int = PLAN_HORIZON
    current_plan: PlanIntent | None = None
    plan_id: int = 0
    actions_in_plan: int = 0
    unproductive_streak: int = 0
    total_penalties: int = 0
    history: list[PlanEvaluation] = field(default_factory=list)
    _replanned_at_step: int | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if isinstance(self.penalty_per_unproductive_window, bool) or not isinstance(self.penalty_per_unproductive_window, int) or self.penalty_per_unproductive_window >= 0:
            raise ValueError("penalty_per_unproductive_window deve ser inteiro negativo.")
        if isinstance(self.penalty_window, bool) or not isinstance(self.penalty_window, int) or self.penalty_window != PLAN_HORIZON:
            raise ValueError(f"penalty_window deve ser {PLAN_HORIZON}.")

    @property
    def needs_plan(self) -> bool:
        return self.current_plan is None or self.actions_in_plan >= self.current_plan.horizon

    def declare_plan(self, plan: PlanIntent) -> int:
        """Declara ou substitui um plano a qualquer momento, sem custo por replanejar.

        A sequência improdutiva não é apagada só por trocar o texto do plano.
        Ela só é interrompida por uma ação com finalidade/evidência contextual.
        """
        if not isinstance(plan, PlanIntent):
            raise TypeError("plan deve ser PlanIntent.")
        if self.current_plan is not None and plan.declared_at_step < self.current_plan.declared_at_step:
            raise ValueError("um novo plano não pode começar antes do plano atual.")
        if self.current_plan is not None:
            self._replanned_at_step = plan.declared_at_step
        self.plan_id += 1
        self.current_plan = plan
        self.actions_in_plan = 0
        return self.plan_id

    def assess(self, assessment: ActionAssessment) -> PlanEvaluation:
        if not isinstance(assessment, ActionAssessment):
            raise TypeError("assessment deve ser ActionAssessment.")
        if self.needs_plan:
            raise RuntimeError("declare um plano antes da próxima ação; replanejar é livre.")
        plan = self.current_plan
        assert plan is not None
        expected_tick = plan.declared_at_step + self.actions_in_plan + 1
        if assessment.tick != expected_tick:
            raise ValueError(
                f"tick fora da sequência do plano: esperado {expected_tick}, recebido {assessment.tick}."
            )

        # Uma mensagem coletiva recém-recebida pode atualizar o estado do
        # destino durante a janela. Só conta como desconhecido se continuar
        # desconhecido no conhecimento atual do indivíduo.
        target_knowledge = (
            assessment.current_target_knowledge
            if assessment.current_target_knowledge is not None
            else plan.target_knowledge
        )
        replanned_action = self._replanned_at_step == assessment.tick - 1
        self._replanned_at_step = None
        # D9: explorar um destino desconhecido só vale se a ação não for laço.
        unknown_route = (
            target_knowledge == TargetKnowledge.UNKNOWN
            and assessment.consistent_with_plan
            and not assessment.repeated_known_unproductive_behavior
        )
        # Explorar não significa apenas entrar em célula inédita. Uma célula
        # herdada/conhecida ainda pode ser investigada; a intenção explícita de
        # exploração, coerente com o plano e sem prova de ciclo improdutivo,
        # continua sendo uma ação com propósito.
        purposeful_exploration = (
            plan.purpose == "explore"
            and assessment.consistent_with_plan
            and not assessment.repeated_known_unproductive_behavior
        )
        known_destination_with_reason = (
            target_knowledge == TargetKnowledge.KNOWN
            and plan.has_known_basis
            and assessment.consistent_with_plan
        )
        purposeful = any((
            replanned_action,
            unknown_route,
            purposeful_exploration,
            known_destination_with_reason,
            assessment.entered_unknown_area,
            assessment.produced_new_information,
            assessment.served_known_need,
            assessment.responded_to_observed_threat,
        ))

        reason = "contextual_action"
        penalty_delta = 0
        if purposeful:
            # Declarar uma nova intenção torna a troca de plano intencional,
            # mas a declaração sozinha não apaga repetições já comprovadas.
            if replanned_action and assessment.repeated_known_unproductive_behavior:
                self.unproductive_streak += 1
                if self.unproductive_streak >= self.penalty_window:
                    penalty_delta = self.penalty_per_unproductive_window
                    self.total_penalties += 1
                    self.unproductive_streak = 0
            elif not replanned_action:
                self.unproductive_streak = 0
            if replanned_action:
                reason = "penalty_for_aimless_repetition" if penalty_delta else "replanned_context"
            elif purposeful_exploration:
                reason = "exploring_within_declared_plan"
            elif unknown_route:
                reason = "exploring_unknown_target"
            elif assessment.responded_to_observed_threat:
                reason = "responding_to_observed_threat"
            elif assessment.served_known_need:
                reason = "serving_known_need"
            elif known_destination_with_reason:
                reason = "known_target_with_evidence"
            elif assessment.produced_new_information or assessment.entered_unknown_area:
                reason = "new_exploration_or_information"
        elif assessment.repeated_known_unproductive_behavior:
            self.unproductive_streak += 1
            reason = "repeated_known_behavior_without_purpose"
            if self.unproductive_streak >= self.penalty_window:
                penalty_delta = self.penalty_per_unproductive_window
                self.total_penalties += 1
                self.unproductive_streak = 0
                reason = "penalty_for_aimless_repetition"
        else:
            # D9: uma ação neutra/obstruída não prova exploração a esmo e
            # interrompe a sequência: só dez repetições comprovadas
            # consecutivas são penalizadas.
            self.unproductive_streak = 0
            reason = "insufficient_evidence_no_penalty"

        self.actions_in_plan += 1
        expired = self.actions_in_plan >= plan.horizon
        result = PlanEvaluation(
            tick=assessment.tick,
            plan_id=self.plan_id,
            purposeful=purposeful,
            reason=reason,
            unproductive_streak=self.unproductive_streak,
            penalty_delta=penalty_delta,
            plan_expired=expired,
            repeated_known_unproductive_behavior=assessment.repeated_known_unproductive_behavior,
        )
        self.history.append(result)
        return result

    def to_dict(self) -> dict:
        return {
            "plan_horizon": PLAN_HORIZON,
            "penalty_window": self.penalty_window,
            "penalty_per_unproductive_window": self.penalty_per_unproductive_window,
            "plan_id": self.plan_id,
            "actions_in_plan": self.actions_in_plan,
            "needs_plan": self.needs_plan,
            "unproductive_streak": self.unproductive_streak,
            "total_penalties": self.total_penalties,
            "current_plan": None if self.current_plan is None else {
                "purpose": self.current_plan.purpose,
                "declared_at_step": self.current_plan.declared_at_step,
                "target_ref": self.current_plan.target_ref,
                "target_knowledge": self.current_plan.target_knowledge.value,
                "evidence_refs": list(self.current_plan.evidence_refs),
                "horizon": self.current_plan.horizon,
            },
        }
