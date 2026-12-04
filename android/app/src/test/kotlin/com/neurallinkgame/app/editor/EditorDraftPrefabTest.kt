package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftPrefabTest {
    private fun draft() = EditorDraft(
        name = "Prefabs",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(GridBlock(BlockType.Wall, 1, 1, 1, 1)),
    )

    @Test
    fun insertPrefabPositionsBlocksAtAnchorAndCreatesIndependentGroupAndPairIds() {
        val prefab = listOf(
            GridBlock(
                BlockType.Teleporter, 1, 1, 1, 1,
                teleporterPairId = "pair-a",
                groupId = "prefab-group",
            ),
            GridBlock(
                BlockType.Teleporter, 3, 1, 1, 1,
                teleporterPairId = "pair-a",
                groupId = "prefab-group",
            ),
        )

        val result = draft().insertPrefab(prefab, Cell(5, 5))

        assertNull(result.error)
        val first = result.draft.blocks[1]
        val second = result.draft.blocks[2]
        assertEquals(5, first.col)
        assertEquals(5, first.row)
        assertEquals(7, second.col)
        assertEquals(5, second.row)
        assertEquals(first.groupId, second.groupId)
        assertNotEquals("prefab-group", first.groupId)
        assertEquals(first.teleporterPairId, second.teleporterPairId)
        assertNotEquals("pair-a", first.teleporterPairId)
    }

    @Test
    fun pasteRejectsAnIncompleteTeleporterPair() {
        val prefab = listOf(
            GridBlock(BlockType.Teleporter, 1, 1, 1, 1, teleporterPairId = "pair-a"),
        )
        val result = draft().insertPrefab(prefab, Cell(5, 5))
        org.junit.Assert.assertNotNull(result.error)
        assertEquals(1, result.draft.blocks.size)
    }
}
