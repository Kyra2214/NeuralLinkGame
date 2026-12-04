package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftAlignmentTest {
    private fun draft(blocks: List<GridBlock>) = EditorDraft(
        name = "Alinhamento",
        cols = 12,
        rows = 10,
        start = Cell(0, 0),
        goal = Cell(11, 9),
        blocks = blocks,
    )

    @Test
    fun alignBlocksMovesSelectedBoundsToTheSameLeftEdge() {
        val original = draft(listOf(
            GridBlock(BlockType.Wall, 1, 1, 1, 1),
            GridBlock(BlockType.Obstacle, 5, 4, 2, 1),
        ))

        val result = original.alignBlocks(setOf(0, 1), "left")

        assertNull(result.error)
        assertEquals(1, result.draft.blocks[0].col)
        assertEquals(1, result.draft.blocks[1].col)
        assertEquals(4, result.draft.blocks[1].row)
    }

    @Test
    fun alignBlocksRejectsAnOverlapWithoutChangingTheDraft() {
        val original = draft(listOf(
            GridBlock(BlockType.Wall, 1, 1, 1, 1),
            GridBlock(BlockType.Obstacle, 5, 1, 1, 1),
        ))

        val result = original.alignBlocks(setOf(0, 1), "left")

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }

    @Test
    fun distributeBlocksEvenlySpreadsTheGapsAndKeepsOuterBounds() {
        val original = draft(listOf(
            GridBlock(BlockType.Wall, 1, 1, 1, 1),
            GridBlock(BlockType.Obstacle, 4, 1, 1, 1),
            GridBlock(BlockType.Platform, 8, 1, 1, 1),
        ))

        val result = original.distributeBlocks(setOf(0, 1, 2), "horizontal")

        assertNull(result.error)
        val blocks = result.draft.blocks
        assertEquals(1, blocks[0].col)
        assertEquals(8, blocks[2].col)
        val firstGap = blocks[1].col + blocks[1].offsetX -
            (blocks[0].col + blocks[0].offsetX + 1.0)
        val secondGap = blocks[2].col + blocks[2].offsetX -
            (blocks[1].col + blocks[1].offsetX + 1.0)
        assertEquals(firstGap, secondGap, 0.000001)
    }

    @Test
    fun distributeBlocksRequiresAtLeastThreeItems() {
        val original = draft(listOf(
            GridBlock(BlockType.Wall, 1, 1, 1, 1),
            GridBlock(BlockType.Obstacle, 5, 1, 1, 1),
        ))

        val result = original.distributeBlocks(setOf(0, 1), "horizontal")

        assertNotNull(result.error)
        assertEquals(original.blocks, result.draft.blocks)
    }
}
