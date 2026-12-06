"""Consultas de observabilidade sobre experimentos já gravados (Fase 19, somente leitura).

Tudo aqui lê o que ``ExperimentRepository.record_generation`` já persistiu: observações,
traces neurais, snapshots de cérebro, deltas de pesos e metadata. Nada altera reward,
fitness, seleção, política de vida ou regras de aprendizagem.
"""

import json
from pathlib import Path
from typing import Any

from neural_link_game.lab.repository import ExperimentRepository

DEFAULT_TICK_LIMIT = 500
MAX_TICK_LIMIT = 5_000


def generation_members(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int | None = None,
) -> dict[str, Any]:
    """Indivíduos de uma geração (a última, se omitida) com o que há para inspecionar."""
    manifest = repository.read_manifest(experiment_id)
    generations = [int(item) for item in manifest.get("generations", [])]
    if not generations:
        return {"experiment_id": experiment_id, "generation": None, "members": []}
    if generation is None:
        generation = max(generations)
    elif generation not in generations:
        raise KeyError(f"Geração {generation} não registrada no experimento {experiment_id!r}.")
    document = repository.read_generation(experiment_id, generation)
    return {
        "experiment_id": experiment_id,
        "generation": generation,
        "members": [
            {
                "member_id": item["member_id"],
                "status": item.get("status"),
                "reason": item.get("reason"),
                "score": item.get("score"),
                "actions": item.get("actions", 0),
                "observations": item.get("observations", 0),
                "network_trace_count": item.get("network_trace_count", 0),
            }
            for item in document["individuals"]
        ],
    }


def episode_observations(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
    *,
    start_tick: int = 1,
    end_tick: int | None = None,
    limit: int = DEFAULT_TICK_LIMIT,
) -> dict[str, Any]:
    """Vetores de observação (sensores) de um indivíduo, com janela de ticks."""
    individual, record = _load_individual_record(repository, experiment_id, generation, member_id)
    start_tick, end_tick, limit = _window(start_tick, end_tick, limit)
    items = [
        {"tick": int(item["tick"]), "values": list(item["values"])}
        for item in record.get("observations", [])
        if _in_window(item, start_tick, end_tick)
    ]
    items.sort(key=lambda item: item["tick"])
    total = len(items)
    selected = items[:limit]
    observation_size = len(selected[0]["values"]) if selected else individual[
        "network_config"
    ]["input_size"]
    return {
        "experiment_id": experiment_id,
        "generation": generation,
        "member_id": member_id,
        "observation_size": observation_size,
        "sensor_layout": _sensor_layout(record, observation_size),
        "window": {"start_tick": start_tick, "end_tick": end_tick},
        "total_in_window": total,
        "returned": len(selected),
        "truncated": total > len(selected),
        "observations": selected,
    }


def trajectory(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
    *,
    start_tick: int = 0,
    end_tick: int | None = None,
    limit: int = DEFAULT_TICK_LIMIT,
) -> dict[str, Any]:
    """Caminho (x, y por tick) de um indivíduo gravado, com limites para desenhar.

    Acima de ``limit`` pontos a lista é reduzida por passo fixo, mantendo sempre o primeiro e o
    último ponto; ``total_in_window`` informa quantos existiam. Os limites (``bounds``) valem para
    todos os pontos da janela, não só para os devolvidos.
    """
    _, record = _load_individual_record(repository, experiment_id, generation, member_id)
    start_tick, end_tick, limit = _window(start_tick, end_tick, limit)
    points = [
        {"tick": int(item["tick"]), "x": float(item["x"]), "y": float(item["y"])}
        for item in record.get("trajectory", [])
        if _in_window(item, start_tick, end_tick)
    ]
    points.sort(key=lambda item: item["tick"])
    total = len(points)
    bounds = None
    if points:
        xs = [item["x"] for item in points]
        ys = [item["y"] for item in points]
        bounds = {"min_x": min(xs), "max_x": max(xs), "min_y": min(ys), "max_y": max(ys)}
    if total > limit:
        step = (total - 1) / (limit - 1) if limit > 1 else 0
        indices = sorted({round(i * step) for i in range(limit)} | {total - 1})
        points = [points[i] for i in indices]
    return {
        "experiment_id": experiment_id,
        "generation": generation,
        "member_id": member_id,
        "window": {"start_tick": start_tick, "end_tick": end_tick},
        "total_in_window": total,
        "returned": len(points),
        "truncated": total > len(points),
        "bounds": bounds,
        "outcome": record.get("outcome"),
        "points": points,
    }


def neural_activity(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
    *,
    start_tick: int = 1,
    end_tick: int | None = None,
    limit: int = DEFAULT_TICK_LIMIT,
) -> dict[str, Any]:
    """Entradas, saídas e ativações por camada gravadas por tick."""
    individual, record = _load_individual_record(repository, experiment_id, generation, member_id)
    start_tick, end_tick, limit = _window(start_tick, end_tick, limit)
    traces = [
        {"tick": int(item["tick"]), **dict(item["trace"])}
        for item in record.get("network_traces", [])
        if _in_window(item, start_tick, end_tick)
    ]
    traces.sort(key=lambda item: item["tick"])
    total = len(traces)
    selected = traces[:limit]
    return {
        "experiment_id": experiment_id,
        "generation": generation,
        "member_id": member_id,
        "network_config": individual["network_config"],
        "window": {"start_tick": start_tick, "end_tick": end_tick},
        "total_in_window": total,
        "returned": len(selected),
        "truncated": total > len(selected),
        "layer_summary": _layer_summary(selected),
        "traces": selected,
    }


def weight_changes(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int | None = None,
) -> dict[str, Any]:
    """Mudanças de pesos entre progenitores e descendentes, por geração."""
    manifest = repository.read_manifest(experiment_id)
    generations = [int(item) for item in manifest.get("generations", [])]
    if generation is not None:
        if generation not in generations:
            raise KeyError(f"Geração {generation} não registrada no experimento {experiment_id!r}.")
        generations = [generation]
    rows = []
    for number in generations:
        document = repository.read_generation(experiment_id, number)
        deltas = list(document.get("offspring_weight_deltas", []))
        rows.append({
            "generation": number,
            "offspring_pairs": len(deltas),
            "mean_changed_parameters": _mean(item["changed_parameters"] for item in deltas),
            "mean_absolute_delta": _mean(item["mean_absolute_delta"] for item in deltas),
            "maximum_absolute_delta": max(
                (item["maximum_absolute_delta"] for item in deltas), default=0.0
            ),
            "deltas": deltas if generation is not None else [],
        })
    return {"experiment_id": experiment_id, "generations": rows}


def brain_diff(
    repository: ExperimentRepository,
    experiment_id: str,
    *,
    generation_a: int,
    member_a: str,
    generation_b: int,
    member_b: str,
) -> dict[str, Any]:
    """Diferença camada a camada entre os pesos e biases de dois indivíduos gravados."""
    brain_a = _load_brain(repository, experiment_id, generation_a, member_a)
    brain_b = _load_brain(repository, experiment_id, generation_b, member_b)
    if brain_a["config"] != brain_b["config"]:
        raise ValueError("As redes têm topologias diferentes; a diferença camada a camada não se aplica.")
    layers = []
    total_params = 0
    total_changed = 0
    for index, (weights_a, weights_b) in enumerate(zip(brain_a["weights"], brain_b["weights"])):
        biases_a = brain_a["biases"][index]
        biases_b = brain_b["biases"][index]
        flat_a = [value for row in weights_a for value in row] + list(biases_a)
        flat_b = [value for row in weights_b for value in row] + list(biases_b)
        differences = [abs(left - right) for left, right in zip(flat_a, flat_b)]
        changed = sum(value > 0 for value in differences)
        total_params += len(differences)
        total_changed += changed
        layers.append({
            "layer": index,
            "parameters": len(differences),
            "changed_parameters": changed,
            "mean_absolute_delta": _mean(differences),
            "maximum_absolute_delta": max(differences, default=0.0),
        })
    return {
        "experiment_id": experiment_id,
        "a": {"generation": generation_a, "member_id": member_a},
        "b": {"generation": generation_b, "member_id": member_b},
        "parameters": total_params,
        "changed_parameters": total_changed,
        "layers": layers,
    }


def provenance(repository: ExperimentRepository, experiment_id: str) -> dict[str, Any]:
    """Parâmetros, versão do código e versão do conhecimento registrados no experimento."""
    manifest = repository.read_manifest(experiment_id)
    metadata = manifest.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
    per_generation = []
    for number in manifest.get("generations", []):
        document = repository.read_generation(experiment_id, number)
        per_generation.append({
            "generation": document["generation"],
            "code_version": document.get("code_version"),
            "knowledge_versions": list(document.get("knowledge_versions", [])),
            "phase_ids": list(document.get("phase_ids", [])),
            "phase_revisions": list(document.get("phase_revisions", [])),
            "seed": document.get("seed"),
        })
    return {
        "experiment_id": experiment_id,
        "name": manifest.get("name"),
        "status": manifest.get("status"),
        "created_at": manifest.get("created_at"),
        "finished_at": manifest.get("finished_at"),
        "code_version": metadata.get("code_version"),
        "knowledge_version": metadata.get("knowledge_version"),
        "phase": metadata.get("phase"),
        "simulation": metadata.get("simulation"),
        "network": metadata.get("network"),
        "evolution": metadata.get("evolution"),
        "life_policy": metadata.get("life_policy"),
        "memory": metadata.get("memory"),
        "execution_budget": metadata.get("execution_budget"),
        "generations": per_generation,
    }


def replay_spec(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
) -> dict[str, Any]:
    """O que é preciso para reproduzir um episódio: seed, fase exata e ações gravadas."""
    individual, record = _load_individual_record(repository, experiment_id, generation, member_id)
    metadata = dict(record.get("metadata", {}))
    manifest_phase = (repository.read_manifest(experiment_id).get("metadata") or {}).get("phase") or {}
    ticks = sorted(int(item["tick"]) for item in record.get("actions", []))
    contiguous = ticks == list(range(1, len(ticks) + 1))
    reasons = []
    if not ticks:
        reasons.append("O registro não contém ações.")
    elif not contiguous:
        reasons.append("A sequência de ações possui ticks ausentes ou duplicados.")
    if metadata.get("seed") is None:
        reasons.append("O registro não traz a seed do episódio.")
    individual_ids = {item.get("individual_id") for item in record.get("actions", [])}
    if len(individual_ids) > 1:
        reasons.append("O registro mistura ações de mais de um indivíduo.")
    return {
        "experiment_id": experiment_id,
        "generation": generation,
        "member_id": member_id,
        "episode_id": metadata.get("episode_id"),
        "episode_record": individual["episode_record"],
        "seed": metadata.get("seed"),
        "experiment_seed": metadata.get("experiment_seed"),
        "phase_id": metadata.get("phase_id"),
        "phase_revision": metadata.get("phase_version"),
        "phase_sha256": metadata.get("phase_sha256") or manifest_phase.get("sha256"),
        "code_version": metadata.get("code_version"),
        "knowledge_version": metadata.get("knowledge_version"),
        "action_count": len(ticks),
        "replayable": not reasons,
        "reasons": reasons,
    }


def run_replay(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
    phase,
) -> dict[str, Any]:
    """Reexecuta o episódio gravado com a fase informada; erra se seed, revisão ou sha256 divergirem."""
    from neural_link_game.lab.replay import EpisodeReplay

    spec = replay_spec(repository, experiment_id, generation, member_id)
    if not spec["replayable"]:
        raise ValueError("Episódio não reproduzível: " + " ".join(spec["reasons"]))
    individual = _load_individual(repository, experiment_id, generation, member_id)
    base = (repository.root / experiment_id).resolve()
    path = (base / individual["episode_record"]).resolve()
    if base not in path.parents:
        raise ValueError("Caminho do episódio fora do diretório do experimento.")
    result = EpisodeReplay().replay(
        path.read_text(encoding="utf-8"),
        phase,
        original_trajectory=individual.get("trajectory") or None,
    )
    return {"spec": spec, "replay": result.to_dict()}


def build_report(repository: ExperimentRepository, experiment_id: str) -> dict[str, Any]:
    """Relatório consolidado e serializável de um experimento (sem episódios brutos)."""
    from neural_link_game.lab.dashboard import ExperimentDashboard

    dashboard = ExperimentDashboard(repository)
    overview = next(
        (item for item in dashboard.overview() if item["experiment_id"] == experiment_id), None
    )
    if overview is None:
        raise KeyError(f"Experimento {experiment_id!r} não encontrado.")
    return {
        "kind": "experiment_report",
        "schema_version": 1,
        "overview": overview,
        "provenance": provenance(repository, experiment_id),
        "history": repository.history(experiment_id),
        "weight_changes": weight_changes(repository, experiment_id),
        "discovery_origins": [dict(item) for item in dashboard.discovery_origins(experiment_id)],
    }


def export_report(
    repository: ExperimentRepository,
    experiment_id: str,
    destination: str | Path,
) -> Path:
    """Grava o relatório consolidado em JSON de forma atômica e devolve o caminho."""
    report = build_report(repository, experiment_id)
    path = Path(destination).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    repository._write_json(path, report)
    return path


# ---------------------------------------------------------------------- auxiliares
def _load_individual(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
) -> dict[str, Any]:
    document = repository.read_generation(experiment_id, generation)
    individual = next(
        (item for item in document["individuals"] if item["member_id"] == member_id), None
    )
    if individual is None:
        raise KeyError(f"Indivíduo {member_id!r} não encontrado na geração {generation}.")
    return individual


def _load_individual_record(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    individual = _load_individual(repository, experiment_id, generation, member_id)
    episode_id = Path(individual["episode_record"]).stem
    stored = repository.read_episode(experiment_id, episode_id)
    return individual, stored.get("payload", stored)


def _load_brain(
    repository: ExperimentRepository,
    experiment_id: str,
    generation: int,
    member_id: str,
) -> dict[str, Any]:
    individual = _load_individual(repository, experiment_id, generation, member_id)
    base = (repository.root / experiment_id).resolve()
    path = (base / individual["brain_snapshot"]).resolve()
    if base not in path.parents:
        raise ValueError("Caminho de snapshot fora do diretório do experimento.")
    return json.loads(path.read_text(encoding="utf-8"))


def _window(start_tick: int, end_tick: int | None, limit: int) -> tuple[int, int | None, int]:
    for name, value in (("start_tick", start_tick), ("limit", limit)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} deve ser inteiro.")
    if end_tick is not None and (isinstance(end_tick, bool) or not isinstance(end_tick, int)):
        raise ValueError("end_tick deve ser inteiro.")
    if start_tick < 0:
        raise ValueError("start_tick não pode ser negativo.")
    if end_tick is not None and end_tick < start_tick:
        raise ValueError("end_tick não pode ser menor que start_tick.")
    if limit < 1:
        raise ValueError("limit deve ser positivo.")
    return start_tick, end_tick, min(limit, MAX_TICK_LIMIT)


def _sensor_layout(record: dict[str, Any], observation_size: int) -> list[dict[str, Any]] | None:
    """Blocos nomeados da observação, com ``start``; ``None`` se o registro não os traz ou não fecham.

    Registros anteriores ao F19-I não gravam o layout; nesses casos não se inventa rótulo.
    """
    raw = record.get("metadata", {}).get("sensor_layout")
    if not isinstance(raw, list) or not raw:
        return None
    blocks: list[dict[str, Any]] = []
    start = 0
    for item in raw:
        if not isinstance(item, dict):
            return None
        size = item.get("output_size")
        name = item.get("name")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0 or not isinstance(name, str):
            return None
        blocks.append({"name": name, "start": start, "output_size": size})
        start += size
    return blocks if start == observation_size else None


def _in_window(item: dict[str, Any], start_tick: int, end_tick: int | None) -> bool:
    tick = int(item["tick"])
    return tick >= start_tick and (end_tick is None or tick <= end_tick)


def _layer_summary(traces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    layer_count = max((len(item.get("activations", [])) for item in traces), default=0)
    summary = []
    for layer in range(layer_count):
        values = [
            abs(value)
            for item in traces
            if layer < len(item.get("activations", []))
            for value in item["activations"][layer]
        ]
        summary.append({
            "layer": layer,
            "samples": len(values),
            "mean_absolute_activation": _mean(values),
            "maximum_absolute_activation": max(values, default=0.0),
        })
    return summary


def _mean(values) -> float:
    items = list(values)
    return sum(items) / len(items) if items else 0.0
