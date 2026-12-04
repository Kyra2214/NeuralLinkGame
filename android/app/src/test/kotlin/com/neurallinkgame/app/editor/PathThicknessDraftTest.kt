package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PathThicknessDraftTest {
    private fun draft() = EditorDraft(
        name = "Caminho fino",
        cols = 12,
        rows = 8,
        start = Cell(0, 0),
        goal = Cell(11, 7),
        blocks = listOf(GridBlock(BlockType.Path, 2, 3, 5, 1)),
    )

    @Test
    fun continuousThicknessChangesPhysicalDimensionsAndSurvivesRoundTrip() {
        val result = draft().updateBlock(0, BlockType.Path, 5, 1, thickness = 0.25)
        assertNull(result.error)
        val block = result.draft.blocks.single()
        assertEquals(5.0, block.physicalWidth, 0.000001)
        assertEquals(0.25, block.physicalHeight, 0.000001)

        val restored = EditorDraft.fromParams(result.draft.toParams())
        assertEquals(result.draft, restored)
        assertEquals(0.25, restored.blocks.single().thickness, 0.000001)
    }

    @Test
    fun pathThicknessMustBePositiveAndFitTheWorld() {
        val invalid = draft().updateBlock(0, BlockType.Path, 5, 1, thickness = 0.0)
        val edgeDraft = draft().copy(blocks = listOf(GridBlock(BlockType.Path, 2, 0, 5, 1)))
        val outside = edgeDraft.updateBlock(0, BlockType.Path, 5, 1, thickness = 2.0)
        assertNotNull(invalid.error)
        assertNotNull(outside.error)
        assertFalse(outside.draft.blocks.single().thickness == 2.0)
    }

    @Test
    fun rotatedThinPathHitTestUsesPhysicalCenterAndThickness() {
        val path = GridBlock(
            BlockType.Path, 0, 0, 5, 1, rotationDegrees = 90.0, thickness = 0.25,
        )
        assertTrue(path.covers(Cell(2, 0)))
        assertTrue(path.covers(Cell(2, 2)))
        assertFalse(path.covers(Cell(0, 0)))
    }
}
