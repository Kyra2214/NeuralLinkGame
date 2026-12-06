"""Diário durável de execução para detectar e retomar gerações interrompidas."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any


class RunRecoveryJournal:
    SCHEMA_VERSION = 1

    def __init__(self, project_root: str | Path, run_id: str = "default") -> None:
        if not run_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in run_id):
            raise ValueError("run_id inválido.")
        self.directory = Path(project_root).expanduser().resolve() / "run_logs"
        self.path = self.directory / f"{run_id}.json"

    def begin_generation(
        self, generation: int, checkpoint_id: str, next_checkpoint_id: str | None = None
    ) -> None:
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser inteiro não negativo.")
        if not checkpoint_id:
            raise ValueError("checkpoint_id é obrigatório.")
        state = self.read()
        state.update({
            "kind": "neural_link_game_run",
            "schema_version": self.SCHEMA_VERSION,
            "status": "running",
            "active_generation": generation,
            "resume_checkpoint_id": checkpoint_id,
            "pending_next_checkpoint_id": next_checkpoint_id,
            "started_at": state.get("started_at") or self._now(),
            "updated_at": self._now(),
            "events": state.get("events", []) + [{
                "event": "generation_started",
                "generation": generation,
                "checkpoint_id": checkpoint_id,
                "at": self._now(),
            }],
        })
        self._write(state)

    def complete_generation(self, generation: int, next_checkpoint_id: str) -> None:
        state = self.read()
        if state.get("status") != "running" or state.get("active_generation") != generation:
            raise ValueError("Não há geração ativa correspondente no diário.")
        state.update({
            "status": "ready",
            "last_completed_generation": generation,
            "active_generation": None,
            "resume_checkpoint_id": next_checkpoint_id,
            "pending_next_checkpoint_id": None,
            "updated_at": self._now(),
        })
        state.setdefault("events", []).append({
            "event": "generation_completed",
            "generation": generation,
            "next_checkpoint_id": next_checkpoint_id,
            "at": self._now(),
        })
        self._write(state)

    def reconcile_completed_checkpoint(self, generation: int, checkpoint_id: str) -> None:
        """Reconcilia crash ocorrido após salvar o próximo checkpoint e antes do journal."""
        state = self.read()
        state.update({
            "status": "ready",
            "last_completed_generation": generation - 1,
            "active_generation": None,
            "resume_checkpoint_id": checkpoint_id,
            "pending_next_checkpoint_id": None,
            "updated_at": self._now(),
        })
        state.setdefault("events", []).append({
            "event": "checkpoint_reconciled_after_interruption",
            "generation": generation,
            "checkpoint_id": checkpoint_id,
            "at": self._now(),
        })
        self._write(state)

    def record_failure(self, generation: int, error: BaseException) -> None:
        state = self.read()
        # Num diário ainda sem begin_generation, read() devolve só {"events": []};
        # sem estes campos o arquivo gravado ficaria ilegível para read().
        state.update({
            "kind": "neural_link_game_run",
            "schema_version": self.SCHEMA_VERSION,
            "status": "interrupted",
            "active_generation": generation,
            "updated_at": self._now(),
        })
        state.setdefault("events", []).append({
            "event": "generation_failed",
            "generation": generation,
            "error_type": type(error).__name__,
            "error": str(error),
            "at": self._now(),
        })
        self._write(state)

    def read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"events": []}
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Diário de execução corrompido: {exc}") from exc
        if (
            not isinstance(state, dict)
            or state.get("kind") != "neural_link_game_run"
            or state.get("schema_version") != self.SCHEMA_VERSION
            or not isinstance(state.get("events"), list)
        ):
            raise ValueError("Formato do diário de execução incompatível.")
        return state

    def interrupted_checkpoint(self) -> str | None:
        state = self.read()
        if state.get("status") not in {"running", "interrupted"}:
            return None
        value = state.get("resume_checkpoint_id")
        return value if isinstance(value, str) and value else None

    def _write(self, state: dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        content = json.dumps(state, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n", dir=self.directory,
                prefix=f".{self.path.name}.", suffix=".tmp", delete=False,
            ) as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
                temporary = Path(handle.name)
            os.replace(temporary, self.path)
            if hasattr(os, "O_DIRECTORY"):
                descriptor = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
        except OSError:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()
