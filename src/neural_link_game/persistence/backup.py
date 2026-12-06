"""Backup portátil e restauração segura de dados do NeuralLinkGame."""
from datetime import datetime, timezone
import hashlib
import json
import os
import sqlite3
import stat
from pathlib import Path, PurePosixPath
import tempfile
import zipfile
from neural_link_game.core.errors import BackupError
from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


_BACKUP_KIND = "neural_link_game_backup"
_BACKUP_SCHEMA = 1
_DEFAULT_DIRECTORIES = (
    "phases", "generations", "knowledge", "experiments",
    "checkpoints", "prefabs", "templates", ".neural_link_game",
)
_SQLITE_SIDECARS = ("-wal", "-shm", "-journal")


class ProjectBackup:
    def __init__(
        self,
        project_root: str | Path,
        *,
        max_file_bytes: int = 512 * 1024 * 1024,
        max_total_bytes: int = 2 * 1024 * 1024 * 1024,
    ) -> None:
        for name, value in (("max_file_bytes", max_file_bytes), ("max_total_bytes", max_total_bytes)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} deve ser inteiro positivo.")
        if max_file_bytes > max_total_bytes:
            raise ValueError("max_file_bytes não pode exceder max_total_bytes.")
        self.root = Path(project_root).expanduser().resolve()
        self.max_file_bytes = max_file_bytes
        self.max_total_bytes = max_total_bytes

    def create(
        self,
        destination: str | Path,
        *,
        directories: tuple[str, ...] = _DEFAULT_DIRECTORIES,
    ) -> Path:
        if not self.root.exists():
            raise FileNotFoundError(f"O projeto não existe: {self.root}")
        if not self.root.is_dir():
            raise NotADirectoryError(f"O caminho do projeto não é uma pasta: {self.root}")
        raw_output = Path(destination).expanduser()
        if raw_output.is_symlink():
            raise BackupError("Destino do backup não pode ser link simbólico.")
        output = raw_output.resolve()
        if self.root == output or self.root in output.parents:
            raise BackupError("Backup deve ficar fora da pasta do projeto.")
        if output.exists():
            raise FileExistsError(output)
        entries: dict[str, dict[str, object]] = {}
        files: list[tuple[str, Path]] = []
        for directory in directories:
            candidate = self.root / directory
            if candidate.is_symlink():
                raise BackupError(f"Backup não aceita diretórios simbólicos: {candidate}")
            base = self._safe_source(directory)
            if not base.exists():
                continue
            for source in sorted(base.rglob("*")):
                if source.is_symlink() or any(parent.is_symlink() for parent in source.parents):
                    raise BackupError(f"Backup não aceita links simbólicos: {source}")
                if source.is_file() and not source.name.endswith(_SQLITE_SIDECARS):
                    relative = source.relative_to(self.root).as_posix()
                    files.append((relative, source))
        declared_total = 0
        for relative, source in files:
            size = source.stat().st_size
            if size > self.max_file_bytes:
                raise BackupError(f"Arquivo excede max_file_bytes: {relative}")
            declared_total += size
            if declared_total > self.max_total_bytes:
                raise BackupError("Backup excede max_total_bytes.")
        # Todas as validações de origem e destino terminaram: só agora se escreve em disco.
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=output.parent, prefix=f".{output.name}.", suffix=".tmp", delete=False
            ) as handle:
                temporary = Path(handle.name)
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for relative, source in files:
                    data = self._read_consistent_bytes(source)
                    if len(data) > self.max_file_bytes:
                        raise BackupError(f"Snapshot excede max_file_bytes: {relative}")
                    current_total = sum(int(item["size"]) for item in entries.values()) + len(data)
                    if current_total > self.max_total_bytes:
                        raise BackupError("Snapshot do backup excede max_total_bytes.")
                    archive.writestr(relative, data)
                    entries[relative] = {
                        "size": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                manifest = {
                    "kind": _BACKUP_KIND,
                    "schema_version": _BACKUP_SCHEMA,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "files": entries,
                }
                archive.writestr(
                    "BACKUP_MANIFEST.json",
                    json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2),
                )
            with temporary.open("rb") as handle:
                os.fsync(handle.fileno())
            if output.exists():
                raise FileExistsError(output)
            link_or_copy_no_overwrite(temporary, output)
            temporary.unlink(missing_ok=True)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return output

    def inspect(self, backup_path: str | Path) -> dict:
        source = Path(backup_path).expanduser().resolve()
        if not source.exists():
            raise FileNotFoundError(f"Backup não encontrado: {source}")
        try:
            with zipfile.ZipFile(source, "r") as archive:
                names = archive.namelist()
                if len(names) != len(set(names)):
                    raise BackupError("Backup contém caminhos duplicados.")
                if "BACKUP_MANIFEST.json" not in names:
                    raise BackupError("Manifesto de backup ausente.")
                if archive.getinfo("BACKUP_MANIFEST.json").file_size > 2 * 1024 * 1024:
                    raise BackupError("Manifesto de backup excede o tamanho permitido.")
                manifest = json.loads(archive.read("BACKUP_MANIFEST.json"))
                if not isinstance(manifest, dict):
                    raise BackupError("Manifesto de backup deve ser um objeto JSON.")
                if manifest.get("kind") != _BACKUP_KIND or manifest.get("schema_version") != _BACKUP_SCHEMA:
                    raise BackupError("Formato de backup incompatível.")
                expected = manifest.get("files")
                if not isinstance(expected, dict):
                    raise BackupError("Manifesto de backup inválido.")
                if set(names) != set(expected) | {"BACKUP_MANIFEST.json"}:
                    raise BackupError("Conteúdo do arquivo não corresponde ao manifesto.")
                total_size = 0
                for relative, metadata in expected.items():
                    self._validate_archive_path(relative)
                    info = archive.getinfo(relative)
                    mode = info.external_attr >> 16
                    if stat.S_ISLNK(mode):
                        raise BackupError(f"Backup contém link simbólico: {relative}")
                    if info.file_size > self.max_file_bytes:
                        raise BackupError(f"Arquivo excede max_file_bytes: {relative}")
                    total_size += info.file_size
                    if total_size > self.max_total_bytes:
                        raise BackupError("Backup excede max_total_bytes.")
                    if not isinstance(metadata, dict) or metadata.get("size") != info.file_size:
                        raise BackupError(f"Tamanho declarado inválido: {relative}")
                    data = archive.read(relative)
                    if len(data) != metadata.get("size"):
                        raise BackupError(f"Tamanho divergente: {relative}")
                    if hashlib.sha256(data).hexdigest() != metadata.get("sha256"):
                        raise BackupError(f"SHA-256 divergente: {relative}")
                return manifest
        except (OSError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
            raise BackupError(f"Não foi possível verificar o backup: {exc}") from exc

    def restore(
        self,
        backup_path: str | Path,
        *,
        overwrite: bool = False,
    ) -> tuple[Path, ...]:
        manifest = self.inspect(backup_path)
        source = Path(backup_path).expanduser().resolve()
        restored: list[Path] = []
        with zipfile.ZipFile(source, "r") as archive:
            staged: list[tuple[Path, Path]] = []
            staging_root = self.root / ".restore-staging"
            if staging_root.is_symlink():
                raise BackupError("Diretório de staging não pode ser link simbólico.")
            staging_root.mkdir(parents=True, exist_ok=True)
            try:
                staging_root.resolve().relative_to(self.root)
            except ValueError as exc:
                raise BackupError("Staging de restauração fora do projeto.") from exc
            try:
                for relative in manifest["files"]:
                    target = self._safe_target(relative)
                    if target.exists() and not overwrite:
                        raise FileExistsError(f"Restauração não sobrescreve arquivo existente: {relative}")
                    staged_path = staging_root / relative
                    staged_path.parent.mkdir(parents=True, exist_ok=True)
                    staged_path.write_bytes(archive.read(relative))
                    staged.append((staged_path, target))
                for staged_path, target in staged:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if overwrite:
                        os.replace(staged_path, target)
                    else:
                        link_or_copy_no_overwrite(staged_path, target)
                        staged_path.unlink(missing_ok=True)
                    restored.append(target)
            except Exception:
                if not overwrite:
                    for target in reversed(restored):
                        target.unlink(missing_ok=True)
                raise
            finally:
                import shutil
                shutil.rmtree(staging_root, ignore_errors=True)
        return tuple(restored)

    @staticmethod
    def _read_consistent_bytes(source: Path) -> bytes:
        if source.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}:
            return source.read_bytes()
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=source.suffix, delete=False) as handle:
                temporary_path = Path(handle.name)
            source_uri = source.as_uri() + "?mode=ro"
            origin = sqlite3.connect(source_uri, uri=True)
            snapshot = sqlite3.connect(temporary_path)
            try:
                origin.backup(snapshot)
                snapshot.commit()
            finally:
                snapshot.close()
                origin.close()
            return temporary_path.read_bytes()
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _safe_source(self, relative: str) -> Path:
        candidate = self.root / relative
        if any(parent.is_symlink() for parent in (candidate, *candidate.parents)):
            raise BackupError("Origem do backup contém link simbólico.")
        path = candidate.resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise BackupError("Origem do backup fora do projeto.") from exc
        return path

    def _safe_target(self, relative: str) -> Path:
        self._validate_archive_path(relative)
        candidate = self.root / relative
        if any(parent.is_symlink() for parent in (candidate, *candidate.parents)):
            raise BackupError("Destino de restauração contém link simbólico.")
        path = candidate.resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise BackupError("Destino de restauração fora do projeto.") from exc
        return path

    @staticmethod
    def _validate_archive_path(relative: str) -> None:
        if not isinstance(relative, str) or not relative or "\\" in relative:
            raise BackupError(f"Caminho inseguro no backup: {relative}")
        path = PurePosixPath(relative)
        if path.is_absolute() or not path.parts or path.as_posix() != relative or any(part in {"", ".", ".."} for part in path.parts):
            raise BackupError(f"Caminho inseguro no backup: {relative}")
        if path.parts[0] not in _DEFAULT_DIRECTORIES:
            raise BackupError(f"Área não permitida no backup: {relative}")
