"""Indicadores de aprendizado entre gerações (somente leitura).

Trabalha sobre os documentos de geração já gravados pelo ``ExperimentRepository``;
não cria persistência própria, não altera memória, cérebros nem pontuação.

O que mede, por vida e por geração:

* exploração: células distintas, entradas repetidas, eficiência (células/passos);
* perdas: soma das penalidades por tipo (quando o diagnóstico da vida foi gravado);
* progresso espacial: quanto da distância inicial até o alvo foi vencida (aproximação máxima);
* fim da vida: chegada, piso de pontuação ou limite de passos;
* conhecimento herdado: células conhecidas por memória/chat, mensagens recebidas e ações reaproveitadas;
* descendentes × pais: se os filhos fazem mais que a média dos pais.

O veredito é uma tendência observada; sem grupo de controle não afirma causalidade.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import floor, hypot
from statistics import mean
from typing import Any, Iterable, Sequence

# Métricas de geração e se o aumento é melhora (True) ou piora (False).
HIGHER_IS_BETTER: dict[str, bool] = {
    "mean_progress": True,
    "best_progress": True,
    "mean_distinct_cells": True,
    "mean_exploration_efficiency": True,
    "mean_score": True,
    "success_rate": True,
    "mean_repeat_rate": False,
    "floor_rate": False,
}

MINIMUM_GENERATIONS = 3
RELATIVE_TOLERANCE = 0.05  # variações menores que 5% da escala não contam como mudança
CAVEAT = (
    "Tendência observada entre gerações; sem grupo de controle não prova que a "
    "memória ou o chat causaram a mudança."
)


def goal_position(phase: Any) -> tuple[float, float] | None:
    """Posição do alvo do primeiro objetivo de alcançar (REACH), ou ``None``."""
    for objective in phase.objectives.objectives:
        kind = getattr(objective.kind, "value", objective.kind)
        if kind != "reach" or not objective.target_entity_id:
            continue
        for entity in phase.entities:
            if entity.entity_id == objective.target_entity_id:
                position = entity.transform.position
                return float(position.x), float(position.y)
    return None


@dataclass(frozen=True, slots=True)
class LifeIndicators:
    member_id: str
    parent_ids: tuple[str, ...]
    score: int
    steps: int
    ended_by: str
    distinct_cells: int
    cell_entries: int
    repeated_entries: int
    repeat_rate: float
    exploration_efficiency: float
    new_discoveries: int
    known_discoveries: int
    loss_total: int | None
    losses_by_kind: dict[str, int]
    progress: float | None
    inherited_cells: int
    chat_cells: int
    messages_received: int
    actions_reused: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "parent_ids": list(self.parent_ids),
            "score": self.score,
            "steps": self.steps,
            "ended_by": self.ended_by,
            "distinct_cells": self.distinct_cells,
            "cell_entries": self.cell_entries,
            "repeated_entries": self.repeated_entries,
            "repeat_rate": self.repeat_rate,
            "exploration_efficiency": self.exploration_efficiency,
            "new_discoveries": self.new_discoveries,
            "known_discoveries": self.known_discoveries,
            "loss_total": self.loss_total,
            "losses_by_kind": dict(self.losses_by_kind),
            "progress": self.progress,
            "inherited_cells": self.inherited_cells,
            "chat_cells": self.chat_cells,
            "messages_received": self.messages_received,
            "actions_reused": self.actions_reused,
        }


def _cells_from_trajectory(trajectory: Sequence[dict[str, Any]]) -> tuple[int, int]:
    """(células distintas, entradas em células) a partir dos pontos da trajetória."""
    visited: set[tuple[int, int]] = set()
    entries = 0
    previous: tuple[int, int] | None = None
    for point in trajectory:
        cell = (floor(float(point["x"])), floor(float(point["y"])))
        if cell != previous:
            entries += 1
            visited.add(cell)
            previous = cell
    return len(visited), entries


def _progress(
    trajectory: Sequence[dict[str, Any]], goal: tuple[float, float] | None
) -> float | None:
    """Fração da distância inicial até o alvo vencida na melhor aproximação (0 a 1)."""
    if goal is None or not trajectory:
        return None
    distances = [
        hypot(float(point["x"]) - goal[0], float(point["y"]) - goal[1])
        for point in trajectory
    ]
    initial = distances[0]
    if initial <= 0:
        return 1.0
    return max(0.0, min(1.0, 1.0 - min(distances) / initial))


def _ended_by(status: str, reason: str | None) -> str:
    if status == "success":
        return "goal"
    if reason == "score_floor":
        return "score_floor"
    if status == "timeout" or reason == "step_limit":
        return "step_limit"
    return reason or status or "unknown"


def life_indicators(
    individual: dict[str, Any], goal: tuple[float, float] | None = None
) -> LifeIndicators:
    """Indicadores de uma vida a partir da linha de ``individuals`` da geração."""
    trajectory = individual.get("trajectory") or []
    distinct, entries = _cells_from_trajectory(trajectory)
    repeated = max(0, entries - distinct)
    steps = int(individual.get("metrics", {}).get("steps", 0) or 0)
    diagnostics = individual.get("diagnostics")
    losses: dict[str, int] = {}
    loss_total: int | None = None
    origins: dict[str, int] = {}
    if isinstance(diagnostics, dict):
        for kind, entry in (diagnostics.get("penalties_by_kind") or {}).items():
            losses[str(kind)] = int(entry.get("total", 0))
        loss_total = sum(losses.values())
        origins = diagnostics.get("known_cells_by_origin") or {}
    communication = individual.get("collective_communication") or {}
    return LifeIndicators(
        member_id=str(individual["member_id"]),
        parent_ids=tuple(individual.get("parent_ids", ())),
        score=int(individual.get("score", 0)),
        steps=steps,
        ended_by=_ended_by(str(individual.get("status", "")), individual.get("reason")),
        distinct_cells=distinct,
        cell_entries=entries,
        repeated_entries=repeated,
        repeat_rate=repeated / entries if entries else 0.0,
        exploration_efficiency=distinct / steps if steps else 0.0,
        new_discoveries=int(individual.get("new_discoveries", 0)),
        known_discoveries=int(individual.get("known_discoveries", 0)),
        loss_total=loss_total,
        losses_by_kind=losses,
        progress=_progress(trajectory, goal),
        inherited_cells=int(origins.get("memory", 0)),
        chat_cells=int(origins.get("chat", 0)),
        messages_received=int(communication.get("messages_received", 0)),
        actions_reused=int(communication.get("actions_reused", 0)),
    )


def _mean(values: Iterable[float | int | None]) -> float | None:
    items = [float(value) for value in values if value is not None]
    return mean(items) if items else None


def generation_indicators(
    document: dict[str, Any], goal: tuple[float, float] | None = None
) -> dict[str, Any]:
    """Agregado de uma geração e as vidas que a compõem."""
    lives = [life_indicators(item, goal) for item in document.get("individuals", ())]
    size = len(lives)
    progress_values = [life.progress for life in lives if life.progress is not None]
    losses = [life.loss_total for life in lives if life.loss_total is not None]
    return {
        "generation": int(document["generation"]),
        "population_size": size,
        "mean_score": _mean(life.score for life in lives),
        "best_score": max((life.score for life in lives), default=None),
        "worst_score": min((life.score for life in lives), default=None),
        "mean_steps": _mean(life.steps for life in lives),
        "mean_distinct_cells": _mean(life.distinct_cells for life in lives),
        "mean_exploration_efficiency": _mean(life.exploration_efficiency for life in lives),
        "mean_repeat_rate": _mean(life.repeat_rate for life in lives),
        "mean_new_discoveries": _mean(life.new_discoveries for life in lives),
        "mean_loss": _mean(losses),
        "mean_progress": _mean(progress_values),
        "best_progress": max(progress_values) if progress_values else None,
        "success_rate": sum(life.ended_by == "goal" for life in lives) / size if size else 0.0,
        "floor_rate": sum(life.ended_by == "score_floor" for life in lives) / size if size else 0.0,
        "step_limit_rate": sum(life.ended_by == "step_limit" for life in lives) / size if size else 0.0,
        "inherited_cells": sum(life.inherited_cells for life in lives),
        "chat_cells": sum(life.chat_cells for life in lives),
        "messages_received": sum(life.messages_received for life in lives),
        "actions_reused": sum(life.actions_reused for life in lives),
        "lives": [life.to_dict() for life in lives],
    }


def offspring_vs_parents(
    previous: dict[str, Any], current: dict[str, Any]
) -> dict[str, Any] | None:
    """Compara cada filho da geração atual com a média dos pais da anterior."""
    parents = {life["member_id"]: life for life in previous["lives"]}
    score_deltas: list[float] = []
    cell_deltas: list[float] = []
    progress_deltas: list[float] = []
    for child in current["lives"]:
        linked = [parents[parent_id] for parent_id in child["parent_ids"] if parent_id in parents]
        if not linked:
            continue
        score_deltas.append(child["score"] - mean(item["score"] for item in linked))
        cell_deltas.append(
            child["distinct_cells"] - mean(item["distinct_cells"] for item in linked)
        )
        parent_progress = [item["progress"] for item in linked if item["progress"] is not None]
        if child["progress"] is not None and parent_progress:
            progress_deltas.append(child["progress"] - mean(parent_progress))
    if not score_deltas:
        return None
    return {
        "generation": current["generation"],
        "children_compared": len(score_deltas),
        "mean_score_delta": mean(score_deltas),
        "mean_distinct_cells_delta": mean(cell_deltas),
        "mean_progress_delta": mean(progress_deltas) if progress_deltas else None,
        "share_scoring_above_parents": sum(value > 0 for value in score_deltas) / len(score_deltas),
    }


def _window_change(values: list[float | None]) -> dict[str, Any] | None:
    """Média do primeiro terço contra a do último terço da série."""
    series = [value for value in values if value is not None]
    if len(series) < MINIMUM_GENERATIONS:
        return None
    span = max(1, len(series) // 3)
    early = mean(series[:span])
    late = mean(series[-span:])
    scale = max(abs(early), abs(late), 1e-9)
    return {"early": early, "late": late, "delta": late - early, "relative": (late - early) / scale}


def learning_trend(generations: list[dict[str, Any]]) -> dict[str, Any]:
    """Tendência por métrica e veredito geral (``improving``/``worsening``/``inconclusive``)."""
    if len(generations) < MINIMUM_GENERATIONS:
        return {
            "verdict": "insufficient_data",
            "generations_analyzed": len(generations),
            "minimum_generations": MINIMUM_GENERATIONS,
            "metrics": {},
            "caveat": CAVEAT,
        }
    metrics: dict[str, Any] = {}
    improved = worsened = 0
    for name, higher_is_better in HIGHER_IS_BETTER.items():
        change = _window_change([item.get(name) for item in generations])
        if change is None:
            continue
        direction = "unchanged"
        if abs(change["relative"]) >= RELATIVE_TOLERANCE:
            better = (change["delta"] > 0) == higher_is_better
            direction = "improved" if better else "worsened"
        improved += direction == "improved"
        worsened += direction == "worsened"
        metrics[name] = {**change, "direction": direction}
    balance = improved - worsened
    verdict = "improving" if balance >= 2 else "worsening" if balance <= -2 else "inconclusive"
    return {
        "verdict": verdict,
        "generations_analyzed": len(generations),
        "improved_metrics": improved,
        "worsened_metrics": worsened,
        "metrics": metrics,
        "caveat": CAVEAT,
    }


def analyze_generations(
    documents: Sequence[dict[str, Any]], goal: tuple[float, float] | None = None
) -> dict[str, Any]:
    """Análise completa a partir dos documentos de geração, em ordem crescente."""
    ordered = sorted(documents, key=lambda item: int(item["generation"]))
    generations = [generation_indicators(item, goal) for item in ordered]
    comparisons = [
        comparison
        for previous, current in zip(generations, generations[1:])
        if (comparison := offspring_vs_parents(previous, current)) is not None
    ]
    knowledge_channels = {
        "inherited_cells": sum(item["inherited_cells"] for item in generations),
        "chat_cells": sum(item["chat_cells"] for item in generations),
        "messages_received": sum(item["messages_received"] for item in generations),
        "actions_reused": sum(item["actions_reused"] for item in generations),
    }
    knowledge_channels["active"] = any(knowledge_channels.values())
    return {
        "goal_known": goal is not None,
        "generations": [
            {key: value for key, value in item.items() if key != "lives"}
            for item in generations
        ],
        "lives": {item["generation"]: item["lives"] for item in generations},
        "offspring_vs_parents": comparisons,
        "knowledge_channels": knowledge_channels,
        "trend": learning_trend(generations),
    }


def analyze_experiment(
    repository: Any, experiment_id: str, goal: tuple[float, float] | None = None
) -> dict[str, Any]:
    """Lê as gerações do experimento (somente leitura) e as analisa."""
    manifest = repository.read_manifest(experiment_id)
    documents = [
        repository.read_generation(experiment_id, generation)
        for generation in manifest.get("generations", [])
    ]
    return {"experiment_id": experiment_id, **analyze_generations(documents, goal)}
