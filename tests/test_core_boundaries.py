"""Testes da verificação de fronteira núcleo Python / interface Android (Fase 24)."""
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


def test_detects_interface_package_imports_and_directories(tmp_path):
    _, namespace = _checker()
    _write(tmp_path, "__init__.py", "")
    _write(tmp_path, "engine/uses_ui.py", "from neural_link_game.rendering.camera import Camera2D\n")
    _write(tmp_path, "editor/model.py", "")
    violations = namespace["check"](tmp_path)
    assert any("engine/uses_ui.py" in item for item in violations)
    assert any(item.startswith("editor/") for item in violations)
