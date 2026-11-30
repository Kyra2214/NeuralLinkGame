import runpy
from pathlib import Path


def test_code_has_no_experiment_references():
    root = Path(__file__).resolve().parents[1]
    module = runpy.run_path(str(root / "scripts" / "check_code_docs_separation.py"))
    assert module["scan"](root) == []
