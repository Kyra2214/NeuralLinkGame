"""Contrato entre a fachada de serviço e o parser Kotlin da interface (``Models.kt``).

Confere que as respostas trazem exatamente as chaves que a interface Android lê.
"""
import json

from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.persistence.phase_codec import encode_phase
from neural_link_game.service.core_service import CoreService


def _service(tmp_path):
    service = CoreService(tmp_path / "project")
    document = encode_phase(create_single_goal_400_phase())
    assert service.handle("phases.save", {"document": document})["ok"]
    return service


def test_gallery_entries_have_the_keys_read_by_the_ui(tmp_path):
    result = _service(tmp_path).handle("phases.gallery", {"include_invalid": True})["result"]
    entry = result["entries"][0]
    for key in ("phase_id", "name", "revision", "entity_count", "objective_count", "valid", "error"):
        assert key in entry


def test_phase_document_has_the_envelope_and_fields_used_by_the_preview(tmp_path):
    service = _service(tmp_path)
    phase_id = create_single_goal_400_phase().phase_id
    result = service.handle("phases.get", {"phase_id": phase_id})["result"]
    assert isinstance(result["document"], str)
    payload = json.loads(result["document"])["payload"]
    for key in ("width_cells", "height_cells", "cell_width", "cell_height"):
        assert key in payload["size"]
    entity = payload["entities"][0]
    assert {"entity_id", "entity_type", "properties"} <= set(entity)
    assert {"x", "y"} <= set(entity["transform"]["position"])


def test_validate_and_experiment_list_shapes(tmp_path):
    service = _service(tmp_path)
    phase_id = create_single_goal_400_phase().phase_id
    validation = service.handle("phases.validate", {"phase_id": phase_id})["result"]
    assert validation["valid"] is True and validation["issues"] == []
    assert service.handle("experiments.list")["result"] == {"experiments": []}


def test_errors_are_structured_for_the_ui_snackbar(tmp_path):
    response = _service(tmp_path).handle("experiments.status", {"experiment_id": "inexistente"})
    assert response["ok"] is False
    assert {"type", "message"} <= set(response["error"])


# --- Recursos e identidade visual da interface (CP-034) ---

import re
from pathlib import Path

_ANDROID_MAIN = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main"


def test_manifest_theme_exists_for_light_and_night():
    manifest = (_ANDROID_MAIN / "AndroidManifest.xml").read_text(encoding="utf-8")
    match = re.search(r'android:theme="@style/([\w.]+)"', manifest)
    assert match, "o manifesto deve usar um tema próprio (fundo da janela segue a marca)"
    for folder in ("values", "values-night"):
        themes = (_ANDROID_MAIN / "res" / folder / "themes.xml").read_text(encoding="utf-8")
        assert f'name="{match.group(1)}"' in themes


def test_compose_theme_uses_the_documented_brand_palette():
    docs = (Path(__file__).resolve().parents[1] / "docs" / "BRAND_IDENTITY.md").read_text(encoding="utf-8")
    theme = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "NlgTheme.kt").read_text(encoding="utf-8")
    for hex_value in ("101820", "F1F5F9", "46C2A5", "4D9DE0", "E3A64B", "D96C6C"):
        assert hex_value in docs, hex_value
        assert f"0xFF{hex_value}" in theme, hex_value


def test_ui_sources_follow_the_project_language_rule():
    ui = _ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui"
    # Textos visíveis em português: nenhum rótulo comum em inglês nas telas.
    forbidden = ('Text("Refresh"', 'Text("Cancel"', 'Text("Back"', 'Text("Loading')
    for source in ui.glob("*.kt"):
        text = source.read_text(encoding="utf-8")
        for marker in forbidden:
            assert marker not in text, f"{source.name}: {marker}"


def test_experiment_screen_exposes_population_and_explicit_start_action():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "ExperimentsScreen.kt").read_text(encoding="utf-8")
    assert 'else "Iniciar"' in screen
    assert 'label = { Text("Quantidade de indivíduos") }' in screen
    assert 'onCreate: (id: String, phaseId: String, name: String, size: Int' in screen


# --- Editor de grade (CP-035) ---

def test_grid_save_response_has_the_keys_read_by_the_ui(tmp_path):
    result = CoreService(tmp_path / "project").handle("phases.create_from_grid", {
        "name": "Contrato", "cols": 10, "rows": 10,
        "start": {"col": 0, "row": 0}, "goal": {"col": 9, "row": 9}, "blocks": [],
    })["result"]
    assert {"phase_id", "reachable"} <= set(result)


def test_kotlin_block_types_match_the_core():
    from neural_link_game.service.grid_phase import BLOCK_TYPES

    source = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    wires = set(re.findall(r'\w+\("(\w+)", "[^"]+", (?:true|false)(?:, (?:true|false))?\)', source))
    assert wires == set(BLOCK_TYPES)
    blocks_path = dict(re.findall(r'\("(\w+)", "[^"]+", (true|false)(?:, (?:true|false))?\)', source))
    for wire, (_, blocks) in BLOCK_TYPES.items():
        assert blocks_path[wire] == ("true" if blocks else "false")


def test_kotlin_draft_limits_match_the_core():
    from neural_link_game.service import grid_phase

    source = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    assert f"MAX_SIDE = {grid_phase.MAX_GRID_SIDE}" in source
    assert f"MAX_BLOCKS = {grid_phase.MAX_BLOCKS}" in source


# --- Visão ao vivo (CP-036): chaves lidas por `parseLiveFrame` em Models.kt ---

def test_live_frame_has_the_keys_read_by_the_ui(tmp_path):
    service = CoreService(tmp_path / "project")
    phase = create_single_goal_400_phase()
    assert service.handle("phases.save", {"document": encode_phase(phase)})["ok"]
    assert service.handle("experiments.create", {
        "experiment_id": "contrato", "phase_id": phase.phase_id,
        "population_size": 2, "seed": 1, "max_steps_per_episode": 20,
    })["ok"]
    frame = service.handle("experiments.live_step", {"experiment_id": "contrato", "steps": 2})["result"]
    for key in (
        "generation", "tick", "advanced", "full", "started", "generation_finished",
        "members", "trails", "chat", "totals", "status",
    ):
        assert key in frame
    for key in ("id", "label", "x", "y", "status", "score", "known_cells", "steps"):
        assert key in frame["members"][0]
    assert {"new_cells", "interactions", "active"} <= set(frame["totals"])
    assert {"seq", "tick", "who", "member_id", "kind", "text"} <= set(frame["chat"][0])
    assert frame["status"]["live"] is True and {"experiment_id", "phase_id", "active", "population"} <= set(frame["status"])
    point = next(iter(frame["trails"].values()))[0]
    assert len(point) == 2
    # sem geração em andamento, `live_frame` responde `live = false` e o status
    finished = service.handle("experiments.live_step", {"experiment_id": "contrato", "steps": 500})["result"]
    assert finished["generation_finished"] is True and "cycle" in finished
    idle = service.handle("experiments.live_frame", {"experiment_id": "contrato"})["result"]
    assert idle["live"] is False and "status" in idle


def test_kotlin_models_and_screens_for_the_live_view_exist():
    models = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "Models.kt").read_text(encoding="utf-8")
    for name in ("class LiveFrame", "fun parseLiveFrame", "class ChatLine", "class LiveMember"):
        assert name in models
    repository = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "NlgRepository.kt").read_text(encoding="utf-8")
    for method in ("experiments.live_step", "experiments.live_frame", "experiments.live_abort"):
        assert method in repository
    assert (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "LiveScreen.kt").is_file()


# --- Tela de configuração e indicadores de aprendizado (CP-042) ---

_KOTLIN = _ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app"


def _experiment(tmp_path, **extra):
    service = CoreService(tmp_path / "project")
    phase = create_single_goal_400_phase()
    assert service.handle("phases.save", {"document": encode_phase(phase)})["ok"]
    params = {
        "experiment_id": "contrato", "phase_id": phase.phase_id,
        "population_size": 3, "seed": 1, "max_steps_per_episode": 20, **extra,
    }
    created = service.handle("experiments.create", params)
    assert created["ok"], created
    return service, created["result"]


def test_status_reports_chat_decision_for_active_and_finished_experiments(tmp_path):
    service, created = _experiment(tmp_path, chat_decision=True)
    assert created["chat_decision"] is True
    assert service.handle("experiments.status", {"experiment_id": "contrato"})["result"]["chat_decision"] is True
    assert service.handle("experiments.finish", {"experiment_id": "contrato"})["ok"]
    stopped = service.handle("experiments.status", {"experiment_id": "contrato"})["result"]
    assert stopped["active"] is False and stopped["chat_decision"] is True


def test_chat_decision_defaults_to_off_when_the_ui_does_not_send_it(tmp_path):
    _, created = _experiment(tmp_path)
    assert created["chat_decision"] is False


def test_learning_response_has_the_keys_read_by_parse_learning(tmp_path):
    service, _ = _experiment(tmp_path)
    # Sem gerações: o veredito é `insufficient_data` e o app precisa conseguir ler a resposta.
    empty = service.handle("experiments.learning", {"experiment_id": "contrato"})["result"]
    assert {"experiment_id", "goal_known", "generations", "offspring_vs_parents", "knowledge_channels", "trend"} <= set(empty)
    assert {"verdict", "generations_analyzed", "minimum_generations", "caveat"} <= set(empty["trend"])
    for _ in range(3):
        assert service.handle("experiments.run_generation", {"experiment_id": "contrato"})["ok"]
    report = service.handle("experiments.learning", {"experiment_id": "contrato"})["result"]
    assert len(report["generations"]) == 3
    for key in (
        "generation", "population_size", "mean_score", "mean_progress", "best_progress", "mean_distinct_cells",
        "mean_exploration_efficiency", "mean_repeat_rate", "success_rate", "floor_rate", "step_limit_rate",
    ):
        assert key in report["generations"][0], key
    assert {"inherited_cells", "chat_cells", "messages_received", "actions_reused", "active"} <= set(report["knowledge_channels"])
    trend = report["trend"]
    assert {"verdict", "generations_analyzed", "improved_metrics", "worsened_metrics", "metrics", "caveat"} <= set(trend)
    for metric in trend["metrics"].values():
        assert {"early", "late", "delta", "relative", "direction"} <= set(metric)
    for comparison in report["offspring_vs_parents"]:
        assert {
            "generation", "children_compared", "mean_score_delta", "mean_distinct_cells_delta",
            "mean_progress_delta", "share_scoring_above_parents",
        } <= set(comparison)


def test_kotlin_trend_labels_match_the_core_metrics():
    from neural_link_game.lab.learning_analysis import HIGHER_IS_BETTER

    source = (_KOTLIN / "ui" / "LearningSection.kt").read_text(encoding="utf-8")
    labelled = set(re.findall(r'MetricLabel\("(\w+)"', source))
    assert labelled == set(HIGHER_IS_BETTER)


def test_kotlin_configuration_screen_exposes_chat_decision_and_learning():
    repository = (_KOTLIN / "NlgRepository.kt").read_text(encoding="utf-8")
    assert '"experiments.learning"' in repository and '"chat_decision"' in repository
    experiments = (_KOTLIN / "ui" / "ExperimentsScreen.kt").read_text(encoding="utf-8")
    assert 'Text("Decisão por chat"' in experiments
    assert "chatDecision: Boolean" in experiments
    models = (_KOTLIN / "Models.kt").read_text(encoding="utf-8")
    for name in ("class LearningReport", "fun parseLearning", "chat_decision"):
        assert name in models
    lab = (_KOTLIN / "ui" / "LabScreen.kt").read_text(encoding="utf-8")
    assert "LearningSection(" in lab


# --- Política de vida na tela de criação (CP-043) ---

def test_status_reports_the_life_policy_for_active_and_finished_experiments(tmp_path):
    service, created = _experiment(tmp_path, life_policy={"max_steps": 77, "minimum_score": -5})
    assert created["life_policy"] == {"max_steps": 77, "minimum_score": -5}
    assert service.handle("experiments.finish", {"experiment_id": "contrato"})["ok"]
    stopped = service.handle("experiments.status", {"experiment_id": "contrato"})["result"]
    assert stopped["life_policy"] == {"max_steps": 77, "minimum_score": -5}


def test_status_life_policy_is_the_core_default_when_the_ui_sends_none(tmp_path):
    from neural_link_game.evolution.lifecycle import IndividualLifePolicy

    _, created = _experiment(tmp_path)
    default = IndividualLifePolicy()
    assert created["life_policy"] == {"max_steps": default.max_steps, "minimum_score": default.minimum_score}


def test_kotlin_life_policy_defaults_match_the_core():
    from neural_link_game.evolution.lifecycle import IndividualLifePolicy

    source = (_KOTLIN / "ui" / "ExperimentsScreen.kt").read_text(encoding="utf-8")
    default = IndividualLifePolicy()
    assert f"DEFAULT_LIFE_MAX_STEPS = {default.max_steps}" in source
    assert f"DEFAULT_LIFE_MINIMUM_SCORE = {default.minimum_score}" in source
    assert 'label = { Text("Passos por vida") }' in source and 'label = { Text("Piso de pontuação") }' in source
    repository = (_KOTLIN / "NlgRepository.kt").read_text(encoding="utf-8")
    assert '"life_policy"' in repository and '"max_steps"' in repository and '"minimum_score"' in repository
    assert "class LifePolicyInfo" in (_KOTLIN / "Models.kt").read_text(encoding="utf-8")


# --- Paleta do editor sem sobreposição e com navegação horizontal (CP-089) ---

def test_editor_palette_does_not_cover_canvas_and_uses_catalog_previews():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    assert "CanvasToolPalette(" in screen
    assert ".verticalScroll(rememberScrollState())" in screen
    assert "val gridHeight = (LocalConfiguration.current.screenHeightDp * 0.34f).coerceIn(200f, 380f).dp" in screen
    assert "Box(Modifier.fillMaxWidth().height(gridHeight))" in screen
    assert "Modifier.align(Alignment.BottomCenter)" not in screen
    assert "item.previewGlyph(catalog)" in screen
    assert "item.previewColor(catalog)" in screen
    assert "onClick = { onSelect(item) }" in screen
    assert "toolForCatalogElement(element.entityType)" in screen


# --- Hierarquia de entidades no editor (CP-106) ---

def test_editor_entity_hierarchy_lists_blocks_and_selects_the_inspector_target():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    assert 'Text("Hierarquia de entidades · ${draft.blocks.size}"' in screen
    assert "gridItems(" in screen
    assert "val index = row.blockIndex ?: return@gridItems" in screen
    assert "} ?: listOf(index)" in screen
    assert "selectedBlockIndices = block.groupId?.let { groupId ->" in screen
    assert "selectedBlockIndices = row.members.filter" in screen
    assert "selectedBlockType = block.type" in screen
    assert "draft.isVisible(block) && !draft.isLocked(block)" in screen


# --- Alinhamento e distribuição de blocos (CP-107) ---

def test_editor_exposes_alignment_and_distribution_for_multi_selection():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    draft = (_KOTLIN / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    assert 'Text("Alinhamento"' in screen
    assert 'it.alignBlocks(selectedIndices.toSet(), alignment)' in screen
    assert 'it.distributeBlocks(selectedIndices.toSet(), "horizontal")' in screen
    assert 'it.distributeBlocks(selectedIndices.toSet(), "vertical")' in screen
    assert "fun alignBlocks(" in draft and "fun distributeBlocks(" in draft


# --- Grupos persistentes no editor (CP-108) ---

def test_editor_groups_are_persisted_and_selected_as_a_unit():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    draft = (_KOTLIN / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    assert "fun groupBlocks(" in draft and "fun ungroupBlocks(" in draft
    assert 'blockJson.put("group_id", it.groupId)' in draft
    assert "Selecionar grupo" in screen and "Agrupar" in screen and "Desagrupar" in screen
    assert "draft.blocks[index].groupId == groupId" in screen

    assert "rotateBlocks(selectedIndices.toSet())" in screen
    assert "fun rotateBlocks(" in draft

# --- Biblioteca de prefabs reutilizáveis (CP-110) ---

def test_editor_exposes_prefab_save_library_and_click_to_place():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    repository = (_KOTLIN / "NlgRepository.kt").read_text(encoding="utf-8")
    view_model = (_KOTLIN / "NlgViewModel.kt").read_text(encoding="utf-8")
    assert "Salvar como modelo" in screen and "Modelos (" in screen
    assert "Modelos reutilizáveis" in screen
    assert "pendingPrefabBlocks != null" in screen
    assert "it.insertPrefab(pendingPrefabBlocks, cell)" in screen
    assert "onPrefabPlaced()" in screen
    assert '"prefabs.save"' in repository and '"prefabs.get"' in repository
    assert "preparePrefabInsert" in view_model and "insertPrefab(pendingPrefabBlocks, cell)" in screen

# --- Desenho contínuo de caminhos (CP-111) ---

def test_path_tool_draws_a_continuous_segment_from_dragged_cells():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    draft = (_KOTLIN / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    assert "it.addPathSegment(from, to, thickness)" in screen
    assert "it.addPathSegment(cell, cell, thickness)" in screen
    assert 'Text("Espessura do caminho")' in screen
    assert "fun addPathSegment(" in draft

# --- Edição visual de rotas (CP-112) ---

def test_editor_has_visual_route_mode_and_canvas_preview():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    assert "Editar rota visualmente" in screen
    assert "routeEditPoints = routeEditPoints + cell" in screen
    assert "routePreviewIndex = routeEditIndex" in screen
    assert "Text(\"Aplicar rota\")" in screen
    assert "Tool.Route" in screen

# --- Edição visual de sensores (CP-113) ---

def test_enemy_sensor_editor_exposes_range_fov_and_canvas_visualization():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    assert "Editar sensor visualmente" in screen
    assert "SensorEditMode.Range" in screen and "SensorEditMode.FieldOfView" in screen
    assert "sensorPreviewRange" in screen and "sensorPreviewFov" in screen
    assert "drawArc(" in screen and "Aplicar sensor" in screen
    assert "detectionRange = range, fovDegrees = fov" in screen

# --- Editor visual de gatilhos e conexões de eventos (CP-114) ---

def test_editor_exposes_visual_rule_conditions_and_actions():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    draft = (_KOTLIN / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    assert "Gatilhos e conexões" in screen
    assert "Proximidade" in screen and "Possui item" in screen and "Evento recebido" in screen
    assert '"emit_event" to "Emitir evento"' in screen and '"open_door" to "Porta"' in screen
    assert "Emitir evento" in screen and '"open_door"' in screen
    assert 'Text("Abrir")' in screen and 'Text("Fechar")' in screen
    assert "fun parseEditorRules(" in draft or "private fun parseEditorRules(" in draft
    assert 'properties.put("rules"' in draft

def test_editor_draws_connections_between_matching_emitted_and_received_events():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    assert 'it.type == "emit_event"' in screen
    assert 'rule.condition.type == "event"' in screen
    assert "PathEffect.dashPathEffect" in screen
    assert "Gatilhos e conexões" in screen

# --- Playtest manual dentro do editor (CP-115) ---

def test_editor_can_launch_pause_restart_and_inspect_manual_phase_test():
    editor = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    playtest = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseTestScreen.kt").read_text(encoding="utf-8")
    repository = (_KOTLIN / "NlgRepository.kt").read_text(encoding="utf-8")
    view_model = (_KOTLIN / "NlgViewModel.kt").read_text(encoding="utf-8")
    assert "Testar fase" in editor
    assert "Pausar" in playtest and "Reiniciar" in playtest
    assert "Inspecionar entidades" in playtest and "Controle manual" in playtest
    assert '"phases.test.start"' in repository and '"phases.test.restart"' in repository
    assert "togglePhaseTestPlay" in view_model and "inspectPhaseTest" in view_model

# --- Hierarquia de entidades e organização de camadas (CP-116) ---

def test_editor_exposes_expandable_group_tree_layer_order_and_broken_reference_warnings():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    draft = (_KOTLIN / "editor" / "EditorDraft.kt").read_text(encoding="utf-8")
    assert "hierarchyRows" in screen and "expandedGroupIds" in screen
    assert "Selecionar" in screen and "Excluir camada" in screen
    assert "it.moveLayer(layer.id" in screen
    assert "brokenReferenceCount(index)" in screen
    assert "fun moveLayer(" in draft and "fun deleteLayer(" in draft
    assert "fun brokenReferenceCount(" in draft and "__missing__:" in draft


# --- Ajuda contextual por ferramenta (CP-117) ---

def test_editor_contextual_help_covers_every_tool_with_specific_guidance():
    screen = (_ANDROID_MAIN / "kotlin" / "com" / "neurallinkgame" / "app" / "ui" / "PhaseEditorScreen.kt").read_text(encoding="utf-8")
    help_body = screen.split("private fun editorToolHelp(tool: Tool): String = when (tool)", 1)[1].split("\n}\n", 1)[0]
    for tool in (
        "Move", "Select", "SelectCells", "Sensor", "Start", "Goal", "Floor", "Path",
        "Route", "Wall", "Obstacle", "Platform", "Trap", "Hazard", "SafeZone",
        "Key", "Door", "Teleporter", "Crate", "MovingObstacle", "Enemy", "Erase",
    ):
        assert f"Tool.{tool} ->" in help_body, tool
    assert "Tool.Enemy ->" in help_body and "patrulha, perseguição ou guarda" in help_body
    assert "Tool.Teleporter ->" in help_body and "recíproco" in help_body
    assert "Tool.SelectCells ->" in help_body and "temporária" in help_body
    assert "Tool.Path ->" in help_body and "overlay não bloqueante" in help_body
