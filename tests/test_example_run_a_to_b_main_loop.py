"""Testes do laço de rodadas de `main` (examples/run_a_to_b_population.py), submódulo 4.

Cobertura: decisão/passo por vida, curiosidade, descobertas, fim de vida, seleção de Alfa e
do arquivo comportamental, renascimento, vitória, interrupção e escopo de transação por rodada.

As vidas são substituídas por simulações controláveis (``_make_life``), de modo que cada
rodada seja determinística e barata; o restante da preparação (memória coletiva, chat,
depósito de experiências, log) é o real. ``random`` do módulo é substituído por um gerador de
valor fixo para exercitar os limiares de herança sem depender de sementes.

Os relatórios periódicos (a cada 100 rodadas) e o resumo final pertencem ao submódulo 5.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from neural_link_game.engine.individual_map import IndividualSpatialMap
from neural_link_game.examples import run_a_to_b_population as mod
from neural_link_game.examples.run_a_to_b_population import _cell_from_discovery_id
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


# ------------------------------------------------------------------------------ simulações
class FakeBrain:
    config = SimpleNamespace(hidden_layers=(4,))


class FakeEpisode:
    def __init__(self, env, serial, kwargs):
        self.env = env
        self.serial = serial
        self.kwargs = kwargs
        self.agent_id = f"ind-{serial:03d}"
        self.episode_id = f"ep-{serial:03d}"
        self.generation = kwargs.get("generation", 0)
        self.status = "running"
        self.reason = None
        self.world = SimpleNamespace(tick=0)
        self.score_tracker = SimpleNamespace(score=env.initial_scores.get(serial, 0), events=[])
        brain = object() if serial in env.non_brain else FakeBrain()
        self.agent = SimpleNamespace(
            brain=brain,
            transform=SimpleNamespace(position=SimpleNamespace(x=10.0, y=200.0)),
        )
        self.experience = SimpleNamespace(steps=[])
        # Módulo 21: o exemplo lê as células descobertas no mapa individual
        # do episódio (o bus carrega a identidade espacial como referência
        # opaca). O fake espelha um episódio real: entrar numa célula nova
        # registra a visita no mapa — a sincronização abaixo, em step(),
        # traduz os eventos discovery.new do roteiro em visitas.
        self.individual_map = IndividualSpatialMap(400.0, 400.0)
        self._discovery_cursor = 0
        self.semantic_memory_base_size = env.base_size
        self.planning_summary = {"plan": serial}
        self.penalty_regime = kwargs.get("penalty_regime")
        self.contextual_planning_enabled = True
        self.collective_publish_decision_enabled = False
        self.genetic_metadata = {"topology_mutation": None, "mutated_parameters": 0}
        self.collective_communication_stats = {
            "messages_sent": 0, "messages_received": 0, "actions_reused": 0,
        }
        self.collective_publication_stats = {}
        self._pending_collective_publications = []
        self.exploration_pressure = SimpleNamespace(
            last_green_tick=0, to_dict=lambda: {"last_green_tick": 0}
        )

    def observe(self):
        self.env.calls.append((self.agent_id, "observe"))
        return [float(self.serial), 0.2, 0.3]

    def decide(self, observation):
        self.env.calls.append((self.agent_id, "decide"))
        return [1.0]

    def step(self, action):
        self.env.calls.append((self.agent_id, "step"))
        self.world.tick += 1
        if self.env.records_transitions:
            self.experience.steps.append(SimpleNamespace(
                observation=[float(self.serial), 0.2, 0.3],
                action=list(action),
                next_observation=[float(self.serial), 0.2, 0.3 + self.world.tick],
            ))
        script = self.env.plan.get(self.serial, self.env.default_script)
        if script is not None:
            script(self)
        # Módulo 21: espelho do episódio real — um evento discovery.new do
        # roteiro corresponde a entrar numa célula nova: a visita vai para
        # o mapa individual, de onde o exemplo lê as descobertas. Só
        # discovery.new conta (como antes); outros eventos com discovery_id
        # não são descobertas.
        new_events = self.score_tracker.events[self._discovery_cursor:]
        self._discovery_cursor = len(self.score_tracker.events)
        for score_event in new_events:
            if getattr(score_event, "kind", None) != "discovery.new":
                continue
            cell = _cell_from_discovery_id(
                str(getattr(score_event, "details", {}).get("discovery_id", ""))
            )
            if cell is not None:
                self.individual_map.record_visit(cell)

    def individual_diagnostics(self):
        return {"serial": self.serial}


class FakeCuriosity:
    def __init__(self, env, path):
        self.env = env
        self.path = path
        self.flushes = 0

    def observe_transition(self, *, observation, action, next_observation):
        self.env.curiosity_calls.append(
            {"observation": list(observation), "action": list(action),
             "next_observation": list(next_observation)}
        )
        reward = self.env.rewards.get(int(observation[0]), 0.5)
        return SimpleNamespace(
            intrinsic_reward=reward,
            new_state=self.env.new_state,
            new_transition=self.env.new_transition,
        )

    def flush(self):
        self.flushes += 1

    def stats(self):
        return {"states": 0}


class FakeBehaviorArchive:
    def __init__(self, env, path):
        self.env = env
        self.path = path
        self.records = []

    def __len__(self):
        return len(self.records) + self.env.archive_preseed

    def record(self, **kwargs):
        self.records.append(kwargs)

    def sample_parent(self, *, seed):
        self.env.archive_samples.append(seed)
        return self.env.archive_parent


class FakePopulationMemory:
    def __init__(self, env, directory):
        self.env = env
        directory.mkdir(parents=True, exist_ok=True)
        self.heritage_path = directory / "heritage.sqlite3"
        self.chat_path = directory / "chat.sqlite3"
        self.database_count = 2
        self._active = {}

    def consolidate_and_release(self, **kwargs):
        self.env.events.append(("consolidate", kwargs))


class Env:
    def __init__(self):
        self.calls = []
        self.events = []
        self.lives = {}
        self.curiosity_calls = []
        self.archive_samples = []
        self.seeds = []
        self.plan = {}
        self.default_script = None
        self.initial_scores = {}
        self.non_brain = set()
        self.rewards = {}
        self.base_size = None
        self.records_transitions = True
        self.new_state = True
        self.new_transition = True
        self.archive_preseed = 0
        self.archive_parent = None
        self.random_value = 0.99
        self.curiosity = None
        self.behavior = None
        self.pending_calls = []


@pytest.fixture
def env(monkeypatch):
    env = Env()

    def fake_make_life(**kwargs):
        serial = kwargs["serial"]
        life = FakeEpisode(env, serial, kwargs)
        env.lives[serial] = life
        env.events.append(("make_life", serial))
        return life

    class FakeRandom:
        def __init__(self, seed):
            env.seeds.append(seed)

        def random(self):
            return env.random_value

    def curiosity_factory(path):
        env.curiosity = FakeCuriosity(env, path)
        return env.curiosity

    def behavior_factory(path):
        env.behavior = FakeBehaviorArchive(env, path)
        return env.behavior

    def pending_spy(collective_memory, active, completed_lives, log_path):
        env.pending_calls.append({
            "active": [item.agent_id for item in active],
            "completed": len(completed_lives),
            "log_path": log_path,
        })
        return ()

    monkeypatch.setattr(mod, "_make_life", fake_make_life)
    monkeypatch.setattr(mod, "random", SimpleNamespace(Random=FakeRandom))
    monkeypatch.setattr(mod, "NeuralNetwork", FakeBrain)
    monkeypatch.setattr(mod, "CuriosityArchive", curiosity_factory)
    monkeypatch.setattr(mod, "BehaviorArchive", behavior_factory)
    monkeypatch.setattr(
        mod, "PopulationMemoryManager",
        lambda directory, **kwargs: FakePopulationMemory(env, directory),
    )
    monkeypatch.setattr(mod, "_apply_pending_discovery_rewards", pending_spy)
    return env


def dies_at(tick, *, reason="score_floor", status="failed"):
    def script(ep):
        if ep.world.tick == tick:
            ep.status = status
            ep.reason = reason
    return script


def succeeds_at(tick):
    def script(ep):
        if ep.world.tick == tick:
            ep.status = "success"
            ep.agent.transform.position = SimpleNamespace(x=297.0, y=196.0)
    return script


def raises_at(tick, exc):
    def script(ep):
        if ep.world.tick == tick:
            raise exc
    return script


def discovers_at(tick, cells):
    # Módulo 06: o score não guarda mais o "metadata" da descoberta; a
    # célula é lida do discovery_id (identidade, não conteúdo).
    def script(ep):
        if ep.world.tick == tick:
            for cell in cells:
                ep.score_tracker.events.append(SimpleNamespace(
                    kind="discovery.new",
                    details={"discovery_id": f"spatial-cell:{cell['x']}:{cell['y']}"},
                ))
    return script


def combine(*scripts):
    def script(ep):
        for item in scripts:
            item(ep)
    return script


def launch(tmp_path, *, population=2, steps=1, extra=()):
    out = tmp_path / "run" / "result.json"
    mem = tmp_path / "run" / "memory"
    argv = ["--output", str(out), "--memory-dir", str(mem),
            # Fase F: os testes correm em tmpfs (pytest tmp_path) e aceitam
            # explicitamente a perda; a produção recusa-a.
            "--allow-ephemeral-memory-dir",
            "--population-size", str(population), "--max-population-steps", str(steps), *extra]
    code = mod.main(argv)
    return code, out


def summary(out):
    return json.loads(out.read_text(encoding="utf-8"))


def log_events(out):
    path = out.parent / "individual-logs.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ----------------------------------------------------------------------- decisão e passo
def test_each_round_observes_decides_and_steps_every_running_life_in_order(tmp_path, env):
    code, out = launch(tmp_path, population=2, steps=2)
    assert code == 1
    assert env.calls == [
        ("ind-000", "observe"), ("ind-000", "decide"), ("ind-000", "step"),
        ("ind-001", "observe"), ("ind-001", "decide"), ("ind-001", "step"),
    ] * 2
    data = summary(out)
    assert data["population_steps"] == 2 and data["stop_reason"] == "max_population_steps"
    assert data["lives_created"] == 2 and data["lives_ended_before_victory"] == 0


def test_initial_lives_are_created_in_serial_order_with_the_run_seed(tmp_path, env):
    launch(tmp_path, population=3, steps=1, extra=("--seed", "11"))
    assert sorted(env.lives) == [0, 1, 2]
    assert [env.lives[i].kwargs["seed"] for i in range(3)] == [11, 11, 11]
    assert all("generation" not in life.kwargs for life in env.lives.values())


def test_round_limit_is_checked_before_a_round_starts(tmp_path, env):
    code, out = launch(tmp_path, population=1, steps=3)
    assert code == 1
    assert [call for call in env.calls if call[1] == "step"] == [("ind-000", "step")] * 3
    assert summary(out)["population_steps"] == 3


# ------------------------------------------------------------------------------ curiosidade
def test_curiosity_observes_each_transition_with_the_semantic_base_slice(tmp_path, env):
    env.base_size = 2
    launch(tmp_path, population=1, steps=2)
    assert len(env.curiosity_calls) == 2
    first = env.curiosity_calls[0]
    assert first["observation"] == [0.0, 0.2] and first["next_observation"] == [0.0, 0.2]
    assert first["action"] == [1.0]


def test_curiosity_falls_back_to_the_whole_observation_without_a_base_size(tmp_path, env):
    env.base_size = None
    launch(tmp_path, population=1, steps=1)
    assert env.curiosity_calls[0]["observation"] == [0.0, 0.2, 0.3]
    assert env.curiosity_calls[0]["next_observation"] == pytest.approx([0.0, 0.2, 1.3])


def test_curiosity_is_skipped_when_the_life_recorded_no_transition(tmp_path, env):
    env.records_transitions = False
    launch(tmp_path, population=2, steps=2)
    assert env.curiosity_calls == []


def test_curiosity_archive_is_flushed_at_the_end(tmp_path, env):
    launch(tmp_path, population=1, steps=1)
    assert env.curiosity.flushes >= 1


# ----------------------------------------------------------------- fim de vida e registros
def test_life_end_is_logged_and_summarised_with_the_distance_to_the_goal(tmp_path, env):
    env.plan = {0: dies_at(1, reason="timeout", status="timeout")}
    code, out = launch(tmp_path, population=2, steps=1)
    assert code == 1
    data = summary(out)
    assert data["lives_ended_before_victory"] == 1 and data["lives_created"] == 3
    (life,) = data["recent_lives"]
    assert life["individual_id"] == "ind-000" and life["episode_id"] == "ep-000"
    assert life["life_steps"] == 1 and life["score"] == 0
    assert life["status"] == "timeout" and life["reason"] == "timeout"
    assert life["distance_remaining"] == pytest.approx(290.0)
    assert life["penalty_regime"] == "contextual"
    assert life["contextual_planning_enabled"] is True
    assert life["collective_publish_decision_enabled"] is False
    assert life["planning"] == {"plan": 0} and life["diagnostics"] == {"serial": 0}
    ended = [event for event in log_events(out) if event["event"] == "life_ended"]
    assert len(ended) == 1
    assert ended[0]["individual_id"] == "ind-000" and ended[0]["population_round"] == 0
    assert ended[0]["lineage_parent_id"] is None and ended[0]["reason"] == "timeout"
    assert ended[0]["planning"] == {"plan": 0} and ended[0]["diagnostics"] == {"serial": 0}


def test_ended_life_is_never_stepped_again_and_the_replacement_takes_its_place(tmp_path, env):
    env.plan = {0: dies_at(1, reason="timeout", status="timeout")}
    launch(tmp_path, population=2, steps=2)
    steps = [call[0] for call in env.calls if call[1] == "step"]
    assert steps == ["ind-000", "ind-001", "ind-002", "ind-001"]


def test_success_ends_the_run_with_a_winner_and_no_life_end_record(tmp_path, env):
    env.plan = {0: succeeds_at(2)}
    code, out = launch(tmp_path, population=2, steps=50)
    assert code == 0
    data = summary(out)
    assert data["stop_reason"] == "victory"
    assert data["winner"]["individual_id"] == "ind-000"
    assert data["winner"]["life_steps"] == 2
    assert data["winner"]["distance_remaining"] == pytest.approx(5.0)
    assert data["lives_ended_before_victory"] == 0 and data["recent_lives"] == []
    assert data["population_steps"] == 2
    # a vida seguinte não é passada depois da vitória na mesma rodada
    steps = [call[0] for call in env.calls if call[1] == "step"]
    assert steps == ["ind-000", "ind-001", "ind-000"]
    assert all(event["event"] != "life_ended" for event in log_events(out))
    consolidations = [item for item in env.events if item[0] == "consolidate"]
    assert consolidations == [("consolidate", {
        "individual_id": "ind-000", "generation": 0, "episode_id": "ep-000",
    })]


def test_recent_lives_keep_only_the_last_hundred(tmp_path, env):
    env.default_script = dies_at(1, reason="timeout", status="timeout")
    code, out = launch(tmp_path, population=1, steps=105)
    data = summary(out)
    assert data["lives_ended_before_victory"] == 105 and data["lives_created"] == 106
    assert len(data["recent_lives"]) == 100
    assert data["recent_lives"][0]["individual_id"] == "ind-005"
    assert data["recent_lives"][-1]["individual_id"] == "ind-104"
    # o log append-only preserva todas as vidas encerradas
    assert sum(1 for e in log_events(out) if e["event"] == "life_ended") == 105


# ---------------------------------------------------------------------------- descobertas
def test_discoveries_are_counted_by_unique_valid_cell_in_the_behavior_archive(tmp_path, env):
    env.rewards = {0: 0.0}
    env.plan = {0: combine(
        discovers_at(1, [{"x": 3, "y": 4}, {"x": 3, "y": 4}, {"x": "a", "y": 1}]),
        dies_at(2, reason="timeout", status="timeout"),
    )}
    launch(tmp_path, population=1, steps=2)
    (record,) = env.behavior.records
    assert record["discoveries"] == 1 and record["individual_id"] == "ind-000"
    assert record["curiosity_score"] == 0.0


def test_other_score_events_are_not_discoveries(tmp_path, env):
    env.rewards = {0: 0.0}

    def other_event(ep):
        if ep.world.tick == 1:
            ep.score_tracker.events.append(SimpleNamespace(
                kind="repeat.penalty",
                details={"discovery_id": "spatial-cell:1:1"},
            ))

    env.plan = {0: combine(other_event, dies_at(2, reason="timeout", status="timeout"))}
    launch(tmp_path, population=1, steps=2)
    assert env.behavior.records == []


# --------------------------------------------------------------------- arquivo comportamental
def test_life_with_curiosity_is_archived_with_its_final_state(tmp_path, env):
    env.initial_scores = {0: -30}
    env.rewards = {0: 0.25}
    env.plan = {0: dies_at(2)}
    launch(tmp_path, population=1, steps=2)
    (record,) = env.behavior.records
    assert record["curiosity_score"] == pytest.approx(0.5)
    assert record["score"] == -30 and record["discoveries"] == 0
    assert record["position_x"] == 10.0 and record["position_y"] == 200.0
    assert record["generation"] == 0 and isinstance(record["brain"], FakeBrain)


def test_life_without_curiosity_or_discoveries_is_not_archived(tmp_path, env):
    env.rewards = {0: 0.0}
    env.plan = {0: dies_at(1)}
    launch(tmp_path, population=1, steps=1)
    assert env.behavior.records == []


def test_life_without_a_neural_brain_is_not_archived(tmp_path, env):
    env.non_brain = {0}
    env.plan = {0: dies_at(1)}
    launch(tmp_path, population=1, steps=1)
    assert env.behavior.records == []


# ------------------------------------------------------------------------------ renascimento
def test_score_floor_death_inherits_the_best_running_life(tmp_path, env):
    env.initial_scores = {1: 5, 2: 9}
    env.plan = {0: dies_at(1)}
    code, out = launch(tmp_path, population=3, steps=1)
    child = env.lives[3].kwargs
    assert child["alpha_parent_id"] == "ind-002" and child["parent_memory_id"] == "ind-002"
    assert child["inherited_brain"] is env.lives[2].agent.brain
    assert child["generation"] == 1 and child["parent_score"] == 9
    assert child["mutation_strength"] == 0.15 and child["birth_reason"] == "score_floor"
    assert child["parent_memory_generation"] == 0 and child["parent_memory_episode_id"] == "ep-002"
    assert child["lineage_sender_ids"] == ("ind-002",)
    assert child["experiment_id"] == "a-to-b-2plusx" and child["penalty_regime"] == "contextual"
    assert child["individual_map_sensor"] is True and child["enriched_chat_decision"] is True
    assert child["contextual_planning"] is True and child["experience_deposit"] is not None
    birth = [e for e in log_events(out) if e["event"] == "birth"]
    assert birth == [{
        "event": "birth", "population_round": 0, "individual_id": "ind-003",
        "generation": 1, "parent_id": "ind-002", "birth_reason": "score_floor",
        "inheritance": "mutated_brain", "parent_score": 9, "mutation_strength": 0.15,
        "topology_mutation": None, "mutated_parameters": 0,
    }]


def test_alpha_ties_are_broken_by_curiosity(tmp_path, env):
    env.initial_scores = {1: 4, 2: 4}
    env.rewards = {1: 0.5, 2: 0.9}
    env.plan = {0: dies_at(2)}
    launch(tmp_path, population=3, steps=2)
    assert env.lives[3].kwargs["alpha_parent_id"] == "ind-002"


def test_alpha_must_have_a_neural_brain(tmp_path, env):
    env.initial_scores = {1: 5, 2: 9}
    env.non_brain = {2}
    env.plan = {0: dies_at(1)}
    launch(tmp_path, population=3, steps=1)
    assert env.lives[3].kwargs["alpha_parent_id"] == "ind-001"


def test_without_a_running_candidate_the_birth_is_a_new_random_lineage(tmp_path, env):
    env.plan = {0: dies_at(1)}
    code, out = launch(tmp_path, population=1, steps=1)
    child = env.lives[1].kwargs
    assert child["alpha_parent_id"] is None and child["inherited_brain"] is None
    assert child["generation"] == 0 and child["parent_score"] is None
    assert child["lineage_sender_ids"] == ()
    (birth,) = [e for e in log_events(out) if e["event"] == "birth"]
    assert birth["inheritance"] == "new_random_lineage" and birth["parent_id"] is None


@pytest.mark.parametrize("reason,expected", [("timeout", "timeout"), (None, "unknown")])
def test_non_score_floor_death_never_inherits(tmp_path, env, reason, expected):
    env.initial_scores = {1: 9}
    env.random_value = 0.0
    env.archive_parent = (FakeBrain(), {"individual_id": "arch-1", "generation": 4, "score": 12})
    env.plan = {0: dies_at(1, reason=reason, status="timeout")}
    code, out = launch(tmp_path, population=2, steps=1)
    child = env.lives[2].kwargs
    assert child["alpha_parent_id"] is None and child["inherited_brain"] is None
    assert child["birth_reason"] == expected and child["generation"] == 0
    assert env.archive_samples == []
    (birth,) = [e for e in log_events(out) if e["event"] == "birth"]
    assert birth["birth_reason"] == expected and birth["inheritance"] == "new_random_lineage"


def test_dead_lives_and_newborns_are_never_alpha_in_the_same_round(tmp_path, env):
    env.initial_scores = {0: 50, 1: 3, 2: 1}
    env.plan = {0: dies_at(1), 1: dies_at(1)}
    launch(tmp_path, population=3, steps=1)
    assert env.lives[3].kwargs["alpha_parent_id"] == "ind-001"
    assert env.lives[4].kwargs["alpha_parent_id"] == "ind-002"


def test_consolidation_happens_before_the_replacement_is_created(tmp_path, env):
    env.plan = {0: dies_at(1, reason="timeout", status="timeout")}
    launch(tmp_path, population=1, steps=1)
    assert env.events == [
        ("make_life", 0),
        ("consolidate", {"individual_id": "ind-000", "generation": 0, "episode_id": "ep-000"}),
        ("make_life", 1),
    ]


def test_offspring_chain_records_the_lineage_of_each_life(tmp_path, env):
    env.initial_scores = {1: 5}
    env.plan = {0: dies_at(1), 2: dies_at(1)}
    code, out = launch(tmp_path, population=2, steps=2)
    # ind-000 morre na rodada 0 e gera ind-002 (pai ind-001); ind-002 morre na rodada 1
    assert env.lives[2].kwargs["alpha_parent_id"] == "ind-001"
    assert env.lives[3].kwargs["alpha_parent_id"] == "ind-001"
    ended = {e["individual_id"]: e for e in log_events(out) if e["event"] == "life_ended"}
    assert ended["ind-000"]["lineage_parent_id"] is None
    assert ended["ind-002"]["lineage_parent_id"] == "ind-001"
    assert ended["ind-002"]["population_round"] == 1


def test_archive_parent_is_used_when_the_draw_is_below_the_threshold(tmp_path, env):
    env.initial_scores = {1: 9}
    env.random_value = 0.0
    env.archive_parent = (FakeBrain(), {"individual_id": "arch-1", "generation": 4, "score": 12})
    env.plan = {0: dies_at(1)}
    code, out = launch(tmp_path, population=2, steps=1)
    child = env.lives[2].kwargs
    assert child["inherited_brain"] is env.archive_parent[0]
    assert child["alpha_parent_id"] == "arch-1" and child["generation"] == 5
    assert child["parent_score"] == 12 and child["mutation_strength"] == 0.15
    assert child["parent_memory_generation"] == 4
    assert child["parent_memory_episode_id"] == "live-inheritance-snapshot"
    assert child["lineage_sender_ids"] == ("arch-1",)
    assert env.archive_samples == [7 + 2 + 0]
    (birth,) = [e for e in log_events(out) if e["event"] == "birth"]
    assert birth["parent_id"] == "arch-1" and birth["inheritance"] == "mutated_brain"


def test_archive_is_not_used_when_the_draw_is_at_or_above_the_threshold(tmp_path, env):
    env.initial_scores = {1: 9}
    env.random_value = 0.15
    env.archive_parent = (FakeBrain(), {"individual_id": "arch-1", "generation": 4, "score": 12})
    env.plan = {0: dies_at(1)}
    launch(tmp_path, population=2, steps=1)
    assert env.lives[2].kwargs["alpha_parent_id"] == "ind-001"
    assert env.archive_samples == []


def test_empty_archive_sample_falls_back_to_the_alpha(tmp_path, env):
    env.initial_scores = {1: 9}
    env.random_value = 0.0
    env.archive_parent = None
    env.plan = {0: dies_at(1)}
    launch(tmp_path, population=2, steps=1)
    assert env.archive_samples == [9]
    assert env.lives[2].kwargs["alpha_parent_id"] == "ind-001"


def test_archive_is_not_consulted_while_it_is_empty(tmp_path, env):
    env.initial_scores = {1: 9}
    env.rewards = {0: 0.0}
    env.random_value = 0.0
    env.archive_parent = (FakeBrain(), {"individual_id": "arch-1", "generation": 4, "score": 12})
    env.plan = {0: dies_at(1)}
    launch(tmp_path, population=2, steps=1)
    assert env.archive_samples == []
    assert env.lives[2].kwargs["alpha_parent_id"] == "ind-001"


# ---------------------------------------------------------------------------- estagnação
STAGNANT_STEPS = 501


def test_stagnation_can_force_a_new_random_lineage_and_raises_mutation(tmp_path, env):
    env.initial_scores = {1: 9}
    env.random_value = 0.1
    env.plan = {0: dies_at(STAGNANT_STEPS)}
    code, out = launch(tmp_path, population=2, steps=STAGNANT_STEPS)
    child = env.lives[2].kwargs
    assert child["alpha_parent_id"] is None and child["inherited_brain"] is None
    assert child["generation"] == 0 and child["parent_score"] is None
    assert child["mutation_strength"] == 0.30
    assert env.seeds[-1] == 7 + 2 + 500
    (birth,) = [e for e in log_events(out) if e["event"] == "birth"]
    assert birth["inheritance"] == "new_random_lineage" and birth["population_round"] == 500


def test_stagnation_widens_the_archive_threshold(tmp_path, env):
    env.initial_scores = {1: 9}
    env.random_value = 0.27
    env.archive_parent = (FakeBrain(), {"individual_id": "arch-1", "generation": 4, "score": 12})
    env.plan = {0: dies_at(STAGNANT_STEPS)}
    launch(tmp_path, population=2, steps=STAGNANT_STEPS)
    child = env.lives[2].kwargs
    assert child["alpha_parent_id"] == "arch-1" and child["mutation_strength"] == 0.30
    assert env.archive_samples == [7 + 2 + 500]


def test_a_recent_discovery_resets_the_stagnation_counter(tmp_path, env):
    env.initial_scores = {1: 9}
    env.random_value = 0.1
    env.plan = {
        0: dies_at(STAGNANT_STEPS),
        1: discovers_at(101, [{"x": 5, "y": 6}]),
    }
    launch(tmp_path, population=2, steps=STAGNANT_STEPS)
    child = env.lives[2].kwargs
    assert child["mutation_strength"] == 0.15
    assert child["alpha_parent_id"] == "ind-001"


# --------------------------------------------------------------- recompensas tardias
def test_pending_discovery_rewards_are_applied_once_per_round_after_the_steps(tmp_path, env):
    env.plan = {0: dies_at(1, reason="timeout", status="timeout")}
    code, out = launch(tmp_path, population=2, steps=2)
    assert [call["active"] for call in env.pending_calls] == [
        ["ind-002", "ind-001"], ["ind-002", "ind-001"],
    ]
    assert [call["completed"] for call in env.pending_calls] == [1, 1]
    assert all(call["log_path"] == out.parent / "individual-logs.jsonl" for call in env.pending_calls)


# ------------------------------------------------------------------- escopo da rodada
class ScopeSpy:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        self.log.append("enter")
        return self

    def __exit__(self, *exc):
        self.log.append(("exit", exc))


def test_each_round_opens_and_closes_exactly_one_scope(tmp_path, env, monkeypatch):
    log = []
    monkeypatch.setattr(WorldKnowledgeMemory, "round", lambda self: ScopeSpy(log))
    launch(tmp_path, population=1, steps=3)
    assert log == [
        "enter", ("exit", (None, None, None)),
        "enter", ("exit", (None, None, None)),
        "enter", ("exit", (None, None, None)),
    ]


def test_scope_receives_the_exception_and_the_error_propagates(tmp_path, env, monkeypatch):
    log = []
    monkeypatch.setattr(WorldKnowledgeMemory, "round", lambda self: ScopeSpy(log))
    env.plan = {0: raises_at(2, RuntimeError("falha"))}
    out = tmp_path / "run" / "result.json"
    with pytest.raises(RuntimeError, match="falha"):
        mod.main(["--output", str(out), "--memory-dir", str(tmp_path / "run" / "memory"),
                  "--allow-ephemeral-memory-dir",
                  "--population-size", "1", "--max-population-steps", "5"])
    assert not out.exists()
    assert log[0] == "enter" and log[-1][0] == "exit"
    assert log[-1][1][0] is RuntimeError
    assert log.count("enter") == 2


def test_keyboard_interrupt_stops_the_run_and_still_writes_the_summary(tmp_path, env, capsys):
    env.plan = {0: raises_at(2, KeyboardInterrupt())}
    code, out = launch(tmp_path, population=1, steps=10)
    assert code == 1
    data = summary(out)
    assert data["stop_reason"] == "interrupted" and data["winner"] is None
    assert data["population_steps"] == 1
    assert "Encerramento: interrupted" in capsys.readouterr().out


def test_keyboard_interrupt_closes_the_open_scope_without_an_error(tmp_path, env, monkeypatch):
    log = []
    monkeypatch.setattr(WorldKnowledgeMemory, "round", lambda self: ScopeSpy(log))
    env.plan = {0: raises_at(2, KeyboardInterrupt())}
    launch(tmp_path, population=1, steps=10)
    assert log == [
        "enter", ("exit", (None, None, None)),
        "enter", ("exit", (None, None, None)),
    ]


# --------------------------------------------------------------- chat com TTL real
def test_real_round_scope_keeps_the_run_consistent_over_many_rounds(tmp_path, env):
    code, out = launch(tmp_path, population=2, steps=25)
    assert code == 1
    assert summary(out)["population_steps"] == 25

@pytest.mark.parametrize("value", ["../escape", "nested/name", "a\\b", ".", "é", ""])
def test_experiment_id_rejects_path_components_before_creating_files(tmp_path, value):
    output = tmp_path / "out" / "result.json"
    memory = tmp_path / "memory"
    with pytest.raises(SystemExit) as error:
        mod.main([
            "--experiment-id", value, "--population-size", "1",
            "--max-population-steps", "1", "--output", str(output),
            "--memory-dir", str(memory),
        ])
    assert error.value.code == 2
    assert not output.parent.exists()
    assert not memory.exists()


def test_experiment_id_is_canonicalized_to_lowercase():
    assert mod._normalize_experiment_id("Exp-Test_A") == "exp-test_a"


def test_nonempty_memory_directory_is_refused_without_modification(tmp_path):
    memory = tmp_path / "memory"
    memory.mkdir()
    sentinel = memory / "keep.txt"
    sentinel.write_text("existing experiment data", encoding="utf-8")
    output = tmp_path / "out" / "result.json"
    with pytest.raises(SystemExit) as error:
        mod.main([
            "--experiment-id", "second-experiment", "--population-size", "1",
            "--max-population-steps", "1", "--output", str(output),
            "--memory-dir", str(memory),
            # Fase F: sem isto, a recusa seria por tmpfs e não pelo
            # diretório não vazio — o que este teste quer provar.
            "--allow-ephemeral-memory-dir",
        ])
    assert error.value.code == 2
    assert sentinel.read_text(encoding="utf-8") == "existing experiment data"
    assert not output.parent.exists()

def test_memory_directory_lock_blocks_concurrent_runs_and_releases(tmp_path):
    first = mod._acquire_memory_dir_lock(tmp_path, "first-run")
    try:
        assert not mod._memory_dir_has_data(tmp_path)
        with pytest.raises(RuntimeError, match="já está em uso"):
            mod._acquire_memory_dir_lock(tmp_path, "second-run")
    finally:
        first.close()

    second = mod._acquire_memory_dir_lock(tmp_path, "second-run")
    second.close()
