"""Onda 2 — D1 + D2: fase do editor com chave+porta nasce vencível.

Causas raiz (AUDITORIA-COMPLETA-2026-12-11 §3, D1/D2):

- D1: ``build_grid_phase`` criava só o objetivo ``reach-point-b`` — sem
  COLLECT (chave), sem ACTIVATE (porta) e sem regras na porta — e a chave
  não recebia ``Carryable``. Como a coleta só existe dentro do
  ``ObjectiveSystem`` COLLECT, a fase do editor com chave+porta era
  impossível de vencer, silenciosamente.
- D2: validação de pares unidirecional e duplicada (``reference.door_key``
  emitido duas vezes); nada exigia que a porta tivesse como abrir, que a
  chave fosse alcançável por objetivo, nem que a porta tivesse ``key_id``.

Correção: (a) o editor gera a cadeia COLLECT → ACTIVATE → REACH e as duas
regras da porta (espelhando o 12×12) e a chave recebe
``Carryable(auto_pickup=False)``; (b) a validação rejeita fase salva com
chave sem COLLECT, porta sem ACTIVATE, porta sem regra e porta sem
``key_id`` — nos dois caminhos (editor e documento salvo).

Decisões registradas aqui (com evidência no relatório da onda):

- Chave avulsa COM COLLECT continua válida em documento montado à mão
  (ex.: fragmento de mapa em ``create_exploration_return_phase``): o
  erro "chave sem porta" é do caminho do editor, não do validador.
- Porta JÁ ABERTA sem chave/regra/ACTIVATE é passagem, não cadeado, e
  fica fora das checagens de porta fechada.
- Porta com UMA regra ``open_door`` continua válida (o ``OpenDoorAction``
  destranca sozinho quando o agente tem a chave); o editor gera as duas
  regras, mas não exige as duas de quem monta à mão.
"""
from __future__ import annotations

from collections import deque
from math import hypot

import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.interactions import Carryable, CarrySlot, DoorState, Inventory
from neural_link_game.domain.objectives import ObjectiveGraph, ObjectiveKind
from neural_link_game.domain.physics_body import PhysicsBody
from neural_link_game.domain.phase_validation import PhaseValidator
from neural_link_game.engine.carry import CarrySystem
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.examples.key_door_teleport_12x12 import build_phase as build_12x12_phase
from neural_link_game.service.core_service import CoreService
from neural_link_game.service.grid_phase import GridPhaseError, build_grid_phase

COLS = ROWS = 8
KEY_ID = "gold-key"
KEY_CELL = (3, 3)
DOOR_CELL = (6, 7)
GOAL_CELL = (7, 7)


def _world_cell(col: int, row: int) -> Vector2:
    """Centro da célula da grade em coordenadas do mundo."""
    return Vector2(col + 0.5, ROWS - (row + 0.5))


def _draft(blocks, *, name="fase-chave-porta", phase_id="fase-chave-porta"):
    return {
        "name": name,
        "phase_id": phase_id,
        "cols": COLS,
        "rows": ROWS,
        "start": {"col": 0, "row": 0},
        "goal": {"col": GOAL_CELL[0], "row": GOAL_CELL[1]},
        "blocks": blocks,
    }


def _key_door_blocks(*, door_properties=None):
    """Parede acima de B + porta (única entrada de B) + chave."""
    properties = {"key_id": KEY_ID, "is_open": False}
    if door_properties is not None:
        properties.update(door_properties)
    return [
        {"type": "wall", "col": 7, "row": 6, "w": 1, "h": 1},
        {"type": "door", "col": DOOR_CELL[0], "row": DOOR_CELL[1], "w": 1, "h": 1,
         "properties": properties},
        {"type": "key", "col": KEY_CELL[0], "row": KEY_CELL[1], "w": 1, "h": 1,
         "properties": {"key_id": KEY_ID}},
    ]


def _build_key_door_phase(**kwargs):
    phase, _ = build_grid_phase(_draft(_key_door_blocks(**kwargs)), existing_phase_ids=[])
    return phase


def _codes(result):
    return {issue.code for issue in result.issues}


def _place(runner, position):
    runner.agent.transform = Transform2D(
        position=position,
        rotation_radians=runner.agent.transform.rotation_radians,
        scale=runner.agent.transform.scale,
    )
    body = runner.agent.components.try_get(PhysicsBody)
    if body is not None:
        body.velocity = Vector2()
        body.acceleration = Vector2()
    runner._recent_positions = deque([position], maxlen=11)


def _drive(runner, target, max_steps=200):
    """Guia o agente até perto do alvo; devolve os passos usados."""
    for step in range(max_steps):
        if runner.status != "running":
            return step
        offset = target - runner.agent.transform.position
        if hypot(offset.x, offset.y) < 0.15:
            return step
        magnitude = hypot(offset.x, offset.y)
        runner.step((offset.x / magnitude, offset.y / magnitude))
    return max_steps


def _runner(phase, individual_id="test-agent"):
    return EpisodeRunner(
        phase,
        SimulationConfig(seed=7, max_steps_per_episode=550),
        individual_id=individual_id,
    )


def _door_rules(phase):
    door = next(item for item in phase.entities if item.entity_type == "door")
    return door.properties.get("rules", [])


def _action_types(rules):
    return [
        (action.get("type"), action.get("door_entity_id"))
        for rule in rules
        for action in (rule.get("actions") or [])
        if isinstance(action, dict)
    ]


# ------------------------------------------------- (a) ponta a ponta


def test_editor_phase_with_key_and_door_is_winnable_end_to_end():
    """D1: fase criada no editor com chave+porta É vencível por um
    indivíduo — coletar chave → destrancar → abrir → chegar a B.

    O ``path_exists`` do motor devolve False aqui por desenho (a porta
    fechada é a única passagem até B); a vitória prova que a cadeia
    gerada funciona apesar do aviso.
    """
    phase, reachable = build_grid_phase(_draft(_key_door_blocks()), existing_phase_ids=[])
    assert reachable is False  # porta fechada bloqueia B — por desenho
    assert PhaseValidator().validate(phase).is_valid

    runner = _runner(phase)
    key_pos = _world_cell(*KEY_CELL)
    _drive(runner, key_pos)
    runner.step((0.0, 0.0))
    assert runner.objectives.statuses["collect-gold-key"].value == "completed"
    assert runner.agent.components.try_get(Inventory).contains(KEY_ID)
    door = runner.world.get_entity("block-0002")
    assert door.components.try_get(DoorState).is_unlocked is True

    _drive(runner, _world_cell(5, 7))  # vizinho da porta: abre por proximidade
    runner.step((0.0, 0.0))
    assert door.components.try_get(DoorState).is_open is True
    assert runner.objectives.statuses["open-block-0002"].value == "completed"

    _drive(runner, _world_cell(*GOAL_CELL))
    runner.step((0.0, 0.0))
    assert runner.objectives.phase_state == "won"
    assert runner.objectives.statuses["reach-point-b"].value == "completed"


def test_build_grid_phase_generates_key_door_chain_and_rules():
    """D1 (a): objetivos COLLECT/ACTIVATE encadeados e as duas regras da
    porta, espelhando o 12×12 — sem montar nada à mão."""
    phase = _build_key_door_phase()
    objectives = {item.objective_id: item for item in phase.objectives.objectives}
    assert set(objectives) == {"collect-gold-key", "open-block-0002", "reach-point-b"}
    assert objectives["collect-gold-key"].kind == ObjectiveKind.COLLECT
    assert objectives["collect-gold-key"].target_entity_id == "block-0003"
    assert objectives["open-block-0002"].kind == ObjectiveKind.ACTIVATE
    assert objectives["open-block-0002"].target_entity_id == "block-0002"
    assert objectives["open-block-0002"].prerequisites == ("collect-gold-key",)
    assert objectives["reach-point-b"].prerequisites == ("open-block-0002",)

    rules = _door_rules(phase)
    assert len(rules) == 2
    assert _action_types(rules) == [
        ("unlock_door", "block-0002"),
        ("open_door", "block-0002"),
    ]
    unlock, open_rule = rules
    assert unlock["condition"] == {"type": "has_item", "item_id": KEY_ID}
    assert open_rule["condition"]["type"] == "all"
    assert open_rule["actions"][0]["proximity_radius"] == 1.5
    # O rascunho canônico guarda as regras: reabrir no editor não duplica.
    draft_blocks = phase.metadata["grid_editor"]["blocks"]
    draft_door = next(item for item in draft_blocks if item["type"] == "door")
    assert len(draft_door["properties"]["rules"]) == 2

    loaded = PhaseLoader().load(phase)
    key = loaded.world.get_entity("block-0003")
    carryable = key.components.try_get(Carryable)
    assert carryable is not None
    assert carryable.auto_pickup is False
    door = loaded.world.get_entity("block-0002")
    assert door.components.try_get(DoorState).required_key_id == KEY_ID


def test_build_grid_phase_completes_partial_user_rules_without_duplicating():
    """D1 (a): regra parcial do autor é completada, não duplicada."""
    unlock_only = [{
        "condition": {"type": "has_item", "item_id": KEY_ID},
        "actions": [{"type": "unlock_door", "door_entity_id": "block-0002"}],
        "once": True,
    }]
    phase = _build_key_door_phase(door_properties={"rules": unlock_only})
    assert _action_types(_door_rules(phase)) == [
        ("unlock_door", "block-0002"),
        ("open_door", "block-0002"),
    ]

    open_only = [{
        "condition": {"type": "has_item", "item_id": KEY_ID},
        "actions": [{"type": "open_door", "door_entity_id": "block-0002"}],
        "once": True,
    }]
    phase = _build_key_door_phase(door_properties={"rules": open_only})
    assert _action_types(_door_rules(phase)) == [
        ("open_door", "block-0002"),
        ("unlock_door", "block-0002"),
    ]

    # Regras completas do autor passam intactas.
    from neural_link_game.examples.key_door_teleport_12x12 import KEY_ID as _K
    full = [
        {"condition": {"type": "has_item", "item_id": _K},
         "actions": [{"type": "unlock_door", "door_entity_id": "block-0002"}], "once": True},
        {"condition": {"type": "all", "conditions": [
            {"type": "has_item", "item_id": _K},
            {"type": "proximity", "target_entity_id": "$agent", "radius": 1.5}]},
         "actions": [{"type": "open_door", "door_entity_id": "block-0002",
                      "proximity_radius": 1.5}], "once": True},
    ]
    phase = _build_key_door_phase(door_properties={"rules": full})
    assert _door_rules(phase) == full


def test_key_is_carryable_for_scenario_pickup_but_not_auto_grabbed():
    """D1: a chave recebe Carryable — a ação ``pickup`` de cenário a pega.

    E o ``auto_pickup=False`` importa: com True, o CarrySystem a agarraria
    a 1,0 e a seguraria a 0,8 do agente — fora do toque do COLLECT
    (0,5 + 0,2 = 0,7) — e a chave nunca entraria no inventário.
    """
    loaded = PhaseLoader().load(_build_key_door_phase(), spawn_individual=True)
    agent_id = loaded.agent_entity_id
    world = loaded.world
    agent = world.get_entity(agent_id)
    key_pos = _world_cell(*KEY_CELL)
    agent.transform = Transform2D(position=Vector2(key_pos.x - 0.9, key_pos.y))
    CarrySystem().update(world)
    slot = agent.components.try_get(CarrySlot)
    assert slot.carried_entity_id is None  # nada de auto-pickup a 0,9
    assert CarrySystem().pickup(world, agent_id, "block-0003") is True
    assert slot.carried_entity_id == "block-0003"


# ------------------------------------------------- (b) editor rejeita


def test_editor_save_rejects_key_without_door(tmp_path):
    """D2: editor não salva chave sem porta (cada chave é chave de porta)."""
    service = CoreService(tmp_path / "project")
    response = service.handle("phases.create_from_grid", _draft([
        {"type": "key", "col": 2, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": "vault"}},
    ]))
    assert response["ok"] is False
    assert "não abre nenhuma porta" in response["error"]["message"]


def test_editor_rejects_door_without_key_id(tmp_path):
    """D2: porta fechada sem key_id vira parede permanente — erro."""
    service = CoreService(tmp_path / "project")
    response = service.handle("phases.create_from_grid", _draft([
        {"type": "door", "col": 5, "row": 2, "w": 1, "h": 2},
    ]))
    assert response["ok"] is False
    assert "sem key_id" in response["error"]["message"]


def test_editor_rejects_door_rule_citing_wrong_key():
    """D2: regra da porta citando outra chave é erro no caminho do editor."""
    blocks = _key_door_blocks(door_properties={"rules": [{
        "condition": {"type": "has_item", "item_id": "outra-chave"},
        "actions": [{"type": "unlock_door", "door_entity_id": "block-0002"}],
    }]})
    with pytest.raises(GridPhaseError, match="cita a chave"):
        build_grid_phase(_draft(blocks), existing_phase_ids=[])


# ------------------------------------------------- (b) validador rejeita


def test_validator_rejects_key_without_collect_objective():
    """D2: chave sem COLLECT nunca entra no inventário — fase morta."""
    phase = _build_key_door_phase()
    remaining = [
        item for item in phase.objectives.objectives
        if item.kind != ObjectiveKind.COLLECT
    ]
    for item in remaining:
        item.prerequisites = tuple(
            prereq for prereq in item.prerequisites if prereq != "collect-gold-key"
        )
    phase.objectives = ObjectiveGraph(objectives=remaining)
    result = PhaseValidator().validate(phase)
    assert result.is_valid is False
    assert "key.without_collect_objective" in _codes(result)


def test_validator_rejects_door_without_activate_objective():
    """D2: porta sem ACTIVATE — a abertura não faz parte da vitória."""
    phase = _build_key_door_phase()
    remaining = [
        item for item in phase.objectives.objectives
        if item.kind != ObjectiveKind.ACTIVATE
    ]
    for item in remaining:
        item.prerequisites = tuple(
            prereq for prereq in item.prerequisites if prereq != "open-block-0002"
        )
    phase.objectives = ObjectiveGraph(objectives=remaining)
    result = PhaseValidator().validate(phase)
    assert "door.without_activate_objective" in _codes(result)


def test_validator_rejects_door_without_door_rule():
    """D2: porta sem nenhuma regra unlock_door/open_door — sem como abrir."""
    phase = _build_key_door_phase()
    door = next(item for item in phase.entities if item.entity_type == "door")
    door.properties["rules"] = []
    result = PhaseValidator().validate(phase)
    assert "door.without_door_rule" in _codes(result)


def test_validator_rejects_door_without_key_id():
    """D2: porta fechada sem key_id — parede permanente validada como OK."""
    phase = _build_key_door_phase()
    door = next(item for item in phase.entities if item.entity_type == "door")
    door.properties["key_id"] = ""
    result = PhaseValidator().validate(phase)
    assert "door.missing_key" in _codes(result)


def test_reference_door_key_error_is_emitted_once():
    """D2: a duplicata de ``reference.door_key`` emite o erro UMA vez."""
    phase = _build_key_door_phase()
    door = next(item for item in phase.entities if item.entity_type == "door")
    door.properties["key_id"] = "inexistente"
    result = PhaseValidator().validate(phase)
    assert [issue.code for issue in result.issues].count("reference.door_key") == 1


def test_validator_rejects_door_rule_targeting_another_door():
    """D2: open_door/unlock_door mirando outra porta é inconsistência."""
    blocks = _key_door_blocks() + [
        {"type": "door", "col": 1, "row": 6, "w": 1, "h": 1,
         "properties": {"key_id": "segunda-chave", "is_open": False}},
        {"type": "key", "col": 1, "row": 2, "w": 1, "h": 1,
         "properties": {"key_id": "segunda-chave"}},
    ]
    phase, _ = build_grid_phase(_draft(blocks), existing_phase_ids=[])
    door = next(item for item in phase.entities if item.entity_id == "block-0002")
    door.properties["rules"][1]["actions"][0]["door_entity_id"] = "block-0004"
    result = PhaseValidator().validate(phase)
    assert "rule.door_target" in _codes(result)


def test_validator_rejects_door_bypass_actions_d10_2():
    """D10.2 (encaixe trivial): neutralizar ou desativar a porta por regra
    remove a porta sem a chave — atalho que furaria a cadeia D1/D2."""
    phase = _build_key_door_phase()
    wall = next(item for item in phase.entities if item.entity_type == "wall")
    wall.properties["rules"] = [{
        "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
        "actions": [{"type": "neutralize", "target_entity_id": "block-0002"}],
    }]
    assert "rule.door_bypass" in _codes(PhaseValidator().validate(phase))

    wall.properties["rules"] = [{
        "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
        "actions": [{"type": "activate_entity", "target_entity_id": "block-0002",
                     "enabled": False}],
    }]
    assert "rule.door_bypass" in _codes(PhaseValidator().validate(phase))

    # Reativar não fura nada (a porta volta fechada e trancada) e
    # neutralizar um não-porta continua permitido.
    wall.properties["rules"] = [{
        "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
        "actions": [{"type": "activate_entity", "target_entity_id": "block-0002",
                     "enabled": True}],
    }]
    assert "rule.door_bypass" not in _codes(PhaseValidator().validate(phase))
    wall.properties["rules"] = [{
        "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
        "actions": [{"type": "neutralize", "target_entity_id": "block-0003"}],
    }]
    assert "rule.door_bypass" not in _codes(PhaseValidator().validate(phase))


# ------------------------------------------------- não quebrar o que existe


def test_twelve_by_twelve_hand_built_example_still_works():
    """D1 (d): o 12×12 montado à mão continua funcionando — a geração
    automática não duplica as regras nem os objetivos dele."""
    phase, info = build_12x12_phase()
    objectives = {item.objective_id: item for item in phase.objectives.objectives}
    assert set(objectives) == {"collect-gold-key", "open-gold-door", "reach-point-b"}
    assert objectives["reach-point-b"].reach_mode == "cell"
    door = next(item for item in phase.entities if item.entity_id == "block-0007")
    assert len(door.properties["rules"]) == 2  # sem duplicação
    assert _action_types(door.properties["rules"]) == [
        ("unlock_door", "block-0007"),
        ("open_door", "block-0007"),
    ]
    assert PhaseValidator().validate(phase).is_valid
    assert info["validation"]["reachable_goal_door_open"] is True
    assert info["validation"]["reachable_goal_door_closed"] is False
    loaded = PhaseLoader().load(phase)
    key = loaded.world.get_entity("block-0008")
    assert key.components.try_get(Carryable) is not None
    assert key.components.try_get(Carryable).auto_pickup is False


def test_phase_without_key_or_door_stays_valid():
    """D1 (e): fase sem chave/porta (só reach-point-b) continua válida."""
    phase, _ = build_grid_phase(_draft([]), existing_phase_ids=[])
    assert [item.objective_id for item in phase.objectives.objectives] == ["reach-point-b"]
    assert PhaseValidator().validate(phase).is_valid


def test_open_door_without_key_is_a_passage_not_a_lock():
    """Porta já aberta sem chave/regra/ACTIVATE é passagem, não cadeado."""
    phase, _ = build_grid_phase(_draft([
        {"type": "door", "col": 5, "row": 2, "w": 1, "h": 1,
         "properties": {"is_open": True}},
    ]), existing_phase_ids=[])
    assert PhaseValidator().validate(phase).is_valid


def test_single_open_door_rule_still_valid_by_hand():
    """Porta com uma só regra open_door continua válida: o OpenDoorAction
    destranca sozinho quando o agente tem a chave (como no mapa composto
    de referência). O editor gera as duas regras; a mão não é obrigada."""
    phase = _build_key_door_phase(door_properties={"rules": [{
        "condition": {"type": "has_item", "item_id": KEY_ID},
        "actions": [{"type": "open_door", "door_entity_id": "block-0002"}],
        "once": True,
    }]})
    # A geração completa a segunda regra; o documento com só uma também
    # passa — o que prova que o validador aceita o estilo de uma regra.
    door = next(item for item in phase.entities if item.entity_type == "door")
    door.properties["rules"] = door.properties["rules"][:1]
    assert door.properties["rules"][0]["actions"][0]["type"] == "open_door"
    assert PhaseValidator().validate(phase).is_valid
