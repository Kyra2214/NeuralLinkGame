"""Testes do inventário de bibliotecas nativas (Fase 23). Reservados à validação final."""
import json
import runpy
from pathlib import Path


def _namespaces():
    root = Path(__file__).resolve().parents[1]
    return (
        root,
        runpy.run_path(str(root / "scripts" / "inventory_native_libraries.py")),
        runpy.run_path(str(root / "scripts" / "create_sbom.py")),
    )


def test_inventory_has_versioned_schema_and_limitations(tmp_path):
    _root, inventory_ns, _sbom = _namespaces()
    output = tmp_path / "native.json"
    inventory = inventory_ns["write_inventory"](output)
    assert inventory["kind"] == "native_library_inventory"
    assert inventory["schema_version"] == 1
    assert inventory["limitations"]
    assert json.loads(output.read_text(encoding="utf-8"))["platform"]["system"]
    for library in inventory["libraries"]:
        assert library["name"]
        assert "sha256" in library or "error" in library


def test_sbom_merges_native_inventory_without_asserting_license(tmp_path):
    root, _inventory_ns, sbom_ns = _namespaces()
    inventory = {
        "kind": "native_library_inventory",
        "schema_version": 1,
        "platform": {"system": "Android", "machine": "aarch64"},
        "libraries": [
            {"name": "libsqlite3.so", "path": "/system/lib64/libsqlite3.so", "sha256": "a" * 64},
            {"name": "libsqlite3.so", "path": "/other/libsqlite3.so", "sha256": "a" * 64},
            {"name": "libz.so.1", "path": "/system/lib64/libz.so.1", "sha256": "b" * 64},
        ],
    }
    path = tmp_path / "native.json"
    path.write_text(json.dumps(inventory), encoding="utf-8")
    sbom = sbom_ns["create_sbom"](root, tmp_path / "SBOM.json", native_inventories=[path])
    native = [p for p in sbom["packages"] if p["SPDXID"].startswith("SPDXRef-NativeLibrary")]
    assert sorted(p["name"] for p in native) == ["libsqlite3.so", "libz.so.1"]
    assert all(p["licenseDeclared"] == "NOASSERTION" for p in native)
    assert all(p["checksums"][0]["algorithm"] == "SHA256" for p in native)


def test_sbom_rejects_unknown_inventory_schema(tmp_path):
    import pytest

    root, _inventory_ns, sbom_ns = _namespaces()
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"kind": "native_library_inventory", "schema_version": 99}), encoding="utf-8")
    with pytest.raises(ValueError):
        sbom_ns["create_sbom"](root, tmp_path / "SBOM.json", native_inventories=[path])
