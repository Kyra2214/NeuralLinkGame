"""Migração não destrutiva de arquivos legados de episódios (módulo 38, F5).

O problema: os arquivos de episódio escritos antes do módulo 16 (esquema
v1) guardam os eventos completos em claro — incluindo ``goal_distance`` e
a célula de B. A leitura canónica (``recording.load_episode_record``) já
os redige ao ler, mas qualquer código ou processo com o caminho do ficheiro
lê o segredo direto do disco (sonda do módulo 38: ficheiro v1 com ``307``
e ``137`` em claro). Os bytes antigos nunca foram reescritos por princípio
— e continuam a não ser: esta ferramenta NÃO apaga nem reescreve
destrutivamente dados históricos.

O que a ferramenta faz, por ficheiro legado (``episode_record`` v1 ou
documento pré-envelope com eventos):

1. calcula o sha256 dos bytes originais;
2. move o original para o arquivo restrito
   ``<episodes>/_legacy_restricted/<nome>.json`` (diretório 0o700,
   ficheiro 0o600) e verifica o hash depois da mudança — o original
   sobrevive byte a byte, só muda de lugar e de permissões;
3. escreve no caminho original a visão redigida canónica
   (``recording.redacted_episode_document`` — a mesma da leitura, com a
   marca ``redaction``/``legacy_unredacted``), para que os leitores
   existentes (``read_episode``, ``load_episode_record``, replay) passem
   a ler bytes já redigidos;
4. regista tudo no manifesto do arquivo
   (``_legacy_restricted/_redaction_manifest.json``): caminho, arquivo,
   hashes antes/depois e marcas de redação.

Ficheiros já limpos (visão idêntica ao original) não são tocados; ficheiros
que não são registros de episódio e JSON inválido são registados como
ignorados/erro e deixados intactos. ``dry_run=True`` só relata, sem tocar
no disco. Apagar os originais do arquivo restrito NÃO é feito aqui — é uma
decisão externa, registada como proposta pendente no relatório do módulo
38 (os originais continuam a existir, com acesso restrito).

Uso (operador)::

    from neural_link_game.lab.legacy_redaction import redact_legacy_episode_files
    report = redact_legacy_episode_files(
        Path("experiments/exp-a/episodes"))
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from neural_link_game.engine.recording import redacted_episode_document

ARCHIVE_DIR_NAME = "_legacy_restricted"
MANIFEST_NAME = "_redaction_manifest.json"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(document: Any) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _is_episode_document(document: Any) -> bool:
    """True para envelopes episode_record ou documentos pré-envelope com eventos."""
    if not isinstance(document, dict):
        return False
    if document.get("kind") == "episode_record":
        return isinstance(document.get("payload"), dict)
    return isinstance(document.get("events"), list)


def redact_legacy_episode_files(
    episodes_dir: str | Path,
    *,
    archive_dir_name: str = ARCHIVE_DIR_NAME,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Migra ficheiros legados de episódios num diretório (não destrutivo).

    Devolve um relatório com contagens e uma entrada por ficheiro
    (``scanned``, ``redacted``, ``already_clean``, ``skipped``,
    ``errors`` e a lista ``files``). Nunca apaga dados: o original vai
    para o arquivo restrito e a cópia redigida ocupa o caminho original.
    """
    episodes_path = Path(episodes_dir).expanduser()
    if not episodes_path.is_dir():
        raise ValueError(f"Diretório de episódios inexistente: {episodes_path}")
    archive_path = episodes_path / archive_dir_name
    files: list[dict[str, Any]] = []
    counts = {"scanned": 0, "redacted": 0, "already_clean": 0, "skipped": 0, "errors": 0}
    # Primeiro passo: classificar tudo sem tocar no disco. Uma colisão no
    # arquivo (original já arquivado) falha ANTES de qualquer migração —
    # nunca deixar uma migração parcial por resolver manualmente.
    to_redact: list[tuple[Path, dict[str, Any], dict[str, Any]]] = []
    for path in sorted(episodes_path.glob("*.json")):
        counts["scanned"] += 1
        entry: dict[str, Any] = {"path": str(path), "name": path.name}
        try:
            raw = path.read_bytes()
        except OSError as exc:
            entry.update({"status": "error", "error": f"leitura: {exc}"})
            counts["errors"] += 1
            files.append(entry)
            continue
        entry["sha256_before"] = _sha256(raw)
        try:
            document = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            entry.update({"status": "skipped", "reason": f"JSON inválido: {exc}"})
            counts["skipped"] += 1
            files.append(entry)
            continue
        if not _is_episode_document(document):
            entry.update({"status": "skipped", "reason": "não é registro de episódio"})
            counts["skipped"] += 1
            files.append(entry)
            continue
        view = redacted_episode_document(document)
        if _canonical(view) == _canonical(document):
            entry.update({"status": "already_clean"})
            counts["already_clean"] += 1
            files.append(entry)
            continue
        redaction = (
            dict(view["payload"]["redaction"])
            if isinstance(view, dict)
            and isinstance(view.get("payload"), dict)
            and isinstance(view["payload"].get("redaction"), dict)
            else dict(view.get("redaction", {}))
            if isinstance(view, dict)
            else {}
        )
        entry["redaction"] = redaction
        to_redact.append((path, entry, view))
    if not dry_run:
        collisions = [
            str(archive_path / path.name)
            for path, _, _ in to_redact
            if (archive_path / path.name).exists()
        ]
        if collisions:
            raise ValueError(
                "O arquivo restrito já contém originais com estes nomes; a "
                "migração não sobrescreve originais arquivados — resolva "
                f"manualmente: {collisions}"
            )
    # Segundo passo: migrar (ou só relatar em dry_run).
    for path, entry, view in to_redact:
        if dry_run:
            entry.update({"status": "would_redact", "dry_run": True})
            counts["redacted"] += 1
            files.append(entry)
            continue
        if not archive_path.exists():
            archive_path.mkdir(parents=True)
            os.chmod(archive_path, 0o700)
        archived = archive_path / path.name
        shutil.move(str(path), str(archived))
        os.chmod(archived, 0o600)
        if _sha256(archived.read_bytes()) != entry["sha256_before"]:
            raise ValueError(f"O original arquivado diverge do hash: {archived}")
        redacted_bytes = (
            json.dumps(view, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode("utf-8")
        path.write_bytes(redacted_bytes)
        os.chmod(path, 0o644)
        entry.update({
            "status": "redacted",
            "archive_path": str(archived),
            "sha256_after": _sha256(redacted_bytes),
        })
        counts["redacted"] += 1
        files.append(entry)
    report: dict[str, Any] = {
        "episodes_dir": str(episodes_path),
        "archive_dir": str(archive_path),
        "dry_run": dry_run,
        "counts": counts,
        "files": files,
    }
    if not dry_run and counts["redacted"]:
        _append_manifest(archive_path, report)
    return report


def _append_manifest(archive_path: Path, report: dict[str, Any]) -> None:
    manifest_path = archive_path / MANIFEST_NAME
    entries: list[dict[str, Any]] = []
    if manifest_path.exists():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(previous, dict) and isinstance(previous.get("runs"), list):
                entries = previous["runs"]
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            entries = []
    entries.append({"run_at": time.time(), "report": report})
    manifest_path.write_text(
        json.dumps({"runs": entries}, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    os.chmod(manifest_path, 0o600)


def redact_legacy_experiments_root(
    root: str | Path,
    *,
    archive_dir_name: str = ARCHIVE_DIR_NAME,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Aplica :func:`redact_legacy_episode_files` a cada ``<exp>/episodes/`` sob ``root``.

    Layout de ``ExperimentRepository``: ``<root>/<experiment_id>/episodes/*.json``.
    """
    root_path = Path(root).expanduser()
    if not root_path.is_dir():
        raise ValueError(f"Raiz de experimentos inexistente: {root_path}")
    reports: list[dict[str, Any]] = []
    totals = {"scanned": 0, "redacted": 0, "already_clean": 0, "skipped": 0, "errors": 0}
    for episodes_dir in sorted(root_path.glob("*/episodes")):
        if not episodes_dir.is_dir():
            continue
        report = redact_legacy_episode_files(
            episodes_dir, archive_dir_name=archive_dir_name, dry_run=dry_run
        )
        reports.append(report)
        for key in totals:
            totals[key] += report["counts"][key]
    return {"root": str(root_path), "dry_run": dry_run, "counts": totals, "reports": reports}
