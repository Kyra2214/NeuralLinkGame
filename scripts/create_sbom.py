#!/usr/bin/env python3
"""Gera SPDX 2.3 para dependências declaradas e componentes opcionais do runtime.

O manifesto cobre declarações do projeto, não os pacotes transitivos do sistema
operacional ou do ambiente isolado de build. Esses ambientes devem ser inventariados
separadamente antes da publicação de cada release.
"""
from __future__ import annotations

import argparse
import ctypes.util
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import re
import os
import platform
from pathlib import Path
import sqlite3
import sys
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


def _installed_distribution_packages() -> tuple[list[dict], list[dict]]:
    """Inventaria distribuições presentes no ambiente isolado de release."""
    distributions = []
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata.get("Name")
        version = distribution.version
        if not name or not version:
            continue
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        distributions.append((normalized, name, version, distribution))

    packages: list[dict] = []
    relationships: list[dict] = []
    for index, (normalized, name, version, distribution) in enumerate(
        sorted(distributions, key=lambda item: (item[0], item[2]))
    ):
        spdx_id = f"SPDXRef-InstalledEnvironment{index}"
        license_expression = distribution.metadata.get("License-Expression")
        raw_license = distribution.metadata.get("License")
        declared = license_expression.strip() if license_expression else "NOASSERTION"
        package = _package(
            spdx_id,
            name,
            version,
            declared,
            f"https://pypi.org/project/{name}/",
            "Distribuição instalada no ambiente isolado de release; presença não implica dependência direta do aplicativo.",
        )
        if raw_license:
            package["licenseComments"] = raw_license[:4000]
        package["externalRefs"] = [{
            "referenceCategory": "PACKAGE-MANAGER",
            "referenceType": "purl",
            "referenceLocator": f"pkg:pypi/{normalized}@{version}",
        }]
        packages.append(package)
        relationships.append({
            "spdxElementId": "SPDXRef-DOCUMENT",
            "relationshipType": "DESCRIBES",
            "relatedSpdxElement": spdx_id,
        })
    return packages, relationships


def _platform_inventory_packages() -> tuple[list[dict], list[dict], dict]:
    """Registra o runtime nativo detectável sem inferir licenças desconhecidas."""
    try:
        import tkinter
        tcl_version = str(tkinter.Tcl().eval("info patchlevel"))
        tk_version = str(getattr(tkinter, "TkVersion", "unknown"))
    except Exception:
        tcl_version = None
        tk_version = None

    library_names = (
        "tcl8.7", "tcl8.6", "tk8.7", "tk8.6", "sqlite3",
        "z", "bz2", "ssl", "crypto", "ffi", "readline", "ncursesw", "expat",
    )
    native_libraries = {}
    for name in library_names:
        try:
            located = ctypes.util.find_library(name)
        except (OSError, RuntimeError):
            located = None
        if located:
            native_libraries[name] = located

    inventory = {
        "operating_system": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "python_executable": Path(sys.executable).name,
        "sqlite_version": sqlite3.sqlite_version,
        "tcl_version": tcl_version,
        "tk_version": tk_version,
        "native_libraries": dict(sorted(native_libraries.items())),
    }

    packages: list[dict] = [
        _package(
            "SPDXRef-OperatingSystem",
            platform.system() or "Unknown operating system",
            platform.release() or "unknown",
            "NOASSERTION",
            "NOASSERTION",
            "Sistema operacional detectado no ambiente de release; licença e pacotes nativos devem ser verificados na distribuição específica.",
        )
    ]
    relationships = [{
        "spdxElementId": "SPDXRef-DOCUMENT",
        "relationshipType": "DESCRIBES",
        "relatedSpdxElement": "SPDXRef-OperatingSystem",
    }]

    known = {"tcl8.7", "tcl8.6", "tk8.7", "tk8.6", "sqlite3"}
    for index, (name, located) in enumerate(sorted(native_libraries.items())):
        if name in known:
            continue
        package = _package(
            f"SPDXRef-NativeRuntime{index}",
            f"Native runtime library ({name})",
            "version-not-reported",
            "NOASSERTION",
            "NOASSERTION",
            f"ctypes.util.find_library detectou {located!r}; pode ser dependência transitiva do runtime Python. Identidade exata e licença precisam ser confirmadas no sistema de release.",
        )
        packages.append(package)
        relationships.append({
            "spdxElementId": "SPDXRef-DOCUMENT",
            "relationshipType": "DESCRIBES",
            "relatedSpdxElement": package["SPDXID"],
        })
    return packages, relationships, inventory

\ndef create_sbom(root: Path, output: Path, *, include_installed: bool = False, include_platform: bool = False) -> dict:
    root = root.expanduser().resolve()
    pyproject_path = root / "pyproject.toml"
    pyproject_bytes = pyproject_path.read_bytes()
    project = tomllib.loads(pyproject_bytes.decode("utf-8"))["project"]
    build_system = tomllib.loads(pyproject_bytes.decode("utf-8")).get("build-system", {})
    version = str(project["version"])
    project_name = str(project["name"])
    pyproject_digest = hashlib.sha256(pyproject_bytes).hexdigest()
    namespace_seed = f"{project_name}:{version}:{pyproject_digest}"
    installed_packages: list[dict] = []
    installed_relationships: list[dict] = []
    platform_packages: list[dict] = []
    platform_relationships: list[dict] = []
    platform_inventory: dict | None = None
    if include_platform:
        platform_packages, platform_relationships, platform_inventory = _platform_inventory_packages()
        namespace_seed += ":platform:" + hashlib.sha256(
            json.dumps(platform_inventory, sort_keys=True).encode("utf-8")
        ).hexdigest()
    if include_installed:
        installed_packages, installed_relationships = _installed_distribution_packages()
        environment_digest = hashlib.sha256(
            json.dumps(
                [(item["name"], item["versionInfo"]) for item in installed_packages],
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        namespace_seed += f":installed:{environment_digest}"
    namespace_id = uuid5(NAMESPACE_URL, namespace_seed)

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
        name = _requirement_name(requirement)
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

    if platform_inventory is not None:
        packages[1]["versionInfo"] = platform_inventory["python_version"]
        packages[1]["comment"] += (
            f" Ambiente de release: {platform_inventory['python_implementation']} "
            f"{platform_inventory['python_version']} ({platform_inventory['machine']})."
        )
        packages[2]["versionInfo"] = platform_inventory["tcl_version"] or "not-detected"
        packages[2]["comment"] += f" Tk version detectada: {platform_inventory['tk_version'] or 'not-detected'}."
        packages[3]["versionInfo"] = platform_inventory["sqlite_version"]
    packages.extend(installed_packages)
    packages.extend(platform_packages)
    relationships.extend(installed_relationships)
    relationships.extend(platform_relationships)

    sbom = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"{project_name}-{version}-" + (
            "-".join(filter(None, (
                "release" if include_installed or include_platform else "declared",
                "build-environment" if include_installed else None,
                "platform-inventory" if include_platform else None,
                "dependencies" if not include_installed and not include_platform else None,
            )))
        ),
        "documentNamespace": f"https://spdx.org/spdxdocs/{project_name}-{version}-{namespace_id}",
        "creationInfo": {
            "creators": ["Tool: neural-link-game-sbom-generator"],
            "created": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        },
        "packages": packages,
        "relationships": relationships,
        "comment": (
            "Inventário de dependências declaradas e componentes opcionais conhecidos. "
            + (
                "Inclui as distribuições instaladas no ambiente Python atual; use somente "
                "em um ambiente virtual isolado e dedicado à release. Componentes do SO "
                "continuam exigindo inventário específico da plataforma."
                if include_installed else
                "Não inclui dependências transitivas do sistema operacional nem todas as "
                "distribuições do ambiente efetivamente usado para construir um artefato."
            )
            + (
                " Inclui informações detectáveis do SO, Python, SQLite, Tcl/Tk e bibliotecas "
                "nativas encontradas pelo sistema; licenças desconhecidas permanecem NOASSERTION."
                if include_platform else ""
            )
            + (
                " Detalhes detectados: "
                + json.dumps(platform_inventory, ensure_ascii=False, sort_keys=True)
                if platform_inventory is not None else ""
            )
        ),
    }

    raw_output = output.expanduser()
    if raw_output.is_symlink() or any(parent.is_symlink() for parent in raw_output.parents):
        raise ValueError("O caminho de saída do SBOM não pode conter links simbólicos.")
    output_parent = raw_output.parent.resolve()
    output = output_parent / raw_output.name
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
    parser.add_argument(
        "--include-installed", action="store_true",
        help="Incluir distribuições instaladas no ambiente Python atual; use em venv isolado de release.",
    )
    parser.add_argument(
        "--include-platform", action="store_true",
        help="Incluir inventário detectável do SO e bibliotecas nativas do ambiente de release.",
    )
    args = parser.parse_args(argv)
    root = args.root.expanduser().resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    sbom = create_sbom(
        root, output,
        include_installed=args.include_installed,
        include_platform=args.include_platform,
    )
    scope = "declarado" + (
        " + ambiente instalado" if args.include_installed else ""
    ) + (" + plataforma" if args.include_platform else "")
    print(f"SBOM SPDX 2.3 ({scope}) criado com {len(sbom['packages'])} componentes: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
