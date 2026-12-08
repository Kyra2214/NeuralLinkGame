"""Benchmark do armazenamento da memória coletiva (SQLite), para medir no aparelho.

Execute explicitamente apenas na fase de validação/benchmark:
python -m neural_link_game.lab.storage_benchmark --individuals 20 --rounds 300 --repeat 3

Compara, no mesmo código e no mesmo sistema de arquivos, três configurações:

- ``anterior``: uma conexão por operação, ``synchronous=FULL``, cada operação confirma na hora;
- ``persistente_full``: conexão persistente e uma transação por rodada, ``synchronous=FULL``;
- ``padrao``: conexão persistente e uma transação por rodada, ``synchronous=NORMAL``.

A carga é sintética e declarada nos parâmetros: por rodada, cada indivíduo grava uma
observação de célula a cada ``--observe-every`` rodadas, publica uma mensagem a cada
``--message-every`` rodadas e lê o canal coletivo (desligável com ``--no-member-reads``);
a geração ao vivo lê todas as mensagens uma vez por rodada. Ela não mede a simulação, só o
custo do armazenamento; o custo real por rodada vem do campo ``storage`` do quadro ao vivo.
Use ``--directory`` para apontar o armazenamento interno do app, onde o ``fsync`` custa de verdade.

O benchmark é núcleo puro, sem dependência de interface.
"""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Any

from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

MODES: tuple[tuple[str, dict[str, Any]], ...] = (
    ("anterior", {"persistent_connection": False, "synchronous": "FULL"}),
    ("persistente_full", {"persistent_connection": True, "synchronous": "FULL"}),
    ("padrao", {"persistent_connection": True, "synchronous": "NORMAL"}),
)
MAP_ID = "benchmark:revision:1"


def _run_once(
    directory: Path, options: dict[str, Any], *, individuals: int, rounds: int,
    observe_every: int, message_every: int, member_reads: bool,
) -> dict[str, Any]:
    workdir = Path(tempfile.mkdtemp(prefix="nlg-storage-", dir=directory))
    try:
        memory = WorldKnowledgeMemory(workdir / "world.sqlite3", **options)
        memory.reset_stats()
        names = [f"i{index}" for index in range(individuals)]
        cursor = 0
        started = perf_counter()
        for tick in range(1, rounds + 1):
            with memory.round():
                for index, name in enumerate(names):
                    if (tick + index) % observe_every == 0:
                        memory.record_cell_observation(
                            map_id=MAP_ID, cell_x=tick, cell_y=index,
                            attributes={"block_id": f"{tick}:{index}", "observed": True},
                            individual_id=name, generation=0, episode_id=f"e-{name}",
                            tick=tick, entry_direction="1:0",
                            experience_note="individual-traversed-cell",
                        )
                    if (tick + index) % message_every == 0:
                        memory.publish_message(
                            map_id=MAP_ID, sender_id=name, generation=0,
                            episode_id=f"e-{name}", tick=tick,
                            message_type="inactivity-warning", payload={"penalty": -1},
                        )
                    if member_reads:
                        memory.read_messages(map_id=MAP_ID, reader_id=name, after_message_id=cursor)
                # Módulo 24: o benchmark lê como "operator" — só o que é
                # transmitido PUBLIC (as inactivity-warning publicadas).
                for message in memory.read_all_messages(
                    map_id=MAP_ID, reader_id="operator",
                    after_message_id=cursor, limit=500,
                ):
                    cursor = max(cursor, int(message["message_id"]))
        elapsed = perf_counter() - started
        stats = memory.stats()
        memory.close()
        connection = sqlite3.connect(workdir / "world.sqlite3")
        try:
            rows = connection.execute("SELECT COUNT(*) FROM cell_observations").fetchone()[0]
            messages = connection.execute("SELECT COUNT(*) FROM collective_messages").fetchone()[0]
        finally:
            connection.close()
        return {
            "seconds": elapsed,
            "ms_per_round": 1000.0 * elapsed / rounds,
            "rows_persisted": rows,
            "messages_persisted": messages,
            "storage": stats,
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def run_storage_benchmark(
    *, directory: Path | None = None, individuals: int = 20, rounds: int = 300,
    repeat: int = 3, observe_every: int = 2, message_every: int = 10,
    member_reads: bool = True,
) -> dict[str, Any]:
    for name, value in (("individuals", individuals), ("rounds", rounds), ("repeat", repeat),
                        ("observe_every", observe_every), ("message_every", message_every)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} deve ser inteiro positivo.")
    base = Path(directory).expanduser() if directory is not None else Path(tempfile.gettempdir())
    base.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {}
    for label, options in MODES:
        runs = [
            _run_once(
                base, options, individuals=individuals, rounds=rounds,
                observe_every=observe_every, message_every=message_every,
                member_reads=member_reads,
            )
            for _ in range(repeat)
        ]
        middle = sorted(runs, key=lambda item: item["ms_per_round"])[len(runs) // 2]
        results[label] = {
            "options": dict(options),
            "ms_per_round_median": median(item["ms_per_round"] for item in runs),
            "ms_per_round_runs": [round(item["ms_per_round"], 4) for item in runs],
            "median_run": middle,
        }
    baseline = results["anterior"]["ms_per_round_median"]
    for label, item in results.items():
        item["speedup_vs_anterior"] = (
            round(baseline / item["ms_per_round_median"], 3)
            if item["ms_per_round_median"] > 0 else None
        )
    return {
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "sys_platform": sys.platform,
            "machine": platform.machine(),
            "sqlite_library": sqlite3.sqlite_version,
            "directory": str(base),
        },
        "parameters": {
            "individuals": individuals, "rounds": rounds, "repeat": repeat,
            "observe_every": observe_every, "message_every": message_every,
            "member_reads": member_reads,
        },
        "synthetic_workload": True,
        "results": results,
    }


def format_report(report: dict[str, Any]) -> str:
    env, params = report["environment"], report["parameters"]
    lines = [
        f"Python {env['python']} ({env['sys_platform']}, {env['machine']}), SQLite {env['sqlite_library']}",
        f"{params['individuals']} indivíduos x {params['rounds']} rodadas, "
        f"mediana de {params['repeat']} execuções; carga sintética em {env['directory']}",
    ]
    for label, item in report["results"].items():
        run = item["median_run"]["storage"]
        lines.append(
            f"{label:>17}: {item['ms_per_round_median']:8.3f} ms/rodada  "
            f"x{item['speedup_vs_anterior']}  "
            f"transações/rodada {run['rounds']['avg_transactions']}  "
            f"conexões abertas após o início {run['totals']['connections_opened']}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark do armazenamento da memória coletiva.")
    parser.add_argument("--individuals", type=int, default=20)
    parser.add_argument("--rounds", type=int, default=300)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--observe-every", type=int, default=2)
    parser.add_argument("--message-every", type=int, default=10)
    parser.add_argument("--no-member-reads", action="store_true")
    parser.add_argument("--directory", type=Path, default=None,
                        help="Pasta onde os bancos temporários são criados (use o armazenamento do app).")
    parser.add_argument("--output", type=Path, default=None, help="Grava o relatório em JSON.")
    args = parser.parse_args(argv)
    report = run_storage_benchmark(
        directory=args.directory, individuals=args.individuals, rounds=args.rounds,
        repeat=args.repeat, observe_every=args.observe_every,
        message_every=args.message_every, member_reads=not args.no_member_reads,
    )
    print(format_report(report))
    if args.output is not None:
        args.output.expanduser().write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
