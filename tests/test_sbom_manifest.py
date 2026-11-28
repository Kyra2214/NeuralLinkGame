from pathlib import Path
import runpy


def test_declared_dependency_sbom_is_spdx_23(tmp_path):
    root = Path(__file__).resolve().parents[1]
    namespace = runpy.run_path(str(root / "scripts" / "create_sbom.py"))
    output = tmp_path / "SBOM.spdx.json"

    sbom = namespace["create_sbom"](root, output)

    assert sbom["spdxVersion"] == "SPDX-2.3"
    assert output.is_file()
    packages = {item["name"]: item for item in sbom["packages"]}
    assert packages["neural-link-game"]["licenseDeclared"] == "MIT"
    assert packages["setuptools"]["licenseDeclared"] == "MIT"
    assert packages["Python"]["licenseDeclared"] == "PSF-2.0"
