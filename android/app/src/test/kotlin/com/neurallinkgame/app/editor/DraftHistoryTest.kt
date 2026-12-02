package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DraftHistoryTest {
    private fun initial() = EditorDraft("Histórico", 10, 10)

    @Test
    fun undoAndRedoRestoreExactDraftSnapshots() {
        val first = initial().setPoint(true, Cell(1, 1)).draft
        val second = first.setPoint(false, Cell(8, 8)).draft
        val history = DraftHistory().record(initial()).record(first)

        val undone = history.undo(second)!!
        assertEquals(first, undone.draft)
        assertTrue(undone.history.canRedo)
        assertTrue(undone.history.canUndo)

        val redone = undone.history.redo(undone.draft)!!
        assertEquals(second, redone.draft)
        assertTrue(redone.history.canUndo)
        assertFalse(redone.history.canRedo)
    }

    @Test
    fun newEditAfterUndoClearsRedoBranch() {
        val first = initial().setPoint(true, Cell(1, 1)).draft
        val second = first.setPoint(false, Cell(8, 8)).draft
        val history = DraftHistory().record(initial()).record(first)
        val undone = history.undo(second)!!
        val branch = undone.draft.setPoint(false, Cell(7, 7)).draft
        val updated = undone.history.record(undone.draft)

        assertEquals(Cell(7, 7), branch.goal)
        assertFalse(updated.canRedo)
    }

    @Test
    fun emptyHistoryDoesNotProduceUndoOrRedoSteps() {
        val draft = initial()
        val history = DraftHistory()

        assertNull(history.undo(draft))
        assertNull(history.redo(draft))
        assertFalse(history.canUndo)
        assertFalse(history.canRedo)
    }

    @Test
    fun historyIsBoundedToOneHundredSnapshots() {
        var history = DraftHistory()
        var current = initial()
        repeat(DraftHistory.MAX_ENTRIES + 20) { index ->
            history = history.record(current)
            current = current.copy(name = "Histórico $index")
        }

        assertEquals(DraftHistory.MAX_ENTRIES, history.undo.size)
    }
}
