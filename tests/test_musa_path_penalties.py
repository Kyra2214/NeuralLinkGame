"""Módulo 05 (E) — penalizações por caminho e distância: removidas.

`apply_progress_feedback` (±1 por aproximação de B) e `report_wrong_path`
(−1 por "caminho errado" julgado externamente) não tinham chamadores em
produção e qualquer uso deles era, por definição, a recompensa/punição
por proximidade que o plano proíbe (§2.2 e regras §2.5). O módulo remove
os dois métodos e o efeito de score/contagem do evento "path.wrong" em
`ScoreTracker.consume`, em vez de trancar por exceção: a API proibida
deixa de existir, então nenhum código futuro pode reativá-la por engano.

Os tipos de evento `path.wrong` / `progress.feedback` e os campos
`ScorePolicy.wrong_path` / `IndividualMetrics.wrong_paths` permanecem
apenas por compatibilidade de registros e checkpoints antigos — com
valor sempre zero e sem efeito. O ranking (`evolution/evaluation.py`)
continua subtraindo `wrong_paths`, que agora é sempre 0.

Fora do escopo deste módulo (achados F3.1/F3.5 da auditoria comparativa,
atribuídos à Fase 4 do plano, com testes próprios que os consagram):
a penalidade de −50 por inatividade e a pressão de exploração de −10.
Elas não são mecanismos de caminho/distância até B, e alterá-las aqui
seria escopo fora dos achados do módulo E. Ver o relatório do módulo.
"""

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.scoring import ScoreEventKind, ScoreTracker
from neural_link_game.engine.events import WorldEvent
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def _event(seq, name, tick=1, **payload):
    return WorldEvent(seq, tick, name, payload)


def test_apply_progress_feedback_no_longer_exists():
    assert not hasattr(ScoreTracker("me"), "apply_progress_feedback")
    assert not hasattr(ScoreTracker, "apply_progress_feedback")


def test_report_wrong_path_no_longer_exists():
    runner = EpisodeRunner(
        create_single_goal_400_phase(), SimulationConfig(), individual_id="ind-a")
    assert not hasattr(runner, "report_wrong_path")
    assert not hasattr(EpisodeRunner, "report_wrong_path")


def test_path_wrong_and_progress_feedback_events_have_no_effect():
    tracker = ScoreTracker("me")
    events = (
        _event(1, ScoreEventKind.WRONG_PATH.value, individual_id="me"),
        _event(2, ScoreEventKind.PROGRESS_FEEDBACK.value, individual_id="me"),
        _event(3, ScoreEventKind.WRONG_PATH.value, individual_id="me"),
    )
    assert tracker.consume(events, world=None) == 0
    assert tracker.score == 0
    assert tracker.events == []
    assert tracker.metrics.wrong_paths == 0


def test_exploration_without_approaching_b_is_not_penalised():
    """Caminhar lateralmente, sem aproximar de B, não gera penalização
    por distância: nenhum evento progress.feedback e score inalterado."""
    runner = EpisodeRunner(
        create_single_goal_400_phase(), SimulationConfig(), individual_id="ind-a")
    for _ in range(20):
        runner.step((0.0, 1.0))  # sobe — não se aproxima de B
    assert runner.status == "running"
    kinds = [e.kind for e in runner.score_tracker.events]
    assert "progress.feedback" not in kinds
    assert "path.wrong" not in kinds
    assert runner.score_tracker.score == 0
    assert runner.score_tracker.metrics.wrong_paths == 0
