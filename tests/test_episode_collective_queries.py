"""Consultas coletivas, erro semântico, laço do cérebro e codec cooperativo de EpisodeRunner."""

import pytest

from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.cooperation.codec import CooperativeDecisionCodec
from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.decision import MemoryRetentionPolicy
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _runner(individual_id="ind-a", **config):
    return EpisodeRunner(
        create_single_goal_400_phase(), SimulationConfig(**config), individual_id=individual_id)


def _with_chat(memory, individual_id):
    runner = _runner(individual_id)
    runner.world_knowledge_memory = memory
    runner.collective_communication_enabled = True
    return runner


# ------------------------------------------------------------ histórico do chat
def test_chat_history_without_memory_is_empty():
    runner = _runner()
    assert runner.recent_collective_messages() == ()
    assert runner.collective_chat_history() == ()


def test_chat_history_filters_types_and_self(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "w.sqlite3")
    a, b = _with_chat(memory, "a"), _with_chat(memory, "b")
    a.send_collective_chat("experience-note", {"classification": "green", "evidence": "x"})
    b.send_collective_chat("interaction-result",
                           {"target_id": "d", "tool": "k", "result": "ok", "effect": "e"})
    # Mensagem fora da lista permitida fica no banco, mas não aparece no histórico.
    a.publish_collective_message("inactivity-warning", {"reason": "parado"})

    types_all = {m["message_type"] for m in a.recent_collective_messages()}
    assert "inactivity-warning" in types_all

    history = a.collective_chat_history()
    assert [m["message_type"] for m in history] == ["interaction-result"]
    with_self = a.collective_chat_history(include_self=True)
    assert [m["message_type"] for m in with_self] == ["experience-note", "interaction-result"]


def test_recent_messages_respects_limit_and_order(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "w.sqlite3")
    a, b = _with_chat(memory, "a"), _with_chat(memory, "b")
    for n in range(5):
        a.send_collective_chat("experience-note", {"classification": "green", "evidence": f"e{n}"})
    recent = b.recent_collective_messages(limit=2)
    assert [m["payload"]["evidence"] for m in recent] == ["e3", "e4"]
    assert [m["message_id"] for m in recent] == sorted(m["message_id"] for m in recent)


def test_direct_message_is_hidden_from_third_party(tmp_path):
    memory = WorldKnowledgeMemory(tmp_path / "w.sqlite3")
    a, b, c = (_with_chat(memory, name) for name in ("a", "b", "c"))
    a.send_collective_chat("experience-note", {"classification": "green", "evidence": "so-b"},
                           recipient_id="b")
    assert len(b.collective_chat_history()) == 1
    assert c.collective_chat_history() == ()


# --------------------------------------------------------- memória coletiva
def _validate(memory, runner, context_id, discovery_id="safe-route"):
    for who, life, tick in (("x", "life-x", 1), ("y", "life-y", 2)):
        memory.classify_and_record(
            discovery_id, phase_id=runner.phase.phase_id, phase_revision=runner.phase.revision,
            individual_id=who, generation=0, episode_id=life, tick=tick, context_id=context_id,
            metadata={"state": {"s": [0.1]}, "action": {"m": [1.0]}, "consequence": {"e": "ok"}},
            validated=True)


def test_query_collective_memory_without_memory_is_empty():
    assert _runner().query_collective_memory("ctx") == ()


def test_query_collective_memory_is_scoped_to_context(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3")
    runner = _runner()
    runner.collective_memory = memory
    _validate(memory, runner, "ctx-a")
    assert len(runner.query_collective_memory("ctx-a")) == 1
    assert runner.query_collective_memory("ctx-b") == ()
    with pytest.raises(ValueError):
        runner.query_collective_memory(" ")
    with pytest.raises(ValueError):
        runner.query_collective_memory("ctx-a", limit=0)


def test_query_collective_memory_applies_retention_policy(tmp_path):
    memory = CollectiveMemory(tmp_path / "c.sqlite3")
    runner = _runner()
    runner.collective_memory = memory
    _validate(memory, runner, "ctx-a")
    runner.generation = 7

    class Spy:
        calls = []

        def filter_collective(self, records, *, current_generation):
            self.calls.append((len(records), current_generation))
            return ()

    spy = Spy()
    runner.memory_retention_policy = spy
    assert runner.query_collective_memory("ctx-a", limit=1) == ()  # resultado vem do filtro
    assert spy.calls == [(1, 7)]  # recebe os registros e a geração atual

    runner.memory_retention_policy = MemoryRetentionPolicy()
    assert len(runner.query_collective_memory("ctx-a")) == 1


# ----------------------------------------------------------- erro semântico
def test_report_wrong_path_scores_and_counts():
    runner = _runner()
    before = runner.score_tracker.score
    runner.report_wrong_path("porta errada", context_id="ctx", details={"porta": 3})
    assert runner.score_tracker.metrics.wrong_paths == 1
    assert runner.score_tracker.score == before + runner.score_tracker.policy.wrong_path
    runner.report_wrong_path("de novo")
    assert runner.score_tracker.metrics.wrong_paths == 2


@pytest.mark.parametrize("reason", ["", "  ", None, 5])
def test_report_wrong_path_rejects_invalid_reason(reason):
    runner = _runner()
    with pytest.raises(ValueError):
        runner.report_wrong_path(reason)
    assert runner.score_tracker.metrics.wrong_paths == 0


def test_report_wrong_path_after_finish_is_rejected():
    runner = _runner(max_steps_per_episode=1)
    runner.step((0.0, 0.0))
    assert runner.status != "running"
    with pytest.raises(RuntimeError):
        runner.report_wrong_path("tarde")


# --------------------------------------------------------------- run_brain
def _network(runner, seed=3):
    return NeuralNetwork(
        NeuralNetworkConfig(input_size=len(runner.observe()), hidden_layers=(4,),
                            output_size=runner.agent.action_size), seed=seed)


def test_run_brain_requires_brain():
    with pytest.raises(RuntimeError):
        _runner().run_brain()


def test_run_brain_runs_until_the_episode_ends():
    runner = _runner(max_steps_per_episode=5)
    runner.attach_brain(_network(runner), brain_id="b1", generation=2)
    result = runner.run_brain()
    assert runner.status != "running"
    assert result.final_tick == 5
    assert result.reason == "step_limit"


def test_run_brain_is_deterministic_for_same_seed():
    results = []
    for _ in range(2):
        runner = _runner(max_steps_per_episode=8)
        runner.attach_brain(_network(runner, seed=11), brain_id="b")
        results.append(runner.run_brain())
    assert results[0].trajectory == results[1].trajectory
    assert results[0].score == results[1].score


def test_trace_observation_and_experience_share_decision_input_after_publication_choice():
    class _WorldKnowledge:
        def publish_message(self, **kwargs):
            return 1

    runner = _runner(max_steps_per_episode=1)
    runner.collective_publish_enabled = True
    runner.collective_publish_decision_enabled = True
    runner.world_knowledge_memory = _WorldKnowledge()
    runner.attach_brain(
        NeuralNetwork(
            NeuralNetworkConfig(
                input_size=len(runner.observe()),
                hidden_layers=(4,),
                output_size=runner.agent.action_size + 1,
            ),
            seed=17,
        ),
        brain_id="trace-input",
    )
    runner._queue_collective_publication(
        "experience-note", {"lesson": "same decision input"}, deferred=False
    )

    observation = runner.observe()
    action = runner.decide(observation)
    runner.step(action)

    record = runner.recorder.to_dict()
    trace_input = tuple(record["network_traces"][0]["trace"]["inputs"])
    persisted_observation = tuple(record["observations"][0]["values"])
    experience_observation = runner.experience.steps[0].observation
    decision_id = record["network_traces"][0]["decision_id"]
    action_record = record["actions"][0]
    publication_event = next(
        event for event in record["events"]
        if event["name"].startswith("collective_publication.")
    )
    assert trace_input == tuple(observation)
    assert persisted_observation == trace_input
    assert experience_observation == trace_input
    assert action_record["decision_id"] == decision_id
    assert action_record["action_id"] and action_record["source"] == "neural"
    assert publication_event["actor_id"] == runner.agent_id
    assert publication_event["decision_id"] == decision_id
    assert publication_event["action_id"] != action_record["action_id"]
    assert publication_event["consequence"]["publication_status"] == publication_event["name"].rsplit(".", 1)[1]
    assert publication_event["provenance"] == ["neural-output"]


def test_collective_memory_replay_is_not_misattributed_to_neural_decision():
    class _CollectiveMemory:
        def query_for_agent(self, **_kwargs):
            return ({"record_id": "validated-memory-record"},)

    class _ReplayDecision:
        action = (0.0, 0.0)
        record_id = "validated-memory-record"
        distance = 0.0

        def to_dict(self):
            return {"action": self.action, "record_id": self.record_id,
                    "distance": self.distance}

    class _ReplayPolicy:
        def select_action(self, _observation, _neural_action, memories):
            assert memories
            return _ReplayDecision()

    runner = _runner(max_steps_per_episode=1)
    runner.collective_memory = _CollectiveMemory()
    runner.memory_decision_policy = _ReplayPolicy()
    runner.memory_context_resolver = lambda _runner, _observation: "ctx"
    runner.attach_brain(_network(runner), brain_id="memory-replay")

    action = runner.decide(runner.observe())
    runner.step(action)

    record = runner.recorder.to_dict()
    replay_event = next(event for event in record["events"]
                        if event["name"] == "memory.action_replayed")
    action_record = record["actions"][0]
    assert record["network_traces"][0]["decision_id"]
    assert replay_event["actor_id"] == runner.agent_id
    assert replay_event["decision_id"] is None
    assert replay_event["action_id"] == action_record["action_id"]
    assert replay_event["provenance"] == ["memory-policy", "collective"]
    assert action_record.get("decision_id") is None
    assert action_record["source"] == "collective-memory"


@pytest.mark.parametrize("generation", [-1, True, 1.0, "1"])
def test_attach_brain_rejects_invalid_generation(generation):
    runner = _runner()
    with pytest.raises(ValueError):
        runner.attach_brain(_network(runner), generation=generation)
    assert runner.agent.brain is None


# ----------------------------------------------------------- codec cooperativo
def _codec(runner, **override):
    args = dict(
        bus=TeamCommunicationBus(), member_ids=(runner.agent_id, "other"),
        member_id=runner.agent_id, local_input_size=len(runner.agent.observe(runner.world)),
        action_size=runner.agent.action_size, message_payload_size=1)
    args.update(override)
    return CooperativeDecisionCodec(
        args["bus"], args["member_ids"], args["member_id"],
        args["local_input_size"], args["action_size"], args["message_payload_size"])


def test_attach_cooperative_codec_accepts_matching_codec():
    runner = _runner()
    codec = _codec(runner)
    runner.attach_cooperative_codec(codec)
    assert runner.cooperative_codec is codec


@pytest.mark.parametrize("override_key,delta", [("local_input_size", 1), ("action_size", 1)])
def test_attach_cooperative_codec_rejects_dimension_mismatch(override_key, delta):
    runner = _runner()
    base = {"local_input_size": len(runner.agent.observe(runner.world)),
            "action_size": runner.agent.action_size}
    codec = _codec(runner, **{override_key: base[override_key] + delta})
    with pytest.raises(ValueError):
        runner.attach_cooperative_codec(codec)
    assert runner.cooperative_codec is None


def test_attach_cooperative_codec_rejects_other_member():
    runner = _runner("ind-a")
    codec = _codec(runner, member_ids=("ind-a", "ind-z"), member_id="ind-z")
    with pytest.raises(ValueError):
        runner.attach_cooperative_codec(codec)
    assert runner.cooperative_codec is None
