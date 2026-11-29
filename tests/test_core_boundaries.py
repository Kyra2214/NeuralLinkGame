"""Testes da verificação de fronteira núcleo/interface (Fase 24). Reservados à validação final."""
import runpy
import textwrap
from pathlib import Path


def _checker():
    root = Path(__file__).resolve().parents[1]
    return root, runpy.run_path(str(root / "scripts" / "check_core_boundaries.py"))


def _write(base: Path, relative: str, content: str) -> None:
    path = base / "neural_link_game" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content), encoding="utf-8")


def test_repository_respects_core_ui_boundary():
    root, namespace = _checker()
    assert namespace["check"](root / "src") == []


def test_detects_tkinter_in_core_and_top_level_in_ui(tmp_path):
    _, namespace = _checker()
    _write(tmp_path, "__init__.py", "")
    _write(tmp_path, "domain/bad.py", "import tkinter\n")
    _write(tmp_path, "rendering/eager.py", "import tkinter\n")
    _write(tmp_path, "rendering/lazy.py", "def open_window():\n    import tkinter\n    return tkinter\n")
    violations = namespace["check"](tmp_path)
    assert any("domain/bad.py" in item and "núcleo importa" in item for item in violations)
    assert any("rendering/eager.py" in item and "topo" in item for item in violations)
    assert not any("rendering/lazy.py" in item for item in violations)


def test_detects_core_importing_ui_package(tmp_path):
    _, namespace = _checker()
    _write(tmp_path, "__init__.py", "")
    _write(tmp_path, "engine/uses_ui.py", "from neural_link_game.rendering.camera import Camera2D\n")
    _write(tmp_path, "persistence/uses_editor.py", "def f():\n    from neural_link_game.editor.model import X\n")
    violations = namespace["check"](tmp_path)
    assert any("engine/uses_ui.py" in item for item in violations)
    assert any("persistence/uses_editor.py" in item for item in violations)


def test_phase_codec_keeps_editor_compatibility_reexport():
    from neural_link_game.editor import phase_codec as legacy
    from neural_link_game.persistence import phase_codec as current

    assert legacy.decode_phase is current.decode_phase
    assert legacy.encode_phase is current.encode_phase
    assert legacy.phase_payload is current.phase_payload


def test_no_core_to_ui_exceptions_remain():
    _, namespace = _checker()
    assert namespace["ALLOWED_CORE_TO_UI"] == set()


def test_world_application_lives_in_rendering():
    root = Path(__file__).resolve().parents[1] / "src" / "neural_link_game"
    assert (root / "rendering" / "application.py").is_file()
    assert not (root / "engine" / "application.py").exists()
