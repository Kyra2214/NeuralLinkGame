"""Pacotes portáteis e seguros para fases e experimentos do NeuralLinkGame.

O formato é um ZIP com manifesto versionado e SHA-256 por arquivo. A importação
valida caminhos, tipos de entrada, tamanhos, hashes e documentos antes de
escrever qualquer dado no projeto de destino.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
from typing import Any
import zipfile

from neural_link_game import __version__
from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


BUNDLE_MANIFEST = "neural_link_game_bundle.json"
BUNDLE_KIND = "neural-link-game-portable-bundle"
BUNDLE_SCHEMA_VERSION = 1
_MAX_ENTRIES = 20_000
_MAX_MANIFEST_BYTES = 2 * 1024 * 1024
_MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
_MAX_FILE_BYTES = 512 * 1024 * 1024
_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_BUNDLE_ROOTS = {"phases", "experiments", "generations", "knowledge", "checkpoints"}
_SQLITE_SUFFIXES = {".db", ".sqlite", ".sqlite3"}
_SQLITE_SIDECARS = ("-wal", "-shm", "-journal")


class PortableBundleError(ValueError):
    """Pacote inválido, incompatível ou inseguro."""


class PortableBundleManager:
    """Exporta/importa fases e experimentos sem sobrescrever dados existentes."""

    def export_project(
        self,
        project_root: str | Path,
        destination: str | Path,
        *,
        phase_ids: tuple[str, ...] | None = None,
        experiment_ids: tuple[str, ...] | None = None,
        include_project_data: bool = True,
        extra_files: tuple[tuple[str, str | Path], ...] = (),
    ) -> Path:
        if not isinstance(include_project_data, bool):
            raise TypeError("include_project_data deve ser booleano.")
        if not isinstance(extra_files, tuple):
            raise TypeError("extra_files deve ser uma tupla de pares (caminho_no_pacote, origem).")
        root = Path(project_root).expanduser().resolve()
        selected: list[tuple[str, Path]] = []

        include_all = phase_ids is None and experiment_ids is None
        phase_root = root / "phases"
        if phase_root.exists():
            wanted = None if include_all else set(phase_ids or ())
            for source in sorted(phase_root.glob("*.json")):
                phase_id = source.stem
                if wanted is not None and phase_id not in wanted:
                    continue
                self._validate_id(phase_id)
                self._add_source(selected, f"phases/{source.name}", source)
            if wanted is not None:
                found = {Path(name).stem for name, _ in selected if name.startswith("phases/")}
                missing = wanted - found
                if missing:
                    raise FileNotFoundError(f"Fases não encontradas: {', '.join(sorted(missing))}")
        elif phase_ids:
            raise FileNotFoundError("A pasta phases/ não existe.")

        experiment_root = root / "experiments"
        if experiment_root.exists():
            wanted_experiments = None if include_all else set(experiment_ids or ())
            for directory in sorted(experiment_root.iterdir()):
                if not directory.is_dir():
                    continue
                experiment_id = directory.name
                if wanted_experiments is not None and experiment_id not in wanted_experiments:
                    continue
                self._validate_id(experiment_id)
                for source in sorted(directory.rglob("*")):
                    if source.is_dir() or source.name.endswith(_SQLITE_SIDECARS):
                        continue
                    relative = source.relative_to(experiment_root).as_posix()
                    self._add_source(selected, f"experiments/{relative}", source)
            if wanted_experiments is not None:
                found = {Path(name).parts[1] for name, _ in selected if name.startswith("experiments/")}
                missing = wanted_experiments - found
                if missing:
                    raise FileNotFoundError(
                        f"Experimentos não encontrados: {', '.join(sorted(missing))}"
                    )
        elif experiment_ids:
            raise FileNotFoundError("A pasta experiments/ não existe.")

        if include_project_data:
            for directory_name in ("generations", "knowledge", "checkpoints"):
                base = root / directory_name
                if not base.exists():
                    continue
                if base.is_symlink():
                    raise PortableBundleError(f"Diretório de dados não pode ser link simbólico: {base}")
                for source in sorted(base.rglob("*")):
                    if source.is_dir():
                        continue
                    if source.name.endswith(_SQLITE_SIDECARS):
                        continue
                    relative = source.relative_to(root).as_posix()
                    self._add_source(selected, relative, source)

        for item in extra_files:
            if not isinstance(item, tuple) or len(item) != 2:
                raise TypeError("Cada arquivo extra deve ser um par (caminho_no_pacote, origem).")
            archive_name, source_value = item
            safe_name = self._safe_archive_path(archive_name)
            parts = PurePosixPath(safe_name).parts
            if len(parts) < 3 or parts[:2] != ("knowledge", "external"):
                raise PortableBundleError(
                    "Arquivos externos devem ser mapeados para knowledge/external/<nome>."
                )
            raw_source = Path(source_value).expanduser()
            if raw_source.is_symlink() or any(parent.is_symlink() for parent in raw_source.parents):
                raise PortableBundleError(f"Links simbólicos não são permitidos no arquivo externo: {raw_source}")
            self._add_source(selected, safe_name, raw_source)

        archive_names = [name for name, _ in selected]
        if len(archive_names) != len(set(archive_names)):
            raise PortableBundleError("Dois arquivos tentam ocupar o mesmo caminho no pacote.")
        if not selected:
            raise PortableBundleError("Nenhuma fase, experimento ou arquivo externo foi selecionado para exportação.")

        if len(selected) > _MAX_ENTRIES:
            raise PortableBundleError("Quantidade de arquivos excede o limite do pacote.")
        file_data: list[tuple[str, bytes]] = []
        entries = []
        total_size = 0
        for archive_name, source in selected:
            if source.stat().st_size > _MAX_FILE_BYTES:
                raise PortableBundleError(f"Arquivo excede o limite: {archive_name}")
            if source.suffix.lower() in _SQLITE_SUFFIXES:
                from neural_link_game.persistence.backup import ProjectBackup
                data = ProjectBackup._read_consistent_bytes(source)
            else:
                data = source.read_bytes()
            if len(data) > _MAX_FILE_BYTES:
                raise PortableBundleError(f"Arquivo excede o limite: {archive_name}")
            total_size += len(data)
            if total_size > _MAX_TOTAL_BYTES:
                raise PortableBundleError("Projeto excede o limite total do pacote.")
            file_data.append((archive_name, data))
            entries.append({
                "path": archive_name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })

        manifest = {
            "kind": BUNDLE_KIND,
            "schema_version": BUNDLE_SCHEMA_VERSION,
            "application": "NeuralLinkGame",
            "application_version": __version__,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "entries": entries,
        }
        manifest_bytes = json.dumps(
            manifest, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
        ).encode("utf-8")

        raw_target = Path(destination).expanduser()
        if raw_target.is_symlink():
            raise PortableBundleError("Destino do pacote não pode ser link simbólico.")
        target = raw_target.resolve()
        if target.exists():
            raise FileExistsError(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False
            ) as handle:
                temporary = Path(handle.name)
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(BUNDLE_MANIFEST, manifest_bytes)
                for archive_name, data in file_data:
                    archive.writestr(archive_name, data)
            with temporary.open("rb") as handle:
                os.fsync(handle.fileno())
            link_or_copy_no_overwrite(temporary, target)
            temporary.unlink(missing_ok=True)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return target

    def verify(self, source: str | Path) -> dict[str, Any]:
        """Verifica um pacote sem extrair ou alterar arquivos do projeto."""
        archive_path = Path(source).expanduser().resolve()
        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                infos = archive.infolist()
                if len(infos) < 2 or len(infos) > _MAX_ENTRIES + 1:
                    raise PortableBundleError("Quantidade de entradas do pacote inválida.")
                names: set[str] = set()
                total_size = 0
                for info in infos:
                    name = self._safe_archive_path(info.filename)
                    if name in names:
                        raise PortableBundleError(f"Entrada duplicada no pacote: {name}")
                    names.add(name)
                    mode = (info.external_attr >> 16) & 0xFFFF
                    if stat.S_ISLNK(mode) or info.is_dir():
                        raise PortableBundleError(f"Tipo de entrada não permitido: {name}")
                    if info.file_size > _MAX_FILE_BYTES:
                        raise PortableBundleError(f"Arquivo excede o limite: {name}")
                    total_size += info.file_size
                    if total_size > _MAX_TOTAL_BYTES:
                        raise PortableBundleError("Pacote excede o limite total de descompactação.")
                if BUNDLE_MANIFEST not in names:
                    raise PortableBundleError("Manifesto do pacote ausente.")
                info = archive.getinfo(BUNDLE_MANIFEST)
                if info.file_size > _MAX_MANIFEST_BYTES:
                    raise PortableBundleError("Manifesto excede o tamanho permitido.")
                try:
                    manifest = json.loads(archive.read(BUNDLE_MANIFEST).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise PortableBundleError("Manifesto JSON inválido.") from exc
                expected = self._validate_manifest(manifest)
                if names != expected | {BUNDLE_MANIFEST}:
                    raise PortableBundleError("As entradas do ZIP divergem do manifesto.")
                staged = []
                for entry in manifest["entries"]:
                    name = entry["path"]
                    data = archive.read(name)
                    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                        raise PortableBundleError(f"Checksum SHA-256 divergente: {name}")
                    if len(data) != entry["size"]:
                        raise PortableBundleError(f"Tamanho divergente: {name}")
                    staged.append((name, data))
            self._validate_payloads(staged)
            return {
                "valid": True,
                "kind": manifest["kind"],
                "schema_version": manifest["schema_version"],
                "application_version": manifest.get("application_version"),
                "entry_count": len(staged),
                "file_count": len(staged),
                "issues": [],
                "total_size": sum(len(data) for _, data in staged),
                "phase_ids": sorted(
                    Path(name).stem for name, _ in staged if name.startswith("phases/")
                ),
                "experiment_ids": sorted({
                    PurePosixPath(name).parts[1]
                    for name, _ in staged if name.startswith("experiments/")
                }),
                "data_directories": sorted({
                    PurePosixPath(name).parts[0]
                    for name, _ in staged
                    if PurePosixPath(name).parts[0] in {"generations", "knowledge", "checkpoints"}
                }),
            }
        except (OSError, zipfile.BadZipFile, PortableBundleError, KeyError, TypeError) as exc:
            return {"valid": False, "error": str(exc), "issues": [str(exc)]}

    def import_bundle(
        self,
        source: str | Path,
        project_root: str | Path,
    ) -> tuple[Path, ...]:
        archive_path = Path(source).expanduser().resolve()
        root = Path(project_root).expanduser().resolve()

        if not archive_path.exists():
            raise FileNotFoundError(f"Pacote não encontrado: {archive_path}")
        try:
            archive = zipfile.ZipFile(archive_path, "r")
        except (OSError, zipfile.BadZipFile) as exc:
            raise PortableBundleError(f"Não foi possível abrir o pacote: {exc}") from exc

        with archive:
            infos = archive.infolist()
            if len(infos) < 2 or len(infos) > _MAX_ENTRIES + 1:
                raise PortableBundleError("Quantidade de entradas do pacote inválida.")
            names: set[str] = set()
            total_size = 0
            for info in infos:
                name = self._safe_archive_path(info.filename)
                if name in names:
                    raise PortableBundleError(f"Entrada duplicada no pacote: {name}")
                names.add(name)
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    raise PortableBundleError(f"Links simbólicos não são permitidos: {name}")
                if info.is_dir():
                    raise PortableBundleError("O pacote não deve conter entradas de diretório.")
                if info.file_size > _MAX_FILE_BYTES:
                    raise PortableBundleError(f"Arquivo excede o limite: {name}")
                total_size += info.file_size
                if total_size > _MAX_TOTAL_BYTES:
                    raise PortableBundleError("Pacote excede o limite total de descompactação.")

            if BUNDLE_MANIFEST not in names:
                raise PortableBundleError("Manifesto do pacote ausente.")
            manifest_info = archive.getinfo(BUNDLE_MANIFEST)
            if manifest_info.file_size > _MAX_MANIFEST_BYTES:
                raise PortableBundleError("Manifesto excede o tamanho permitido.")
            try:
                manifest = json.loads(archive.read(BUNDLE_MANIFEST).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise PortableBundleError("Manifesto JSON inválido.") from exc
            expected_names = self._validate_manifest(manifest)
            if names != expected_names | {BUNDLE_MANIFEST}:
                raise PortableBundleError("As entradas do ZIP divergem do manifesto.")

            staged: list[tuple[str, bytes]] = []
            for entry in manifest["entries"]:
                name = entry["path"]
                data = archive.read(name)
                if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                    raise PortableBundleError(f"Checksum SHA-256 divergente: {name}")
                if len(data) != entry["size"]:
                    raise PortableBundleError(f"Tamanho divergente: {name}")
                staged.append((name, data))

        self._validate_payloads(staged)
        root.mkdir(parents=True, exist_ok=True)
        destinations = [(name, self._destination(root, name)) for name, _ in staged]
        conflicts = [str(path) for _, path in destinations if path.exists()]
        if conflicts:
            raise FileExistsError(
                "A importação não sobrescreve dados existentes: " + ", ".join(conflicts[:8])
            )

        written: list[Path] = []
        try:
            for (name, data), (_, destination) in zip(staged, destinations):
                destination.parent.mkdir(parents=True, exist_ok=True)
                temporary = destination.with_name(f".{destination.name}.importing")
                with temporary.open("xb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                link_or_copy_no_overwrite(temporary, destination)
                temporary.unlink(missing_ok=True)
                written.append(destination)
        except Exception:
            for path in reversed(written):
                path.unlink(missing_ok=True)
            raise
        return tuple(written)

    @staticmethod
    def _add_source(selected: list[tuple[str, Path]], archive_name: str, source: Path) -> None:
        if source.is_symlink() or any(parent.is_symlink() for parent in source.parents):
            raise PortableBundleError(f"Links simbólicos não são permitidos no caminho: {source}")
        if not source.is_file():
            raise PortableBundleError(f"Somente arquivos regulares podem ser exportados: {source}")
        PortableBundleManager._safe_archive_path(archive_name)
        selected.append((archive_name, source))

    @staticmethod
    def _safe_archive_path(value: str) -> str:
        if not isinstance(value, str) or not value or "\\" in value:
            raise PortableBundleError("Caminho de arquivo inválido no pacote.")
        path = PurePosixPath(value)
        if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
            raise PortableBundleError(f"Caminho inseguro no pacote: {value}")
        if path.as_posix() != value:
            raise PortableBundleError(f"Caminho não canônico no pacote: {value}")
        if path.parts[0] not in _BUNDLE_ROOTS and value != BUNDLE_MANIFEST:
            raise PortableBundleError(f"Área não permitida no pacote: {value}")
        return value

    @staticmethod
    def _validate_manifest(manifest: Any) -> set[str]:
        if not isinstance(manifest, dict):
            raise PortableBundleError("Manifesto deve ser um objeto JSON.")
        if manifest.get("kind") != BUNDLE_KIND or manifest.get("schema_version") != BUNDLE_SCHEMA_VERSION:
            raise PortableBundleError("Tipo ou versão do pacote não suportados.")
        entries = manifest.get("entries")
        if not isinstance(entries, list) or not entries or len(entries) > _MAX_ENTRIES:
            raise PortableBundleError("Lista de arquivos do manifesto inválida.")
        expected: set[str] = set()
        total_size = 0
        for entry in entries:
            if not isinstance(entry, dict):
                raise PortableBundleError("Entrada do manifesto inválida.")
            name = PortableBundleManager._safe_archive_path(entry.get("path"))
            if name == BUNDLE_MANIFEST or name in expected:
                raise PortableBundleError(f"Caminho duplicado ou reservado: {name}")
            size = entry.get("size")
            digest = entry.get("sha256")
            if isinstance(size, bool) or not isinstance(size, int) or not 0 <= size <= _MAX_FILE_BYTES:
                raise PortableBundleError(f"Tamanho inválido no manifesto: {name}")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise PortableBundleError(f"SHA-256 inválido no manifesto: {name}")
            total_size += size
            if total_size > _MAX_TOTAL_BYTES:
                raise PortableBundleError("Manifesto excede o limite total de dados.")
            parts = PurePosixPath(name).parts
            if parts[0] == "phases" and (len(parts) != 2 or not name.endswith(".json")):
                raise PortableBundleError(f"Arquivo de fase fora do padrão: {name}")
            if parts[0] == "experiments":
                if len(parts) < 3:
                    raise PortableBundleError(f"Arquivo de experimento fora do padrão: {name}")
                PortableBundleManager._validate_id(parts[1])
            elif parts[0] in {"generations", "knowledge", "checkpoints"} and len(parts) < 2:
                raise PortableBundleError(f"Arquivo de dados fora do padrão: {name}")
            expected.add(name)
        return expected

    @staticmethod
    def _validate_payloads(staged: list[tuple[str, bytes]]) -> None:
        experiments: dict[str, dict[str, Any]] = {}
        experiment_files: dict[str, set[str]] = {}
        for name, data in staged:
            parts = PurePosixPath(name).parts
            if parts[0] == "phases":
                try:
                    from neural_link_game.persistence.phase_codec import decode_phase
                    from neural_link_game.domain.phase_validation import PhaseValidator
                    phase = decode_phase(data.decode("utf-8"))
                    phase.validate()
                    validation = PhaseValidator().validate(phase)
                    if not validation.is_valid:
                        raise ValueError("; ".join(item.message for item in validation.errors))
                except (UnicodeDecodeError, ValueError, KeyError, TypeError) as exc:
                    raise PortableBundleError(f"Fase inválida no pacote: {name}: {exc}") from exc
                if phase.phase_id != Path(name).stem:
                    raise PortableBundleError(f"ID interno da fase diverge do arquivo: {name}")
                continue

            if parts[0] == "experiments":
                experiment_id = parts[1]
                relative_name = "/".join(parts[2:])
                experiment_files.setdefault(experiment_id, set()).add(relative_name)
                if relative_name == "manifest.json":
                    try:
                        manifest = json.loads(data.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise PortableBundleError(f"Manifesto de experimento inválido: {name}") from exc
                    if (
                        not isinstance(manifest, dict)
                        or manifest.get("schema_version") != 1
                        or manifest.get("experiment_id") != experiment_id
                    ):
                        raise PortableBundleError(f"Identidade/versão de experimento inválida: {name}")
                    experiments[experiment_id] = manifest
                elif name.endswith(".json"):
                    try:
                        document = json.loads(data.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise PortableBundleError(f"JSON inválido em experimento: {name}") from exc
                    if not isinstance(document, dict):
                        raise PortableBundleError(f"Documento de experimento não é objeto: {name}")
                continue

            if name.endswith(".json"):
                try:
                    document = json.loads(data.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise PortableBundleError(f"JSON inválido em dados do projeto: {name}") from exc
                if not isinstance(document, dict):
                    raise PortableBundleError(f"Documento de dados não é objeto: {name}")
            elif Path(name).suffix.lower() in _SQLITE_SUFFIXES:
                if not data.startswith(b"SQLite format 3\x00"):
                    raise PortableBundleError(f"Arquivo SQLite inválido: {name}")

        expected_experiments = set(experiment_files)
        if expected_experiments != set(experiments):
            raise PortableBundleError("Cada experimento precisa de um manifest.json interno.")
        for experiment_id, manifest in experiments.items():
            generation_ids = manifest.get("generations", [])
            if not isinstance(generation_ids, list) or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in generation_ids
            ):
                raise PortableBundleError(f"Lista de gerações inválida: {experiment_id}")
            available = experiment_files.get(experiment_id, set())
            missing = [
                f"generations/{value:06d}.json"
                for value in generation_ids
                if f"generations/{value:06d}.json" not in available
            ]
            if missing:
                raise PortableBundleError(
                    f"Experimento {experiment_id} referencia gerações ausentes: {', '.join(missing)}"
                )

    @staticmethod
    def _destination(root: Path, archive_name: str) -> Path:
        parts = PurePosixPath(archive_name).parts
        candidate = root.joinpath(*parts)
        if any(parent.is_symlink() for parent in (candidate, *candidate.parents)):
            raise PortableBundleError(f"Destino contém link simbólico: {archive_name}")
        destination = candidate.resolve()
        if root != destination and root not in destination.parents:
            raise PortableBundleError(f"Destino escapa do projeto: {archive_name}")
        return destination

    @staticmethod
    def _validate_id(value: str) -> None:
        if not isinstance(value, str) or not _ID_PATTERN.fullmatch(value):
            raise PortableBundleError(f"Identificador inválido: {value!r}")
