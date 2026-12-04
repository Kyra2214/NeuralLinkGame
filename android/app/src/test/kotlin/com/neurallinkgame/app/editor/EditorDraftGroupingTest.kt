package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftGroupingTest {
    private fun draft() = EditorDraft(
        name = "Grupos",
        cols = 12,
        rows = 10,
        start = Cell(0, 0),
        goal = Cell(11, 9),
        blocks = listOf(
            GridBlock(BlockType.Wall, 2, 2, 1, 1),
            GridBlock(BlockType.Obstacle, 5, 2, 1, 1),
            GridBlock(BlockType.Platform, 8, 2, 1, 1),
        ),
    )

    @Test
    fun groupAndUngroupPersistIdentityOnSelectedBlocks() {
        val grouped = draft().groupBlocks(setOf(0, 1))
        assertNull(grouped.error)
        val groupId = grouped.draft.blocks[0].groupId
        assertEquals("group-0001", groupId)
        assertEquals(groupId, grouped.draft.blocks[1].groupId)
        assertNull(grouped.draft.blocks[2].groupId)

        val ungrouped = grouped.draft.ungroupBlocks(setOf(0, 1))
        assertNull(ungrouped.error)
        assertNull(ungrouped.draft.blocks[0].groupId)
        assertNull(ungrouped.draft.blocks[1].groupId)
    }

    @Test
    fun duplicateGroupGetsANewIdentityAndKeepsInternalMembership() {
        val grouped = draft().groupBlocks(setOf(0, 1)).draft
        val duplicated = grouped.duplicateBlocks(setOf(0, 1))

        assertNull(duplicated.error)
        val originalGroup = duplicated.draft.blocks[0].groupId
        val copiedFirst = duplicated.draft.blocks[3].groupId
        val copiedSecond = duplicated.draft.blocks[4].groupId
        assertEquals("group-0001", originalGroup)
        assertEquals("group-0001-copy-1", copiedFirst)
        assertEquals(copiedFirst, copiedSecond)
    }

    @Test
    fun groupRejectsLockedLayersAndSingleSelection() {
        val base = draft().addLayer("Protegida").draft
        val locked = base.updateLayer("layer-2", locked = true).draft
        val withGroupedCandidate = locked.copy(
            blocks = locked.blocks + GridBlock(
                BlockType.Wall, 2, 5, 1, 1, layerId = "layer-2",
            ),
        )
        assertNotNull(withGroupedCandidate.groupBlocks(setOf(0)).error)
        assertNotNull(withGroupedCandidate.groupBlocks(setOf(0, 3)).error)
    }
    @Test
    fun groupIdentityIsSerializedAndRestored() {
        val grouped = draft().groupBlocks(setOf(0, 1)).draft
        val params = grouped.toParams()
        val restored = EditorDraft.fromParams(params)
        assertEquals(grouped.blocks.map { it.groupId }, restored.blocks.map { it.groupId })
    }

    @Test
    fun rotateBlocksTurnsTheWholeSelectionAroundItsSharedCenter() {
        val original = EditorDraft(
            name = "Rotação em grupo",
            cols = 12,
            rows = 10,
            start = Cell(0, 0),
            goal = Cell(11, 9),
            blocks = listOf(
                GridBlock(BlockType.Wall, 2, 2, 2, 1),
                GridBlock(BlockType.Obstacle, 5, 2, 1, 2),
            ),
        )

        val result = original.rotateBlocks(setOf(0, 1))

        assertNull(result.error)
        assertEquals(90.0, result.draft.blocks[0].rotationDegrees, 0.000001)
        assertEquals(90.0, result.draft.blocks[1].rotationDegrees, 0.000001)
        assertEquals(4, result.draft.blocks[0].col)
        assertEquals(1, result.draft.blocks[0].row)
        assertEquals(3, result.draft.blocks[1].col)
        assertEquals(4, result.draft.blocks[1].row)
    }

}
