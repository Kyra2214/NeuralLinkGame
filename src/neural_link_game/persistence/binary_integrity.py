"""Verificação somente leitura de artefatos binários por manifesto SHA-256."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
from typing import Iterable
from neural_link_game.core.errors import BinaryIntegrityError
from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


_MANIFEST_KIND = "neural-link-game-binary-manifest"
_MANIFEST_SCHEMA = 1
_MAX_MANIFEST_BYTES = 2 * 1024 * 1024
_MAX_ENTRIES = 20_000
_DEFAULT_MAX_FILE_BYTES = 512 * 1024 * 1024
_DEFAULT_MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True, slots=True)
class BinaryIntegrityIssue:
    path: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class BinaryIntegrityReport:
    checked_files: int
    issues: tuple[BinaryIntegrityIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not self.issues


class BinaryArtifactVerifier:
    """Cria e verifica manifestos de arquivos binários sem alterar os artefatos."""

    def __init__(
        self,
        project_root: str | Path,
        *,
        max_file_bytes: int = _DEFAULT_MAX_FILE_BYTES,
        max_total_bytes: int = _DEFAULT_MAX_TOTAL_BYTES,
    ) -> None:
        for name, value in (
            ("max_file_bytes", max_file_bytes),
            ("max_total_bytes", max_total_bytes),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} deve ser inteiro positivo.")
        if max_file_bytes > max_total_bytes:
            raise ValueError("max_file_bytes não pode exceder max_total_bytes.")
        self.root = Path(project_root).expanduser().resolve()
        self.max_file_bytes = max_file_bytes
        self.max_total_bytes = max_total_bytes

    def build_manifest(self, files: Iterable[str]) -> dict:
        entries: dict[str, dict[str, int | str]] = {}
        total = 0
        for relative in files:
            name = self._input_relative(relative)
            if name in entries:
                raise BinaryIntegrityError(f"Arquivo duplicado no manifesto: {name}")
            if len(entries) >= _MAX_ENTRIES:
                raise BinaryIntegrityError("Quantidade de arquivos excede o limite do manifesto.")
            path = self._resolve_project_path(name)
            if not path.is_file():
                raise FileNotFoundError(path)
            size = path.stat().st_size
            if size > self.max_file_bytes:
                raise BinaryIntegrityError(f"Arquivo excede max_file_bytes: {name}")
            total += size
            if total > self.max_total_bytes:
                raise BinaryIntegrityError("Arquivos excedem max_total_bytes.")
            entries[name] = {"size": size, "sha256": self._sha256(path)}
        if not entries:
            raise BinaryIntegrityError("Informe ao menos um arquivo binário.")
        return {
            "kind": _MANIFEST_KIND,
            "schema_version": _MANIFEST_SCHEMA,
            "files": dict(sorted(entries.items())),
        }

    def write_manifest(self, files: Iterable[str], destination: str | Path) -> Path:
        """Grava manifesto novo; nunca sobrescreve um manifesto existente."""
        manifest = self.build_manifest(files)
        target_name = self._relative_argument(destination)
        if target_name in manifest["files"]:
            raise BinaryIntegrityError("O manifesto não pode incluir a si próprio.")
        target = self._resolve_project_path(target_name, allow_missing=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Revalidar após criar os diretórios para não aceitar componentes simbólicos.
        target = self._resolve_project_path(target_name, allow_missing=True)
        if target.exists():
            raise FileExistsError(target)
        payload = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        if len(payload) > _MAX_MANIFEST_BYTES:
            raise BinaryIntegrityError("Manifesto excede 2 MiB.")
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "wb", dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False
            ) as handle:
                temporary = Path(handle.name)
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            link_or_copy_no_overwrite(temporary, target)
            temporary.unlink(missing_ok=True)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return target

    def verify(self, manifest_path: str | Path) -> BinaryIntegrityReport:
        issues: list[BinaryIntegrityIssue] = []
        checked = 0
        try:
            manifest_name = self._relative_argument(manifest_path)
            source = self._resolve_project_path(manifest_name)
            if not source.is_file():
                raise FileNotFoundError(source)
            if source.stat().st_size > _MAX_MANIFEST_BYTES:
                raise ValueError("Manifesto excede 2 MiB.")
            manifest = json.loads(source.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                raise ValueError("Manifesto deve ser um objeto JSON.")
            if manifest.get("kind") != _MANIFEST_KIND or manifest.get("schema_version") != _MANIFEST_SCHEMA:
                raise ValueError("Tipo ou versão do manifesto não suportados.")
            files = manifest.get("files")
            if not isinstance(files, dict) or not files or len(files) > _MAX_ENTRIES:
                raise ValueError("Lista de arquivos do manifesto inválida.")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
            return BinaryIntegrityReport(
                0, (BinaryIntegrityIssue(str(manifest_path), "manifest.invalid", str(exc)),)
            )

        total = 0
        for relative, metadata in sorted(files.items()):
            checked += 1
            try:
                name = self._safe_relative(relative)
                if not isinstance(metadata, dict):
                    raise ValueError("Metadados do arquivo devem ser um objeto.")
                size = metadata.get("size")
                digest = metadata.get("sha256")
                if isinstance(size, bool) or not isinstance(size, int) or size < 0:
                    raise ValueError("Tamanho declarado inválido.")
                if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                    raise ValueError("SHA-256 declarado inválido.")
                if size > self.max_file_bytes:
                    raise ValueError("Arquivo excede max_file_bytes.")
                total += size
                if total > self.max_total_bytes:
                    raise ValueError("Manifesto excede max_total_bytes.")
                path = self._resolve_project_path(name)
                if not path.is_file():
                    raise FileNotFoundError(path)
                actual_size = path.stat().st_size
                if actual_size != size:
                    raise ValueError(f"Tamanho divergente: esperado {size}, encontrado {actual_size}.")
                actual_digest = self._sha256(path)
                if actual_digest != digest:
                    raise ValueError("SHA-256 divergente.")
            except (OSError, ValueError, TypeError) as exc:
                issues.append(BinaryIntegrityIssue(str(relative), "binary.integrity", str(exc)))
        return BinaryIntegrityReport(checked, tuple(issues))

    def _relative_argument(self, value: str | Path) -> str:
        raw = Path(value).expanduser()
        if raw.is_absolute():
            try:
                relative = raw.relative_to(self.root)
            except ValueError as exc:
                raise BinaryIntegrityError("Caminho precisa ficar dentro do projeto.") from exc
            return self._safe_relative(relative.as_posix())
        return self._safe_relative(raw.as_posix().replace("\\", "/"))

    @staticmethod
    def _input_relative(value: str | Path) -> str:
        if isinstance(value, Path):
            normalized = value.as_posix()
        else:
            normalized = str(value).replace("\\", "/")
        return BinaryArtifactVerifier._safe_relative(normalized)

    @staticmethod
    def _safe_relative(value: str) -> str:
        if (
            not isinstance(value, str) or not value or "\\" in value
            or re.match(r"^[A-Za-z]:", value)
        ):
            raise BinaryIntegrityError(f"Caminho inválido: {value!r}")
        path = PurePosixPath(value)
        if path.is_absolute() or path.as_posix() != value or any(
            part in {"", ".", ".."} for part in path.parts
        ):
            raise BinaryIntegrityError(f"Caminho inseguro: {value!r}")
        return value

    def _resolve_project_path(self, relative: str, *, allow_missing: bool = False) -> Path:
        path = self.root
        for part in PurePosixPath(relative).parts:
            path = path / part
            if path.is_symlink():
                raise BinaryIntegrityError(f"Links simbólicos não são permitidos: {relative}")
        resolved = path.resolve(strict=not allow_missing)
        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            raise BinaryIntegrityError(f"Caminho fora do projeto: {relative}") from exc
        return resolved

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
