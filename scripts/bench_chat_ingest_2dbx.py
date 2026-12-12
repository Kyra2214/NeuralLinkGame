"""Medição de desempenho do chat (2db+x, §8.2) — antes/depois da Onda 2.

Cenário curto e reproduzível: N ticks × M vivos partilhando um
``WorldKnowledgeMemory`` (banco de chat), modo ``continuous``, com
mensagens publicadas antes do laço. Conta, por tick e por vivo:

- ``read_messages`` — 1 chamada = 1 SELECT no banco de chat fora de
  rodada (ver ``world_knowledge.read_messages``; dentro de rodada o
  cache serve todos os leitores com 1 SELECT por rodada);
- tempo de parede total e por tick/vivo;
- mensagens recebidas e agregados de ``transition-evidence``.

E mede o custo do defeito C-B5: reset() + re-ingestão — quantas
mensagens são relidas e quanto os agregados dobram.

Uso:
    python scripts/bench_chat_ingest_2dbx.py [--ticks 100] [--vivos 5]
        [--messages 20] [--out caminho.json]

Não faz parte da suíte: é um roteiro de medição da Onda 2.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.semantic_memory import SemanticMemory
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory

OBSERVATION = (0.1, 0.2, 0.3)


def _episode(memory, individual_id, *, semantic=None):
    episode = EpisodeRunner(
        create_single_goal_400_phase(), individual_id=individual_id,
    )
    episode.world_knowledge_memory = memory
    episode.collective_communication_enabled = True
    if semantic is not None:
        episode.semantic_memory = semantic
    return episode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=int, default=100)
    parser.add_argument("--vivos", type=int, default=5)
    parser.add_argument("--messages", type=int, default=20)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="nlg-bench-chat-") as tmp:
        tmp_path = Path(tmp)
        memory = WorldKnowledgeMemory(tmp_path / "world.sqlite3")
        sender = _episode(memory, "sender-0")
        vivos = []
        for index in range(args.vivos):
            semantic = SemanticMemory(tmp_path / f"semantic-{index}.sqlite3")
            vivos.append(_episode(memory, f"vivo-{index}", semantic=semantic))

        # Publica a mistura antes do laço (metade interaction-result,
        # metade transition-evidence sobre um contexto fixo).
        signature = vivos[0].semantic_memory.signature(OBSERVATION)
        for index in range(args.messages):
            if index % 2 == 0:
                sender.send_collective_chat(
                    "interaction-result",
                    {"target_id": f"target-{index}", "interaction": "item.collected",
                     "result": "success", "tool": "key"},
                )
            else:
                sender.publish_collective_message(
                    "transition-evidence",
                    {"context_signature": signature, "reward": 2.0,
                     "consequences": ["item.collected"], "outcome": "positive",
                     "step": 0,
                     "evidence_scope": "observed_transition_without_action_or_coordinates"},
                    deferred=False,
                )

        # Conta chamadas a read_messages (1 SELECT no chat por chamada
        # fora de rodada) e tempo do laço de ingestão.
        calls = {"read_messages": 0}
        original_read = memory.read_messages

        def counting_read(*, map_id, reader_id, after_message_id=0, limit=100):
            calls["read_messages"] += 1
            return original_read(
                map_id=map_id, reader_id=reader_id,
                after_message_id=after_message_id, limit=limit,
            )

        memory.read_messages = counting_read  # type: ignore[method-assign]

        start = time.perf_counter()
        for _ in range(args.ticks):
            for vivo in vivos:
                vivo._ingest_collective_messages()
        elapsed = time.perf_counter() - start

        first_received = sum(
            vivo.collective_communication_stats["messages_received"] for vivo in vivos
        )
        evidence = vivos[0]._collective_context_evidence.get(signature, {})
        baseline = {
            "ticks": args.ticks,
            "vivos": args.vivos,
            "messages_published": args.messages,
            "read_messages_calls": calls["read_messages"],
            "selects_chat_por_tick_por_vivo": (
                calls["read_messages"] / max(1, args.ticks * args.vivos)
            ),
            "tempo_total_s": round(elapsed, 4),
            "tempo_ms_por_tick_por_vivo": round(
                elapsed * 1000 / max(1, args.ticks * args.vivos), 4
            ),
            "messages_received_total": first_received,
            "evidence_vivo0": {
                "reward_sum": evidence.get("reward_sum"),
                "count": evidence.get("count"),
            },
            "cursor_vivo0": vivos[0]._collective_message_cursor,
        }

        # C-B5: reset() + re-ingestão — quanto é relido e quanto dobra.
        calls_before = calls["read_messages"]
        received_before = vivos[0].collective_communication_stats["messages_received"]
        vivos[0].reset()
        cursor_after_reset = vivos[0]._collective_message_cursor
        vivos[0]._ingest_collective_messages()
        evidence_after = vivos[0]._collective_context_evidence.get(signature, {})
        reset_probe = {
            "cursor_apos_reset": cursor_after_reset,
            "read_messages_extras_apos_reset": calls["read_messages"] - calls_before,
            "messages_received_extras_apos_reset": (
                vivos[0].collective_communication_stats["messages_received"] - received_before
            ),
            "evidence_reward_sum_apos_reset": evidence_after.get("reward_sum"),
            "evidence_count_apos_reset": evidence_after.get("count"),
        }

        result = {**baseline, "reset_probe": reset_probe}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(
                json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8",
            )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
