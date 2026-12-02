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
import importlib.metadata
import json
import re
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


def _native_inventory_packages(inventory_paths: list[Path]) -> tuple[list[dict], list[dict]]:
    """Converte inventários de ``inventory_native_libraries.py`` em pacotes SPDX.

    A licença permanece NOASSERTION: o inventário lista arquivos, não licencia nada.
    """
    packages: list[dict] = []
    relationships: list[dict] = []
    seen: set[tuple[str, str]] = set()
    counter = 0
    for inventory_path in inventory_paths:
        data = json.loads(Path(inventory_path).read_text(encoding="utf-8"))
        if data.get("kind") != "native_library_inventory" or data.get("schema_version") != 1:
            raise ValueError(f"Inventário nativo inválido ou de versão desconhecida: {inventory_path}")
        system = str(data.get("platform", {}).get("system", "unknown"))
        machine = str(data.get("platform", {}).get("machine", "unknown"))
        for item in data.get("libraries", []):
            name = item.get("name")
            digest = item.get("sha256")
            if not name or not digest or (name, digest) in seen:
                continue
            seen.add((name, digest))
            spdx_id = f"SPDXRef-NativeLibrary{counter}"
            counter += 1
            package = _package(
                spdx_id, name, "NOASSERTION", "NOASSERTION", "NOASSERTION",
                f"Biblioteca nativa observada em {system}/{machine}; licença e versão exigem confirmação "
                "manual (docs/NATIVE_LIBRARIES.md).",
            )
            package["checksums"] = [{"algorithm": "SHA256", "checksumValue": digest}]
            packages.append(package)
            relationships.append({
                "spdxElementId": "SPDXRef-NeuralLinkGame",
                "relationshipType": "DEPENDS_ON",
                "relatedSpdxElement": spdx_id,
            })
    return packages, relationships



def _android_gradle_packages(root: Path) -> tuple[list[dict], list[dict], str]:
    """Inventaria dependências diretas declaradas no version catalog Android.

    Versões administradas pelo Compose BOM permanecem explicitamente não resolvidas
    até que o build Gradle produza o grafo de dependências efetivo.
    """
    catalog_path = root / "android" / "gradle" / "libs.versions.toml"
    catalog_bytes = catalog_path.read_bytes()
    catalog = tomllib.loads(catalog_bytes.decode("utf-8"))
    versions = catalog.get("versions", {})
    packages: list[dict] = []
    relationships: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    counter = 0

    def add_component(
        group: str,
        artifact: str,
        version: str,
        license_id: str,
        scope: str,
        comment: str,
    ) -> None:
        nonlocal counter
        key = (group, artifact, version)
        if key in seen:
            return
        seen.add(key)
        spdx_id = f"SPDXRef-AndroidGradle{counter}"
        counter += 1
        resolved = version not in {"", "NOASSERTION"} and not version.startswith("BOM-managed")
        if group == "org.gradle" and artifact == "gradle":
            coordinate = f"pkg:generic/gradle@{version}"
            download = f"https://services.gradle.org/distributions/gradle-{version}-bin.zip"
        else:
            coordinate = f"pkg:maven/{group}/{artifact}" + (f"@{version}" if resolved else "")
            if group.startswith("androidx.") or group.startswith("com.android."):
                repository_url = "https://dl.google.com/dl/android/maven2/"
            else:
                repository_url = "https://repo.maven.apache.org/maven2/"
            download = (
                f"{repository_url}{group.replace('.', '/')}/{artifact}/{version}/"
                if resolved else "NOASSERTION"
            )
        package = _package(
            spdx_id,
            f"{group}:{artifact}",
            version or "NOASSERTION",
            license_id,
            download,
            comment,
        )
        package["externalRefs"] = [{
            "referenceCategory": "PACKAGE-MANAGER",
            "referenceType": "purl",
            "referenceLocator": coordinate,
        }]
        packages.append(package)
        if scope == "build":
            relationship = {
                "spdxElementId": spdx_id,
                "relationshipType": "BUILD_TOOL_OF",
                "relatedSpdxElement": "SPDXRef-NeuralLinkGame",
            }
        elif scope == "test":
            relationship = {
                "spdxElementId": spdx_id,
                "relationshipType": "TEST_DEPENDENCY_OF",
                "relatedSpdxElement": "SPDXRef-NeuralLinkGame",
            }
        else:
            relationship = {
                "spdxElementId": "SPDXRef-NeuralLinkGame",
                "relationshipType": "DEPENDS_ON",
                "relatedSpdxElement": spdx_id,
            }
        relationships.append(relationship)

    plugin_modules = {
        "android-application": ("com.android.tools.build", "gradle", "Apache-2.0"),
        "kotlin-android": ("org.jetbrains.kotlin", "kotlin-gradle-plugin", "Apache-2.0"),
        "kotlin-compose": ("org.jetbrains.kotlin", "compose-compiler-gradle-plugin", "Apache-2.0"),
        "chaquopy": ("com.chaquo.python", "gradle", "MIT"),
    }
    for alias, plugin in catalog.get("plugins", {}).items():
        if alias not in plugin_modules:
            continue
        group, artifact, license_id = plugin_modules[alias]
        version_ref = plugin.get("version", {}).get("ref")
        version = str(versions.get(version_ref, "NOASSERTION"))
        add_component(
            group, artifact, version, license_id, "build",
            f"Plugin Gradle {plugin.get('id', alias)}; licença declarada pelo projeto a confirmar no artefato resolvido.",
        )

    for alias, library in catalog.get("libraries", {}).items():
        module = library.get("module", "")
        if ":" not in module:
            continue
        group, artifact = module.split(":", 1)
        version_spec = library.get("version", {})
        version_ref = version_spec.get("ref") if isinstance(version_spec, dict) else None
        version = str(versions.get(version_ref, "NOASSERTION")) if version_ref else ""
        if not version and group.startswith("androidx.compose"):
            bom_version = str(versions.get("composeBom", "NOASSERTION"))
            version = f"BOM-managed (androidx.compose:compose-bom@{bom_version}; unresolved)"
        elif not version:
            version = "NOASSERTION"

        if group == "junit":
            license_id, scope = "EPL-1.0", "test"
        elif group.startswith("androidx.") or group.startswith("org.jetbrains.kotlinx"):
            license_id, scope = "Apache-2.0", "runtime"
        else:
            license_id, scope = "NOASSERTION", "runtime"
        add_component(
            group, artifact, version, license_id, scope,
            f"Biblioteca declarada no version catalog Android (alias {alias}); "
            "versão/escopo efetivo e transitivas devem ser confirmados no build Gradle.",
        )

    kotlin_version = str(versions.get("kotlin", "NOASSERTION"))
    add_component(
        "org.jetbrains.kotlin", "kotlin-stdlib", kotlin_version, "Apache-2.0", "runtime",
        "Biblioteca padrão Kotlin incluída implicitamente pelo plugin Kotlin Android.",
    )

    app_gradle_path = root / "android" / "app" / "build.gradle.kts"
    if app_gradle_path.exists():
        app_gradle_text = app_gradle_path.read_text(encoding="utf-8")
        for scope_name, group, artifact, version in re.findall(
            r'(implementation|testImplementation)\s*\(\s*"([^:"]+):([^:"]+):([^"]+)"\s*\)',
            app_gradle_text,
        ):
            license_id = "EPL-1.0" if group == "junit" and artifact == "junit" else "NOASSERTION"
            add_component(
                group, artifact, version, license_id,
                "test" if scope_name == "testImplementation" else "runtime",
                "Dependência declarada diretamente em android/app/build.gradle.kts; "
                "licença e transitivas devem ser confirmadas no artefato resolvido.",
            )

    chaquopy_version = str(versions.get("chaquopy", "NOASSERTION"))
    add_component(
        "com.chaquo.python.runtime", "chaquopy", chaquopy_version, "MIT", "runtime",
        "Runtime Python embarcado pelo Chaquopy; licença MIT indicada no POM Maven Central.",
    )

    wrapper_path = root / "android" / "gradle" / "wrapper" / "gradle-wrapper.properties"
    if wrapper_path.exists():
        wrapper_text = wrapper_path.read_text(encoding="utf-8")
        match = re.search(r"gradle-([0-9.]+)-(?:bin|all)\.zip", wrapper_text)
        if match:
            version = match.group(1)
            add_component(
                "org.gradle", "gradle", version, "Apache-2.0", "build",
                "Distribuição Gradle Wrapper declarada; dependências do ambiente de build não resolvidas aqui.",
            )

    wrapper_bytes = wrapper_path.read_bytes() if wrapper_path.exists() else b""
    app_gradle_path = root / "android" / "app" / "build.gradle.kts"
    app_gradle_bytes = app_gradle_path.read_bytes() if app_gradle_path.exists() else b""
    digest = hashlib.sha256(catalog_bytes + b"\\0" + wrapper_bytes + b"\\0" + app_gradle_bytes).hexdigest()
    return packages, relationships, digest


def create_sbom(
    root: Path,
    output: Path,
    *,
    include_installed: bool = False,
    native_inventories: list[Path] | None = None,
    android_gradle: bool = False,
) -> dict:
    root = root.expanduser().resolve()
    pyproject_path = root / "pyproject.toml"
    pyproject_bytes = pyproject_path.read_bytes()
    project = tomllib.loads(pyproject_bytes.decode("utf-8"))["project"]
    build_system = tomllib.loads(pyproject_bytes.decode("utf-8")).get("build-system", {})
    version = str(project["version"])
    project_name = str(project["name"])
    pyproject_digest = hashlib.sha256(pyproject_bytes).hexdigest()
    namespace_seed = f"{project_name}:{version}:{pyproject_digest}"
    android_packages: list[dict] = []
    android_relationships: list[dict] = []
    if android_gradle:
        android_packages, android_relationships, android_digest = _android_gradle_packages(root)
        namespace_seed += f":android-gradle:{android_digest}"
    installed_packages: list[dict] = []
    installed_relationships: list[dict] = []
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
            "Runtime Python embarcado no app Android (Chaquopy).",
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

    packages.extend(installed_packages)
    relationships.extend(installed_relationships)
    packages.extend(android_packages)
    relationships.extend(android_relationships)
    if native_inventories:
        native_packages, native_relationships = _native_inventory_packages(
            [Path(item) for item in native_inventories]
        )
        packages.extend(native_packages)
        relationships.extend(native_relationships)

    sbom = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"{project_name}-{version}-" + "-".join(
            item for item, enabled in (
                ("android-gradle", android_gradle),
                ("release-build-environment", include_installed),
            ) if enabled
        ) if (android_gradle or include_installed) else f"{project_name}-{version}-declared-dependencies",
        "documentNamespace": f"https://spdx.org/spdxdocs/{project_name}-{version}-{namespace_id}",
        "creationInfo": {
            "creators": ["Tool: neural-link-game-sbom-generator"],
            "created": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        },
        "packages": packages,
        "relationships": relationships,
        "comment": (
            "Inventário de dependências declaradas e componentes opcionais conhecidos. "
            + ("Inclui componentes Android Gradle do version catalog; versões geridas pelo BOM "
               "e dependências transitivas permanecem não resolvidas até o build. " if android_gradle else "")
            + (
                "Inclui as distribuições instaladas no ambiente Python atual; use somente "
                "em um ambiente virtual isolado e dedicado à release. Componentes do SO "
                "continuam exigindo inventário específico da ABI Android."
                if include_installed else
                "Não inclui dependências transitivas do sistema operacional nem todas as "
                "distribuições do ambiente efetivamente usado para construir um artefato."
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
        help="Incluir distribuições instaladas no ambiente Python atual; use em ambiente Python isolado de release.",
    )
    parser.add_argument(
        "--native-inventory", type=Path, action="append", default=[],
        help="Inventário JSON de bibliotecas nativas (scripts/inventory_native_libraries.py); repetível por ABI Android.",
    )
    parser.add_argument(
        "--android-gradle", action="store_true",
        help="Incluir plugins/bibliotecas declarados em android/gradle/libs.versions.toml e Gradle Wrapper.",
    )
    args = parser.parse_args(argv)
    root = args.root.expanduser().resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    sbom = create_sbom(
        root, output,
        include_installed=args.include_installed,
        native_inventories=args.native_inventory,
        android_gradle=args.android_gradle,
    )
    scope = ", ".join(item for item, enabled in (("ambiente instalado", args.include_installed), ("Android Gradle", args.android_gradle)) if enabled) or "declarado"
    print(f"SBOM SPDX 2.3 ({scope}) criado com {len(sbom['packages'])} componentes: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
