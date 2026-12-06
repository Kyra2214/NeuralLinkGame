"""Verificação de integridade para arquivos JSON versionados do projeto."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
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


class SqliteLogicError(ValueError):
    """Banco SQLite legível, mas com inconsistência de conteúdo (não é erro de formato)."""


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
            candidates = sorted(
                item for item in base.rglob("*")
                if item.is_file() and item.suffix.lower() in {".json", ".db", ".sqlite", ".sqlite3"}
            )
            for path in candidates:
                checked += 1
                relative_path = str(path.relative_to(self.root))
                try:
                    path.resolve().relative_to(self.root)
                    if path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
                        self._check_sqlite(path)
                        continue
                    raw = path.read_bytes()
                    document = json.loads(raw.decode("utf-8"))
                    self._validate_finite(document)
                    if relative.startswith("phases") or path.is_relative_to(self.root / "phases"):
                        self._validate_phase(raw.decode("utf-8"))
                except sqlite3.Error as exc:
                    issues.append(IntegrityIssue(relative_path, "sqlite.error", str(exc)))
                except SqliteLogicError as exc:
                    issues.append(IntegrityIssue(relative_path, "sqlite.logic", str(exc)))
                except (OSError, UnicodeDecodeError) as exc:
                    issues.append(IntegrityIssue(relative_path, "file.read", str(exc)))
                except json.JSONDecodeError as exc:
                    issues.append(IntegrityIssue(
                        relative_path, "json.syntax",
                        f"Linha {exc.lineno}, coluna {exc.colno}: {exc.msg}",
                    ))
                except ValueError as exc:
                    issues.append(IntegrityIssue(relative_path, "json.value", str(exc)))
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

    @staticmethod
    def _check_sqlite(path: Path) -> None:
        uri = path.as_uri() + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        try:
            result = connection.execute("PRAGMA integrity_check").fetchone()
            if result is None or result[0] != "ok":
                raise SqliteLogicError(f"SQLite integrity_check: {result[0] if result else 'sem resultado'}")
            violations = connection.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise SqliteLogicError(f"SQLite contém {len(violations)} violação(ões) de chave estrangeira.")
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            connection.close()
        if {"memory_metadata", "discoveries", "discovery_evidence"}.issubset(tables):
            from neural_link_game.memory.integrity import CollectiveMemoryIntegrityAuditor
            report = CollectiveMemoryIntegrityAuditor(path).audit()
            if not report.is_valid:
                details = "; ".join(
                    f"{issue.code}: {issue.message}" for issue in report.issues[:5]
                )
                raise SqliteLogicError(f"Auditoria lógica da memória coletiva falhou: {details}")

    @staticmethod
    def _validate_phase(content: str) -> None:
        from neural_link_game.domain.phase_validation import PhaseValidator
        from neural_link_game.persistence.phase_codec import decode_phase
        phase = decode_phase(content)
        result = PhaseValidator().validate(phase)
        if not result.is_valid:
            details = "; ".join(issue.message for issue in result.errors)
            raise ValueError(f"Validação semântica da fase falhou: {details}")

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
