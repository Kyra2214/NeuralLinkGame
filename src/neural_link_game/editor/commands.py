"""Comandos reversíveis usados pelo editor."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Callable

from neural_link_game.domain.phase import PhaseDocument


@dataclass(slots=True)
class PhaseSnapshotCommand:
    description: str
    before: PhaseDocument
    after: PhaseDocument

    def undo(self) -> PhaseDocument:
        return deepcopy(self.before)

    def redo(self) -> PhaseDocument:
        return deepcopy(self.after)


def create_snapshot_command(
    description: str,
    before: PhaseDocument,
    after: PhaseDocument,
) -> PhaseSnapshotCommand:
    return PhaseSnapshotCommand(description, deepcopy(before), deepcopy(after))
