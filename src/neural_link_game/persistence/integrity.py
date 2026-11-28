"""Verificação de integridade para arquivos JSON versionados do projeto."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class IntegrityIssue:
    path: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class IntegrityReport:
    checked_files: int
    issues: tuple[IntegrityIssue, ...]

    @property
    def is_valid(self) -> bool:
        return not self.issues


class JsonIntegrityScanner:
    """Inspeciona JSON sem alterar ou descartar arquivos, inclusive os corrompidos."""

    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve()

    def scan(self, directories: Iterable[str] = (
        "phases", "generations", "knowledge", "experiments"
    )) -> IntegrityReport:
        issues: list[IntegrityIssue] = []
        checked = 0
        for relative in directories:
            base = self._safe_directory(relative)
            if not base.exists():
                continue
            for path in sorted(base.rglob("*.json")):
                if not path.is_file():
                    continue
                checked += 1
                try:
                    path.resolve().relative_to(self.root)
                    raw = path.read_bytes()
                    text = raw.decode("utf-8")
                    document = json.loads(text)
                    self._validate_finite(document)
                except (OSError, UnicodeDecodeError) as exc:
                    issues.append(IntegrityIssue(str(path.relative_to(self.root)), "file.read", str(exc)))
                except json.JSONDecodeError as exc:
                    issues.append(IntegrityIssue(
                        str(path.relative_to(self.root)), "json.syntax",
                        f"Linha {exc.lineno}, coluna {exc.colno}: {exc.msg}",
                    ))
                except ValueError as exc:
                    issues.append(IntegrityIssue(str(path.relative_to(self.root)), "json.value", str(exc)))
        return IntegrityReport(checked, tuple(issues))

    def sha256(self, relative_path: str) -> str:
        path = self._safe_file(relative_path)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def _safe_directory(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("Diretório de inspeção fora do projeto.") from exc
        return path

    def _safe_file(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("Arquivo fora do projeto.") from exc
        if not path.is_file():
            raise FileNotFoundError(relative)
        return path

    @classmethod
    def _validate_finite(cls, value) -> None:
        if isinstance(value, float):
            import math
            if not math.isfinite(value):
                raise ValueError("JSON contém valor numérico não finito.")
        elif isinstance(value, dict):
            for item in value.values():
                cls._validate_finite(item)
        elif isinstance(value, list):
            for item in value:
                cls._validate_finite(item)
