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
    wires = set(re.findall(r'\w+\("(\w+)", "[^"]+", (?:true|false)\)', source))
    assert wires == set(BLOCK_TYPES)
    blocks_path = dict(re.findall(r'\("(\w+)", "[^"]+", (true|false)\)', source))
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
