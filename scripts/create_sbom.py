#!/usr/bin/env python3
"""Gera SPDX 2.3 para dependências declaradas e componentes opcionais do runtime.

O manifesto cobre declarações do projeto, não os pacotes transitivos do sistema
operacional ou do ambiente isolado de build. Esses ambientes devem ser inventariados
separadamente antes da publicação de cada release.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import tomllib
from uuid import NAMESPACE_URL, uuid5


def _requirement_name(requirement: str) -> str:
    name = requirement.split(";")[0].strip().split("[")[0]
    for separator in ("<", ">", "=", "!", "~", " "):
        name = name.split(separator, 1)[0]
    return name.strip()


def _package(
    spdx_id: str,
    name: str,
    version: str,
    license_id: str,
    download: str,
    comment: str,
) -> dict:
    return {
        "name": name,
        "SPDXID": spdx_id,
        "versionInfo": version,
        "downloadLocation": download,
        "filesAnalyzed": False,
        "licenseConcluded": license_id,
        "licenseDeclared": license_id,
        "copyrightText": "NOASSERTION",
        "comment": comment,
    }


def create_sbom(root: Path, output: Path) -> dict:
    root = root.expanduser().resolve()
    pyproject_path = root / "pyproject.toml"
    pyproject_bytes = pyproject_path.read_bytes()
    project = tomllib.loads(pyproject_bytes.decode("utf-8"))["project"]
    build_system = tomllib.loads(pyproject_bytes.decode("utf-8")).get("build-system", {})
    version = str(project["version"])
    project_name = str(project["name"])
    pyproject_digest = hashlib.sha256(pyproject_bytes).hexdigest()
    namespace_id = uuid5(NAMESPACE_URL, f"{project_name}:{version}:{pyproject_digest}")

    packages = [
        {
            "name": project_name,
            "SPDXID": "SPDXRef-NeuralLinkGame",
            "versionInfo": version,
            "downloadLocation": "https://github.com/Kyra2214/NeuralLinkGame",
            "filesAnalyzed": False,
            "licenseConcluded": "MIT",
            "licenseDeclared": "MIT",
            "copyrightText": "Copyright (c) 2026 NeuralLinkGame contributors",
            "primaryPackagePurpose": "APPLICATION",
        },
        _package(
            "SPDXRef-Python", "Python", ">=3.11", "PSF-2.0",
            "https://www.python.org/downloads/",
            "Runtime externo fornecido pelo ambiente do usuário.",
        ),
        _package(
            "SPDXRef-TclTk", "Tcl/Tk", "system-provided", "TCL",
            "https://www.tcl.tk/",
            "Componente opcional exigido pelas interfaces Tkinter; versão depende do sistema.",
        ),
        _package(
            "SPDXRef-SQLite", "SQLite", "stdlib/system-provided", "blessing",
            "https://www.sqlite.org/",
            "Biblioteca SQLite utilizada pela persistência local.",
        ),
    ]

    relationships = [
        {
            "spdxElementId": "SPDXRef-DOCUMENT",
            "relationshipType": "DESCRIBES",
            "relatedSpdxElement": "SPDXRef-NeuralLinkGame",
        },
        {
            "spdxElementId": "SPDXRef-NeuralLinkGame",
            "relationshipType": "DEPENDS_ON",
            "relatedSpdxElement": "SPDXRef-Python",
        },
        {
            "spdxElementId": "SPDXRef-NeuralLinkGame",
            "relationshipType": "DEPENDS_ON",
            "relatedSpdxElement": "SPDXRef-SQLite",
        },
        {
            "spdxElementId": "SPDXRef-TclTk",
            "relationshipType": "OPTIONAL_COMPONENT_OF",
            "relatedSpdxElement": "SPDXRef-NeuralLinkGame",
        },
    ]

    for index, requirement in enumerate(project.get("dependencies", [])):
        name = _requirement_name(requirement)
        if not name:
            continue
        spdx_id = f"SPDXRef-RuntimeDependency{index}"
        packages.append(_package(
            spdx_id, name, requirement, "NOASSERTION",
            f"https://pypi.org/project/{name}/",
            "Dependência runtime declarada; licença deve ser confirmada no release.",
        ))
        relationships.append({
            "spdxElementId": "SPDXRef-NeuralLinkGame",
            "relationshipType": "DEPENDS_ON",
            "relatedSpdxElement": spdx_id,
        })

    for index, requirement in enumerate(build_system.get("requires", [])):
        name = re.split(r"[\\s<>=!~;\\[]", requirement, maxsplit=1)[0].strip()
        if not name:
            continue
        spdx_id = f"SPDXRef-BuildDependency{index}"
        license_id = "MIT" if name.lower() == "setuptools" else "NOASSERTION"
        packages.append(_package(
            spdx_id, name, requirement, license_id,
            f"https://pypi.org/project/{name}/",
            "Dependência de build declarada; licenças transitivas do ambiente são inventariadas separadamente.",
        ))
        relationships.append({
            "spdxElementId": spdx_id,
            "relationshipType": "BUILD_TOOL_OF",
            "relatedSpdxElement": "SPDXRef-NeuralLinkGame",
        })

    sbom = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"{project_name}-{version}-declared-dependencies",
        "documentNamespace": f"https://spdx.org/spdxdocs/{project_name}-{version}-{namespace_id}",
        "creationInfo": {
            "creators": ["Tool: neural-link-game-sbom-generator"],
            "created": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        },
        "packages": packages,
        "relationships": relationships,
        "comment": (
            "Inventário de dependências declaradas e componentes opcionais conhecidos. "
            "Não inclui dependências transitivas do sistema operacional nem o ambiente "
            "isolado efetivamente usado para construir um artefato."
        ),
    }

    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "wb", dir=output.parent, prefix=f".{output.name}.", suffix=".tmp", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write((json.dumps(sbom, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, output)
    except Exception:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise
    return sbom


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("dist/SBOM.spdx.json"))
    args = parser.parse_args(argv)
    root = args.root.expanduser().resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    sbom = create_sbom(root, output)
    print(f"SBOM SPDX 2.3 criado com {len(sbom['packages'])} componentes declarados: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
