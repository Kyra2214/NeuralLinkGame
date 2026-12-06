"""Testes dos relatórios periódicos e do resumo final de `main` (examples/run_a_to_b_population.py).

Submódulo 5. Reutiliza as simulações de vida do arquivo do laço (submódulo 4): o fixture
``env`` substitui ``_make_life``, ``random``, os arquivos de curiosidade/comportamento e o
gerenciador de memória da população; chat, depósito, log e resumo são reais.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from neural_link_game.examples import run_a_to_b_population as mod
from neural_link_game.examples.reference_maps import create_single_goal_400_phase

# O fixture ``env`` e os auxiliares vêm do arquivo do laço (pytest insere ``tests/`` no caminho).
from test_example_run_a_to_b_main_loop import (  # noqa: F401
    combine, dies_at, discovers_at, env, launch, log_events, succeeds_at, summary,
)

HEADERS = ["INDIVÍDUO", "GER.", "PASSOS", "PONTOS", "CURIOSIDADE", "POSIÇÃO",
           "AÇÃO / EXPLORAÇÃO", "NASCIMENTO / HERANÇA"]


def moves_at(tick, x, y):
    def script(ep):
        if ep.world.tick == tick:
            ep.agent.transform.position = SimpleNamespace(x=x, y=y)
    return script


def reports(text):
    """Separa o texto impresso em blocos de relatório (um por 'RODADA n')."""
    blocks = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("RODADA "):
            blocks.append(lines[index:index + 12])
    return blocks


def rows_of(block):
    rows = {}
    for line in block:
        if line.startswith("nd-"):
            cells = [cell.strip() for cell in line.split(" | ", 7)]
            rows[cells[0]] = cells
    return rows


# ----------------------------------------------------------------------------- relatórios
def test_no_report_before_the_hundredth_round(tmp_path, env, capsys):
    launch(tmp_path, population=2, steps=99)
    assert reports(capsys.readouterr().out) == []
    assert env.curiosity.flushes == 1


def test_report_is_printed_at_every_hundredth_round_and_flushes_curiosity(tmp_path, env, capsys):
    launch(tmp_path, population=2, steps=200)
    out = capsys.readouterr().out
    blocks = reports(out)
    assert len(blocks) == 2
    assert blocks[0][0] == "RODADA 100 | vidas criadas: 2 | encerradas: 0 | indivíduos ativos: 2"
    assert blocks[1][0] == "RODADA 200 | vidas criadas: 2 | encerradas: 0 | indivíduos ativos: 2"
    assert env.curiosity.flushes == 3  # um por relatório e um no fim
    assert ("=" * 150) in out


def test_report_table_has_headers_separator_and_one_row_per_active_life(tmp_path, env, capsys):
    launch(tmp_path, population=2, steps=100)
    block = reports(capsys.readouterr().out)[0]
    header = [cell.strip() for cell in block[1].split(" | ")]
    assert header == HEADERS
    assert set(block[2]) <= {"-", "+"} and "-+-" in block[2]
    rows = rows_of(block)
    assert set(rows) == {"nd-000", "nd-001"}
    assert len(rows["nd-000"]) == 8


def test_report_row_of_an_initial_life(tmp_path, env, capsys):
    launch(tmp_path, population=2, steps=100)
    row = rows_of(reports(capsys.readouterr().out)[0])["nd-000"]
    assert row[1:6] == ["0", "100", "+0", "50.0", "(10.0,200.0)"]
    assert row[6] == "0 descobertas; 1 células novas; deslocou 0.0"
    assert row[7] == "População inicial | aleatório"


def test_second_report_shows_only_what_changed_since_the_first(tmp_path, env, capsys):
    env.plan = {0: combine(moves_at(150, 13.0, 204.0), discovers_at(150, [{"x": 7, "y": 8}]))}
    launch(tmp_path, population=2, steps=200)
    first, second = [rows_of(block) for block in reports(capsys.readouterr().out)]
    assert first["nd-000"][6] == "0 descobertas; 1 células novas; deslocou 0.0"
    assert second["nd-000"][6] == "+1 descobertas; 1 células novas; deslocou 5.0"
    assert second["nd-001"][6] == "0 descobertas; 0 células novas; deslocou 0.0"
    assert second["nd-000"][2] == "200" and second["nd-000"][4] == "100.0"


def test_report_row_of_a_life_born_from_a_parent_shows_parent_sigma_and_topology(tmp_path, env, capsys, monkeypatch):
    original = mod._make_life

    def with_topology(**kwargs):
        episode = original(**kwargs)
        if kwargs["serial"] == 2:
            episode.genetic_metadata = {
                "topology_mutation": "add_neuron", "mutated_parameters": 3, "hidden_layers": [6],
            }
        return episode

    monkeypatch.setattr(mod, "_make_life", with_topology)
    env.initial_scores = {1: 5}
    env.plan = {0: dies_at(50)}
    launch(tmp_path, population=2, steps=100)
    block = reports(capsys.readouterr().out)[0]
    assert block[0] == "RODADA 100 | vidas criadas: 3 | encerradas: 1 | indivíduos ativos: 2"
    row = rows_of(block)["nd-002"]
    assert row[1:4] == ["1", "50", "+0"] and row[4] == "25.0"
    assert row[7] == "Pai nd-001 | σ=0.15 | topologia: add_neuron"


def test_report_row_of_a_life_born_without_a_parent_shows_the_birth_reason(tmp_path, env, capsys):
    env.plan = {0: dies_at(50, reason="timeout", status="timeout")}
    launch(tmp_path, population=1, steps=100)
    row = rows_of(reports(capsys.readouterr().out)[0])["nd-001"]
    assert row[7] == "Nova linhagem | timeout"
    assert row[1] == "0"


def test_report_without_topology_change_says_so(tmp_path, env, capsys):
    env.initial_scores = {1: 5}
    env.plan = {0: dies_at(50)}
    launch(tmp_path, population=2, steps=100)
    row = rows_of(reports(capsys.readouterr().out)[0])["nd-002"]
    assert row[7] == "Pai nd-001 | σ=0.15 | topologia: sem alteração"


def test_report_archives_the_collective_chat_for_the_phase_map(tmp_path, env, capsys, monkeypatch):
    calls = []
    monkeypatch.setattr(
        mod, "_archive_collective_chat",
        lambda deposit, knowledge, map_id: calls.append((deposit, knowledge, map_id)) or 0,
    )
    launch(tmp_path, population=1, steps=200)
    phase = create_single_goal_400_phase()
    expected = f"{phase.phase_id}:revision:{phase.revision}:grid:10"
    assert [call[2] for call in calls] == [expected, expected]
    assert all(call[0] is not None and call[1] is not None for call in calls)


# ----------------------------------------------------------------------- vitória e resumo
def test_victory_prints_the_winner_and_the_closing_lines(tmp_path, env, capsys):
    env.plan = {0: succeeds_at(2)}
    code, out = launch(tmp_path, population=2, steps=50)
    text = capsys.readouterr().out
    assert code == 0
    assert "VITÓRIA: ind-000 | passos: 2 | pontuação: 0" in text
    assert "Vidas encerradas antes da vitória: 0" in text
    assert f"Registro: {out}" in text and "Encerramento: victory" in text
    assert reports(text) == []


def test_no_victory_line_without_a_winner(tmp_path, env, capsys):
    launch(tmp_path, population=1, steps=1)
    text = capsys.readouterr().out
    assert "VITÓRIA" not in text and "Encerramento: max_population_steps" in text


def test_summary_file_is_indented_json_with_the_run_configuration(tmp_path, env):
    code, out = launch(tmp_path, population=2, steps=3, extra=("--seed", "5", "--penalty-regime", "contextual"))
    assert code == 1
    assert out.read_text(encoding="utf-8").startswith('{\n  "experiment": "a-to-b-2plusx",\n')
    data = summary(out)
    assert data["penalty_regime"] == "contextual" and data["seed"] == 5
    assert data["individual_map_sensor"] is True and data["enriched_chat_decision"] is True
    assert data["contextual_planning"] is True and data["memory_architecture"] == "2+x"
    assert data["population_size"] == 2 and data["max_population_steps"] == 3
    assert data["life_max_steps"] == 400 and data["minimum_score"] == -30
    assert data["world"] == {"width": 400, "height": 400, "start": [0, 200], "goal": [300, 200]}
    assert data["population_steps"] == 3 and data["lives_created"] == 2
    assert data["lives_ended_before_victory"] == 0 and data["recent_lives"] == []
    assert data["winner"] is None and data["stop_reason"] == "max_population_steps"
    assert data["logs"] == str(out.parent / "individual-logs.jsonl")


def test_summary_memory_block_describes_databases_archives_and_communication(tmp_path, env, monkeypatch):
    original = mod._make_life

    def configured(**kwargs):
        episode = original(**kwargs)
        manager = kwargs["population_memory"]
        manager.database_count = 5
        manager._active[episode.agent_id] = SimpleNamespace(
            database_path=Path(tmp_path / "db" / f"{episode.agent_id}.sqlite3")
        )
        if kwargs["serial"] == 0:
            episode.collective_communication_stats = {
                "messages_sent": 3, "messages_received": 2, "actions_reused": 1}
            episode.collective_publication_stats = {
                "published": 2, "withheld": 1, "wait_ticks_total": 6, "max_queue_length": 4}
            episode._pending_collective_publications = [1, 2]
        elif kwargs["serial"] == 1:
            episode.collective_communication_stats = {
                "messages_sent": 1, "messages_received": 1, "actions_reused": 1}
            episode.collective_publication_stats = {
                "published": 1, "withheld": 0, "wait_ticks_total": 2, "max_queue_length": 7}
        return episode

    monkeypatch.setattr(mod, "_make_life", configured)
    env.archive_preseed = 4
    code, out = launch(tmp_path, population=2, steps=2)
    memory = summary(out)["memory"]
    assert memory["architecture"] == "2+x"
    assert memory["heritage_database"].endswith("heritage.sqlite3")
    assert memory["chat_database"].endswith("chat.sqlite3")
    assert memory["individual_database_count"] == 3
    assert memory["active_individual_databases"] == {
        "ind-000": str(tmp_path / "db" / "ind-000.sqlite3"),
        "ind-001": str(tmp_path / "db" / "ind-001.sqlite3"),
    }
    assert memory["behavior_archive"].endswith("behavior-archive.json")
    assert memory["behavior_archive_entries"] == 4  # só as 4 preexistentes: nenhuma vida terminou
    assert memory["curiosity"] == {"states": 0}
    assert memory["communication_active_lives"] == {
        "messages_sent": 4, "messages_received": 3, "actions_reused": 2}
    queue = memory["publication_queue_active_lives"]
    assert queue["published"] == 3 and queue["withheld"] == 1 and queue["wait_ticks_total"] == 8
    assert queue["max_queue_length"] == 7 and queue["pending"] == 2
    assert queue["publish_rate"] == pytest.approx(0.75) and queue["mean_wait_ticks"] == pytest.approx(2.0)


def test_summary_lists_only_active_lives_in_the_database_map(tmp_path, env, monkeypatch):
    original = mod._make_life

    def registered(**kwargs):
        episode = original(**kwargs)
        kwargs["population_memory"]._active[episode.agent_id] = SimpleNamespace(
            database_path=Path(f"/x/{episode.agent_id}.sqlite3"))
        return episode

    monkeypatch.setattr(mod, "_make_life", registered)
    env.plan = {0: dies_at(1, reason="timeout", status="timeout")}
    code, out = launch(tmp_path, population=2, steps=1)
    assert summary(out)["memory"]["active_individual_databases"] == {
        "ind-002": "/x/ind-002.sqlite3", "ind-001": "/x/ind-001.sqlite3"}


def test_summary_counts_recent_lives_and_ended_lives_together(tmp_path, env):
    env.plan = {0: dies_at(1, reason="timeout", status="timeout")}
    code, out = launch(tmp_path, population=2, steps=2)
    data = summary(out)
    assert data["lives_created"] == 3 and data["lives_ended_before_victory"] == 1
    assert [life["individual_id"] for life in data["recent_lives"]] == ["ind-000"]
    assert log_events(out)[0]["event"] in {"life_ended", "birth"}


def test_curiosity_archive_is_flushed_before_the_summary_is_written(tmp_path, env):
    code, out = launch(tmp_path, population=1, steps=1)
    assert env.curiosity.flushes == 1 and out.exists()
