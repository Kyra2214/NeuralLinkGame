package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class GridCellSelectionTest {
    private fun draft() = EditorDraft("Células", 20, 20)

    @Test
    fun tapTogglesOneCellWithoutChangingTheDraft() {
        val original = draft()
        val selected = GridCellSelection().toggle(original, Cell(3, 4))!!

        assertEquals(setOf(Cell(3, 4)), selected.cells)
        assertEquals(GridCellSelection(), selected.toggle(original, Cell(3, 4)))
        assertEquals(emptyList<GridBlock>(), original.blocks)
    }

    @Test
    fun dragSelectsInclusiveRectangleRegardlessOfDirection() {
        val selected = GridCellSelection().rectangle(draft(), Cell(4, 5), Cell(2, 3))!!

        assertEquals(9, selected.cells.size)
        assertEquals(
            setOf(Cell(2, 3), Cell(3, 3), Cell(4, 3), Cell(2, 4), Cell(3, 4), Cell(4, 4),
                Cell(2, 5), Cell(3, 5), Cell(4, 5)),
            selected.cells,
        )
    }

    @Test
    fun selectionRejectsOutOfBoundsTapAndOversizedRectangle() {
        val original = draft()

        assertNull(GridCellSelection().toggle(original, Cell(-1, 0)))
        assertNull(
            GridCellSelection().rectangle(
                original.copy(cols = 1000, rows = 1000),
                Cell(0, 0), Cell(999, 999),
            ),
        )
    }

    @Test
    fun rectangleClipsDragToGridBounds() {
        val selected = GridCellSelection().rectangle(draft(), Cell(-3, -2), Cell(1, 1))!!

        assertEquals(4, selected.cells.size)
        assertEquals(true, Cell(0, 0) in selected.cells)
        assertEquals(false, Cell(2, 1) in selected.cells)
    }
}
