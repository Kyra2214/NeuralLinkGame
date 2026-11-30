"""Avaliação de repetição improdutiva (decisão D9 do plano de consolidação).

Módulo puro: não conhece o ambiente, o objetivo oculto nem o mapa global. O
controlador informa, por passo, apenas o que o próprio indivíduo sabe (célula
alcançada, se houve comando de movimento, se a célula é inédita *para ele*).

Uma ação é repetitiva quando NENHUMA das justificativas abaixo vale:

- a célula alcançada é inédita para o indivíduo;
- a ação produziu informação nova;
- a ação é coerente com um plano de destino conhecido (com base de
  conhecimento, avaliada por quem chama);

e, ao mesmo tempo, vale uma das condições de laço:

- (a) o indivíduo ficou parado sem comando de movimento;
- (b) o indivíduo reentrou em uma célula visitada nos últimos 10 passos.

Ações que não são nem justificadas nem repetitivas são neutras. Isso inclui
comando sem mudança de célula (obstruído) e deslocamento para célula já
conhecida fora da janela. Ação neutra ou obstruída zera a sequência no
``ContextualPlanning``, o que exige 10 repetições comprovadas consecutivas.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

from .planning import ActionAssessment, TargetKnowledge

REPETITION_WINDOW = 10

Cell = tuple[int, int]


class RepetitionKind(str, Enum):
    """Classificação de um passo segundo a D9."""

    NOVEL_CELL = "novel_cell"
    NEW_INFORMATION = "new_information"
    COHERENT_WITH_PLAN = "coherent_with_known_plan"
    STATIONARY = "stationary_without_command"
    REENTRY = "reentry_within_window"
    OBSTRUCTED = "obstructed"
    NEUTRAL = "neutral"


_REPETITIVE = frozenset({RepetitionKind.STATIONARY, RepetitionKind.REENTRY})


@dataclass(frozen=True, slots=True)
class RepetitionVerdict:
    """Resultado da avaliação de um passo."""

    kind: RepetitionKind
    novel: bool
    informative: bool
    coherent: bool

    @property
    def repeated_known_unproductive_behavior(self) -> bool:
        return self.kind in _REPETITIVE

    @property
    def is_loop(self) -> bool:
        """Parado sem comando ou reentrada na janela; invalida explorar o desconhecido."""
        return self.kind in _REPETITIVE

    @property
    def neutral(self) -> bool:
        """Sem prova de propósito nem de repetição (zera a sequência)."""
        return self.kind in (RepetitionKind.OBSTRUCTED, RepetitionKind.NEUTRAL)


class RepetitionTracker:
    """Acompanha as células dos últimos passos de um indivíduo.

    A janela guarda a célula ocupada ao fim de cada um dos últimos
    ``window`` passos (passos parados ocupam espaço na janela). Reentrar em
    uma célula já fora da janela não é repetição comprovada.
    """

    __slots__ = ("window", "current_cell", "_recent")

    def __init__(self, start_cell: Cell, window: int = REPETITION_WINDOW) -> None:
        _validate_cell(start_cell, "start_cell")
        if isinstance(window, bool) or not isinstance(window, int) or window < 1:
            raise ValueError("window deve ser inteiro positivo.")
        self.window = window
        self.current_cell: Cell = start_cell
        self._recent: deque[Cell] = deque([start_cell], maxlen=window)

    def observe(
        self,
        cell_after: Cell,
        *,
        movement_command: bool,
        novel_for_individual: bool,
        produced_new_information: bool = False,
        coherent_with_known_plan: bool = False,
    ) -> RepetitionVerdict:
        """Classifica o passo e avança a janela."""
        _validate_cell(cell_after, "cell_after")
        for name, value in (
            ("movement_command", movement_command),
            ("novel_for_individual", novel_for_individual),
            ("produced_new_information", produced_new_information),
            ("coherent_with_known_plan", coherent_with_known_plan),
        ):
            if not isinstance(value, bool):
                raise TypeError(f"{name} deve ser booleano.")

        moved = cell_after != self.current_cell
        if novel_for_individual and not moved:
            raise ValueError("célula inédita exige mudança de célula.")

        if novel_for_individual:
            kind = RepetitionKind.NOVEL_CELL
        elif produced_new_information:
            kind = RepetitionKind.NEW_INFORMATION
        elif coherent_with_known_plan:
            kind = RepetitionKind.COHERENT_WITH_PLAN
        elif not moved and not movement_command:
            kind = RepetitionKind.STATIONARY
        elif not moved:
            kind = RepetitionKind.OBSTRUCTED
        elif cell_after in self._recent:
            kind = RepetitionKind.REENTRY
        else:
            kind = RepetitionKind.NEUTRAL

        self._recent.append(cell_after)
        self.current_cell = cell_after
        return RepetitionVerdict(
            kind=kind,
            novel=novel_for_individual,
            informative=produced_new_information,
            coherent=coherent_with_known_plan,
        )


def build_action_assessment(
    *,
    tick: int,
    verdict: RepetitionVerdict,
    plan_consistent: bool,
    served_known_need: bool = False,
    responded_to_observed_threat: bool = False,
    current_target_knowledge: TargetKnowledge | None = None,
) -> ActionAssessment:
    """Monta o ``ActionAssessment`` aplicando a D9.

    Um laço (parado sem comando ou reentrada na janela) nunca é coerente com
    um plano de exploração: ``consistent_with_plan`` só vale sem laço.
    """
    if not isinstance(verdict, RepetitionVerdict):
        raise TypeError("verdict deve ser RepetitionVerdict.")
    if not isinstance(plan_consistent, bool):
        raise TypeError("plan_consistent deve ser booleano.")
    return ActionAssessment(
        tick=tick,
        consistent_with_plan=plan_consistent and not verdict.is_loop,
        entered_unknown_area=verdict.novel,
        produced_new_information=verdict.informative,
        served_known_need=served_known_need,
        responded_to_observed_threat=responded_to_observed_threat,
        repeated_known_unproductive_behavior=verdict.repeated_known_unproductive_behavior,
        current_target_knowledge=current_target_knowledge,
    )


def _validate_cell(cell: object, name: str) -> None:
    if (
        not isinstance(cell, tuple)
        or len(cell) != 2
        or any(isinstance(v, bool) or not isinstance(v, int) for v in cell)
    ):
        raise TypeError(f"{name} deve ser tupla (int, int).")
