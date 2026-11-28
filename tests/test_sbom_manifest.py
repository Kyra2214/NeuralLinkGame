import json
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


def test_sbom_can_inventory_installed_release_distributions(tmp_path):
    root = Path(__file__).resolve().parents[1]
    namespace = runpy.run_path(str(root / "scripts" / "create_sbom.py"))
    output = tmp_path / "SBOM-release.spdx.json"

    sbom = namespace["create_sbom"](root, output, include_installed=True)

    assert "release-build-environment" in sbom["name"]
    assert "ambiente Python atual" in sbom["comment"]
    assert output.is_file()
    installed = [
        package for package in sbom["packages"]
        if package["SPDXID"].startswith("SPDXRef-InstalledEnvironment")
    ]
    assert all(package.get("versionInfo") for package in installed)
    assert all(package.get("externalRefs") for package in installed)


def test_release_manifest_requires_wheel_sdist_and_sbom(tmp_path):
    repository = Path(__file__).resolve().parents[1]
    namespace = runpy.run_path(str(repository / "scripts" / "create_release_manifest.py"))
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nname = "neural-link-game"\nversion = "0.1.0"\n', encoding="utf-8")
    dist = root / "dist"
    dist.mkdir()
    (dist / "neural_link_game-0.1.0-py3-none-any.whl").write_bytes(b"wheel")
    (dist / "neural_link_game-0.1.0.tar.gz").write_bytes(b"sdist")

    import pytest
    with pytest.raises(ValueError, match="SBOM.spdx.json"):
        namespace["create_release_manifest"](root, dist)


def test_release_manifest_contains_sbom_and_both_python_artifacts(tmp_path):
    repository = Path(__file__).resolve().parents[1]
    namespace = runpy.run_path(str(repository / "scripts" / "create_release_manifest.py"))
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nname = "neural-link-game"\nversion = "0.1.0"\n', encoding="utf-8")
    dist = root / "dist"
    dist.mkdir()
    for name in (
        "neural_link_game-0.1.0-py3-none-any.whl",
        "neural_link_game-0.1.0.tar.gz",
        "SBOM.spdx.json",
    ):
        (dist / name).write_bytes(name.encode("utf-8"))
    (dist / "SBOM.spdx.json").write_text(json.dumps({
        "spdxVersion": "SPDX-2.3",
        "packages": [
            {"SPDXID": "SPDXRef-OperatingSystem"},
            {"SPDXID": "SPDXRef-InstalledEnvironment0"},
        ],
    }), encoding="utf-8")

    manifest = namespace["create_release_manifest"](root, dist)

    assert {item["file"] for item in manifest["artifacts"]} == {
        "neural_link_game-0.1.0-py3-none-any.whl",
        "neural_link_game-0.1.0.tar.gz",
        "SBOM.spdx.json",
    }
    assert (dist / "release-manifest.json").is_file()
    assert (dist / "SHA256SUMS.txt").is_file()


def test_release_manifest_rejects_declared_only_sbom(tmp_path):
    repository = Path(__file__).resolve().parents[1]
    namespace = runpy.run_path(str(repository / "scripts" / "create_release_manifest.py"))
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\\nname = "neural-link-game"\\nversion = "0.1.0"\\n', encoding="utf-8")
    dist = root / "dist"
    dist.mkdir()
    (dist / "neural_link_game-0.1.0-py3-none-any.whl").write_bytes(b"wheel")
    (dist / "neural_link_game-0.1.0.tar.gz").write_bytes(b"sdist")
    (dist / "SBOM.spdx.json").write_text(json.dumps({
        "spdxVersion": "SPDX-2.3",
        "packages": [{"SPDXID": "SPDXRef-Package"}],
    }), encoding="utf-8")

    import pytest
    with pytest.raises(ValueError, match="inventário de plataforma"):
        namespace["create_release_manifest"](root, dist)


def test_sbom_can_include_detected_platform_components(tmp_path):
    root = Path(__file__).resolve().parents[1]
    namespace = runpy.run_path(str(root / "scripts" / "create_sbom.py"))
    output = tmp_path / "SBOM-platform.spdx.json"

    sbom = namespace["create_sbom"](root, output, include_platform=True)

    packages = {item["SPDXID"]: item for item in sbom["packages"]}
    assert "SPDXRef-OperatingSystem" in packages
    assert packages["SPDXRef-Python"]["versionInfo"]
    assert packages["SPDXRef-SQLite"]["versionInfo"]
    assert "NOASSERTION" in sbom["comment"]
    assert output.is_file()
