package com.neurallinkgame.app.editor

/** Histórico limitado e simétrico de alterações do rascunho. */
data class DraftHistory(
    val undo: List<EditorDraft> = emptyList(),
    val redo: List<EditorDraft> = emptyList(),
) {
    val canUndo: Boolean get() = undo.isNotEmpty()
    val canRedo: Boolean get() = redo.isNotEmpty()

    /** Uma edição nova descarta a trilha de refazer, como em editores convencionais. */
    fun record(previous: EditorDraft): DraftHistory = copy(
        undo = (undo + previous).takeLast(MAX_ENTRIES),
        redo = emptyList(),
    )

    fun undo(current: EditorDraft): DraftHistoryStep? {
        val previous = undo.lastOrNull() ?: return null
        return DraftHistoryStep(
            draft = previous,
            history = copy(
                undo = undo.dropLast(1),
                redo = (redo + current).takeLast(MAX_ENTRIES),
            ),
        )
    }

    fun redo(current: EditorDraft): DraftHistoryStep? {
        val next = redo.lastOrNull() ?: return null
        return DraftHistoryStep(
            draft = next,
            history = copy(
                undo = (undo + current).takeLast(MAX_ENTRIES),
                redo = redo.dropLast(1),
            ),
        )
    }

    companion object {
        const val MAX_ENTRIES = 100
    }
}

data class DraftHistoryStep(val draft: EditorDraft, val history: DraftHistory)
