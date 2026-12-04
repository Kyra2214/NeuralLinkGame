package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftPathDrawingTest {
    private fun draft() = EditorDraft(
        name = "Caminhos",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
    )

    @Test
    fun drawPathSegmentBetweenCellCenters() {
        val result = draft().addPathSegment(Cell(2, 2), Cell(5, 2), 0.25)

        assertNull(result.error)
        val path = result.draft.blocks.single()
        assertEquals(BlockType.Path, path.type)
        assertEquals(3, path.w)
        assertEquals(1, path.h)
        assertEquals(0.0, path.rotationDegrees, 0.000001)
        assertEquals(0.25, path.thickness, 0.000001)
        assertEquals(4.0, path.col + path.w / 2.0 + path.offsetX, 0.000001)
        assertEquals(2.5, path.row + path.h / 2.0 + path.offsetY, 0.000001)
    }

    @Test
    fun drawDiagonalPathUsesItsDirectionAndContinuousOffsets() {
        val result = draft().addPathSegment(Cell(2, 2), Cell(4, 4), 0.3)

        assertNull(result.error)
        val path = result.draft.blocks.single()
        assertEquals(45.0, path.rotationDegrees, 0.000001)
        assertEquals(3.5, path.col + path.w / 2.0 + path.offsetX, 0.000001)
        assertEquals(3.5, path.row + path.h / 2.0 + path.offsetY, 0.000001)
    }

    @Test
    fun drawPathRejectsOutOfBoundsAndOverlap() {
        val outside = draft().addPathSegment(Cell(2, 2), Cell(15, 2))
        assertNotNull(outside.error)

        val withWall = draft().addSized(BlockType.Wall, Cell(3, 2), 1, 1).draft
        val overlap = withWall.addPathSegment(Cell(2, 2), Cell(5, 2))
        assertNotNull(overlap.error)
        assertEquals(1, overlap.draft.blocks.size)
    }
}
