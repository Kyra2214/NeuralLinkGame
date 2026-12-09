"""Testes do início de `main` (examples/run_a_to_b_population.py): CLI, validações e preparação.

Todas as execuções usam ``--max-population-steps 1``: o laço roda uma rodada e encerra,
o que basta para observar argumentos, efeitos em disco e o cabeçalho impresso.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from neural_link_game.examples import run_a_to_b_population as mod
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.world_knowledge import DEFAULT_MESSAGE_TTL_ROUNDS, WorldKnowledgeMemory


def run(tmp_path, *extra, population=2, steps=1, name="run"):
    out = tmp_path / name / "result.json"
    mem = tmp_path / name / "memory"
    argv = ["--output", str(out), "--memory-dir", str(mem),
            # Fase F: os testes correm em tmpfs (pytest tmp_path) e aceitam
            # explicitamente a perda; a produção recusa-a.
            "--allow-ephemeral-memory-dir",
            "--population-size", str(population), "--max-population-steps", str(steps), *extra]
    return mod.main(argv), out, mem


def summary(out):
    return json.loads(out.read_text(encoding="utf-8"))


# --------------------------------------------------------------------- padrões e resumo
def test_defaults_without_arguments_except_the_round_limit(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code = mod.main(["--max-population-steps", "1", "--allow-ephemeral-memory-dir"])
    assert code == 1
    out = tmp_path / "artifacts" / "a-to-b-2plusx" / "result.json"
    data = summary(out)
    assert data["seed"] == 7 and data["population_size"] == 10 and data["lives_created"] == 10
    assert data["penalty_regime"] == "contextual" and data["experiment"] == "a-to-b-2plusx"
    assert data["memory_architecture"] == "2+x" and data["memory"]["architecture"] == "2+x"
    assert data["individual_map_sensor"] is True and data["enriched_chat_decision"] is True
    assert data["contextual_planning"] is True
    assert (tmp_path / "artifacts" / "a-to-b-2plusx" / "individual-logs.jsonl").exists()
    assert (tmp_path / "artifacts" / "a-to-b-2plusx" / "memory" / "collective.sqlite3").exists()
    assert data["logs"] == str(out.parent / "individual-logs.jsonl") or data["logs"].endswith("individual-logs.jsonl")
    assert "EXPERIMENTO A-B | 10 INDIVÍDUOS ATIVOS | 1 RODADAS GLOBAIS" in capsys.readouterr().out


def test_default_round_limit_is_five_thousand(tmp_path, monkeypatch, capsys):
    def stop(self):
        raise RuntimeError("parar na primeira rodada")

    monkeypatch.setattr(WorldKnowledgeMemory, "round", stop)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError):
        mod.main(["--population-size", "1", "--allow-ephemeral-memory-dir"])
    assert "| 5000 RODADAS GLOBAIS |" in capsys.readouterr().out
    assert not (tmp_path / "artifacts" / "a-to-b-2plusx" / "result.json").exists()


def test_summary_describes_the_run_and_returns_one_without_a_winner(tmp_path, capsys):
    code, out, mem = run(tmp_path, "--seed", "11", population=3)
    assert code == 1
    data = summary(out)
    assert data["seed"] == 11 and data["population_size"] == 3 and data["lives_created"] == 3
    assert data["max_population_steps"] == 1 and data["population_steps"] == 1
    assert data["life_max_steps"] == 400 and data["minimum_score"] == -30
    assert data["world"] == {"width": 400, "height": 400, "start": [0, 200], "goal": [300, 200]}
    assert data["stop_reason"] == "max_population_steps" and data["winner"] is None
    assert data["lives_ended_before_victory"] == 0
    assert data["logs"] == str(out.parent / "individual-logs.jsonl")
    assert data["memory"]["heritage_database"].startswith(str(mem))
    text = capsys.readouterr().out
    assert f"Registro: {out}" in text and "Encerramento: max_population_steps" in text
    assert "Vidas encerradas antes da vitória: 0" in text


def test_experiment_id_names_the_run_and_the_default_directories(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code = mod.main(["--experiment-id", "Meu-Teste", "--population-size", "1",
                     "--max-population-steps", "1", "--allow-ephemeral-memory-dir"])
    assert code == 1
    out = tmp_path / "artifacts" / "meu-teste" / "result.json"
    assert summary(out)["experiment"] == "Meu-Teste"
    assert (tmp_path / "artifacts" / "meu-teste" / "memory").is_dir()
    with sqlite3.connect(
        tmp_path / "artifacts" / "meu-teste" / "memory" / "collective.sqlite3"
    ) as db:
        assert db.execute(
            "SELECT value FROM experiment_metadata WHERE key='experiment_id'"
        ).fetchone() == ("Meu-Teste",)
    assert "Experimento: Meu-Teste" in capsys.readouterr().out


def test_explicit_paths_are_used_and_the_log_sits_beside_the_result(tmp_path):
    code, out, mem = run(tmp_path, name="a/b")
    assert code == 1 and out.exists() and (out.parent / "individual-logs.jsonl").exists()
    assert (mem / "collective.sqlite3").exists() and (mem / "heritage.sqlite3").exists()
    assert (mem / "chat.sqlite3").exists() and (mem / "world-knowledge.sqlite3").exists()
    assert (mem / "curiosity-archive.json").exists()


def test_existing_empty_memory_directory_is_accepted(tmp_path):
    (tmp_path / "run" / "memory").mkdir(parents=True)
    code, out, mem = run(tmp_path)
    assert code == 1 and out.exists()


# ----------------------------------------------------------------------------- validações
def _error(tmp_path, capsys, *argv):
    with pytest.raises(SystemExit) as info:
        mod.main(list(argv))
    assert info.value.code == 2
    return capsys.readouterr().err


@pytest.mark.parametrize("size", ["0", "-3"])
def test_non_positive_population_is_a_usage_error_without_side_effects(tmp_path, capsys, size):
    out = tmp_path / "r" / "result.json"
    err = _error(tmp_path, capsys, "--population-size", size, "--output", str(out),
                 "--memory-dir", str(tmp_path / "r" / "memory"))
    assert "--population-size deve ser positivo." in err
    assert not (tmp_path / "r").exists()


@pytest.mark.parametrize("steps", ["0", "-1"])
def test_non_positive_round_limit_is_a_usage_error_without_side_effects(tmp_path, capsys, steps):
    err = _error(tmp_path, capsys, "--max-population-steps", steps,
                 "--output", str(tmp_path / "r" / "result.json"),
                 "--memory-dir", str(tmp_path / "r" / "memory"))
    assert "--max-population-steps deve ser positivo." in err
    assert not (tmp_path / "r").exists()


def test_invalid_penalty_regime_and_non_integer_arguments_are_rejected(tmp_path, capsys):
    assert "invalid choice" in _error(tmp_path, capsys, "--penalty-regime", "outro")
    assert "invalid int value" in _error(tmp_path, capsys, "--seed", "abc")
    assert "invalid int value" in _error(tmp_path, capsys, "--population-size", "1.5")
    assert "unrecognized arguments" in _error(tmp_path, capsys, "--inexistente")


def test_existing_result_is_never_overwritten(tmp_path, capsys):
    out = tmp_path / "run" / "result.json"
    out.parent.mkdir()
    out.write_text("original", encoding="utf-8")
    err = _error(tmp_path, capsys, "--output", str(out), "--memory-dir", str(tmp_path / "run" / "memory"),
                 "--max-population-steps", "1", "--allow-ephemeral-memory-dir")
    assert "Arquivo de resultado já existe; não será sobrescrito" in err and str(out) in err
    assert out.read_text(encoding="utf-8") == "original"
    assert not (out.parent / "memory").exists() and not (out.parent / "individual-logs.jsonl").exists()


def test_existing_log_is_never_overwritten(tmp_path, capsys):
    out = tmp_path / "run" / "result.json"
    log = out.parent / "individual-logs.jsonl"
    log.parent.mkdir()
    log.write_text("linha\n", encoding="utf-8")
    err = _error(tmp_path, capsys, "--output", str(out), "--memory-dir", str(tmp_path / "run" / "memory"),
                 "--max-population-steps", "1", "--allow-ephemeral-memory-dir")
    assert "Log já existe; não será sobrescrito" in err and str(log) in err
    assert log.read_text(encoding="utf-8") == "linha\n"
    assert not out.exists() and not (out.parent / "memory").exists()


def test_non_empty_memory_directory_is_not_reused(tmp_path, capsys):
    mem = tmp_path / "run" / "memory"
    mem.mkdir(parents=True)
    (mem / "dado.txt").write_text("x", encoding="utf-8")
    out = tmp_path / "run" / "result.json"
    err = _error(tmp_path, capsys, "--output", str(out), "--memory-dir", str(mem), "--max-population-steps", "1",
                 "--allow-ephemeral-memory-dir")
    assert "Diretório de memória não está vazio; não será reutilizado" in err and str(mem) in err
    assert [p.name for p in mem.iterdir()] == ["dado.txt"] and not out.exists()


def test_refused_memory_directory_leaves_nothing_on_disk(tmp_path, capsys):
    mem = tmp_path / "memoria"
    mem.mkdir()
    (mem / "dado.txt").write_text("x", encoding="utf-8")
    out = tmp_path / "saida" / "result.json"
    _error(tmp_path, capsys, "--output", str(out), "--memory-dir", str(mem), "--max-population-steps", "1",
           "--allow-ephemeral-memory-dir")
    assert not (tmp_path / "saida").exists()  # nem a pasta do resultado, nem o log
    assert sorted(p.name for p in tmp_path.iterdir()) == ["memoria"]


def test_running_twice_in_the_same_place_is_refused(tmp_path, capsys):
    code, out, mem = run(tmp_path)
    assert code == 1
    first = out.read_text(encoding="utf-8")
    with pytest.raises(SystemExit) as info:
        run(tmp_path)
    assert info.value.code == 2 and out.read_text(encoding="utf-8") == first


# ------------------------------------------------------------------ cabeçalho impresso
def test_header_for_the_legacy_penalty_regime(tmp_path, capsys):
    run(tmp_path, "--penalty-regime", "legacy", population=1)
    text = capsys.readouterr().out
    assert text.splitlines()[0] == "EXPERIMENTO A-B | 1 INDIVÍDUOS ATIVOS | 1 RODADAS GLOBAIS | MEMÓRIA 2+x"
    assert "Regime de penalidades: legacy." in text
    assert "Repetição: sem -30 por célula; repetição improdutiva comprovada (D9)" in text
    assert "Pressão de exploração: média da distância" in text
    assert "Inatividade: 10 passos sem movimento e sem comando = -50." in text
    assert "desligadas neste regime" not in text and "D9" in text
    assert "Vida: 400 passos ou pontuação -30. Renascimento automático em A." in text
    assert "Destino oculto: sensores não recebem direção, distância ou coordenadas de B." in text


def test_header_for_the_contextual_penalty_regime(tmp_path, capsys):
    code, out, _ = run(tmp_path, "--penalty-regime", "contextual", population=1)
    text = capsys.readouterr().out
    assert "Regime de penalidades: contextual." in text
    assert "repetição improdutiva comprovada (D9) = -1 a cada 10 consecutivas." in text
    assert "Pressão de exploração e penalidade de inatividade (-50) desligadas neste regime." in text
    assert "terceira entrada na mesma célula" not in text and "Inatividade: 10 passos" not in text
    assert summary(out)["penalty_regime"] == "contextual"


# ------------------------------------------------------- preparação de memória e vidas
def test_message_lifecycle_is_configured_with_ttl_and_the_deposit_archiver(tmp_path, monkeypatch):
    captured = {}
    real = WorldKnowledgeMemory.configure_message_lifecycle

    def spy(self, **kwargs):
        captured.update(kwargs)
        return real(self, **kwargs)

    monkeypatch.setattr(WorldKnowledgeMemory, "configure_message_lifecycle", spy)
    archived = []
    monkeypatch.setattr(CollectiveExperienceDeposit, "archive",
                        lambda self, map_id, messages: archived.append((map_id, list(messages))) or 7)
    run(tmp_path, population=1)
    assert captured["ttl_rounds"] == DEFAULT_MESSAGE_TTL_ROUNDS
    assert callable(captured["archiver"])
    assert captured["archiver"]("mapa", [{"message_id": 1}]) == 7
    assert archived[-1] == ("mapa", [{"message_id": 1}])


def test_lives_are_created_with_the_full_2plusx_configuration(tmp_path, monkeypatch):
    calls = []
    real = mod._make_life

    def spy(**kwargs):
        calls.append(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(mod, "_make_life", spy)
    run(tmp_path, "--seed", "5", "--penalty-regime", "contextual", "--experiment-id", "ensaio", population=3)
    assert [c["serial"] for c in calls[:3]] == [0, 1, 2] and len(calls) == 3
    for call in calls:
        assert call["seed"] == 5 and call["penalty_regime"] == "contextual"
        assert call["experiment_id"] == "ensaio"
        assert call["individual_map_sensor"] is True and call["enriched_chat_decision"] is True
        assert call["contextual_planning"] is True
        assert call["population_memory"] is not None and call["experience_deposit"] is not None
        assert call["semantic_memory"] is None and call["learning_memory"] is None
        assert call["semantic_knowledge"] is None
        assert call["config"].seed == 5 and call["config"].max_steps_per_episode == 400
        assert call["config"].fixed_delta_seconds == pytest.approx(1.0 / 60.0)
        assert call["phase"].phase_id == "single-individual-a-to-b-400"
    assert len({id(c["collective_memory"]) for c in calls}) == 1
    assert len({id(c["world_knowledge"]) for c in calls}) == 1
    assert len({id(c["experience_deposit"]) for c in calls}) == 1
    assert calls[0]["collective_memory"].database_path.name == "collective.sqlite3"


def test_summary_reports_one_individual_database_per_active_life(tmp_path):
    code, out, mem = run(tmp_path, population=3)
    memory = summary(out)["memory"]
    assert memory["individual_database_count"] == 3
    assert len(memory["active_individual_databases"]) == 3
    assert all(path.startswith(str(mem)) for path in memory["active_individual_databases"].values())
    assert memory["behavior_archive"].startswith(str(mem))
    assert set(memory["communication_active_lives"]) == {"messages_sent", "messages_received", "actions_reused"}
    assert "pending" in memory["publication_queue_active_lives"]


def test_a_failure_while_creating_lives_leaves_no_result_file(tmp_path, monkeypatch):
    def boom(**kwargs):
        raise RuntimeError("falha de criação")

    monkeypatch.setattr(mod, "_make_life", boom)
    out = tmp_path / "run" / "result.json"
    with pytest.raises(RuntimeError):
        mod.main(["--output", str(out), "--memory-dir", str(tmp_path / "run" / "memory"),
                  "--allow-ephemeral-memory-dir",
                  "--max-population-steps", "1"])
    assert not out.exists()


def test_experience_deposit_lives_inside_the_collective_database(tmp_path):
    import sqlite3
    code, out, mem = run(tmp_path, population=1)
    with sqlite3.connect(mem / "collective.sqlite3") as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "archive_cursor" in tables and "discovery_reward_claims" in tables
    assert sorted(p.name for p in mem.glob("*.sqlite3")) == [
        "chat.sqlite3", "collective.sqlite3", "heritage.sqlite3", "world-knowledge.sqlite3",
    ]
