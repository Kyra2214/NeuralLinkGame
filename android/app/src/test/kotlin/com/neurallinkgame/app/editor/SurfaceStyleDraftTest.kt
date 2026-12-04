package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class SurfaceStyleDraftTest {
    private fun draft() = EditorDraft(
        name = "Superfícies",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(BlockType.Floor, 1, 1, 3, 2),
            GridBlock(BlockType.Path, 5, 5, 4, 1),
        ),
    )

    @Test
    fun floorAndPathColorsSurviveRoundTrip() {
        val floor = draft().updateBlock(0, BlockType.Floor, 3, 2, color = "#123456")
        assertNull(floor.error)
        val path = floor.draft.updateBlock(1, BlockType.Path, 4, 1, thickness = 0.4, color = "#ABCDEF")
        assertNull(path.error)

        val restored = EditorDraft.fromParams(path.draft.toParams())
        assertEquals(path.draft, restored)
        assertEquals("#123456", restored.blocks[0].colorOverride)
        assertEquals("#abcdef", restored.blocks[1].colorOverride)
        assertEquals(0.4, restored.blocks[1].thickness, 0.000001)
    }

    @Test
    fun invalidSurfaceColorIsRejected() {
        val invalid = draft().updateBlock(0, BlockType.Floor, 3, 2, color = "red")
        assertNotNull(invalid.error)
    }
}
