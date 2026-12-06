"""Curriculum: taxas e `from_dict` dos rastreadores, geradores de rota/mapa inédito e auxiliares do orquestrador."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from neural_link_game.core.coordinates import Vector2
from neural_link_game.curriculum.assessment import (
    ReintroductionSelection, RetentionDue, RetentionTracker, TransferObservation, TransferTracker,
)
from neural_link_game.curriculum.dataset import PhaseDatasetSplitter
from neural_link_game.curriculum.novel import NovelPhaseGenerator
from neural_link_game.curriculum.orchestrator import CurriculumTrainingOrchestrator as Orchestrator
from neural_link_game.curriculum.progression import DifficultyScheduler
from neural_link_game.curriculum.routes import AlternativeRouteGenerator
from neural_link_game.curriculum.skills import (
    SkillDefinition, SkillDemonstration, SkillLedger, SkillTransferRegistry,
)
from neural_link_game.examples.reference_maps import (
    create_single_goal_400_phase, create_simple_route_phase,
)


# --- RetentionTracker ----------------------------------------------------

def _due(member="m1", skill="s", phase="p", demonstrated=0, interval=5, source=None):
    return RetentionDue(member, skill, phase, demonstrated, demonstrated + interval, source)


def test_retention_rate_is_none_without_observations_and_a_fraction_otherwise():
    tracker = RetentionTracker(interval_generations=2)
    assert tracker.retention_rate is None
    tracker.record(_due("a", demonstrated=0, interval=2), assessment_phase_id="x",
                   assessment_generation=2, retained=True)
    tracker.record(_due("b", demonstrated=0, interval=2), assessment_phase_id="x",
                   assessment_generation=3, retained=False)
    tracker.record(_due("c", demonstrated=0, interval=2), assessment_phase_id="x",
                   assessment_generation=2, retained=True)
    assert tracker.retention_rate == pytest.approx(2 / 3)


def test_retention_tracker_roundtrip_through_dict():
    tracker = RetentionTracker(interval_generations=3)
    tracker.record(_due("a", demonstrated=1, interval=3, source="orig"), assessment_phase_id="x",
                   assessment_generation=5, retained=True)
    data = tracker.to_dict()
    restored = RetentionTracker.from_dict(data)
    assert restored.interval_generations == 3
    assert restored.to_dict() == data
    assert restored.observations[0].source_member_id == "orig"
    assert restored.retention_rate == 1.0


def test_retention_from_dict_without_observations_and_default_source_member():
    assert RetentionTracker.from_dict({"interval_generations": 4}).observations == []
    item = {"member_id": "a", "skill_id": "s", "source_phase_id": "p", "assessment_phase_id": "x",
            "demonstrated_generation": 0, "assessment_generation": 2, "retained": False}
    restored = RetentionTracker.from_dict({"interval_generations": 2, "observations": [item]})
    assert restored.observations[0].source_member_id == "a"


@pytest.mark.parametrize("change, message", [
    ({"retained": "sim"}, "retained serializado"),
    ({"demonstrated_generation": -1}, "demonstrated_generation serializado"),
    ({"assessment_generation": True}, "assessment_generation serializado"),
    ({"assessment_generation": 1.5}, "assessment_generation serializado"),
])
def test_retention_from_dict_rejects_invalid_values(change, message):
    item = {"member_id": "a", "skill_id": "s", "source_phase_id": "p", "assessment_phase_id": "x",
            "demonstrated_generation": 0, "assessment_generation": 2, "retained": True, **change}
    with pytest.raises(ValueError, match=message):
        RetentionTracker.from_dict({"interval_generations": 2, "observations": [item]})


def test_retention_from_dict_rejects_assessment_before_the_schedule():
    item = {"member_id": "a", "skill_id": "s", "source_phase_id": "p", "assessment_phase_id": "x",
            "demonstrated_generation": 0, "assessment_generation": 1, "retained": True}
    with pytest.raises(ValueError, match="antes do intervalo"):
        RetentionTracker.from_dict({"interval_generations": 3, "observations": [item]})


# --- TransferTracker -----------------------------------------------------

def _transfer(member, demonstrated, transferred, generation=0):
    return TransferObservation(member, "s", "src", "dst", generation, demonstrated, transferred)


def test_transfer_rate_counts_only_eligible_observations():
    tracker = TransferTracker()
    assert tracker.transfer_rate is None
    tracker.record(_transfer("a", False, False))
    assert tracker.transfer_rate is None
    tracker.record(_transfer("b", True, True))
    tracker.record(_transfer("c", True, False))
    tracker.record(_transfer("d", True, True))
    assert tracker.transfer_rate == pytest.approx(2 / 3)


def test_transfer_tracker_roundtrip_and_empty_dict():
    tracker = TransferTracker()
    tracker.record(_transfer("a", True, True, 1))
    tracker.record(_transfer("b", False, False, 2))
    data = tracker.to_dict()
    restored = TransferTracker.from_dict(data)
    assert restored.to_dict() == data
    assert TransferTracker.from_dict({}).observations == []


@pytest.mark.parametrize("change", [{"source_demonstrated": 1}, {"transferred": "sim"}])
def test_transfer_from_dict_rejects_non_boolean_states(change):
    item = {**_transfer("a", True, True).to_dict(), **change}
    with pytest.raises(ValueError, match="booleanos"):
        TransferTracker.from_dict({"observations": [item]})


def test_transfer_from_dict_rejects_duplicates_and_transfer_without_source():
    item = _transfer("a", True, True).to_dict()
    with pytest.raises(ValueError, match="duplicada"):
        TransferTracker.from_dict({"observations": [item, dict(item)]})
    bad = {**item, "source_demonstrated": False}
    with pytest.raises(ValueError, match="exige"):
        TransferTracker.from_dict({"observations": [bad]})


# --- skills / progressão -------------------------------------------------

def test_skill_definition_roundtrip_and_validation():
    definition = SkillDefinition("nav", ("a", "b"), "texto")
    assert SkillDefinition.from_dict(definition.to_dict()) == definition
    assert SkillDefinition.from_dict({"skill_id": "x", "objective_ids": ["o"]}).description == ""
    with pytest.raises(TypeError, match="objeto"):
        SkillDefinition.from_dict(["nav"])
    with pytest.raises(ValueError, match="duplicatas"):
        SkillDefinition.from_dict({"skill_id": "x", "objective_ids": ["o", "o"]})
    with pytest.raises(KeyError):
        SkillDefinition.from_dict({"skill_id": "x"})


def _ledger():
    ledger = SkillLedger()
    definition = SkillDefinition("nav", ("goal",))
    ledger.record_episode(
        member_id="m", phase_id="p", phase_revision=2, generation=3, episode_id="e1",
        definitions=(definition,), objective_statuses={"goal": "completed"},
        body_profile={"body_id": "circle", "action_schema": "direction_xy_v1",
                      "sensor_schema": [{"name": "rays", "size": 8}]})
    ledger.record_episode(
        member_id="m", phase_id="p", phase_revision=2, generation=4, episode_id="e2",
        definitions=(definition,), objective_statuses={"goal": "failed"})
    return ledger


def test_skill_ledger_roundtrip_keeps_body_and_sensor_schema():
    ledger = _ledger()
    data = ledger.to_dict()
    restored = SkillLedger.from_dict(data)
    assert restored.to_dict() == data
    first = restored.demonstrations[0]
    assert (first.body_id, first.action_schema, first.sensor_schema) == (
        "circle", "direction_xy_v1", (("rays", 8),))
    assert first.demonstrated is True and restored.demonstrations[1].demonstrated is False
    assert len(restored.demonstrated("nav")) == 1


def test_skill_ledger_from_dict_defaults_and_deduplicates():
    item = {"member_id": "m", "skill_id": "s", "phase_id": "p", "phase_revision": 1,
            "generation": 0, "objective_ids": ["o"], "completed_objective_ids": ["o"],
            "episode_id": "e"}
    restored = SkillLedger.from_dict({"demonstrations": [item, dict(item)]})
    assert len(restored.demonstrations) == 1
    only = restored.demonstrations[0]
    assert (only.body_id, only.action_schema, only.sensor_schema) == ("unknown", "unknown", ())
    assert SkillLedger.from_dict({}).demonstrations == []


@pytest.mark.parametrize("data", [None, [], "x", {"demonstrations": "nao-lista"}])
def test_skill_ledger_from_dict_rejects_invalid_state(data):
    with pytest.raises(ValueError, match="SkillLedger inválido"):
        SkillLedger.from_dict(data)


def test_default_transfer_registry_has_the_three_documented_rules():
    registry = SkillTransferRegistry.defaults()
    assert sorted(registry.rules) == ["goal_navigation", "hazard_avoidance", "item_approach"]
    rule = registry.rules["goal_navigation"]
    assert rule.required_sensors == ("goal_vector", "rays")
    assert rule.allowed_action_schemas == ("direction_xy_v1", "differential_drive_v1")
    assert SkillTransferRegistry.defaults().rules is not registry.rules
    with pytest.raises(ValueError, match="duplicada"):
        registry.register(rule)


def test_difficulty_scheduler_roundtrip_keeps_window_and_outcomes():
    scheduler = DifficultyScheduler(window_size=4, adjustment=0.2)
    for outcome in (True, False, True):
        scheduler.observe(outcome)
    restored = DifficultyScheduler.from_dict(scheduler.to_dict())
    assert restored.to_dict() == scheduler.to_dict()
    assert restored.recent_outcomes == (True, False, True)
    # a janela restaurada continua de onde parou
    assert restored.observe(True) is not None


def test_difficulty_scheduler_from_dict_uses_defaults_for_missing_keys():
    restored = DifficultyScheduler.from_dict({})
    assert (restored.current, restored.window_size) == (0.0, 10)
    assert restored.recent_outcomes == ()


@pytest.mark.parametrize("data, error", [
    ([], TypeError),
    ({"recent_outcomes": "TF"}, ValueError),
    ({"recent_outcomes": [1, 0]}, ValueError),
    ({"window_size": 2, "recent_outcomes": [True, True, True]}, ValueError),
    ({"current": 2.0}, ValueError),
])
def test_difficulty_scheduler_from_dict_rejects_invalid_state(data, error):
    with pytest.raises(error):
        DifficultyScheduler.from_dict(data)


# --- dataset -------------------------------------------------------------

def test_source_id_uses_curriculum_metadata_then_phase_id():
    phase = create_simple_route_phase()
    assert PhaseDatasetSplitter.source_id(phase) == "reference-simple-route"
    phase.metadata["curriculum"] = {"source_phase_id": "origem"}
    assert PhaseDatasetSplitter.source_id(phase) == "origem"
    phase.metadata["curriculum"] = {"source_phase_id": ""}
    assert PhaseDatasetSplitter.source_id(phase) == phase.phase_id
    phase.metadata["curriculum"] = "nao-dict"
    assert PhaseDatasetSplitter.source_id(phase) == phase.phase_id


# --- mapa inédito --------------------------------------------------------

def test_distance_to_segment_cases():
    d = NovelPhaseGenerator._distance_to_segment
    a, b = Vector2(0.0, 0.0), Vector2(10.0, 0.0)
    assert d(Vector2(5.0, 3.0), a, b) == pytest.approx(3.0)      # projeção no meio
    assert d(Vector2(-3.0, 4.0), a, b) == pytest.approx(5.0)     # antes do início
    assert d(Vector2(13.0, 4.0), a, b) == pytest.approx(5.0)     # depois do fim
    assert d(Vector2(3.0, 4.0), a, a) == pytest.approx(5.0)      # segmento degenerado
    assert d(Vector2(5.0, 0.0), a, b) == 0.0


def _obstacle_positions(phase):
    return [(e.entity_id, e.transform.position.x, e.transform.position.y)
            for e in phase.entities if e.entity_type == "obstacle"]


def test_novel_map_is_deterministic_and_does_not_touch_the_source():
    source = create_simple_route_phase()
    before = deepcopy(_obstacle_positions(source))
    first = NovelPhaseGenerator().generate(source, seed=4)
    second = NovelPhaseGenerator().generate(source, seed=4)
    assert _obstacle_positions(first) == _obstacle_positions(second)
    assert _obstacle_positions(source) == before
    assert _obstacle_positions(NovelPhaseGenerator().generate(source, seed=5)) != _obstacle_positions(first)


def test_novel_map_identity_and_metadata():
    source = create_simple_route_phase()
    novel = NovelPhaseGenerator().generate(source, seed=4)
    assert novel.phase_id == "reference-simple-route-novel-4"
    assert novel.name.endswith("(mapa inédito 4)") and novel.revision == 1
    meta = novel.metadata["curriculum"]
    assert meta["novel_evaluation_map"] is True
    assert meta["generator"] == "randomized-obstacle-layout-v1"
    assert meta["source_phase_id"] == source.phase_id and meta["seed"] == 4
    assert PhaseDatasetSplitter.source_id(novel) == source.phase_id


def test_novel_obstacles_keep_clear_of_the_start_goal_segment_and_each_other():
    source = create_simple_route_phase()
    generator = NovelPhaseGenerator(corridor_clearance=1.0)
    novel = generator.generate(source, seed=9)
    start = next(e for e in novel.entities if e.entity_type == "start").transform.position
    goal = next(e for e in novel.entities if e.entity_type == "goal").transform.position
    obstacles = [e for e in novel.entities if e.entity_type == "obstacle"]
    for obstacle in obstacles:
        width = float(obstacle.properties.get("width", 1.0)) * obstacle.transform.scale.x
        height = float(obstacle.properties.get("height", 1.0)) * obstacle.transform.scale.y
        radius = (width ** 2 + height ** 2) ** 0.5 / 2 + 1.0
        assert generator._distance_to_segment(obstacle.transform.position, start, goal) > radius
        assert 0 <= obstacle.transform.position.x <= novel.world_width
        assert 0 <= obstacle.transform.position.y <= novel.world_height


@pytest.mark.parametrize("seed", [True, 1.5, "1", None])
def test_novel_rejects_non_integer_seed(seed):
    with pytest.raises(ValueError, match="seed deve ser inteiro"):
        NovelPhaseGenerator().generate(create_simple_route_phase(), seed=seed)


@pytest.mark.parametrize("kwargs, message", [
    ({"corridor_clearance": -0.1}, "corridor_clearance"),
    ({"corridor_clearance": float("inf")}, "corridor_clearance"),
    ({"corridor_clearance": True}, "corridor_clearance"),
    ({"maximum_attempts_per_obstacle": 0}, "maximum_attempts_per_obstacle"),
    ({"maximum_attempts_per_obstacle": True}, "maximum_attempts_per_obstacle"),
])
def test_novel_rejects_invalid_configuration(kwargs, message):
    with pytest.raises(ValueError, match=message):
        NovelPhaseGenerator(**kwargs).generate(create_simple_route_phase(), seed=1)


def test_novel_requires_obstacles_and_fails_clearly_when_it_cannot_place_them():
    with pytest.raises(ValueError, match="ao menos um obstáculo"):
        NovelPhaseGenerator().generate(create_single_goal_400_phase(), seed=1)
    with pytest.raises(ValueError, match="Não foi possível posicionar"):
        NovelPhaseGenerator(corridor_clearance=100).generate(create_simple_route_phase(), seed=1)


def test_novel_zero_clearance_is_accepted():
    NovelPhaseGenerator(corridor_clearance=0).generate(create_simple_route_phase(), seed=2)


# --- rota alternativa ----------------------------------------------------

def test_alternative_route_shifts_obstacles_and_records_strategy():
    source = create_simple_route_phase()
    result = AlternativeRouteGenerator().generate(source, seed=3, variation_index=1, side=-1, clearance=2.0)
    assert result.source_phase_id == source.phase_id and result.difficulty == 0.0
    assert (result.seed, result.variation_index) == (3, 1)
    meta = result.variant.metadata["curriculum"]
    assert meta["route_strategy"] == "perpendicular-obstacle-shift"
    assert meta["route_side"] == -1 and meta["route_clearance"] == 2.0
    assert _obstacle_positions(result.variant) != _obstacle_positions(source)
    assert result.to_dict()["variant_phase_id"] == "reference-simple-route-variant-3-1"


def test_alternative_route_is_deterministic_and_side_dependent():
    source = create_simple_route_phase()
    gen = AlternativeRouteGenerator()
    a = gen.generate(source, seed=3, variation_index=0)
    b = gen.generate(source, seed=3, variation_index=0)
    flipped = gen.generate(source, seed=3, variation_index=0, side=-1)
    assert _obstacle_positions(a.variant) == _obstacle_positions(b.variant)
    assert _obstacle_positions(a.variant) != _obstacle_positions(flipped.variant)
    assert gen.generate(source, seed=3, variation_index=0).variant.metadata["curriculum"][
        "route_clearance"] == gen.default_clearance


def test_alternative_route_keeps_obstacles_inside_the_world():
    result = AlternativeRouteGenerator().generate(
        create_simple_route_phase(), seed=1, variation_index=0, clearance=500.0)
    for _, x, y in _obstacle_positions(result.variant):
        assert 0 <= x <= result.variant.world_width and 0 <= y <= result.variant.world_height


@pytest.mark.parametrize("side", [0, 2, True, 1.0, "1", None])
def test_alternative_route_rejects_invalid_side(side):
    with pytest.raises(ValueError, match="side deve ser"):
        AlternativeRouteGenerator().generate(create_simple_route_phase(), seed=1, variation_index=0, side=side)


@pytest.mark.parametrize("clearance", [0, -1.0, True, float("nan"), float("inf"), "2"])
def test_alternative_route_rejects_invalid_clearance(clearance):
    with pytest.raises(ValueError, match="clearance deve ser positivo"):
        AlternativeRouteGenerator().generate(
            create_simple_route_phase(), seed=1, variation_index=0, clearance=clearance)


def test_alternative_route_requires_obstacles():
    with pytest.raises(ValueError, match="obstáculos reposicionáveis"):
        AlternativeRouteGenerator().generate(create_single_goal_400_phase(), seed=1, variation_index=0)


# --- auxiliares do orquestrador -----------------------------------------

def _member(member_id, parents=()):
    return SimpleNamespace(member_id=member_id, parent_ids=tuple(parents))


class _Genealogy:
    def __init__(self, ancestors, missing=()):
        self._ancestors, self._missing = ancestors, set(missing)

    def ancestors(self, member_id):
        if member_id in self._missing:
            raise KeyError(member_id)
        return [SimpleNamespace(member_id=a) for a in self._ancestors.get(member_id, ())]


def test_is_descendant_by_identity_parent_and_genealogy():
    is_desc = Orchestrator._is_descendant
    assert is_desc(_member("a"), "a")
    assert is_desc(_member("c", ("a", "b")), "b")
    assert not is_desc(_member("c", ("b",)), "a")
    genealogy = _Genealogy({"c": ("b", "a")})
    assert is_desc(_member("c", ("b",)), "a", genealogy)
    assert not is_desc(_member("c", ("b",)), "z", genealogy)


def test_is_descendant_unknown_member_in_genealogy_is_false():
    assert not Orchestrator._is_descendant(_member("c"), "a", _Genealogy({}, missing=("c",)))


def test_is_descendant_tolerates_members_without_parent_ids():
    assert not Orchestrator._is_descendant(SimpleNamespace(member_id="x"), "a")


def _population(*members):
    return SimpleNamespace(members=list(members))


def test_retention_metadata_only_for_matching_phase_skill_and_descendants():
    due = (
        _due("m1", "nav", "p1", demonstrated=2, interval=3),
        _due("m1", "outra", "p1", demonstrated=2, interval=3),     # habilidade fora da seleção
        _due("m1", "nav", "p9", demonstrated=2, interval=3),       # fase diferente
    )
    selection = ReintroductionSelection("p1", ("nav",), 5)
    population = _population(_member("m1"), _member("child", ("m1",)), _member("stranger"))
    metadata = Orchestrator._retention_due_metadata(due, selection, population)
    assert [(m["member_id"], m["source_member_id"]) for m in metadata] == [
        ("m1", "m1"), ("child", "m1")]
    first = metadata[0]
    assert first == {"member_id": "m1", "source_member_id": "m1", "skill_id": "nav",
                     "source_phase_id": "p1", "demonstrated_generation": 2, "due_generation": 5}


def test_retention_metadata_uses_genealogy_and_deduplicates_repeated_dues():
    item = _due("root", "nav", "p1", demonstrated=1, interval=2)
    selection = ReintroductionSelection("p1", ("nav",), 5)
    population = _population(_member("grandchild", ("mid",)))
    genealogy = _Genealogy({"grandchild": ("mid", "root")})
    metadata = Orchestrator._retention_due_metadata((item, item), selection, population, genealogy)
    assert len(metadata) == 1 and metadata[0]["member_id"] == "grandchild"
    assert Orchestrator._retention_due_metadata((item,), selection, population) == []


def test_retention_metadata_is_empty_without_due_items():
    selection = ReintroductionSelection("p1", ("nav",), 5)
    assert Orchestrator._retention_due_metadata((), selection, _population(_member("a"))) == []


class _Brain:
    def __init__(self, tag):
        self.tag = tag

    def clone(self):
        return _Brain(f"clone-{self.tag}")


def test_rebind_replaces_episodes_keeping_identity_and_cloning_brains(monkeypatch):
    created = []

    class FakeRunner:
        def __init__(self, phase, config, *, individual_id):
            self.phase, self.config, self.individual_id = phase, config, individual_id
            self.attached = None
            created.append(self)

        def attach_brain(self, brain, *, brain_id, generation):
            self.attached = (brain, brain_id, generation)

    from neural_link_game.curriculum import orchestrator as module
    monkeypatch.setattr(module, "EpisodeRunner", FakeRunner)
    members = []
    for name in ("a", "b"):
        old = SimpleNamespace(
            config=f"cfg-{name}", cooperative_input_size=0, cooperative_output_size=0,
        )
        members.append(SimpleNamespace(
            member_id=name, episode=old, brain=_Brain(name), brain_id=f"brain-{name}",
            generation=3, episode_recorded=True))
    new_phase = create_simple_route_phase()
    Orchestrator._rebind_population_phase(_population(*members), new_phase)

    assert [m.episode for m in members] == created
    for member, runner in zip(members, created):
        assert runner.phase is new_phase and runner.individual_id == member.member_id
        assert runner.config == f"cfg-{member.member_id}"
        assert runner.attached[0].tag == f"clone-{member.member_id}"
        assert runner.attached[0] is not member.brain
        assert runner.attached[1:] == (member.brain_id, 3)
        assert member.episode_recorded is False


def test_rebind_does_not_replace_anything_if_a_new_episode_fails(monkeypatch):
    class Boom:
        calls = 0

        def __init__(self, phase, config, *, individual_id):
            Boom.calls += 1
            if Boom.calls == 2:
                raise RuntimeError("falha ao criar")

        def attach_brain(self, *args, **kwargs):
            pass

    from neural_link_game.curriculum import orchestrator as module
    monkeypatch.setattr(module, "EpisodeRunner", Boom)
    originals = [
        SimpleNamespace(config="c", cooperative_input_size=0, cooperative_output_size=0)
        for _ in range(2)
    ]
    members = [SimpleNamespace(member_id=f"m{i}", episode=originals[i], brain=_Brain(i),
                               brain_id="b", generation=0, episode_recorded=True) for i in range(2)]
    with pytest.raises(RuntimeError, match="falha ao criar"):
        Orchestrator._rebind_population_phase(_population(*members), create_simple_route_phase())
    assert [m.episode for m in members] == originals
    assert all(m.episode_recorded is True for m in members)
