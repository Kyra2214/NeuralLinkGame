"""Benchmark de episódio completo: sensores, rede neural e motor, por etapa.

Execute explicitamente apenas na fase de validação/benchmark:
python -m neural_link_game.lab.episode_benchmarks --individuals 20 --steps 300

Cada indivíduo roda em seu próprio ``EpisodeRunner`` (como no ``PopulationRunner``),
com uma rede neural de pesos aleatórios reproduzíveis decidindo a ação a cada passo,
sobre uma fase de referência do projeto. O tempo total vem de uma passagem sem
instrumentação; a divisão por etapa vem de uma segunda passagem com cronômetros nos
métodos do motor (que acrescenta custo próprio, informado no relatório).

O benchmark é núcleo puro, sem dependência de interface.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter
from typing import Any, Callable, Iterator

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.memory_usage import process_resident_memory_bytes
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.experience import ExperienceBuffer
from neural_link_game.domain.individual import ModularIndividual
from neural_link_game.domain.scoring import ScoreTracker
from neural_link_game.domain.sensors import (
    BodyDimensionsSensor,
    ContactSensor,
    GoalVectorSensor,
    ProximitySensor,
    RaySensor,
    SelfStateSensor,
    SensorSuite,
)
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.objectives import ObjectiveSystem
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.recording import EpisodeRecorder
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.engine.world import World
from neural_link_game.examples.reference_maps import (
    create_alternative_route_phase,
    create_compound_interaction_phase,
    create_exploration_return_phase,
    create_simple_route_phase,
)

PHASES: dict[str, Callable[[], Any]] = {
    "simple": create_simple_route_phase,
    "alternative": create_alternative_route_phase,
    "exploration": create_exploration_return_phase,
    "compound": create_compound_interaction_phase,
}

# (rótulo da etapa, classe, método). Cada método é cronometrado sem aninhamento entre si.
_STAGES: tuple[tuple[str, type, str], ...] = (
    ("sensores", SensorSuite, "observe"),
    ("rede_neural", NeuralNetwork, "forward_with_trace"),
    ("registro_trace_rede", EpisodeRecorder, "record_network_trace"),
    ("acao_do_corpo", ModularIndividual, "act"),
    ("cenario", ScenarioSystem, "update"),
    ("fisica", PhysicsSystem, "update"),
    ("objetivos", ObjectiveSystem, "update"),
    ("registro_obs_acao", EpisodeRecorder, "record_observation"),
    ("registro_obs_acao", EpisodeRecorder, "record_action"),
    ("mundo_eventos", World, "begin_step"),
    ("mundo_eventos", World, "finish_step"),
    ("pontuacao", ScoreTracker, "consume"),
    ("pontuacao", ScoreTracker, "update_motion"),
    ("experiencia", ExperienceBuffer, "append"),
    ("contexto_memoria", EpisodeRunner, "resolve_memory_context"),
)

# Subdivisão do custo de ``sensores``: aninhada em SensorSuite.observe, portanto fora da soma.
_SENSOR_STAGES: tuple[tuple[str, type, str], ...] = (
    ("sensores/SelfStateSensor", SelfStateSensor, "read"),
    ("sensores/RaySensor", RaySensor, "read"),
    ("sensores/ContactSensor", ContactSensor, "read"),
    ("sensores/GoalVectorSensor", GoalVectorSensor, "read"),
    ("sensores/ProximitySensor", ProximitySensor, "read"),
    ("sensores/BodyDimensionsSensor", BodyDimensionsSensor, "read"),
)

_WARNING = "Resultados são medidos somente quando este comando for executado."


class _StageTimer:
    def __init__(self) -> None:
        self.seconds: dict[str, float] = {}
        self.calls: dict[str, int] = {}

    def add(self, label: str, elapsed: float) -> None:
        self.seconds[label] = self.seconds.get(label, 0.0) + elapsed
        self.calls[label] = self.calls.get(label, 0) + 1


@contextmanager
def _instrumented(timer: _StageTimer) -> Iterator[None]:
    """Envolve métodos de classe com cronômetros e os restaura ao sair."""
    restored: list[tuple[type, str, Any, bool]] = []
    try:
        for label, owner, name in (*_STAGES, *_SENSOR_STAGES):
            had_own = name in owner.__dict__
            original = getattr(owner, name)

            def make(original=original, label=label):
                def wrapper(*args, **kwargs):
                    started = perf_counter()
                    try:
                        return original(*args, **kwargs)
                    finally:
                        timer.add(label, perf_counter() - started)
                return wrapper

            setattr(owner, name, make())
            restored.append((owner, name, original, had_own))
        yield
    finally:
        for owner, name, original, had_own in reversed(restored):
            if had_own:
                setattr(owner, name, original)
            else:
                delattr(owner, name)


def _parse_hidden(text: str) -> tuple[int, ...]:
    try:
        sizes = tuple(int(part) for part in text.split(",") if part.strip())
    except ValueError as exc:
        raise ValueError("hidden deve ser lista de inteiros, por exemplo 16,12.") from exc
    if not sizes or any(size < 1 for size in sizes):
        raise ValueError("hidden deve conter inteiros positivos.")
    return sizes


def _build(
    phase_name: str,
    individuals: int,
    hidden: tuple[int, ...],
    seed: int,
    max_steps: int,
) -> tuple[list[EpisodeRunner], float]:
    phase = PHASES[phase_name]()
    config = SimulationConfig(seed=seed, max_steps_per_episode=max_steps)
    started = perf_counter()
    runners: list[EpisodeRunner] = []
    for index in range(individuals):
        runner = EpisodeRunner(phase, config, individual_id=f"bench-{index:04d}")
        # Contrato de entradas do episódio (o mesmo que
        # EpisodeRunner.attach_brain verifica): sensores + blocos extras — o
        # bloco de rota (12) é sempre ligado — + entradas cooperativas.
        # Dimensionar só pelos sensores (32) subdimensiona o cérebro (44)
        # e o attach recusa.
        network = NeuralNetwork(
            NeuralNetworkConfig(
                input_size=(
                    runner.agent.get_component(SensorSuite).input_size
                    + runner.extra_input_size
                    + runner.cooperative_input_size
                ),
                hidden_layers=hidden,
                output_size=(
                    runner.agent.action_size
                    + runner.extra_output_size
                    + runner.cooperative_output_size
                ),
            ),
            seed=seed + index,
            interface=runner.observation_interface(),
        )
        runner.attach_brain(network, brain_id=f"bench-brain-{index:04d}")
        runners.append(runner)
    return runners, perf_counter() - started


def _run(runners: list[EpisodeRunner], steps: int) -> dict[str, float | int]:
    """Roda ``steps`` passos por indivíduo, como ``EpisodeRunner.run_brain``."""
    tick_seconds = 0.0
    reset_seconds = 0.0
    resets = 0
    ticks = 0
    for runner in runners:
        done = 0
        while done < steps:
            if runner.status != "running":
                started = perf_counter()
                runner.reset()
                reset_seconds += perf_counter() - started
                resets += 1
                continue
            started = perf_counter()
            # Observação completa do episódio (sensores + blocos extras,
            # incluindo a rota, sempre ligada) — como EpisodeRunner.run_brain.
            # ``agent.observe`` devolve só os sensores (32) e o cérebro
            # espera o contrato completo (44); alimentar o cérebro com a
            # observação parcial falha em ``brain.decide``.
            observation = runner.observe()
            action = runner.decide(observation)
            runner.step(action)
            tick_seconds += perf_counter() - started
            done += 1
            ticks += 1
    return {
        "ticks": ticks,
        "tick_seconds": tick_seconds,
        "reset_seconds": reset_seconds,
        "resets": resets,
    }


def run_episode_benchmark(
    *,
    phase: str = "simple",
    individuals: int = 20,
    steps: int = 300,
    hidden: tuple[int, ...] = (16, 12),
    seed: int = 0,
    repeats: int = 3,
    episode_max_steps: int = 10_000,
) -> dict[str, Any]:
    if phase not in PHASES:
        raise ValueError(f"Fase desconhecida: {phase!r}.")
    if individuals < 1 or steps < 1 or repeats < 1 or episode_max_steps < 1:
        raise ValueError("individuals, steps, repeats e episode_max_steps devem ser positivos.")

    rss_before = process_resident_memory_bytes()

    # Passagens sem instrumentação: tempo total confiável.
    plain_runs: list[dict[str, float | int]] = []
    setup_seconds = 0.0
    sample_runner: EpisodeRunner | None = None
    for _ in range(repeats):
        runners, setup = _build(phase, individuals, hidden, seed, episode_max_steps)
        setup_seconds = setup
        sample_runner = sample_runner or runners[0]
        plain_runs.append(_run(runners, steps))
    rss_after = process_resident_memory_bytes()

    per_tick_ms = [
        run["tick_seconds"] / run["ticks"] * 1000.0 for run in plain_runs
    ]
    best_ms = median(per_tick_ms)
    resets = sum(int(run["resets"]) for run in plain_runs)
    reset_seconds = sum(float(run["reset_seconds"]) for run in plain_runs)

    # Passagem instrumentada: apenas para dividir o custo por etapa.
    timer = _StageTimer()
    runners, _ = _build(phase, individuals, hidden, seed, episode_max_steps)
    with _instrumented(timer):
        instrumented = _run(runners, steps)
    ticks = int(instrumented["ticks"])
    loop_seconds = float(instrumented["tick_seconds"])
    stage_rows = []
    labeled = 0.0
    top_level = [label for label in timer.seconds if "/" not in label]
    for label in sorted(top_level, key=lambda key: -timer.seconds[key]):
        seconds = timer.seconds[label]
        labeled += seconds
        stage_rows.append({
            "etapa": label,
            "chamadas_por_passo": round(timer.calls[label] / ticks, 3),
            "ms_por_passo": round(seconds / ticks * 1000.0, 6),
            "percentual": round(seconds / loop_seconds * 100.0, 2),
        })
    other = max(loop_seconds - labeled, 0.0)
    stage_rows.append({
        "etapa": "outros_nao_instrumentados",
        "chamadas_por_passo": None,
        "ms_por_passo": round(other / ticks * 1000.0, 6),
        "percentual": round(other / loop_seconds * 100.0, 2),
    })
    sensors_total = timer.seconds.get("sensores", 0.0)
    sensor_rows = []
    for label in sorted(
        (key for key in timer.seconds if key.startswith("sensores/")),
        key=lambda key: -timer.seconds[key],
    ):
        seconds = timer.seconds[label]
        sensor_rows.append({
            "sensor": label.split("/", 1)[1],
            "chamadas_por_passo": round(timer.calls[label] / ticks, 3),
            "ms_por_passo": round(seconds / ticks * 1000.0, 6),
            "percentual_dos_sensores": (
                round(seconds / sensors_total * 100.0, 2) if sensors_total else None
            ),
        })
    instrumented_ms = loop_seconds / ticks * 1000.0

    network = sample_runner.agent.brain if sample_runner is not None else None
    frame_ms = 1000.0 / 60.0
    return {
        "warning": _WARNING,
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "sys_platform": sys.platform,
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "workload": {
            "phase": phase,
            "individuals": individuals,
            "steps_per_individual": steps,
            "repeats": repeats,
            "episode_max_steps": episode_max_steps,
            "hidden_layers": list(hidden),
            "input_size": getattr(network, "input_size", None),
            "output_size": getattr(network, "output_size", None),
            "parameter_count": getattr(network, "parameter_count", None),
            "fixed_delta_seconds": 1.0 / 60.0,
        },
        "result": {
            "ms_per_agent_tick": round(best_ms, 6),
            "ms_per_agent_tick_runs": [round(value, 6) for value in per_tick_ms],
            "agent_ticks_per_second": round(1000.0 / best_ms, 2) if best_ms else None,
            "agents_per_60fps_frame_estimate": int(frame_ms // best_ms) if best_ms else None,
            "episode_resets": resets,
            "episode_reset_ms_mean": round(reset_seconds / resets * 1000.0, 4) if resets else None,
            "setup_seconds_for_all_individuals": round(setup_seconds, 4),
        },
        "breakdown": {
            "note": (
                "Percentuais vêm de uma passagem com cronômetros nos métodos do motor; "
                "o custo dos próprios cronômetros está incluído."
            ),
            "instrumented_ms_per_agent_tick": round(instrumented_ms, 6),
            "instrumentation_overhead_ratio": round(instrumented_ms / best_ms, 3) if best_ms else None,
            "stages": stage_rows,
            "sensor_detail": sensor_rows,
        },
        "memory": {
            "rss_before_bytes": rss_before,
            "rss_after_bytes": rss_after,
        },
    }


def format_report(report: dict[str, Any]) -> str:
    work = report["workload"]
    result = report["result"]
    lines = [
        f"Fase: {work['phase']} | indivíduos: {work['individuals']} | passos/indivíduo: "
        f"{work['steps_per_individual']} | rede: {work['input_size']}→"
        f"{'→'.join(str(size) for size in work['hidden_layers'])}→{work['output_size']} "
        f"({work['parameter_count']} parâmetros)",
        f"Python {report['environment']['python']} ({report['environment']['sys_platform']}, "
        f"{report['environment']['machine']})",
        "",
        f"Custo por passo de indivíduo: {result['ms_per_agent_tick']:.3f} ms "
        f"(mediana de {work['repeats']} rodadas: {result['ms_per_agent_tick_runs']})",
        f"Passos de indivíduo por segundo: {result['agent_ticks_per_second']}",
        f"Indivíduos por quadro de 60 fps (estimativa): {result['agents_per_60fps_frame_estimate']}",
        f"Reinícios de episódio: {result['episode_resets']} "
        f"(média {result['episode_reset_ms_mean']} ms cada, fora do custo por passo)",
        "",
        "Divisão por etapa (passagem instrumentada):",
    ]
    for row in report["breakdown"]["stages"]:
        calls = "" if row["chamadas_por_passo"] is None else f"  {row['chamadas_por_passo']:>5} chamadas/passo"
        lines.append(f"  {row['etapa']:<28}{row['ms_por_passo']:>9.4f} ms {row['percentual']:>6.2f}%{calls}")
    if report["breakdown"]["sensor_detail"]:
        lines.append("")
        lines.append("Dentro de sensores (por tipo, % do custo de sensores):")
        for row in report["breakdown"]["sensor_detail"]:
            lines.append(
                f"  {row['sensor']:<28}{row['ms_por_passo']:>9.4f} ms {row['percentual_dos_sensores']:>6.2f}%"
                f"  {row['chamadas_por_passo']:>5} chamadas/passo"
            )
    lines.append(
        "Razão instrumentado/sem instrumentação: "
        f"{report['breakdown']['instrumentation_overhead_ratio']} (perto de 1 = cronômetros baratos; "
        "diferenças pequenas misturam ruído entre passagens)."
    )
    return "\n".join(lines)


def write_report(report: dict[str, Any], output: str) -> None:
    if output:
        destination = Path(output).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark de episódio completo (sensores + rede neural + motor)."
    )
    parser.add_argument("--phase", choices=sorted(PHASES), default="simple")
    parser.add_argument("--individuals", type=int, default=20)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--hidden", default="16,12", help="camadas ocultas, ex.: 16,12")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--episode-max-steps", type=int, default=10_000,
        help="limite de passos do episódio; ao terminar, o episódio é reiniciado",
    )
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)
    try:
        report = run_episode_benchmark(
            phase=args.phase,
            individuals=args.individuals,
            steps=args.steps,
            hidden=_parse_hidden(args.hidden),
            seed=args.seed,
            repeats=args.repeats,
            episode_max_steps=args.episode_max_steps,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(format_report(report))
    write_report(report, args.output)
    if args.output:
        print(f"\nRelatório JSON: {Path(args.output).expanduser().resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
