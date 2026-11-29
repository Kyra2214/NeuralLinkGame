"""Galeria local de fases, em modo somente leitura."""
from dataclasses import dataclass
from pathlib import Path

from neural_link_game.core.errors import PersistenceError
from neural_link_game.domain.phase_validation import PhaseValidator
from neural_link_game.persistence.phase_codec import decode_phase


@dataclass(frozen=True, slots=True)
class PhaseGalleryEntry:
    phase_id: str | None
    name: str
    path: Path
    revision: int | None
    entity_count: int
    objective_count: int
    valid: bool
    error: str | None = None


class PhaseGallery:
    """Indexa fases locais sem corrigir, mover ou remover arquivos."""

    def __init__(self, project_root: str | Path) -> None:
        self.root = Path(project_root).expanduser().resolve()
        self.phases_root = self.root / "phases"
        self.validator = PhaseValidator()

    def list_entries(self, *, include_invalid: bool = False) -> tuple[PhaseGalleryEntry, ...]:
        if not self.phases_root.exists():
            return ()
        entries: list[PhaseGalleryEntry] = []
        for path in sorted(self.phases_root.rglob("*.json")):
            try:
                path.resolve().relative_to(self.phases_root.resolve())
                phase = decode_phase(path.read_text(encoding="utf-8"))
                validation = self.validator.validate(phase)
                errors = [item.message for item in validation.errors]
                entry = PhaseGalleryEntry(
                    phase.phase_id, phase.name, path, phase.revision,
                    len(phase.entities), len(phase.objectives.objectives),
                    validation.is_valid, "; ".join(errors) if errors else None,
                )
            except (OSError, UnicodeDecodeError, ValueError, KeyError, PersistenceError) as exc:
                entry = PhaseGalleryEntry(
                    None, path.stem, path, None, 0, 0, False, str(exc),
                )
            if include_invalid or entry.valid:
                entries.append(entry)
        return tuple(entries)

    def find(self, phase_id: str) -> PhaseGalleryEntry:
        if not phase_id or not phase_id.strip():
            raise ValueError("phase_id obrigatório.")
        matches = [
            item for item in self.list_entries(include_invalid=True)
            if item.phase_id == phase_id
        ]
        if not matches:
            raise FileNotFoundError(f"Fase não encontrada: {phase_id}")
        if len(matches) > 1:
            raise ValueError(f"phase_id duplicado na galeria: {phase_id}")
        return matches[0]
