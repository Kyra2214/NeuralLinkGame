#!/usr/bin/env python3
"""Gera manifesto e checksums para artefatos de release já construídos.

Este script não compila o projeto. Ele deve ser executado somente depois da
validação final e da geração de wheel/sdist.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit(root: Path) -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    value = result.stdout.strip()
    return value if result.returncode == 0 and value else None


def _atomic_write(path: Path, data: bytes) -> None:
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "wb", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise


def create_release_manifest(root: Path, dist_dir: Path) -> dict:
    root = root.expanduser().resolve()
    raw_dist = dist_dir.expanduser()
    if not raw_dist.is_absolute():
        raw_dist = root / raw_dist
    if raw_dist.is_symlink() or any(parent.is_symlink() for parent in raw_dist.parents):
        raise ValueError("dist_dir não pode conter links simbólicos.")
    dist = raw_dist.resolve()
    try:
        dist.relative_to(root)
    except ValueError as exc:
        raise ValueError("dist_dir precisa ficar dentro do repositório.") from exc
    if not dist.is_dir():
        raise FileNotFoundError(f"Pasta de distribuição inválida: {dist}")

    with (root / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)["project"]
    artifacts = []
    for path in sorted(dist.iterdir()):
        if path.name in {"release-manifest.json", "SHA256SUMS.txt"}:
            continue
        if path.is_symlink():
            raise ValueError(f"Artefato não pode ser link simbólico: {path}")
        if not path.is_file():
            continue
        if not (path.name.endswith(".whl") or path.name.endswith(".tar.gz") or path.name == "SBOM.spdx.json"):
            continue
        artifacts.append({
            "file": path.name,
            "size": path.stat().st_size,
            "sha256": _sha256(path),
        })
    artifact_names = {item["file"] for item in artifacts}
    missing = []
    if not any(name.endswith(".whl") for name in artifact_names):
        missing.append("wheel (.whl)")
    if not any(name.endswith(".tar.gz") for name in artifact_names):
        missing.append("source distribution (.tar.gz)")
    if "SBOM.spdx.json" not in artifact_names:
        missing.append("SBOM.spdx.json")
    if missing:
        raise ValueError(
            "Release incompleta; faltam " + ", ".join(missing) + ". Nenhum manifesto foi criado."
        )

    try:
        sbom = json.loads((dist / "SBOM.spdx.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("SBOM.spdx.json inválido ou ilegível.") from exc
    if not isinstance(sbom, dict) or sbom.get("spdxVersion") != "SPDX-2.3":
        raise ValueError("O SBOM de release deve usar SPDX-2.3.")
    sbom_packages = sbom.get("packages")
    if not isinstance(sbom_packages, list):
        raise ValueError("O SBOM não contém uma lista de pacotes válida.")
    sbom_ids = {
        item.get("SPDXID") for item in sbom_packages if isinstance(item, dict)
    }
    if "SPDXRef-OperatingSystem" not in sbom_ids:
        raise ValueError("O SBOM de release precisa incluir o inventário de plataforma.")
    if not any(
        isinstance(identifier, str) and identifier.startswith("SPDXRef-InstalledEnvironment")
        for identifier in sbom_ids
    ):
        raise ValueError("O SBOM de release precisa incluir o ambiente Python instalado.")

    manifest = {
        "kind": "neural-link-game-release",
        "schema_version": 1,
        "application": project["name"],
        "version": project["version"],
        "commit": _git_commit(root),
        "artifacts": artifacts,
    }
    manifest_bytes = (
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")
    sums = "".join(f"{item['sha256']}  {item['file']}\n" for item in artifacts).encode("utf-8")
    _atomic_write(dist / "release-manifest.json", manifest_bytes)
    _atomic_write(dist / "SHA256SUMS.txt", sums)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    args = parser.parse_args(argv)
    root = args.root.expanduser().resolve()
    dist = args.dist_dir if args.dist_dir.is_absolute() else root / args.dist_dir
    manifest = create_release_manifest(root, dist)
    print(f"Manifesto criado para {len(manifest['artifacts'])} artefato(s).")
    for artifact in manifest["artifacts"]:
        print(f"{artifact['sha256']}  {artifact['file']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
