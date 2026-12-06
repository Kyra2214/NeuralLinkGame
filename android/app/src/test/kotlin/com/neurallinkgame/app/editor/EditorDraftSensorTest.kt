package com.neurallinkgame.app.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class EditorDraftSensorTest {
    private fun draft() = EditorDraft(
        name = "Sensores",
        cols = 12,
        rows = 12,
        start = Cell(0, 0),
        goal = Cell(11, 11),
        blocks = listOf(
            GridBlock(BlockType.Enemy, 5, 5, 1, 1, behavior = "pursue", targetEntityId = "block-0002"),
        ),
    )

    @Test
    fun enemySensorRangeAndFieldOfViewCanBeUpdated() {
        val result = draft().updateBlock(
            index = 0,
            type = BlockType.Enemy,
            width = 1,
            height = 1,
            detectionRange = 8.5,
            fovDegrees = 110.0,
        )

        assertNull(result.error)
        assertEquals(8.5, result.draft.blocks[0].detectionRange, 0.000001)
        assertEquals(110.0, result.draft.blocks[0].fovDegrees, 0.000001)
    }

    @Test
    fun enemySensorRejectsNonPositiveRangeAndOutOfRangeFov() {
        val original = draft()
        val badRange = original.updateBlock(
            index = 0, type = BlockType.Enemy, width = 1, height = 1,
            detectionRange = 0.0, fovDegrees = 90.0,
        )
        assertNotNull(badRange.error)
        assertEquals(original.blocks, badRange.draft.blocks)

        val badFov = original.updateBlock(
            index = 0, type = BlockType.Enemy, width = 1, height = 1,
            detectionRange = 5.0, fovDegrees = 361.0,
        )
        assertNotNull(badFov.error)
        assertEquals(original.blocks, badFov.draft.blocks)
    }
}
